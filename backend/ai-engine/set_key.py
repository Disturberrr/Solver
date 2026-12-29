"""Ввод ключа DeepSeek: символы не показываются, ключ пишется только в .env на этом компьютере."""
import re
import sys
from getpass import getpass
from pathlib import Path

env = Path(__file__).parent / ".env"
if not env.exists():
    env.write_text((env.parent / ".env.example").read_text(encoding="utf-8"), encoding="utf-8")

key = getpass("Вставьте ключ DeepSeek (sk-…) и нажмите Enter (символы не видны): ").strip()
name = "DEEPSEEK_API_KEY"
if not re.fullmatch(r"sk-[\w-]{20,}", key):
    sys.exit("Это не похоже на ключ DeepSeek (sk-…). Ничего не изменено.")
text, n = re.subn(rf"(?m)^{name}=.*$", lambda _: f"{name}={key}", env.read_text(encoding="utf-8"))
env.write_text(text if n else f"{text.rstrip()}\n{name}={key}\n", encoding="utf-8")
print("Ключ сохранён. Проверяю связь…")
