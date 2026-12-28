"""Понимание задания: что дано (уравнение, интеграл, реакция…) и какой решатель вызвать."""
from __future__ import annotations

import re

import sympy as sp

from .errors import NotDeterministic, ParseError
from .mathparse import normalize, parse, sym
from .solvers import arithmetic, calculus, chemistry, equations, formulas, inequalities, systems
from .solvers.base import Solution

NUMBERING = re.compile(r"^\s*(?:(?:№|задани[ея]|задача|пример|упражнение)\s*№?\s*\d+\s*[.:)]?\s*|\d{1,3}\s*\)\s*|\d{1,3}\.(?:\s+|(?=[^\d\s]))|[а-г]\)\s*)", re.I)
RELATION = re.compile(r"<=|>=|!=|<|>|=")
# Слова, которые можно отбросить без потери смысла. Любое другое слово = текстовая задача для ИИ.
KNOWN = re.compile(
    r"^(реши\w*|вычисл\w*|найд\w*|найти|определ\w*|упрост\w*|раскро\w*|раскры\w*|скоб\w*|разлож\w*|на|множител\w*|уравнен\w*|неравенств\w*|"
    r"систем\w*|выражен\w*|значен\w*|производн\w*|функци\w*|интеграл\w*|первообразн\w*|предел\w*|от|при|и|в|все|всех|корн\w*|корень|пример\w*|"
    r"сократ\w*|дроб\w*|преобраз\w*|чему|равн\w*|это|сколько|будет|ответ|действи\w*|выполн\w*|неопредел[её]н\w*|посчита\w*|для|точк\w*|уравня\w*|"
    r"расстав\w*|коэффициент\w*|реакци\w*|химическ\w*|квадратн\w*|линейн\w*|методом|интервал\w*|подстановк\w*|или|получ\w*|второ\w*|втор\w*|порядк\w*|задани\w*|молярн\w*|масс\w*|веществ\w*)$", re.I)
INTENTS = [("derivative", r"производн"), ("integral", r"интеграл|первообразн"), ("limit", r"предел"), ("factor", r"множител"),
           ("expand", r"раскро|раскры"), ("molar", r"молярн\w* масс"), ("simplify", r"упрост|сократ|преобраз")]


def strip_numbering(t: str) -> str:
    return NUMBERING.sub("", t, count=1)


def solve_text(text: str) -> Solution:
    raw = strip_numbering(text.strip())
    if not raw:
        raise ParseError("пустое задание")
    f = formulas.try_formula(raw)
    if f:
        return f
    low = raw.lower()
    intent = next((k for k, rx in INTENTS if re.search(rx, low)), None)

    # разделяем русские слова и математику
    words = re.findall(r"[а-яё]{2,}|\b[ви]\b", low)
    unknown = [w for w in words if not KNOWN.match(w)]
    if unknown:
        raise NotDeterministic("текстовая задача")
    at = None
    m = re.search(r"(?:при|в точке)\s+([a-zхy]\w*)\s*=\s*([^\s,;.а-яё]+(?:[.,]\d+)?)", low)
    if m:
        at = (parse(m[1]).expr, parse(m[2]).expr)
        raw = raw[:m.start()] + raw[m.end():]
    body = re.sub(r"[А-Яа-яЁё]{2,}|(?<![А-Яа-яЁё\w(+\-*/=^])[ви](?=\s)", " ", raw)
    body = re.sub(r"(?<!\d)\s*[:.?!]\s*(?=$|\n)|^\s*[:.,]\s*", " ", body).strip(" ?.,:;")
    if not body:
        raise ParseError("нет математической записи")

    if chemistry.looks_like_reaction(body):
        return chemistry.balance(body)
    if intent == "molar":
        return chemistry.molar_mass(re.sub(r"^M\s*\(|\)\s*$", "", body))

    lines = _split_system(body)
    if len(lines) > 1:
        return _system(lines)
    return _single(lines[0], intent, at)


def _split_system(body: str) -> list[str]:
    b = re.sub(r"\\begin\{(cases|aligned|array)\}(\{[^}]*\})?|\\end\{(cases|aligned|array)\}|&", " ", body)
    b = b.replace("\\\\", ";").lstrip("{ ")
    parts = [q.strip(" ,;{") for q in re.split(r";|\n", b)]
    parts = [q for q in parts if q]
    if len(parts) == 1 and len(RELATION.findall(b)) > 1:  # «x+y=5, x-y=1»
        alt = [q.strip() for q in re.split(r",(?!\d)|,(?=\d+[a-zх]|\s)", b) if q.strip()]
        if len(alt) > 1 and all(RELATION.search(q) for q in alt):
            return alt
    return parts


def _relation(line: str):
    n = normalize(line)
    rels = RELATION.findall(n)
    return [q.strip() for q in RELATION.split(n)], rels


def _system(lines: list[str]) -> Solution:
    parsed = []
    for line in lines:
        sides, rels = _relation(line)
        if len(rels) != 1:
            raise ParseError("в каждой строке системы нужен один знак сравнения")
        parsed.append((parse(sides[0], True), rels[0], parse(sides[1], True)))
    kinds = {r == "=" for _, r, _ in parsed}
    if kinds == {True}:
        return systems.solve_system([(a, b) for a, _, b in parsed])
    if kinds == {False}:
        return inequalities.solve_inequality_system(parsed)
    raise NotDeterministic("смешанная система")


def _single(line: str, intent, at) -> Solution:
    n = normalize(line)
    # --- предел
    m = re.match(r"^\\?lim\s*_?\s*[{(]?\s*([a-z])\s*->\s*([^\s})]+(?:\s*oo)?|\s*[-+]?\s*oo)\s*[})]?\s*(.+)$", n)
    if m:
        to = parse(m[2], True).expr
        return calculus.solve_limit(parse(m[3], True), sym(m[1]), to)
    # --- интеграл
    m = re.match(r"^∫\s*(?:_\s*(\{[^{}]*\}|\([^()]*\)|-?\w+(?:\.\d+)?)\s*\^\s*(\{[^{}]*\}|\([^()]*\)|-?\w+(?:\.\d+)?))?\s*(.+?)\s*d\s*([a-z])$", n)
    if m:
        a = parse(m[1].strip("{}()"), True).expr if m[1] else None
        b = parse(m[2].strip("{}()"), True).expr if m[2] else None
        body = re.sub(r"[*]\s*$", "", m[3])
        return calculus.solve_integral(parse(body, True), a, b, sym(m[4]))
    if intent == "integral":
        return calculus.solve_integral(parse(_rhs(n), True))
    # --- производная
    m = re.match(r"^\(?\s*d\s*/\s*d\s*([a-z])\s*\)?\s*(.+)$", n) or re.match(r"^\\frac\s*\{\s*d\s*\}\s*\{\s*d\s*([a-z])\s*\}\s*(.+)$", n)
    if m:
        return calculus.solve_derivative(parse(m[2], True))
    m = re.match(r"^\((.+)\)\s*('{1,3})$", n)
    if m:
        return calculus.solve_derivative(parse(m[1], True), len(m[2]), at and at[1])
    if intent == "derivative":
        order = 2 if re.search(r"втор", line.lower()) else 1
        return calculus.solve_derivative(parse(_rhs(n), True), order, at and at[1])
    if "'" in n:
        raise NotDeterministic("дифференциальное уравнение")

    n = re.sub(r"=\s*\??\s*$", "", n)  # «2+3=»
    sides, rels = _relation(n)
    if not rels:
        p = parse(n, True)
        if at:
            return _evaluate(p, at)
        if not p.expr.free_symbols:
            return arithmetic.solve_arithmetic(p)
        return arithmetic.solve_expression(p, intent if intent in ("factor", "expand") else "simplify")
    if any(not q for q in sides):
        raise ParseError("не хватает части уравнения")
    if set(rels) == {"="}:
        if len(rels) != 1:
            raise NotDeterministic("цепочка равенств")
        return equations.solve_equation(parse(sides[0], True), parse(sides[1], True))
    if "=" in rels:
        raise NotDeterministic("смешанная запись")
    return inequalities.solve_inequality([parse(q, True) for q in sides], rels)


def _rhs(n: str) -> str:
    """«y = x^2» или «f(x) = x^2» → «x^2»."""
    return re.sub(r"^\s*[a-zA-Z]\s*(\(\s*[a-z]\s*\))?\s*'*\s*=\s*", "", n)


def _evaluate(p, at) -> Solution:
    from .mathparse import plain, tex
    x, v = at
    s = Solution("evaluate", "Значение выражения", question_latex=rf"{p.latex},\; {tex(x)} = {tex(v)}")
    simp = sp.simplify(p.expr)
    if sp.count_ops(simp) < sp.count_ops(p.expr):
        s.step("Упрощаем", "Сначала упрощаем выражение — считать будет проще.", tex(simp))
    from .mathparse import substitute, to_latex
    val = sp.simplify(p.expr.subs(x, v))
    if not val.is_finite:
        from .errors import EngineError
        raise EngineError("undefined", "При этом значении выражение не определено.")
    s.step("Подставляем значение", f"Заменяем ${tex(x)}$ на ${tex(v)}$ и вычисляем.", f"{to_latex(substitute(p.node, {str(x): v}))} = {tex(val)}")
    s.answer(plain(val), tex(val))
    s.key, s.verified = ("expr", val), True
    return s
