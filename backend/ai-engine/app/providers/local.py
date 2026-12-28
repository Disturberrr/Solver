from .nvidia import NvidiaProvider


class LocalProvider(NvidiaProvider):
    """Модель на этом же компьютере (Magnitude, Ollama, LM Studio): ключ не нужен, задания никуда не уходят.
    Малые модели чаще ошибаются в формате, поэтому берём ту же проверку схемы, что и для NVIDIA."""
    name = "local"
    think_limit = None
    quick = None

    def __init__(self, model, base_url, effort="", **kw):
        super().__init__("local", model, base_url, **kw)
        self.effort = effort

    async def _send(self, body, schema, limit=None):
        return await super()._send({**body, "reasoning_effort": self.effort} if self.effort else body, schema, limit)
