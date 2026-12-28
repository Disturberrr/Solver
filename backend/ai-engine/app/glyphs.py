"""Уточнение распознанной строки по рисунку: показатели степени и номер задания, слипшийся с условием.

Модель OCR отдаёт «x2» вместо «x²» и «1.2x» вместо «1. 2x». На снимке разница видна:
показатель стоит выше строки, а после номера есть пробел.
"""
from __future__ import annotations

import re
import unicodedata

import cv2
import numpy as np

SUPERSCRIPT = {"2": "²", "3": "³"}
BASE = re.compile(r"[A-Za-zА-Яа-яёπ)\]\d]")


def _runs(gray: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Связные пятна чернил в строке: x0, x1, верх, низ. Степень не сливается с буквой, даже если нависает над ней."""
    paper = float(np.median(gray))
    diff = np.abs(gray.astype(np.float32) - paper)
    ink = (diff > max(40.0, 0.45 * float(np.percentile(diff, 99.5)))).astype(np.uint8)
    stats = cv2.connectedComponentsWithStats(ink, connectivity=8)[2][1:]
    return sorted((int(x), int(x + w), int(y), int(y + h)) for x, y, w, h, area in stats if area >= 5)


def refine(gray: np.ndarray, text: str, chars: list[tuple[str, float, float]]) -> str:
    """gray — строка целиком, chars — (знак, x0, x1) в её координатах. При любом сомнении текст не меняется."""
    solid = [c for c in text if not c.isspace()]
    if solid != [c for c, _, _ in chars] or gray.size == 0:
        return text
    runs = _runs(gray)
    if len(runs) < 2:
        return text

    def run_of(i: int):
        mid = (chars[i][1] + chars[i][2]) / 2
        return min(range(len(runs)), key=lambda k: max(runs[k][0] - mid, mid - runs[k][1], 0) + abs((runs[k][0] + runs[k][1]) / 2 - mid) * 0.01)

    at = [run_of(i) for i in range(len(chars))]
    tall = [runs[at[i]] for i, (c, _, _) in enumerate(chars) if c.isalnum()]
    if not tall:
        return text
    base = float(np.median([r[3] for r in tall]))
    height = float(np.percentile([r[3] - r[2] for r in tall], 75))

    raised = [False] * len(chars)
    for i, (c, _, _) in enumerate(chars):
        a, b, top, bottom = runs[at[i]]
        own = b - a < 1.1 * (bottom - top)  # знак отделён от соседей, а не слит с ними
        raised[i] = c.isdigit() and own and base - bottom > 0.3 * height and bottom - top > 0.3 * height

    out, k, skip_space = [], -1, False
    pieces: list[tuple[int, str]] = []
    for ch in text:
        if ch.isspace():
            pieces.append((-1, ch))
        else:
            k += 1
            pieces.append((k, ch))
    i = 0
    while i < len(pieces):
        k, ch = pieces[i]
        before = "".join(out).rstrip()
        if k >= 0 and raised[k] and before and (before[-1] == "^" or BASE.match(before[-1])):
            digits, last, j = "", None, i
            while j < len(pieces) and (pieces[j][0] < 0 or raised[pieces[j][0]]):
                q, c = pieces[j]
                if q >= 0 and at[q] != last:  # один знак, прочитанный дважды, берём один раз
                    digits += str(unicodedata.digit(c))  # «²» → «2»
                    last = at[q]
                j += 1
            while pieces[j - 1][0] < 0:  # пробел после показателя сохраняем
                j -= 1
            before = before.rstrip("^").rstrip()
            out = [before, SUPERSCRIPT.get(digits, f"^{digits}" if len(digits) == 1 else f"^({digits})")]
            i = j
            continue
        out.append(ch)
        i += 1
    result = "".join(out)

    m = re.match(r"(\d{1,2})\.(?=\d)", result)
    if m and "".join(c for c, _, _ in chars[: len(m[0])]) == m[0]:
        dot = len(m[1])
        gap = runs[at[dot + 1]][0] - runs[at[dot]][1]
        inside = runs[at[dot]][0] - runs[at[dot - 1]][1]
        if at[dot] != at[dot + 1] and at[dot] != at[dot - 1] and gap > 0.35 * height and gap > 1.2 * inside:
            result = f"{m[0]} {result[m.end():]}"
    return result
