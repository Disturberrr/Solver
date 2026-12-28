import base64

from .base import Provider


class GeminiProvider(Provider):
    name = "gemini"

    def __init__(self, key, model, base_url, **kw):
        super().__init__(**kw)
        self.key, self.model, self.base = key, model, base_url

    async def complete(self, system, text, schema, image=None):
        parts = [{"text": text}]
        if image:
            parts.append({"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(image).decode()}})
        data = await self.post(f"{self.base}/models/{self.model}:generateContent", {"x-goog-api-key": self.key}, {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"responseMimeType": "application/json", "responseJsonSchema": schema},
        })
        try:
            raw = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"] if not p.get("thought"))
        except (KeyError, IndexError):
            raw = None
        return self.parse_json(raw)
