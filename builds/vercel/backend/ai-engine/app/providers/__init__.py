from ..config import settings
from .base import Provider
from .deepseek import DeepSeekProvider
from .gemini import GeminiProvider
from .local import LocalProvider
from .nvidia import NvidiaProvider
from .openai import OpenAIProvider


def create_provider(transport=None) -> Provider | None:
    s = settings()
    kw = {"timeout": s.ai_timeout, "transport": transport}
    factories = {
        "deepseek": (s.deepseek_key, lambda: DeepSeekProvider(s.deepseek_key, s.deepseek_model, s.deepseek_url, **kw)),
        "openai": (s.openai_key, lambda: OpenAIProvider(s.openai_key, s.openai_model, s.openai_url, **kw)),
        "gemini": (s.gemini_key, lambda: GeminiProvider(s.gemini_key, s.gemini_model, s.gemini_url, **kw)),
        "nvidia": (s.nvidia_key, lambda: NvidiaProvider(s.nvidia_key, s.nvidia_model, s.nvidia_url, **kw)),
        "local": (s.local_model, lambda: LocalProvider(s.local_model, s.local_url, s.local_effort, **kw)),
    }
    if s.provider == "none":
        return None
    names = list(factories) if s.provider == "auto" else [s.provider]
    for n in names:
        if n not in factories:
            raise RuntimeError(f"Неизвестный AI_PROVIDER: {n}")
        key, make = factories[n]
        if key:
            return make()
    return None
