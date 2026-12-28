"""Рисунок из задания: наружу уходит только он, только по разрешению и никогда — с контрольной."""
import asyncio
import io

import pytest
from PIL import Image, ImageDraw, ImageFont

from app.errors import EngineError
from app.pipeline import Engine


class Spy:
    def __init__(self):
        self.images = []

    async def complete(self, system, text, schema, image=None):
        self.images.append(image)
        return {"assessed": False, "answers": [{"number": "1", "option": "А", "answer": "ответ"}]}


def frame(title, drawing):
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 40)
    except OSError:
        pytest.skip("нет шрифта с кириллицей")
    im = Image.new("RGB", (1080, 2400), "white")
    d = ImageDraw.Draw(im)
    for y, t in ((150, title), (1300, "1. Какую проблему показал автор?"), (1380, "А) Загрязнение природы"), (1460, "Б) Рост цен")):
        d.text((60, y), t, font=font, fill="black")
    d.rectangle((60, 2150, 1020, 2270), fill="blue")
    if drawing:
        d.rectangle((60, 300, 1020, 1200), outline="black", width=4)
        d.rectangle((120, 600, 480, 900), fill="firebrick")
        for x in (170, 280, 390):
            d.rectangle((x, 450, x + 50, 600), fill="firebrick")
            d.ellipse((x - 20, 360, x + 90, 440), fill="gray")
        d.rectangle((64, 900, 1016, 1196), fill="olive")
        d.ellipse((600, 1000, 760, 1080), fill="silver", outline="black")
    b = io.BytesIO()
    im.save(b, "JPEG", quality=85)
    return b.getvalue()


def run(title, drawing, allowed):
    spy = Spy()
    r = asyncio.run(Engine(spy).screen(frame(title, drawing), True, allowed))
    return r, spy.images


def test_only_picture_is_sent():
    r, images = run("Тренировка по истории", True, True)
    assert r["status"] == "ok" and len(images) == 1
    w, h = Image.open(io.BytesIO(images[0])).size
    assert 900 <= w <= 1100 and 800 <= h <= 1000  # рисунок, а не весь экран


@pytest.mark.parametrize("drawing,allowed", [(True, False), (False, True)])
def test_no_picture_without_permission_or_drawing(drawing, allowed):
    assert run("Тренировка по истории", drawing, allowed)[1] == [None]


def test_abandoned_frame_is_not_processed():
    async def gone():
        return True
    spy = Spy()
    with pytest.raises(EngineError) as e:
        asyncio.run(Engine(spy).screen(frame("Тренировка", True), True, True, "", gone))
    assert e.value.code == "cancelled" and spy.images == []


def test_exam_in_tab_title_is_blocked():
    spy = Spy()
    r = asyncio.run(Engine(spy).screen(frame("Задание", True), True, True, "Контрольная работа № 2 — Школа"))
    assert r["status"] == "assessed" and spy.images == []


def test_exam_picture_never_leaves():
    r, images = run("Контрольная работа", True, True)
    assert r["status"] == "assessed" and images == []
