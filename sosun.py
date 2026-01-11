#meta developer: @ceylon1cy
#навайбкодил

from .. import loader, utils
import aiohttp
import asyncio
from typing import Optional


@loader.tds
class SummarizerMod(loader.Module):
    """Модуль для суммаризации текста через Mistral AI API"""
    
    strings = {
        "name": "Summarizer",
        "no_reply": "🚫 <b>Ответьте на текстовое сообщение командой для суммаризации.</b>",
        "no_text": "🚫 <b>В сообщении нет текста для суммаризации.</b>",
        "no_key": "🚫 <b>Не задан API ключ. Установить через конфиг модуля:</b> <code>.fcfg summarizer api_key ключ</code>",
        "requesting": "🧠 <b>Думаю…</b>",
        "error": "❌ <b>Возможно, вы не указали API ключ.\n\nУказать в конфиге: <code>.fcfg summarizer api_key ключ</code>. Если же он указан:\n<blockquote>Ошибка при обращении к API</b>: <code>{error}</code></blockquote>",
        "summary_title": "<b><a href=\"https://t.me/cocoon\">𝗖𝗼𝗰𝗼𝗼𝗻 𝗦𝘂𝗺𝗺𝗮𝗿𝘆</a></b>\n<blockquote>{content}</blockquote>",
        "doc": "📝 <b>Суммаризация текста</b>\nИспользование: <code>.sym [доп. инструкция]</code> в ответ на сообщение\n\nПараметры:\n• <code>[доп. инструкция]</code> - дополнительные пожелания для суммаризации (например, \"сделай короче\", \"акцент на технических деталях\")",
    }

    strings_ru = {
        "name": "Summarizer",
        "no_reply": "🚫 <b>Ответьте на текстовое сообщение командой для суммаризации.</b>",
        "no_text": "🚫 <b>В сообщении нет текста для суммаризации.</b>",
        "no_key": "🚫 <b>Не задан API ключ. Установить через конфиг модуля:</b> <code>.fcfg summarizer api_key ключ</code>",
        "requesting": "🧠 <b>Думаю…</b>",
        "error": "❌ <b>Возможно, вы не указали API ключ.\n\nУказать в конфиге: <code>.fcfg summarizer api_key ключ</code>. Если же он указан:\n<blockquote>Ошибка при обращении к API</b>: <code>{error}</code></blockquote>",
        "summary_title": "<b><a href=\"https://t.me/cocoon\">𝗖𝗼𝗰𝗼𝗼𝗻 𝗦𝘂𝗺𝗺𝗮𝗿𝘆</a></b>\n<blockquote>{content}</blockquote>",
        "doc": "📝 <b>Суммаризация текста</b>\nИспользование: <code>.sym [доп. инструкция]</code> в ответ на сообщение\n\nПараметры:\n• <code>[доп. инструкция]</code> - дополнительные пожелания для суммаризации (например, \"сделай короче\", \"акцент на технических деталях\")",
    }

    def __init__(self):
        self.config = loader.ModuleConfig(
            loader.ConfigValue(
                "api_base",
                "https://api.mistral.ai/v1",
                doc="Базовый URL Mistral API",
            ),
            loader.ConfigValue(
                "api_key",
                "key",
                doc="API ключ для Mistral API (получить на platform.mistral.ai)",
            ),
            loader.ConfigValue(
                "model",
                "mistral-small-latest",
                doc="Имя модели Mistral (mistral-small-latest, mistral-medium-latest, mistral-large-latest)",
            ),
            loader.ConfigValue(
                "temperature",
                0.2,
                doc="Параметр temperature (0.0-1.0)",
            ),
            loader.ConfigValue(
                "max_output_tokens",
                256,
                doc="Максимум токенов для ответа",
            ),
            loader.ConfigValue(
                "max_input_chars",
                32000,
                doc="Ограничение на длину входного текста (в символах). Mistral имеет большие лимиты контекста.",
            ),
            loader.ConfigValue(
                "system_prompt",
                "Ты — ассистент по суммаризации. Кратко и точно перескажи содержание входного текста. "
                "Отвечай на том же языке, что и исходный текст. Не пиши предисловий, не делай списков. 1–3 предложения.",
                doc="Системный промпт для суммаризации",
            ),
        )

    async def client_ready(self, client, db):
        self.client = client

    def _escape_html(self, text: str) -> str:
        if not text:
            return ""
        return (
            text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )

    def _truncate(self, text: str, max_chars: int) -> str:
        if text is None:
            return ""
        if len(text) <= max_chars:
            return text
        # Обрезаем с начала, оставляя последнюю часть, т.к. конец часто содержит выводы/резюме
        return text[-max_chars:]

    async def _summarize_via_mistral(self, text: str, extra_instruction: Optional[str] = None) -> str:
        api_base = self.config["api_base"].rstrip("/")
        api_key = self.config["api_key"]
        model = self.config["model"]
        temperature = float(self.config["temperature"])
        max_tokens = int(self.config["max_output_tokens"])
        system_prompt = str(self.config["system_prompt"])

        if extra_instruction:
            system_prompt = f"{system_prompt}\n\nДополнительные пожелания: {extra_instruction}"

        url = f"{api_base}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": f"Вот текст для суммаризации:\n\n{text}",
                },
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        timeout = aiohttp.ClientTimeout(total=90)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(url, json=payload, headers=headers) as resp:
                if resp.status != 200:
                    try:
                        err_json = await resp.json()
                        detail = err_json.get("message", str(err_json))
                    except Exception:
                        detail = await resp.text()
                    raise RuntimeError(f"HTTP {resp.status}: {detail}")
                data = await resp.json()
                try:
                    content = data["choices"][0]["message"]["content"]
                except (KeyError, IndexError, TypeError):
                    content = None
                if not content:
                    raise RuntimeError("Пустой ответ модели.")
                return content.strip()

    async def symcmd(self, message):
        """- суммаризировать текст (в ответ на сообщение)"""
        args = utils.get_args_raw(message)
        
        # Показываем справку при вызове команды без аргументов не в ответ на сообщение
        if not message.is_reply:
            await utils.answer(message, self.strings("doc"), parse_mode="HTML")
            return

        reply = await message.get_reply_message()
        raw = reply.raw_text or ""
        raw = raw.strip()
        if not raw:
            await utils.answer(message, self.strings("no_text"), parse_mode="HTML")
            return

        api_key = self.config["api_key"]
        if not api_key:
            await utils.answer(message, self.strings("no_key"), parse_mode="HTML")
            return

        max_chars = int(self.config["max_input_chars"])
        text = self._truncate(raw, max_chars)

        status = await utils.answer(message, self.strings("requesting"), parse_mode="HTML")
        try:
            summary = await self._summarize_via_mistral(text, extra_instruction=args if args else None)
            summary_html = self._escape_html(summary)
            out = self.strings("summary_title").format(content=summary_html)
            
            # Определяем topic_id (для чатов с топиками)
            reply_to_id = None
            if hasattr(message, 'reply_to_msg_id') and message.reply_to_msg_id:
                reply_to_id = message.reply_to_msg_id
            else:
                reply_to_id = reply.id
            
            # Пытаемся получить topic_id из исходного сообщения
            topic_id = None
            if hasattr(message, 'message') and hasattr(message.message, 'reply_to') and message.message.reply_to:
                try:
                    # Для супергрупп с топиками
                    if hasattr(message.message.reply_to, 'forum_topic_id'):
                        topic_id = message.message.reply_to.forum_topic_id
                except:
                    pass
            
            # Отправляем ответ в тот же топик
            try:
                # Если есть topic_id, отправляем в указанный топик
                if topic_id and topic_id > 1:  # 1 - это общий топик
                    result = await message.client.send_message(
                        message.peer_id,
                        out,
                        parse_mode="HTML",
                        link_preview=False,
                        reply_to=reply_to_id,
                        forum_topic=topic_id
                    )
                else:
                    # Или обычный ответ
                    result = await message.client.send_message(
                        message.peer_id,
                        out,
                        parse_mode="HTML",
                        link_preview=False,
                        reply_to=reply_to_id
                    )
                
                # Удаляем сообщение со статусом
                if status:
                    await status.delete()
                    
                return result
                    
            except Exception as e:
                # Fallback: отправляем через обычный ответ
                if status:
                    await utils.answer(status, out, parse_mode="HTML")
                else:
                    await utils.answer(message, out, parse_mode="HTML")
                
        except Exception as e:
            err = self._escape_html(str(e))
            await utils.answer(status or message, self.strings("error").format(error=err), parse_mode="HTML")
