import os
from functools import lru_cache
from pathlib import Path


def _load_dotenv():
    f = Path(__file__).resolve().parent.parent / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            k, sep, v = line.partition("=")
            if sep and not k.strip().startswith("#"):
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


@lru_cache
def settings():
    _load_dotenv()
    e = os.environ.get

    class S:
        token = e("ENGINE_TOKEN", "")
        require_token = e("REQUIRE_TOKEN", "0") == "1"
        provider = e("AI_PROVIDER", "auto")  # auto | deepseek | openai | gemini | nvidia | local | none
        deepseek_key = e("DEEPSEEK_API_KEY", "")
        deepseek_model = e("DEEPSEEK_MODEL", "deepseek-flash")
        deepseek_url = e("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
        openai_key = e("OPENAI_API_KEY", "")
        openai_model = e("OPENAI_MODEL", "gpt-5.6-terra")
        openai_url = e("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        gemini_key = e("GEMINI_API_KEY", "")
        gemini_model = e("GEMINI_MODEL", "gemini-3.6-flash")
        gemini_url = e("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        nvidia_key = e("NVIDIA_API_KEY", "")
        nvidia_model = e("NVIDIA_MODEL", "nvidia/nemotron-3.5-super-vl-120b-a12b")
        nvidia_url = e("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1").rstrip("/")
        local_model = e("LOCAL_AI_MODEL", "")
        local_url = e("LOCAL_AI_URL", "http://127.0.0.1:10100/inference/v1").rstrip("/")
        local_effort = e("LOCAL_AI_EFFORT", "none")
        ai_timeout = float(e("AI_TIMEOUT_SECONDS", "80"))
        solve_timeout = float(e("SOLVE_TIMEOUT_SECONDS", "12"))
        workers = int(e("SOLVER_WORKERS", "2"))
        local_ocr = e("LOCAL_OCR", "1") != "0"

    return S
