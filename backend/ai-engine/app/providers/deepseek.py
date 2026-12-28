from .base import QUICK_SCHEMA
from .nvidia import NvidiaProvider

BRISK = {"reasoning_effort": "low"}


class DeepSeekProvider(NvidiaProvider):
    """DeepSeek напрямую (platform.deepseek.com). Схему не принимает, только режим json_object:
    схема уходит в тексте, а поля ответа проверяет общий код."""
    name = "deepseek"
    quick = {"thinking": {"type": "disabled"}}

    async def complete(self, system, text, schema, image=None):
        # переписать условие со снимка можно без рассуждения, для коротких ответов с экрана хватает краткого
        extra = self.quick if image else BRISK if schema is QUICK_SCHEMA else {}
        return await super().complete(system, text, schema, image, extra)

    async def _send(self, body, schema, limit=None):
        return await self.post(f"{self.base}/chat/completions", {"Authorization": f"Bearer {self.key}"},
                               {**body, "response_format": {"type": "json_object"}}, limit or self.think_limit)
