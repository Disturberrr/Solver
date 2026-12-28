"""Мелкий текст посередине экрана телефона: читается целиком, и контрольная в нём тоже распознаётся."""
import asyncio
import io

import pytest
from PIL import Image, ImageDraw, ImageFont

from app import ocr
from app.pipeline import Engine

FONT = "C:/Windows/Fonts/arial.ttf"


def frame(lines, px, color):
    try:
        font = ImageFont.truetype(FONT, px)
    except OSError:
        pytest.skip("нет шрифта с кириллицей")
    im = Image.new("RGB", (1080, 2400), "white")
    d = ImageDraw.Draw(im)
    for i, line in enumerate(lines):
        d.text((540, 1200 + i * px * 1.7), line, font=font, fill=color, anchor="mm")
    b = io.BytesIO()
    im.save(b, "JPEG", quality=85)
    return b.getvalue()


@pytest.mark.parametrize("px,color", [(14, "#282828"), (16, "#969696"), (28, "#282828")])
def test_small_text_is_read(px, color):
    data = frame(["2. Корень уравнения 3x - 7 = 11", "А) 4     Б) 5     В) 6     Г) 8"], px, color)
    lines = ocr.read_screen(ocr.load_image(data, ocr.SCREEN_SIDE))
    text = "".join(l.text for l in lines).replace(" ", "")
    assert "Кореньуравнения" in text and "7=11" in text
    assert all(f"){n}" in text for n in "4568")
    assert all(1100 < l.box[1] < 1300 for l in lines)


def test_small_exam_is_blocked():
    data = frame(["Контрольная работа № 3", "1. Чему равно 15% от 240?"], 16, "#282828")
    assert asyncio.run(Engine(None).screen(data, True))["status"] == "assessed"
