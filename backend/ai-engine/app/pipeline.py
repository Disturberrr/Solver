"""Сценарии движка: распознать → решить символьно → при необходимости обратиться к модели → проверить."""
from __future__ import annotations

import asyncio
import re
import io

from PIL import Image

from . import ocr, pictures, safety
from .config import settings
from .errors import EngineError, NotDeterministic
from .options import fix_options
from .own_text import without_own
from .providers import Provider
from .providers import base as P
from .sandbox import sandbox

LOW = 0.75
ASSESSED_REPLY = {"status": "assessed", "tasks": [], "message": "Похоже на оцениваемую работу. Во время контрольных и экзаменов подсказки отключены."}
# признаки вопроса или вариантов ответа: без них текст экрана провайдеру не отправляется
QUESTION = re.compile(r"\?|^\s*[а-гa-dА-ГA-D1-6]\s*[).]|(?:^|\n)\s*(?:найдите|вычислите|решите|выберите|укажите|определите|сколько|вопрос|задани)", re.I | re.M)


def _jpeg(im: Image.Image) -> bytes:
    b = io.BytesIO()
    im.save(b, "JPEG", quality=88)
    return b.getvalue()


def _clamp(v, default=0.7) -> float:
    try:
        return min(1.0, max(0.0, float(v)))
    except (TypeError, ValueError):
        return default


class Engine:
    def __init__(self, provider: Provider | None):
        self.provider = provider
        self.screen_gate = asyncio.Lock()
        self.quick_cache: dict[tuple[str, bytes], dict] = {}

    async def _det(self, op, *args):
        return await asyncio.to_thread(sandbox().run, op, *args)

    def _need_ai(self, what="Это задание") -> Provider:
        if not self.provider:
            raise EngineError("needs_ai", f"{what} требует ИИ-модели, а на сервере она не подключена. Уравнения, выражения, производные, интегралы и химические реакции решаются без неё.", 422)
        return self.provider

    # ---------- распознавание ----------

    async def _local(self, im, read=ocr.read_lines) -> list[ocr.Line]:
        if not settings().local_ocr:
            raise EngineError("ocr_disabled", "Локальное распознавание отключено на сервере.", 503)
        return await asyncio.to_thread(read, im)

    async def recognize(self, data: bytes) -> dict:
        im = await asyncio.to_thread(ocr.load_image, data)
        problems, source, warnings = [], "local", []
        if self.provider:
            try:
                r = await self.provider.complete(P.RECOGNIZE_PROMPT, "Распознай задания на изображении.", P.RECOGNIZE_SCHEMA, _jpeg(im))
                source = self.provider.name
                for q in r.get("problems", [])[:12]:
                    if str(q.get("text", "")).strip():
                        b = [_clamp(v, 0) for v in (q.get("box") or [])]
                        problems.append({"text": str(q["text"])[:2000], "confidence": _clamp(q.get("confidence")), "box": b if len(b) == 4 and b[2] > b[0] and b[3] > b[1] else None})
            except EngineError as e:
                if not settings().local_ocr:
                    raise
                warnings.append(e.message + " Использовано распознавание на нашем сервере.")
        if not problems and settings().local_ocr:
            lines = await self._local(im)
            source = "local"
            problems = self._norm(ocr.group_problems(lines), im)
            if not problems and lines:  # пользователь сам выделил область — доверяем ему
                text = " ".join(l.text for l in lines if l.score > 0.5).strip()
                if text:
                    problems = [{"text": text, "confidence": min(0.6, min(l.score for l in lines)), "box": None}]
        if not problems:
            raise EngineError("nothing_found", "Не нашли задание на снимке. Наведите рамку точнее или сделайте фото при хорошем свете.")
        return {"problems": problems, "source": source, "warnings": warnings}

    async def detect(self, data: bytes) -> dict:
        """Быстрый поиск областей с заданиями для подсветки на снимке."""
        im = await asyncio.to_thread(ocr.load_image, data)
        return {"regions": self._norm(ocr.group_problems(await self._local(im)), im)}

    @staticmethod
    def _norm(groups, im):
        w, h = im.size
        return [{"text": g["text"], "confidence": g["confidence"], "box": [round(g["box"][0] / w, 4), round(g["box"][1] / h, 4), round(g["box"][2] / w, 4), round(g["box"][3] / h, 4)]} for g in groups]

    # ---------- решение ----------

    async def solve(self, text: str) -> dict:
        try:
            r = await self._det("solve", text)
            r["recognized_question"] = text.strip()
            if any("прочитана как степень" in w for w in r["warnings"]):
                r["confidence"] = 0.85
            return r
        except NotDeterministic:
            pass
        ai = await self._need_ai().complete(P.SOLVE_PROMPT, f"<задание>\n{text}\n</задание>", P.SOLVE_SCHEMA)
        return await self._finish_ai(text, ai)

    async def _finish_ai(self, text, ai) -> dict:
        steps = [{k: str(q.get(k, "")) for k in ("title", "explanation", "formula")} for q in ai.get("steps", []) if isinstance(q, dict)][:12]
        if not str(ai.get("short_answer", "")).strip() or not steps:
            raise EngineError("ai_bad_response", "Сервис ИИ вернул неполный ответ. Попробуйте ещё раз.", 502)
        conf, warnings, verified = _clamp(ai.get("confidence")), [], False
        if ai.get("ambiguity"):
            warnings.append(str(ai["ambiguity"]))
            conf = min(conf, 0.7)
        if ai.get("check_expression") and ai.get("check_value"):
            try:
                verified = await self._det("compare", str(ai["check_expression"]), str(ai["check_value"]).lstrip("}] "))
                if not verified:
                    conf = min(conf, 0.4)
                    warnings.append("Контрольное вычисление не совпало с ответом модели. Перепроверьте решение.")
            except (NotDeterministic, EngineError):
                pass
        if conf < LOW and not warnings:
            warnings.append("Модель не уверена в ответе. Проверьте условие и решение.")
        subject = ai.get("subject") if ai.get("subject") in P.SUBJECTS else "other"
        return {
            "recognized_question": str(ai.get("recognized_question") or text), "question_latex": str(ai.get("question_latex", "")), "subject": subject,
            "topic": "ai", "topic_title": str(ai.get("topic_title") or "Задание"), "short_answer": str(ai["short_answer"]), "answer_latex": str(ai.get("answer_latex", "")),
            "steps": steps, "alternatives": [], "warnings": warnings, "confidence": conf, "verified": verified, "engine": self.provider.name,
        }

    # ---------- тренировка ----------

    async def hint(self, text: str) -> dict:
        try:
            return await self._det("hint", text)
        except NotDeterministic:
            r = await self._need_ai().complete(P.HINT_PROMPT, f"<задание>\n{text}\n</задание>", P.HINT_SCHEMA)
            return {**{k: str(r.get(k, "")) for k in ("topic_title", "subject", "idea", "formula", "question")}, "question_latex": ""}

    async def check(self, text: str, answer: str) -> dict:
        try:
            return await self._det("check", text, answer)
        except NotDeterministic as e:
            if not self.provider:
                raise EngineError("answer_unclear", "Не удалось разобрать ответ. Запишите его проще, например: x = 2 или 3; 5.") from e
            r = await self.provider.complete(P.CHECK_PROMPT, f"<задание>\n{text}\n</задание>\n<ответ_ученика>\n{answer}\n</ответ_ученика>", P.CHECK_SCHEMA)
            return {"correct": r.get("correct") is True, "feedback": str(r.get("feedback", "")), "topic_title": str(r.get("topic_title", ""))}

    async def screen(self, data: bytes, answers: bool = False, with_picture: bool = False, title: str = "", gone=None) -> dict:
        """Кадр экрана. Сам кадр распознаётся только локально; при answers провайдеру уходит лишь текст, прошедший обе проверки,
        а при with_picture — ещё и вырезанный рисунок задания."""
        im = await asyncio.to_thread(ocr.load_image, data, ocr.SCREEN_SIDE)
        async with self.screen_gate:
            await self._still_needed(gone)  # пока кадр ждал очереди, приложение могло прислать более свежий
            lines = await self._local(im, ocr.read_screen)
        await self._still_needed(gone)
        # заголовок окна проверяется, если клиент его прислал: на самом снимке его нет
        full = "\n".join([title, *(l.text for l in lines)])
        if safety.is_sensitive(full):
            return {"status": "private", "tasks": [], "message": "На экране личные данные — кадр удалён без анализа."}
        visible = "\n".join(without_own([l.text for l in lines]))
        if safety.is_assessed(f"{title}\n{visible}"):
            return ASSESSED_REPLY
        tasks = self._norm(ocr.group_problems(lines), im)
        out = {"status": "ok", "tasks": tasks, "message": ""}
        if not answers:
            return out
        try:
            quick = {"assessed": False, "answers": []}
            if visible.strip() and (tasks or QUESTION.search(visible)):
                picture = await asyncio.to_thread(pictures.find_picture, im, lines) if with_picture else None
                quick = await self._quick(f"{title}\n{fix_options(visible)}".strip(), picture)
        except EngineError as e:
            return {**out, "answers": [], "message": e.message}
        if quick["assessed"]:
            return ASSESSED_REPLY
        return {**out, "answers": quick["answers"]}

    @staticmethod
    async def _still_needed(gone):
        if gone and await gone():
            raise EngineError("cancelled", "Запрос отменён.", 499)

    async def _quick(self, text: str, picture: Image.Image | None = None) -> dict:
        """Короткие ответы по порядку. Кадры часто повторяются, поэтому одинаковый текст второй раз не отправляем."""
        text = text[:6000]
        key = (text, pictures.signature(picture) if picture else b"")
        if key not in self.quick_cache:
            r = await self._need_ai("Короткий ответ").complete(
                P.QUICK_PROMPT + (P.PICTURE_RULE if picture else ""), f"<экран>\n{text}\n</экран>", P.QUICK_SCHEMA, _jpeg(picture) if picture else None)
            items = [{k: " ".join(str(q.get(k) or "").split())[:80] for k in ("number", "option", "answer")} for q in r.get("answers") or [] if isinstance(q, dict)]
            if len(self.quick_cache) >= 200:
                self.quick_cache.pop(next(iter(self.quick_cache)))
            self.quick_cache[key] = {"assessed": r.get("assessed") is True, "answers": [q for q in items if q["option"] or q["answer"]][:20]}
        return self.quick_cache[key]
