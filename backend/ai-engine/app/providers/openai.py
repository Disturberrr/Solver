import base64

from .base import Provider


class OpenAIProvider(Provider):
    """OpenAI и любые сервисы с совместимым Chat Completions API."""
    name = "openai"

    def __init__(self, key, model, base_url, **kw):
        super().__init__(**kw)
        self.key, self.model, self.base = key, model, base_url

    async def complete(self, system, text, schema, image=None):
        content = [{"type": "text", "text": text}]
        if image:
            content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(image).decode()}})
        data = await self.post(f"{self.base}/chat/completions", {"Authorization": f"Bearer {self.key}"}, {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}],
            "response_format": {"type": "json_schema", "json_schema": {"name": "result", "strict": True, "schema": schema}},
        })
        try:
            raw = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError):
            raw = None
        return self.parse_json(raw)
