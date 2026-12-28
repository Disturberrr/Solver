"""Локальное распознавание (RapidOCR, восточнославянская модель): работает без ключей и без отправки данных наружу."""
from __future__ import annotations

import io
import os
import re
import threading
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageOps

from .errors import EngineError
from .glyphs import refine
from .interpret import NUMBERING

MAX_SIDE = 1800
SCREEN_SIDE = 2400  # снимок экрана берём почти без уменьшения: мелкий текст нужен целиком
SMALL = 26  # строки ниже (px) детектор читает ненадёжно
MAX_BANDS = 3
Image.MAX_IMAGE_PIXELS = 40_000_000
_engine = None
_lock = threading.Lock()

RELATION = re.compile(r"[=<>≤≥→]")
VERB = re.compile(r"(?i)\b(реши|вычисл|найд|найти|определ|упрост|раскро|разлож|докаж|построй|сократ|преобраз|сколько|чему рав|какова|какой|calculate|solve|find|simplify|evaluate)")
OPERATION = re.compile(r"[\dxyzхуa-z)²³]\s*[+\-−–·*×/:÷^]\s*[\dxyzхуa-z(√]", re.I)
MATHY = re.compile(r"[∫√∑]|\b(?:sin|cos|tg|ctg|log|lg|ln|lim)\b")
WORDS = re.compile(r"[а-яёА-ЯЁ]{3,}")


@dataclass
class Line:
    text: str
    score: float
    box: tuple[int, int, int, int]  # x0 y0 x1 y1


def load_image(data: bytes, side: int = MAX_SIDE) -> Image.Image:
    try:
        im = Image.open(io.BytesIO(data))
        im = ImageOps.exif_transpose(im).convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError):
        raise EngineError("bad_image", "Не удалось открыть изображение. Попробуйте другой снимок.", 400)
    if min(im.size) < 16:
        raise EngineError("bad_image", "Выделенная область слишком маленькая.", 400)
    im.thumbnail((side, side))
    return im


def _get():
    global _engine
    if _engine is None:
        from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR
        _engine = RapidOCR(params={"Rec.lang_type": LangRec.ESLAV, "Rec.ocr_version": OCRVersion.PPOCRV5, "Rec.model_type": ModelType.MOBILE, "Global.log_level": "error",
                                   # все ядра сразу — медленнее, когда компьютер занят; строки разной длины быстрее читать по одной
                                   "EngineConfig.onnxruntime.intra_op_num_threads": min(6, os.cpu_count() or 1), "Rec.rec_batch_num": 1})
    return _engine


def warm_up():
    with _lock:
        _get()


def read_lines(im: Image.Image) -> list[Line]:
    # маленькие фрагменты увеличиваем: детектор плохо видит строки ниже ~30 px
    k = 1
    if max(im.size) < 700:
        k = min(3, 900 / max(im.size))
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    with _lock:
        r = _get()(np.asarray(im)[:, :, ::-1], return_word_box=True, return_single_char_box=True)
    if r.boxes is None:
        return []
    lines = []
    gray = np.asarray(im.convert("L"))
    words = r.word_results or ()
    for i, (box, text, score) in enumerate(zip(r.boxes, r.txts, r.scores)):
        x0, y0 = max(int(box[:, 0].min()), 0), max(int(box[:, 1].min()), 0)
        if i < len(words):
            chars = [(w[0], float(w[2][0][0]) - x0, float(w[2][1][0]) - x0) for w in words[i]]
            text = refine(gray[y0:int(box[:, 1].max()) + 1, x0:int(box[:, 0].max()) + 1], text, chars)
        xs, ys = box[:, 0] / k, box[:, 1] / k
        lines.append(Line(text.strip(), float(score), (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))))
    return _merge_rows([l for l in lines if l.text])


def _small_bands(im: Image.Image, lines: list[Line]) -> list[tuple[int, int, int, int]]:
    """Участки, где что-то напечатано, но строка не найдена или слишком мелкая."""
    gray = np.asarray(im.convert("L")).astype(np.int16)
    edges = np.abs(np.diff(gray, axis=1)) > 24
    for l in lines:
        if l.box[3] - l.box[1] >= SMALL:
            edges[max(l.box[1] - 3, 0):l.box[3] + 3, max(l.box[0] - 3, 0):l.box[2] + 3] = False
    edges[:im.height // 30] = False  # строка состояния
    rows = np.flatnonzero(edges.sum(axis=1) >= 6)
    if not len(rows):
        return []
    bands = []
    for part in np.split(rows, np.flatnonzero(np.diff(rows) > 40) + 1):
        y0, y1 = int(part[0]), int(part[-1]) + 1
        ink = edges[y0:y1]
        cols = np.flatnonzero(ink.any(axis=0))
        if y1 - y0 >= 6 and cols[-1] - cols[0] >= 30:
            bands.append((int(ink.sum()), (max(int(cols[0]) - 16, 0), max(y0 - 16, 0), min(int(cols[-1]) + 18, im.width), min(y1 + 16, im.height))))
    bands.sort(reverse=True)
    return [b for _, b in bands[:MAX_BANDS]]


def read_screen(im: Image.Image) -> list[Line]:
    """Снимок экрана: обычное чтение, затем мелкие и пропущенные участки ещё раз с увеличением."""
    lines = read_lines(im)
    for x0, y0, x1, y1 in _small_bands(im, lines):
        k = min(3.0, 1900 / max(x1 - x0, y1 - y0))
        if k < 1.3:
            continue
        part = im.crop((x0, y0, x1, y1)).resize((round((x1 - x0) * k), round((y1 - y0) * k)), Image.LANCZOS)
        found = [Line(l.text, l.score, (round(l.box[0] / k) + x0, round(l.box[1] / k) + y0, round(l.box[2] / k) + x0, round(l.box[3] / k) + y0)) for l in read_lines(part)]
        inside = [l for l in lines if y0 <= (l.box[1] + l.box[3]) / 2 <= y1 and x0 <= (l.box[0] + l.box[2]) / 2 <= x1]
        if sum(len(l.text) for l in found) >= sum(len(l.text) for l in inside):
            lines = [l for l in lines if l not in inside] + found
    return sorted(lines, key=lambda l: (l.box[1], l.box[0]))


def _merge_rows(lines: list[Line]) -> list[Line]:
    """Детектор может разбить строку на части — склеиваем соседей по горизонтали."""
    lines.sort(key=lambda l: (l.box[1] + l.box[3]) / 2)
    rows: list[list[Line]] = []
    for l in lines:
        h = l.box[3] - l.box[1]
        cy = (l.box[1] + l.box[3]) / 2
        for row in rows:
            q = row[-1]
            qh = q.box[3] - q.box[1]
            if abs(cy - (q.box[1] + q.box[3]) / 2) < 0.4 * min(h, qh):
                row.append(l)
                break
        else:
            rows.append([l])
    out = []
    for row in rows:
        row.sort(key=lambda l: l.box[0])
        cur = row[0]
        for l in row[1:]:
            gap = l.box[0] - cur.box[2]
            h = cur.box[3] - cur.box[1]
            if gap < 1.6 * h:
                cur = Line(f"{cur.text} {l.text}", min(cur.score, l.score) if len(l.text) > 1 else cur.score,
                           (min(cur.box[0], l.box[0]), min(cur.box[1], l.box[1]), max(cur.box[2], l.box[2]), max(cur.box[3], l.box[3])))
            else:
                out.append(cur)
                cur = l
        out.append(cur)
    out.sort(key=lambda l: (l.box[1], l.box[0]))
    return out


def tasklike(text: str) -> bool:
    if re.fullmatch(r"[\d:.,%\s/]+", text):  # часы, даты, проценты
        return bool(re.search(r"\d\s*[+*×·]\s*\d|\d\s*/\s*\d", text))
    return bool((RELATION.search(text) and re.search(r"[\dxyzху]", text, re.I)) or VERB.search(text) or OPERATION.search(text) or MATHY.search(text) or (text.endswith("?") and WORDS.search(text)))


def _pure_equation(t: str) -> bool:
    return bool(RELATION.search(t)) and not WORDS.search(t)


def tidy(t: str) -> str:
    """Ровные пробелы вокруг знаков в чистых формулах: «x+ 5=9» → «x + 5 = 9». Унарный минус не трогаем."""
    if WORDS.search(t):
        return t
    t = re.sub(r"\s*([=<>≤≥→])\s*", r" \1 ", t)
    return re.sub(r"(?<=[\w)\]²³])\s*([+\-−–])\s*(?=[\w(√])", r" \1 ", t).strip()


def group_problems(lines: list[Line]) -> list[dict]:
    """Строки → отдельные задания: по нумерации, отступам и самодостаточным уравнениям."""
    lines = [l for l in lines if l.score > 0.5 and (len(l.text) > 1 or l.text in "{(")]
    groups: list[list[Line]] = []
    for l in lines:
        numbered = NUMBERING.match(l.text) and len(l.text) > 3
        prev = groups[-1][-1] if groups else None
        if prev is None or numbered:
            groups.append([l])
            continue
        h = max(prev.box[3] - prev.box[1], 1)
        gap = l.box[1] - prev.box[3]
        ptext = prev.text
        # два подряд ненумерованных уравнения с общими неизвестными — система
        if _pure_equation(l.text) and _pure_equation(ptext):
            a, b = (set(re.findall(r"[xyzхуt]", q.lower().replace("х", "x").replace("у", "y"))) for q in (l.text, ptext))
            (groups[-1].append(l) if len(a | b) >= 2 and a & b and gap < 1.5 * h else groups.append([l]))
        elif gap < 1.1 * h and (WORDS.search(ptext) or WORDS.search(l.text)) and not (_pure_equation(ptext) and VERB.search(l.text)):
            groups[-1].append(l)
        else:
            groups.append([l])
    out = []
    for g in groups:
        system = len(g) > 1 and all(_pure_equation(NUMBERING.sub("", q.text)) for q in g)
        text = ("; " if system else " ").join(q.text for q in g)
        out.append({
            "text": tidy(NUMBERING.sub("", text).strip()), "confidence": round(sum(q.score for q in g) / len(g), 3),
            "box": [min(q.box[0] for q in g), min(q.box[1] for q in g), max(q.box[2] for q in g), max(q.box[3] for q in g)],
            "tasklike": any(tasklike(q.text) for q in g),
        })
    good = [q for q in out if q["tasklike"]]
    return good
