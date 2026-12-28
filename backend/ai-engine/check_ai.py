"""Проверка подключения ИИ: один настоящий запрос на текст и один на изображение. Ключ не печатается."""
import asyncio
import io
import sys
import time

from PIL import Image, ImageDraw

from app.errors import EngineError
from app.providers import create_provider
from app.providers.base import RECOGNIZE_PROMPT, RECOGNIZE_SCHEMA, SOLVE_PROMPT, SOLVE_SCHEMA


async def main() -> int:
    p = create_provider()
    if not p:
        print("Ключ не задан: заполните DEEPSEEK_API_KEY, NVIDIA_API_KEY, OPENAI_API_KEY или GEMINI_API_KEY в backend/ai-engine/.env")
        return 1
    print(f"Провайдер: {p.name}, модель: {p.model}")
    im = Image.new("RGB", (640, 160), "white")
    ImageDraw.Draw(im).text((40, 50), "2x + 3 = 5", fill="black", font_size=48)
    buf = io.BytesIO()
    im.save(buf, "JPEG")
    failed = 0
    for title, args, show in (
        ("Задача", (SOLVE_PROMPT, "Поезд прошёл 120 км за 2 часа. Найдите скорость.", SOLVE_SCHEMA), lambda r: r["short_answer"]),
        ("Снимок", (RECOGNIZE_PROMPT, "Распознай задания на изображении.", RECOGNIZE_SCHEMA, buf.getvalue()), lambda r: [q["text"] for q in r["problems"]]),
    ):
        t = time.time()
        try:
            print(f"{title}: {show(await p.complete(*args))} ({time.time() - t:.1f} с)")
        except EngineError as e:
            failed = 1
            print(f"{title}: ошибка. {e.message}")
    await p.close()
    return failed


sys.exit(asyncio.run(main()))
