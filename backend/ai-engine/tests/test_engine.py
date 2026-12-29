import io
import json

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont

from app import safety
from app.config import settings
from app.main import app
from app.errors import EngineError
from app.pipeline import Engine
from app.providers.gemini import GeminiProvider
from app.own_text import without_own
from app.providers.base import CHECK_SCHEMA
from app.providers.deepseek import DeepSeekProvider
from app.providers.local import LocalProvider
from app.providers.nvidia import NvidiaProvider
from app.providers.openai import OpenAIProvider

S = settings()
S.token, S.provider = "secret", "none"
H = {"x-engine-token": "secret"}


def picture(lines, size=(1000, 520)):
    im = Image.new("RGB", size, "white")
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype("arial.ttf", 44)
    for i, t in enumerate(lines):
        d.text((40, 30 + i * 95), t, font=f, fill="black")
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_auth(client):
    assert client.post("/solve", json={"text": "2+2"}).status_code == 401


def test_solve_contract(client):
    r = client.post("/solve", json={"text": "2x+3=5"}, headers=H).json()
    assert {"recognized_question", "subject", "short_answer", "steps", "confidence"} <= r.keys()
    assert r["short_answer"] == "x = 1" and set(r["steps"][0]) == {"title", "explanation", "formula"}


def test_word_problem_without_ai(client):
    r = client.post("/solve", json={"text": "Поезд прошёл 120 км за 2 ч. Найдите скорость"}, headers=H)
    assert r.status_code == 422 and r.json()["code"] == "needs_ai"


def test_recognize_many_and_solve(client):
    img = picture(["1) 2x + 3 = 5", "2) x² - 5x + 6 = 0", "3) Решите уравнение 3(x-2)=9"])
    ps = client.post("/recognize", files={"image": img}, headers=H).json()["problems"]
    assert len(ps) == 3
    answers = [client.post("/solve", json={"text": p["text"]}, headers=H).json()["short_answer"] for p in ps]
    assert answers == ["x = 1", "x₁ = 2; x₂ = 3", "x = 5"]
    assert all(0 <= v <= 1 for p in ps for v in p["box"])


def test_recognize_system(client):
    ps = client.post("/recognize", files={"image": picture(["x + y = 5", "x - y = 1"], (700, 230))}, headers=H).json()["problems"]
    assert len(ps) == 1
    assert client.post("/solve", json={"text": ps[0]["text"]}, headers=H).json()["short_answer"] == "x = 3; y = 2"


def test_bad_images(client):
    assert client.post("/recognize", files={"image": b"nope"}, headers=H).json()["code"] == "bad_image"
    assert client.post("/recognize", files={"image": picture([])}, headers=H).json()["code"] == "nothing_found"


def test_screen_rules(client):
    def go(*l):
        r = client.post("/screen", files={"image": picture(l)}, headers=H).json()
        assert "short_answer" not in json.dumps(r)
        return r
    assert go("Тренировка", "2x + 3 = 5")["status"] == "ok"
    assert go("Введите пароль", "2x + 3 = 5") == {"status": "private", "tasks": [], "message": "На экране личные данные — кадр удалён без анализа."}
    r = go("Осталось времени 12:40", "2x + 3 = 5")
    assert r["status"] == "assessed" and not r["tasks"]


def test_safety_rules():
    assert safety.is_sensitive("4276 1234 5678 9012")
    assert not safety.is_assessed("Пробный тест. Завершить тест")
    assert safety.is_assessed("Пробный тест. Прокторинг включён")


AI = {"recognized_question": "Поезд…", "question_latex": "", "subject": "physics", "topic_title": "Движение", "short_answer": "60 км/ч", "answer_latex": "60",
      "steps": [{"title": "Формула", "explanation": "Делим путь на время", "formula": "v = S/t"}], "confidence": 0.95, "ambiguity": "", "check_expression": "120/2", "check_value": "60"}


def openai(handler):
    return OpenAIProvider("k", "m", "https://x/v1", timeout=5, transport=httpx.MockTransport(handler))


@pytest.mark.anyio
async def test_providers_are_interchangeable():
    seen = []

    def oa(req):
        seen.append(json.loads(req.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(AI)}}]})

    def gm(req):
        seen.append(json.loads(req.content))
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(AI)}]}}]})

    text = "Поезд прошёл 120 км за 2 ч. Найдите скорость"
    for p in (openai(oa), GeminiProvider("k", "m", "https://g", timeout=5, transport=httpx.MockTransport(gm))):
        r = await Engine(p).solve(text)
        assert r["short_answer"] == "60 км/ч" and r["verified"] and r["engine"] == p.name
    assert seen[0]["response_format"]["type"] == "json_schema" and "responseJsonSchema" in seen[1]["generationConfig"]


@pytest.mark.anyio
async def test_wrong_ai_arithmetic_is_flagged():
    bad = {**AI, "check_value": "70"}
    r = await Engine(openai(lambda q: httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(bad)}}]}))).solve("Поезд прошёл 120 км за 2 ч")
    assert not r["verified"] and r["confidence"] <= 0.4 and r["warnings"]


@pytest.mark.anyio
async def test_retry_on_temporary_failure():
    calls = []

    def flaky(req):
        calls.append(1)
        return httpx.Response(500) if len(calls) < 2 else httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(AI)}}]})

    assert (await Engine(openai(flaky)).solve("Поезд прошёл 120 км за 2 ч"))["short_answer"]
    assert len(calls) == 2


@pytest.mark.anyio
async def test_nvidia_without_schema_support():
    """Модель отвергает response_format, рассуждает вслух и оборачивает JSON — ответ всё равно разбирается."""
    seen = []

    def nv(req):
        seen.append(json.loads(req.content))
        if "response_format" in seen[-1]:
            return httpx.Response(400)
        return httpx.Response(200, json={"choices": [{"message": {"content": "<think>{…}</think>```json\n" + json.dumps(AI) + "\n```"}}]})

    p = NvidiaProvider("k", "m", "https://n/v1", timeout=5, transport=httpx.MockTransport(nv))
    for _ in range(2):
        r = await Engine(p).solve("Поезд прошёл 120 км за 2 ч. Найдите скорость")
        assert r["short_answer"] == "60 км/ч" and r["verified"] and r["engine"] == "nvidia"
    assert len(seen) == 3 and "check_expression" in seen[-1]["messages"][0]["content"]


@pytest.mark.anyio
async def test_nvidia_incomplete_answer_is_an_error():
    p = NvidiaProvider("k", "m", "https://n/v1", timeout=5, transport=httpx.MockTransport(lambda q: httpx.Response(200, json={"choices": [{"message": {"content": '{"steps": []}'}}]})))
    with pytest.raises(EngineError) as e:
        await Engine(p).solve("Поезд прошёл 120 км за 2 ч. Найдите скорость")
    assert e.value.code == "ai_bad_response"


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_local_provider_sends_effort():
    seen = []

    def h(q):
        seen.append(json.loads(q.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"correct": True, "feedback": "Верно", "topic_title": "Скорость"})}}]})
    p = LocalProvider("qwen", "http://127.0.0.1:1/v1", "none", timeout=5, transport=httpx.MockTransport(h))
    assert (await p.complete("s", "t", CHECK_SCHEMA))["correct"]
    assert seen[0]["model"] == "qwen" and seen[0]["reasoning_effort"] == "none" and "response_format" in seen[0]
    await p.close()


@pytest.mark.anyio
async def test_slow_model_is_not_retried():
    calls = []

    def slow(q):
        calls.append(1)
        raise httpx.ReadTimeout("slow", request=q)
    p = openai(slow)
    with pytest.raises(EngineError) as e:
        await p.complete("s", "t", CHECK_SCHEMA)
    assert e.value.code == "ai_timeout" and len(calls) == 1
    await p.close()


@pytest.mark.anyio
async def test_nvidia_falls_back_to_quick_answer():
    seen = []

    def nv(q):
        seen.append(json.loads(q.content))
        if "chat_template_kwargs" not in seen[-1]:
            raise httpx.ReadTimeout("slow", request=q)
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(AI)}}]})
    p = NvidiaProvider("k", "m", "https://n/v1", timeout=5, transport=httpx.MockTransport(nv))
    r = await Engine(p).solve("Поезд прошёл 120 км за 2 ч. Найдите скорость")
    assert len(seen) == 2 and r["short_answer"] == "60 км/ч" and r["confidence"] <= 0.4 and r["warnings"]
    await p.close()


@pytest.mark.anyio
async def test_deepseek_request_shape_and_balance():
    seen = []

    def ds(q):
        seen.append(json.loads(q.content))
        if len(seen) == 3:
            return httpx.Response(402)
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(AI)}}]})
    p = DeepSeekProvider("k", "deepseek-flash", "https://d", timeout=5, transport=httpx.MockTransport(ds))
    assert (await Engine(p).solve("Поезд прошёл 120 км за 2 ч. Найдите скорость"))["engine"] == "deepseek"
    await p.complete("s", "t", CHECK_SCHEMA | {"required": []}, b"jpg")
    assert seen[0]["response_format"] == {"type": "json_object"} and "thinking" not in seen[0]
    assert seen[1]["thinking"] == {"type": "disabled"} and seen[1]["messages"][1]["content"][1]["type"] == "image_url"
    with pytest.raises(EngineError) as e:
        await p.complete("s", "t", CHECK_SCHEMA)
    assert e.value.code == "ai_balance"
    await p.close()


@pytest.mark.anyio
async def test_screen_quick_answers():
    seen, reply = [], {"assessed": False, "answers": [{"number": "1", "option": "Б", "answer": "x = 1"}, {"number": "2", "option": "", "answer": ""}]}

    def h(q):
        seen.append(json.loads(q.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(reply)}}]})
    e = Engine(openai(h))
    for _ in range(2):
        r = await e.screen(picture(["Тренировка", "2x + 3 = 5"]), True)
        assert r["status"] == "ok" and r["answers"] == [reply["answers"][0]]
    assert len(seen) == 1 and "image_url" not in json.dumps(seen)  # кадр не уходит, повтор берётся из памяти
    for lines, status in ((["Введите пароль", "2x + 3 = 5"], "private"), (["Осталось времени 12:40", "2x + 3 = 5"], "assessed")):
        r = await e.screen(picture(lines), True)
        assert r["status"] == status and "answers" not in r
    assert len(seen) == 1
    reply["assessed"] = True
    assert (await e.screen(picture(["3x + 1 = 7"]), True))["status"] == "assessed"


def test_own_notification_is_not_an_exam():
    own = ["Подсказки отключены", "Похоже на оцениваемую работу. Во", "время контрольных и экзаменов", "подсказки отключены."]
    real = ["Контрольная работа № 3", "Осталось времени 12:40", "Экзамен идёт", "2x + 5 = 17"]
    assert without_own([*own, *real]) == real


def test_server_without_token_is_closed(monkeypatch):
    from fastapi import HTTPException
    from app.main import auth
    monkeypatch.setattr(S, "token", "")
    monkeypatch.setattr(S, "require_token", False)
    auth("")  # свой компьютер: токен не обязателен
    monkeypatch.setattr(S, "require_token", True)
    with pytest.raises(HTTPException):
        auth("")
