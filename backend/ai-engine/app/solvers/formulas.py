"""Задачи «Дано → Найти» по формулам физики и геометрии с переводом единиц в СИ."""
from __future__ import annotations

import re
from dataclasses import dataclass

import sympy as sp

from ..errors import NotDeterministic
from ..mathparse import decimal, is_exact_decimal, sym, tex, to_sympy, Parser, normalize, substitute, to_latex
from .base import Solution


@dataclass(frozen=True)
class F:
    eq: str
    title: str
    units: dict  # символ → единица СИ
    subject: str = "physics"
    shape: str = ""  # ключевое слово фигуры для геометрии
    names: tuple = ()


def _u(**k):
    return k


PHYS = [
    F("v = S/t", "Равномерное движение", _u(v="м/с", S="м", t="с")),
    F("v = v0 + a*t", "Равноускоренное движение", _u(v="м/с", v0="м/с", a="м/с²", t="с")),
    F("S = v0*t + a*t^2/2", "Путь при равноускоренном движении", _u(S="м", v0="м/с", a="м/с²", t="с")),
    F("S = a*t^2/2", "Разгон из состояния покоя", _u(S="м", a="м/с²", t="с")),
    F("F = m*a", "Второй закон Ньютона", _u(F="Н", m="кг", a="м/с²")),
    F("ρ = m/V", "Плотность", _u(ρ="кг/м³", m="кг", V="м³")),
    F("p = F/S", "Давление", _u(p="Па", F="Н", S="м²")),
    F("p = ρ*g*h", "Давление жидкости", _u(p="Па", ρ="кг/м³", g="м/с²", h="м")),
    F("P = m*g", "Вес тела", _u(P="Н", m="кг", g="м/с²")),
    F("Ek = m*v^2/2", "Кинетическая энергия", _u(Ek="Дж", m="кг", v="м/с")),
    F("Ep = m*g*h", "Потенциальная энергия", _u(Ep="Дж", m="кг", g="м/с²", h="м")),
    F("A = F*S", "Механическая работа", _u(A="Дж", F="Н", S="м")),
    F("N = A/t", "Мощность", _u(N="Вт", A="Дж", t="с")),
    F("p = m*v", "Импульс тела", _u(p="кг·м/с", m="кг", v="м/с")),
    F("I = U/R", "Закон Ома", _u(I="А", U="В", R="Ом")),
    F("P = U*I", "Мощность тока", _u(P="Вт", U="В", I="А")),
    F("P = I^2*R", "Мощность тока", _u(P="Вт", I="А", R="Ом")),
    F("P = U^2/R", "Мощность тока", _u(P="Вт", U="В", R="Ом")),
    F("A = U*I*t", "Работа тока", _u(A="Дж", U="В", I="А", t="с")),
    F("Q = I^2*R*t", "Закон Джоуля — Ленца", _u(Q="Дж", I="А", R="Ом", t="с")),
    F("q = I*t", "Электрический заряд", _u(q="Кл", I="А", t="с")),
    F("Q = λ*m", "Теплота плавления", _u(Q="Дж", λ="Дж/кг", m="кг")),
    F("λ = v*T", "Длина волны", _u(λ="м", v="м/с", T="с")),
    F("v = λ*f", "Скорость волны", _u(v="м/с", λ="м", f="Гц")),
    F("T = 1/f", "Период колебаний", _u(T="с", f="Гц")),
]
G = lambda eq, title, shape, **u: F(eq, title, u, "geometry", shape)
GEOM = [
    G("S = pi*r^2", "Площадь круга", "круг", S="²", r=""),
    G("C = 2*pi*r", "Длина окружности", "круг", C="", r=""),
    G("S = pi*d^2/4", "Площадь круга", "круг", S="²", d=""),
    G("C = pi*d", "Длина окружности", "круг", C="", d=""),
    G("S = a*b", "Площадь прямоугольника", "прямоугольник", S="²", a="", b=""),
    G("P = 2*(a+b)", "Периметр прямоугольника", "прямоугольник", P="", a="", b=""),
    G("d = √(a^2+b^2)", "Диагональ прямоугольника", "прямоугольник", d="", a="", b=""),
    G("S = a^2", "Площадь квадрата", "квадрат", S="²", a=""),
    G("P = 4*a", "Периметр квадрата", "квадрат", P="", a=""),
    G("c = √(a^2+b^2)", "Теорема Пифагора", "прямоугольный треугольник", c="", a="", b=""),
    G("S = a*b/2", "Площадь прямоугольного треугольника", "прямоугольный треугольник", S="²", a="", b=""),
    G("S = a*h/2", "Площадь треугольника", "треугольник", S="²", a="", h=""),
    G("P = a+b+c", "Периметр треугольника", "треугольник", P="", a="", b="", c=""),
    G("S = √((a+b+c)/2*((b+c-a)/2)*((a+c-b)/2)*((a+b-c)/2))", "Формула Герона", "треугольник", S="²", a="", b="", c=""),
    G("S = (a+b)/2*h", "Площадь трапеции", "трапеция", S="²", a="", b="", h=""),
    G("S = a*h", "Площадь параллелограмма", "параллелограмм", S="²", a="", h=""),
    G("V = a^3", "Объём куба", "куб", V="³", a=""),
    G("S = 6*a^2", "Площадь поверхности куба", "куб", S="²", a=""),
    G("V = a*b*c", "Объём параллелепипеда", "параллелепипед", V="³", a="", b="", c=""),
    G("V = 4/3*pi*r^3", "Объём шара", "шар", V="³", r=""),
    G("S = 4*pi*r^2", "Площадь сферы", "шар", S="²", r=""),
    G("V = pi*r^2*h", "Объём цилиндра", "цилиндр", V="³", r="", h=""),
    G("V = pi*r^2*h/3", "Объём конуса", "конус", V="³", r="", h=""),
]
SHAPES = [("прямоугольн\\w* треугольник", "прямоугольный треугольник"), ("параллелограмм", "параллелограмм"), ("параллелепипед", "параллелепипед"),
          ("прямоугольник", "прямоугольник"), ("треугольник", "треугольник"), ("трапеци", "трапеция"), ("квадрат", "квадрат"), ("куб", "куб"),
          ("круг|окружност", "круг"), ("шар|сфер", "шар"), ("цилиндр", "цилиндр"), ("конус", "конус")]

# единица → (единица СИ, множитель)
UNITS = {
    "м": ("м", 1), "км": ("м", 1000), "см": ("м", "1/100"), "мм": ("м", "1/1000"), "дм": ("м", "1/10"),
    "с": ("с", 1), "сек": ("с", 1), "мин": ("с", 60), "ч": ("с", 3600), "мс": ("с", "1/1000"),
    "кг": ("кг", 1), "г": ("кг", "1/1000"), "т": ("кг", 1000), "м/с": ("м/с", 1), "км/ч": ("м/с", "5/18"), "км/с": ("м/с", 1000),
    "м/с²": ("м/с²", 1), "н": ("Н", 1), "кн": ("Н", 1000), "па": ("Па", 1), "кпа": ("Па", 1000), "дж": ("Дж", 1), "кдж": ("Дж", 1000),
    "вт": ("Вт", 1), "квт": ("Вт", 1000), "а": ("А", 1), "ма": ("А", "1/1000"), "в": ("В", 1), "кв": ("В", 1000), "ом": ("Ом", 1), "ком": ("Ом", 1000),
    "кл": ("Кл", 1), "гц": ("Гц", 1), "кгц": ("Гц", 1000), "м²": ("м²", 1), "см²": ("м²", "1/10000"), "м³": ("м³", 1), "см³": ("м³", "1/1000000"), "л": ("м³", "1/1000"),
    "кг/м³": ("кг/м³", 1), "г/см³": ("кг/м³", 1000), "дж/кг": ("Дж/кг", 1), "кг·м/с": ("кг·м/с", 1),
}
ASSIGN = re.compile(r"([A-Za-zρλ][a-z0-9₀]?)\s*=\s*(\d+(?:[.,]\d+)?)\s*([а-яА-Я]+(?:/[а-яА-Я]+)?[²³23]?(?:·м/с)?)?(?=\s*(?:[,;.]|$|\s))")
TARGET = re.compile(r"([A-Za-zρλ][a-z0-9₀]?)\s*[=\-–—]\s*\?|(?:найти|найдите|определите)\s*:?\s*([A-Za-zρλ][a-z0-9₀]?)(?![A-Za-zа-яА-Я])", re.I)


def _parse_formula(eq):
    """Имена вида Ek, v0 — единые символы, поэтому заменяем их на греческие плейсхолдеры."""
    l, r = eq.split("=")
    return l.strip(), r.strip()


HOLD = {"Ek": "ε", "Ep": "η", "v0": "ν"}
SHOW = {"ε": "E_{k}", "η": "E_{p}", "ν": "v_{0}"}


def _expr(text):
    for a, b in HOLD.items():
        text = text.replace(a, b)
    return to_sympy(Parser(normalize(text)).parse())


def _tex(e):
    out = tex(e)
    for a, b in SHOW.items():
        out = re.sub(rf"{a}(?!\w)", lambda m: b, out)
    return out


def _num(v):
    if is_exact_decimal(v):
        return (decimal(v, 6) or str(v)).replace(",", "{,}")
    return tex(v)


def try_formula(text: str) -> Solution | None:
    raw = text.replace("₀", "0")
    low = raw.lower()
    shape = next((name for rx, name in SHAPES if re.search(rx, low)), "")
    given, notes = {}, []
    for name, val, unit in ASSIGN.findall(raw):
        v = sp.Rational(val.replace(",", "."))
        given[name] = (v, unit or "")
    target = None
    m = TARGET.search(raw)
    if m:
        target = m[1] or m[2]
    if shape:
        _words(low, shape, given)
        target = target or _target_word(low)
    if not given or not target:
        return None
    given.pop(target, None)
    for f in (GEOM if shape else PHYS):
        if shape and f.shape != shape:
            continue
        need = set(f.units) - {target}
        if target not in f.units or not need <= set(given) | {"g"} or (set(given) - {"g"}) - need:
            continue
        vals, conv = {}, []
        ok = True
        unit0 = next((u for _, u in given.values() if u), "")
        for k in need:
            v, u = given.get(k, (sp.Integer(10), "м/с²"))
            if k == "g" and "g" not in given:
                notes.append(r"Ускорение свободного падения принято $g = 10\ \text{м/с}^2$.")
            if f.subject == "geometry":
                if u and unit0 and u != unit0:
                    ok = False
                vals[k] = v
                continue
            key = re.sub(r"(?<=[а-я])2$", "²", re.sub(r"(?<=[а-я])3$", "³", u.lower()))
            if u:
                si, mult = UNITS.get(key, (None, 1))
                if si != f.units[k]:
                    ok = False
                    break
                if sp.Rational(mult) != 1:
                    conv.append((k, v, u, v * sp.Rational(mult), si))
                v = v * sp.Rational(mult)
            vals[k] = v
        if ok:
            return _build(f, target, vals, conv, notes, unit0)
    return None


def _words(low, shape, given):
    num = r"\D{0,12}?(\d+(?:[.,]\d+)?)\s*(мм|см|дм|км|м)?(?![а-я])"
    for stem, sy in (("радиус", "r"), ("диаметр", "d"), ("высот", "h"), ("гипотенуз", "c")):
        m = re.search(stem + r"[а-я]*" + num, low)
        if m and sy not in given:
            given[sy] = (sp.Rational(m[1].replace(",", ".")), m[2] or "")
    m = re.search(r"(?:сторон|катет|основани|ребр|измерени)[а-я]*(?:[^\d]{0,20}?)((?:\d+(?:[.,]\d+)?\s*(?:мм|см|дм|км|м)?(?:\s*(?:и|,|x|х|×)\s*)?)+)", low)
    if m and "a" not in given:
        vals = re.findall(r"(\d+(?:[.,]\d+)?)\s*(мм|см|дм|км|м)?", m[1])
        unit = next((u for _, u in reversed(vals) if u), "")
        for sy, (v, _) in zip("abc", vals):
            given[sy] = (sp.Rational(v.replace(",", ".")), unit)


def _target_word(low):
    m = re.search(r"(?:найти|найдите|определите|вычислите|чему равн[аоы]?|какова?)\s+(?:\S+\s+)?(площад|периметр|объ[её]м|длин[ауы]? окружност|диагонал|гипотенуз)", low) or \
        re.match(r"\s*(площад|периметр|объ[её]м|длина окружност|диагонал|гипотенуз)", low)
    if not m:
        return None
    w = m[1]
    return {"пл": "S", "пе": "P", "об": "V", "дл": "C", "ди": "d", "ги": "c"}[w[:2]]


def _build(f, target, vals, conv, notes, unit0):
    lhs, rhs = _parse_formula(f.eq)
    L, R = _expr(lhs), _expr(rhs)
    s = Solution("formula", f.title, subject=f.subject, warnings=notes)
    si = f.units[target] if f.subject == "physics" else unit0 + f.units[target] if unit0 else ""
    ut = rf"\ \text{{{si}}}" if si else ""
    order = {k: _expr(k) for k in f.units}
    unit = lambda k: rf"\ \text{{{f.units[k] if f.subject == 'physics' else unit0}}}" if (f.subject == "physics" or unit0) else ""
    given = r",\; ".join(f"{_tex(order[k])} = {_num(v)}{unit(k)}" for k, v in vals.items())
    s.question_latex = rf"{given};\; {_tex(order[target])} = \,?"
    for k, v, u, w, siu in conv:
        s.step("Переводим в СИ", f"Записываем ${_tex(order[k])}$ в основных единицах.", rf"{_num(v)}\ \text{{{u}}} = {_num(w)}\ \text{{{siu}}}")
    s.step("Выбираем формулу", f"{f.title}.", f"{_tex(L)} = {_tex(R)}")
    t = order[target]
    if t == L:
        expr = R
    else:
        cand = [q for q in sp.solve(L - R, t) if sp.N(q.subs({order[k]: v for k, v in vals.items()})) > 0]
        if not cand:
            raise NotDeterministic("нет положительного решения")
        expr = cand[0]
        s.step("Выражаем неизвестное", "Преобразуем формулу относительно искомой величины.", f"{_tex(t)} = {_tex(expr)}")
    val = sp.simplify(expr.subs({order[k]: v for k, v in vals.items()}))
    if not val.is_real or val <= 0:
        raise NotDeterministic("нефизичный результат")
    raw = to_latex(substitute(Parser(normalize(str(expr))).parse(), {str(order[k]): v for k, v in vals.items()}))
    s.step("Подставляем числа", "Подставляем данные и вычисляем.", f"{_tex(t)} = {raw} = {_num(val)}{ut}")
    approx = None if is_exact_decimal(val) else decimal(val)
    text = (decimal(val, 6) or str(val)) if is_exact_decimal(val) else None
    from ..mathparse import plain
    show = target.replace("Ek", "Eₖ").replace("Ep", "Eₚ").replace("v0", "v₀")
    s.answer(f"{show} = {text or plain(val)} {si}".strip(), f"{_tex(t)} = {_num(val)}{ut}")
    if approx:
        s.alternatives.append(rf"{_tex(t)} \approx {approx.replace(',', '{,}')}{ut}")
    s.key = ("expr", val)
    s.verified = abs(complex(sp.N((L - R).subs({**{order[k]: v for k, v in vals.items()}, t: val})))) < 1e-9
    return s
