"""Неравенства: линейные и метод интервалов."""
from __future__ import annotations

import sympy as sp

from ..errors import NotDeterministic
from ..mathparse import Parsed, plain, tex, var_latex
from .base import Solution
from .equations import pick_variable

REL_TEX = {"<": "<", ">": ">", "<=": r"\leq", ">=": r"\geq", "!=": r"\neq"}
FLIP = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}
REL = {"<": sp.Lt, ">": sp.Gt, "<=": sp.Le, ">=": sp.Ge}


def set_tex(st) -> str:
    if st is sp.S.EmptySet or st == sp.S.EmptySet:
        return r"\varnothing"
    if st == sp.S.Reals:
        return r"\left(-\infty;\, +\infty\right)"
    if isinstance(st, sp.Union):
        return r" \cup ".join(set_tex(a) for a in sorted(st.args, key=lambda q: float(q.inf)))
    if isinstance(st, sp.FiniteSet):
        return r"\left\{" + r";\, ".join(tex(a) for a in sorted(st, key=float)) + r"\right\}"
    lo = r"\left(-\infty" if st.start == -sp.oo else (r"\left(" if st.left_open else r"\left[") + tex(st.start)
    hi = r"+\infty\right)" if st.end == sp.oo else tex(st.end) + (r"\right)" if st.right_open else r"\right]")
    return rf"{lo};\, {hi}"


def set_plain(st) -> str:
    if st == sp.S.EmptySet:
        return "нет решений"
    if st == sp.S.Reals:
        return "(−∞; +∞)"
    if isinstance(st, sp.Union):
        return " ∪ ".join(set_plain(a) for a in sorted(st.args, key=lambda q: float(q.inf)))
    if isinstance(st, sp.FiniteSet):
        return "{" + "; ".join(plain(a) for a in sorted(st, key=float)) + "}"
    lo = "(−∞" if st.start == -sp.oo else ("(" if st.left_open else "[") + plain(st.start)
    hi = "+∞)" if st.end == sp.oo else plain(st.end) + (")" if st.right_open else "]")
    return f"{lo}; {hi}"


def solve_inequality(parts: list[Parsed], rels: list[str], only=None) -> Solution:
    """a < b или двойное a < b < c."""
    q = parts[0].latex + "".join(f" {REL_TEX[r]} {p.latex}" for r, p in zip(rels, parts[1:]))
    s = Solution("inequality", "Неравенство", question_latex=q)
    for p in parts:
        s.warnings += p.warnings
    syms = set().union(*[p.expr.free_symbols for p in parts])
    if not syms:
        ok = all(bool(REL[r](a.expr, b.expr)) for r, a, b in zip(rels, parts, parts[1:]))
        s.answer("Неравенство верно" if ok else "Неравенство неверно", q)
        s.step("Сравниваем числа", "Вычисляем обе части и сравниваем.", " ; ".join(tex(sp.simplify(p.expr)) for p in parts))
        s.key, s.verified = ("text", s.short_answer), True
        return s
    if len(syms) > 1:
        raise NotDeterministic("неравенство с параметрами")
    x = pick_variable(syms, only)
    result = sp.S.Reals
    many = len(rels) > 1
    for i, (r, a, b) in enumerate(zip(rels, parts, parts[1:])):
        if r == "!=":
            raise NotDeterministic("≠")
        if many:
            s.step(f"Часть {i + 1}", "Двойное неравенство — это два неравенства, которые выполняются одновременно.", f"{a.latex} {REL_TEX[r]} {b.latex}")
        result = result.intersect(_single(s, a, b, r, x))
    if many:
        s.step("Пересечение", "Берём общую часть найденных промежутков.", rf"{tex(x)} \in {set_tex(result)}")
    _finish(s, x, result, parts, rels)
    return s


def solve_inequality_system(items: list[tuple[Parsed, str, Parsed]]) -> Solution:
    from .systems import cases
    s = Solution("inequality_system", "Система неравенств", question_latex=cases([f"{a.latex} {REL_TEX[r]} {b.latex}" for a, r, b in items]))
    syms = set().union(*[a.expr.free_symbols | b.expr.free_symbols for a, _, b in items])
    if len(syms) != 1:
        raise NotDeterministic("система неравенств с несколькими неизвестными")
    x = syms.pop()
    result = sp.S.Reals
    for i, (a, r, b) in enumerate(items):
        s.step(f"Неравенство {i + 1}", "Решаем каждое неравенство отдельно.", f"{a.latex} {REL_TEX[r]} {b.latex}")
        result = result.intersect(_single(s, a, b, r, x))
    s.step("Пересечение", "Берём общую часть всех промежутков.", rf"{tex(x)} \in {set_tex(result)}")
    _finish(s, x, result, None, None)
    return s


def _finish(s, x, result, parts, rels):
    name = var_latex(x.name)
    if result == sp.S.EmptySet:
        s.answer("Нет решений", r"\varnothing")
    elif isinstance(result, sp.Interval) and (result.start == -sp.oo) != (result.end == sp.oo):
        left = result.start == -sp.oo
        v = result.end if left else result.start
        op = result.right_open if left else result.left_open
        sg = ("<" if op else "<=") if left else (">" if op else ">=")
        s.answer(f"{x.name} {sg.replace('<=', '≤').replace('>=', '≥')} {plain(v)}", f"{name} {REL_TEX[sg]} {tex(v)}")
        s.alternatives.append(rf"{name} \in {set_tex(result)}")
    else:
        s.answer(f"{x.name} ∈ {set_plain(result)}", rf"{name} \in {set_tex(result)}")
    s.key, s.verified = ("set", result), True


def _single(s, a: Parsed, b: Parsed, rel, x):
    expr = a.expr - b.expr
    num, den = sp.fraction(sp.together(expr))
    if not (num.is_polynomial(x) and den.is_polynomial(x)):
        return _general(s, expr, rel, x)
    if not den.has(x) and sp.Poly(num, x).degree() <= 1:
        return _linear(s, a, b, rel, x)
    return _intervals(s, expr, num, den, rel, x)


def _linear(s, a, b, rel, x):
    if not a.expr.has(x) and b.expr.has(x):  # «1 < 2x» читаем как «2x > 1»
        a, b, rel = b, a, FLIP[rel]
        if a.expr != x:
            s.step("Меняем части местами", "Записываем неизвестное слева; знак разворачивается вместе с частями.", f"{a.latex} {REL_TEX[rel]} {b.latex}")
    if a.expr == x and not b.expr.has(x):
        return REL[rel](x, b.expr).as_set()
    p = sp.Poly(sp.expand(a.expr - b.expr), x)
    k, c = p.coeff_monomial(x), p.coeff_monomial(1)
    name = tex(x)
    if k == 0:
        ok = bool(REL[rel](c, 0))
        s.step("Упрощаем", "Неизвестное сократилось. " + ("Неравенство верно всегда." if ok else "Неравенство неверно."), f"{tex(c)} {REL_TEX[rel]} 0")
        return sp.S.Reals if ok else sp.S.EmptySet
    s.step("Собираем неизвестные слева, числа справа", "При переносе через знак неравенства слагаемое меняет знак.", f"{tex(k * x)} {REL_TEX[rel]} {tex(-c)}")
    v = sp.nsimplify(-c / k)
    r2 = rel if k > 0 else FLIP[rel]
    if k != 1:
        why = f"Делим обе части на ${tex(k)}$." + (" Число отрицательное, поэтому знак неравенства меняется на противоположный." if k < 0 else " Число положительное, знак сохраняется.")
        s.step(f"Делим на {plain(k)}", why, f"{name} {REL_TEX[r2]} {tex(v)}")
    return REL[r2](x, v).as_set()


def _intervals(s, expr, num, den, rel, x):
    name = tex(x)
    s.topic, s.topic_title = ("rational_inequality", "Дробное неравенство") if den.has(x) else ("quadratic_inequality" if sp.degree(num, x) == 2 else "polynomial_inequality", "Квадратное неравенство" if sp.degree(num, x) == 2 else "Метод интервалов")
    f = sp.factor(num) / sp.factor(den)
    s.step("Приводим к сравнению с нулём", "Переносим всё влево и раскладываем на множители.", f"{tex(f)} {REL_TEX[rel]} 0")
    zeros = set(sp.real_roots(sp.Poly(num, x))) if num.has(x) else set()
    poles = set(sp.real_roots(sp.Poly(den, x))) if den.has(x) else set()
    zeros -= poles
    pts = sorted(zeros | poles, key=lambda r: float(r))
    if pts:
        t = []
        if zeros:
            t.append(r",\; ".join(f"{name} = {tex(z)}" for z in sorted(zeros, key=float)))
        if poles:
            t.append(r",\; ".join(rf"{name} \neq {tex(z)}" for z in sorted(poles, key=float)))
        s.step("Находим граничные точки", "Это нули числителя" + (" и точки, где знаменатель равен нулю (они всегда выколоты)." if poles else "."), r",\; ".join(t))
    bounds = [-sp.oo, *pts, sp.oo]
    good, signs = [], []
    for lo, hi in zip(bounds, bounds[1:]):
        if lo == -sp.oo:
            probe = sp.Integer(0) if hi == sp.oo else sp.floor(hi) - 1
        else:
            probe = sp.ceiling(lo) + 1 if hi == sp.oo else sp.Rational(str(sp.N((lo + hi) / 2, 25)))
        v = sp.N(expr.subs(x, probe), 20)
        iv = sp.Interval.open(lo, hi)
        signs.append((iv, "+" if v > 0 else "-"))
        if (v > 0) == (rel in (">", ">=")):
            good.append(iv)
    s.step("Определяем знаки", "На каждом промежутке берём любую точку и смотрим знак выражения.",
           r"\begin{aligned}" + r" \\ ".join(f"{set_tex(iv)} &: {sg}" for iv, sg in signs) + r"\end{aligned}")
    res = sp.Union(*good)
    if rel in ("<=", ">="):
        res = sp.Union(res, sp.FiniteSet(*zeros))
    s.step("Выбираем промежутки", f"Нужны промежутки со знаком «{'плюс' if rel in ('>', '>=') else 'минус'}»" + (", нули включаем." if rel in ("<=", ">=") and zeros else ", границы не включаем."), rf"{name} \in {set_tex(res)}")
    return res


def _general(s, expr, rel, x):
    try:
        res = sp.solve_univariate_inequality(REL[rel](expr, 0), x, relational=False)
    except (NotImplementedError, ValueError, TypeError) as e:
        raise NotDeterministic(str(e)) from e
    if not isinstance(res, (sp.Interval, sp.Union, sp.FiniteSet)) and res != sp.S.EmptySet:
        raise NotDeterministic("неравенство")
    if isinstance(res, sp.Union) and not all(isinstance(a, (sp.Interval, sp.FiniteSet)) for a in res.args):
        raise NotDeterministic("неравенство")
    s.step("Переносим всё в одну часть", "Сравниваем выражение с нулём.", f"{tex(expr)} {REL_TEX[rel]} 0")
    s.step("Область определения и знаки", "Учитываем, где выражение определено, находим его нули и проверяем знак на каждом промежутке.", rf"{tex(x)} \in {set_tex(res)}")
    return res
