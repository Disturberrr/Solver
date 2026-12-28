import base64
import json

from ..errors import EngineError
from .base import Provider


class NvidiaProvider(Provider):
    """NVIDIA API Catalog (build.nvidia.com). Строгую схему принимают не все модели каталога,
    поэтому схема дублируется в тексте, а поля ответа проверяются здесь."""
    name = "nvidia"
    think_limit = 50.0  # дольше ждать нельзя: приложение прерывает запрос через 90 секунд
    quick = {"chat_template_kwargs": {"enable_thinking": False}}  # как отключить рассуждение; None — запасного пути нет

    def __init__(self, key, model, base_url, **kw):
        super().__init__(**kw)
        self.key, self.model, self.base = key, model, base_url
        self.strict = True

    async def complete(self, system, text, schema, image=None, extra=None):
        content = [{"type": "text", "text": text}]
        if image:
            content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(image).decode()}})
        body = {
            "model": self.model, "temperature": 0.2, "max_tokens": 8192,
            "messages": [
                {"role": "system", "content": f"{system}\nВерни только один JSON-объект по этой схеме, без пояснений и разметки:\n{json.dumps(schema, ensure_ascii=False)}"},
                {"role": "user", "content": content},
            ],
            **(extra or {}),
        }
        hurried = False
        try:
            data = await self._send(body, schema)
        except EngineError as e:
            if e.code != "ai_timeout" or not self.quick:
                raise
            hurried = True
            data = await self._send({**body, **self.quick}, schema, 30.0)
        try:
            raw = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raw = None
        out = self.parse_json(raw)
        if any(k not in out for k in schema["required"]):
            raise EngineError("ai_bad_response", "Сервис ИИ вернул неполный ответ. Попробуйте ещё раз.", 502)
        if hurried and "confidence" in out:  # ответ без рассуждения чаще ошибочен: просим перепроверить
            out["confidence"] = 0.4
        return out

    async def _send(self, body, schema, limit=None):
        limit = limit or self.think_limit
        url, headers = f"{self.base}/chat/completions", {"Authorization": f"Bearer {self.key}"}
        if self.strict:
            try:
                return await self.post(url, headers, {**body, "response_format": {"type": "json_schema", "json_schema": {"name": "result", "strict": True, "schema": schema}}}, limit)
            except EngineError as e:
                if e.code != "ai_rejected":
                    raise
        data = await self.post(url, headers, body, limit)
        self.strict = False  # модель не принимает схему, но без неё отвечает — больше не тратим лишний запрос
        return data
