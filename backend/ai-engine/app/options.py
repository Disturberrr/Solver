"""Буквы вариантов ответа: распознавание путает «Б» с «B», «6» и «5», поэтому восстанавливаем их по порядку."""
import re

MARK = re.compile(r"(?:(?<=\s)|^)([A-Za-zА-Яа-яЁё0-9])\s?(?:\)|\.(?!\d))", re.M)
CYRILLIC, LATIN = "АБВГДЕ", "ABCDEF"
# как может быть прочитана буква на каждом месте
SEEN_CYRILLIC = ("АAаa", "БбBbВв65", "ВвBb8", "ГгrFfTГ", "ДдDdA", "ЕеEe")
SEEN_LATIN = ("АAаa", "BbВв8", "CcСс", "DdОO0", "EeЕе", "Ff")


def _fits(marks, seen) -> int:
    n = 0
    for m, chars in zip(marks, seen):
        if m[1] not in chars:
            break
        n += 1
    return n


def fix_options(text: str) -> str:
    marks, out, last, i = list(MARK.finditer(text)), [], 0, 0
    russian = len(re.findall(r"[а-яё]", text, re.I)) >= len(re.findall(r"[a-z]", text, re.I))
    while i < len(marks):
        run = marks[i:i + 6]
        c, l = _fits(run, SEEN_CYRILLIC), _fits(run, SEEN_LATIN)
        n = max(c, l)
        if n < 2:
            i += 1
            continue
        letters = CYRILLIC if c > l or (c == l and russian) else LATIN
        if run[0][1].islower():
            letters = letters.lower()
        for m, letter in zip(run[:n], letters):
            out += [text[last:m.start(1)], letter]
            last = m.end(1)
        i += n
    return "".join(out) + text[last:]
