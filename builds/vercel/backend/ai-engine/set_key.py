"""Ввод ключа DeepSeek или NVIDIA: символы не показываются, ключ пишется только в .env на этом компьютере."""
import re
import sys
from getpass import getpass
from pathlib import Path

env = Path(__file__).parent / ".env"
if not env.exists():
    env.write_text((env.parent / ".env.example").read_text(encoding="utf-8"), encoding="utf-8")

key = getpass("Вставьте ключ DeepSeek (sk-…) или NVIDIA (nvapi-…) и нажмите Enter (символы не видны): ").strip()
kinds = {"DEEPSEEK_API_KEY": r"sk-[\w-]{20,}", "NVIDIA_API_KEY": r"nvapi-[\w-]{20,}"}
name = next((n for n, p in kinds.items() if re.fullmatch(p, key)), None)
if not name:
    sys.exit("Это не похоже на ключ DeepSeek (sk-…) или NVIDIA (nvapi-…). Ничего не изменено.")
text, n = re.subn(rf"(?m)^{name}=.*$", lambda _: f"{name}={key}", env.read_text(encoding="utf-8"))
env.write_text(text if n else f"{text.rstrip()}\n{name}={key}\n", encoding="utf-8")
print("Ключ сохранён. Проверяю связь…")
