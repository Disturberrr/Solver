"""Расстановка коэффициентов и молярная масса — точная линейная алгебра, без угадывания."""
from __future__ import annotations

import re

import sympy as sp

from ..errors import EngineError, NotDeterministic
from .base import Solution

_M = """H 1 He 4 Li 7 Be 9 B 11 C 12 N 14 O 16 F 19 Ne 20 Na 23 Mg 24 Al 27 Si 28 P 31 S 32 Cl 35.5 Ar 40 K 39 Ca 40 Sc 45
Ti 48 V 51 Cr 52 Mn 55 Fe 56 Co 59 Ni 59 Cu 64 Zn 65 Ga 70 Ge 73 As 75 Se 79 Br 80 Kr 84 Rb 85.5 Sr 88 Y 89 Zr 91 Nb 93 Mo 96
Ag 108 Cd 112 In 115 Sn 119 Sb 122 Te 128 I 127 Xe 131 Cs 133 Ba 137 La 139 Ce 140 W 184 Pt 195 Au 197 Hg 201 Tl 204 Pb 207 Bi 209 U 238"""
_t = _M.split()
MASS = {a: sp.Rational(b) for a, b in zip(_t[::2], _t[1::2])}
SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
CYR = str.maketrans("НОСРКВМТАЕХасеор", "HOCPKBMTAEXaceop")
FORMULA = re.compile(r"^(?:[A-Z][a-z]?\d*|\((?:[A-Z][a-z]?\d*)+\)\d*)+$")


def atoms(formula: str) -> dict[str, int]:
    stack = [{}]
    for m in re.finditer(r"([A-Z][a-z]?)(\d*)|(\()|(\))(\d*)", formula):
        if m[1]:
            if m[1] not in MASS:
                raise NotDeterministic(f"неизвестный элемент {m[1]}")
            stack[-1][m[1]] = stack[-1].get(m[1], 0) + int(m[2] or 1)
        elif m[3]:
            stack.append({})
        else:
            top = stack.pop()
            for k, v in top.items():
                stack[-1][k] = stack[-1].get(k, 0) + v * int(m[5] or 1)
    return stack[0]


def ftex(f: str) -> str:
    return r"\mathrm{" + re.sub(r"(\d+)", r"_{\1}", f) + "}"


def fplain(f: str) -> str:
    return f.translate(str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉"))


def clean(text: str) -> str:
    t = text.translate(SUB).translate(CYR)
    t = re.sub(r"\\(rightarrow|to|longrightarrow)|→|⟶|➝|=>|->|⇄|⇌", "=", t)
    t = re.sub(r"\\(?:mathrm|text|ce)\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}", r"\1", t)
    return re.sub(r"_\{?(\d+)\}?", r"\1", t).replace("$", "").replace("↑", "").replace("↓", "")


def looks_like_reaction(text: str) -> bool:
    t = clean(text)
    if t.count("=") != 1:
        return False
    parts = [re.sub(r"^\s*\d+\s*", "", p).replace(" ", "") for side in t.split("=") for p in side.split("+")]
    if not parts or not all(p and FORMULA.match(p) for p in parts):
        return False
    try:
        found = [atoms(p) for p in parts]
    except NotDeterministic:
        return False
    # «C = B + N» — это алгебра, а не химия: нужна хотя бы одна настоящая молекула
    return any(len(f) > 1 for f in found) and any(re.search(r"\d|[a-z]", p) for p in parts)


def balance(text: str) -> Solution:
    t = clean(text)
    left, right = [[re.sub(r"^\s*\d+\s*", "", p).replace(" ", "") for p in side.split("+")] for side in t.split("=")]
    s = Solution("chem_balance", "Химическое уравнение", subject="chemistry",
                 question_latex=" + ".join(map(ftex, left)) + r" \to " + " + ".join(map(ftex, right)))
    comp = [atoms(f) for f in left + right]
    elements = sorted({e for c in comp for e in c}, key=lambda e: (e in ("O", "H"), e == "O", e))
    lost = [e for e in elements if (any(e in c for c in comp[:len(left)])) != (any(e in c for c in comp[len(left):]))]
    if lost:
        raise EngineError("unbalanceable", f"Элемент {', '.join(lost)} есть только в одной части уравнения. Проверьте, правильно ли распознаны формулы.")
    n = len(comp)
    m = sp.Matrix([[c.get(e, 0) * (1 if i < len(left) else -1) for i, c in enumerate(comp)] for e in elements])
    ns = m.nullspace()
    if len(ns) != 1:
        raise EngineError("unbalanceable", "Коэффициенты нельзя определить однозначно — проверьте формулы веществ.") if not ns else NotDeterministic("неоднозначная реакция")
    v = ns[0]
    v = v * sp.ilcm(*[q.q for q in v])
    v = v / sp.igcd(*list(v))
    if v[0] < 0:
        v = -v
    if any(k <= 0 for k in v):
        raise EngineError("unbalanceable", "Уравнение не уравнивается при положительных коэффициентах — проверьте формулы веществ.")
    ks = [int(k) for k in v]

    def count(coefs, part):
        rng = range(len(left)) if part == 0 else range(len(left), n)
        return {e: sum(coefs[i] * comp[i].get(e, 0) for i in rng) for e in elements}

    def table(coefs):
        a, b = count(coefs, 0), count(coefs, 1)
        return r"\begin{aligned}" + r" \\ ".join(rf"\mathrm{{{e}}} &: {a[e]} {'=' if a[e] == b[e] else chr(92) + 'neq'} {b[e]}" for e in elements) + r"\end{aligned}"

    s.step("Считаем атомы", "Сравниваем число атомов каждого элемента слева и справа.", table([1] * n))
    letters = "abcdefghij"[:n]
    if n <= 10:
        def eqn(e):
            def side(rng):
                return " + ".join((str(comp[i][e]) if comp[i][e] > 1 else "") + letters[i] for i in rng if e in comp[i])
            return rf"\mathrm{{{e}}} &: {side(range(len(left)))} = {side(range(len(left), n))}"
        s.step("Составляем баланс", "Обозначаем коэффициенты буквами по порядку веществ: число атомов каждого элемента должно совпасть.", r"\begin{aligned}" + r" \\ ".join(eqn(e) for e in elements) + r"\end{aligned}")
        s.step("Находим коэффициенты", "Берём наименьшие натуральные числа, подходящие всем равенствам.", r",\; ".join(f"{c} = {k}" for c, k in zip(letters, ks)))

    def side(fmt, fs, cs):
        return " + ".join((str(c) if c > 1 else "") + fmt(f) for f, c in zip(fs, cs))

    s.step("Проверка", "Теперь атомов каждого элемента поровну.", table(ks))
    s.answer(f"{side(fplain, left, ks)} → {side(fplain, right, ks[len(left):])}", rf"{side(ftex, left, ks)} \to {side(ftex, right, ks[len(left):])}")
    s.verified = count(ks, 0) == count(ks, 1)
    s.key = ("reaction", ks)
    return s


def molar_mass(formula: str) -> Solution:
    f = clean(formula).replace(" ", "")
    if not FORMULA.match(f):
        raise NotDeterministic("не формула")
    c = atoms(f)
    total = sum(MASS[e] * k for e, k in c.items())
    num = lambda q: str(q) if q.is_Integer else str(float(q)).replace(".", "{,}")
    s = Solution("molar_mass", "Молярная масса", subject="chemistry", question_latex=rf"M(\mathrm{{{ftex(f)}}}) = \,?")
    s.step("Состав вещества", "Считаем атомы каждого элемента.", r",\; ".join(rf"\mathrm{{{e}}}: {k}" for e, k in c.items()))
    s.step("Складываем массы", "Умножаем атомные массы из таблицы Менделеева на число атомов.", rf"M = " + " + ".join(rf"{k} \cdot {num(MASS[e])}" for e, k in c.items()) + rf" = {num(total)}\ \text{{г/моль}}")
    s.answer(num(total).replace("{,}", ",") + " г/моль", num(total) + r"\ \text{г/моль}")
    s.key, s.verified = ("expr", total), True
    return s
