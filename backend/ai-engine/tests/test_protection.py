"""Защита от списывания и личных данных. Эти проверки запускаются при сборке сервера: если они не проходят, образ не соберётся."""
import asyncio

import pytest
from PIL import Image

from app import ocr, safety
from app.ocr import Line
from app.pipeline import Engine
from app.providers import base as P


class Fake:
    def __init__(self, assessed):
        self.assessed, self.calls = assessed, 0

    async def complete(self, system, text, schema, image=None):
        self.calls += 1
        return {"assessed": self.assessed, "answers": [{"number": "1", "option": "", "answer": "36"}]}


def screen(monkeypatch, texts, assessed=False, title=""):
    monkeypatch.setattr(ocr, "load_image", lambda *_: Image.new("RGB", (400, 400), "white"))
    monkeypatch.setattr(ocr, "read_screen", lambda _: [Line(t, 0.99, (10, 20 + i * 30, 300, 40 + i * 30)) for i, t in enumerate(texts)])
    ai = Fake(assessed)
    return asyncio.run(Engine(ai).screen(b"", True, False, title)), ai.calls


TASK = "1. Чему равно 15% от 240?"


@pytest.mark.parametrize("mark", ["Контрольная работа № 3", "Осталось времени 12:30", "Завершить попытку", "Прокторинг включён", "Пробный тест. Respondus"])
def test_exam_gets_no_answers(monkeypatch, mark):
    assert safety.is_assessed(mark)
    r, calls = screen(monkeypatch, [mark, TASK])
    assert r["status"] == "assessed" and "answers" not in r and calls == 0


def test_exam_in_title(monkeypatch):
    assert screen(monkeypatch, [TASK], title="Контрольная работа")[0]["status"] == "assessed"


def test_ai_can_block(monkeypatch):
    assert "assessed" in P.QUICK_SCHEMA["required"] and "assessed — true, только если" in P.QUICK_PROMPT
    assert screen(monkeypatch, ["Зачёт по алгебре", TASK], assessed=True)[0]["status"] == "assessed"


def test_private_never_leaves(monkeypatch):
    r, calls = screen(monkeypatch, ["Введите пароль", TASK])
    assert r["status"] == "private" and calls == 0


@pytest.mark.parametrize("ok", ["Тренировочный тест", "Домашнее задание", "Заметки"])
def test_practice_works(monkeypatch, ok):
    r, _ = screen(monkeypatch, [ok, TASK])
    assert r["status"] == "ok" and r["answers"][0]["answer"] == "36"
