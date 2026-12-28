"""Системы уравнений: подстановка для двух неизвестных, метод Гаусса для большего числа."""
from __future__ import annotations

import sympy as sp

from ..errors import NotDeterministic
from ..mathparse import Parsed, plain, tex, var_latex
from .base import Solution
from .equations import PREFERRED


def _order(q):
    return (PREFERRED.index(q.name) if q.name in PREFERRED else 99, q.name)


def cases(lines) -> str:
    return r"\begin{cases}" + r" \\ ".join(lines) + r"\end{cases}"


def solve_system(eqs: list[tuple[Parsed, Parsed]]) -> Solution:
    s = Solution("system", "Система уравнений", question_latex=cases([f"{l.latex} = {r.latex}" for l, r in eqs]))
    for l, r in eqs:
        s.warnings += l.warnings + r.warnings
    exprs = [l.expr - r.expr for l, r in eqs]
    xs = sorted(set().union(*[e.free_symbols for e in exprs]), key=_order)
    if len(xs) > 5:
        raise NotDeterministic("слишком много неизвестных")
    polys = [sp.fraction(sp.together(e))[0] for e in exprs]
    if not all(p.is_polynomial(*xs) for p in polys):
        raise NotDeterministic("нелинейная система")
    linear = all(sp.Poly(p, *xs).total_degree() <= 1 for p in polys)
    if linear:
        sol = list(sp.linsolve(polys, *xs))
        if not sol:
            return _none(s, polys, xs)
        if any(v.free_symbols for v in sol[0]):
            return _infinite(s, xs, sol[0])
        sols = [dict(zip(xs, sol[0]))]
    else:
        s.topic_title = "Нелинейная система"
        sols = [d for d in sp.solve(polys, xs, dict=True) if len(d) == len(xs) and all(v.is_real for v in d.values())]
    sols = [d for d in sols if all(abs(complex(sp.N(e.subs(d)))) < 1e-9 for e in exprs)]
    if len(xs) == 2 and len(polys) == 2:
        _substitution(s, polys, xs, sols)
    elif linear:
        _gauss(s, polys, xs)
    else:
        s.step("Исключаем неизвестные", "Выражаем неизвестные и подставляем в остальные уравнения.", "")
    if not sols:
        s.answer("Нет действительных решений", r"\varnothing")
        s.key, s.verified = ("system", []), True
        return s
    sols.sort(key=lambda d: [float(d[x]) for x in xs])
    s.step("Проверка", "Подставляем найденные значения во все уравнения — равенства верны.",
           cases([f"{tex(sp.simplify(l.expr.subs(sols[0])))} = {tex(sp.simplify(r.expr.subs(sols[0])))}" for l, r in eqs]))
    names = ", ".join(x.name for x in xs)
    if len(sols) == 1:
        s.answer("; ".join(f"{x.name} = {plain(sols[0][x])}" for x in xs), r",\quad ".join(f"{var_latex(x.name)} = {tex(sols[0][x])}" for x in xs))
        s.alternatives.append(rf"({';'.join(var_latex(x.name) for x in xs)}) = ({';\\,'.join(tex(sols[0][x]) for x in xs)})")
    else:
        s.answer(f"({names}): " + "; ".join("(" + "; ".join(plain(d[x]) for x in xs) + ")" for d in sols),
                 r",\quad ".join(r"\left(" + r";\,".join(tex(d[x]) for x in xs) + r"\right)" for d in sols))
    s.key, s.verified = ("system", sols), True
    return s


def _none(s, polys, xs):
    s.step("Сравниваем уравнения", "После исключения неизвестных получается неверное равенство, значит уравнения противоречат друг другу.", cases([f"{tex(p)} = 0" for p in polys]))
    s.answer("Система не имеет решений", r"\varnothing")
    s.key, s.verified = ("system", []), True
    return s


def _infinite(s, xs, values):
    s.step("Сравниваем уравнения", "Уравнения зависимы, поэтому часть неизвестных можно выбрать произвольно.", "")
    pairs = [(x, v) for x, v in zip(xs, values)]
    s.answer("Бесконечно много решений: " + "; ".join(f"{x.name} = {plain(v)}" for x, v in pairs if x != v),
             r",\quad ".join(f"{var_latex(x.name)} = {tex(v)}" for x, v in pairs if x != v) + ",\\quad " + ",".join(rf"{var_latex(x.name)} \in \mathbb{{R}}" for x, v in pairs if x == v))
    s.key, s.verified = ("text", "бесконечно много решений"), True
    return s


def _substitution(s, polys, xs, sols):
    # выбираем самое простое линейное вхождение: коэффициент ±1 предпочтительнее
    options = []
    for i, p in enumerate(polys):
        for x in xs:
            q = sp.Poly(p, x)
            if q.degree() == 1 and q.LC().is_number:
                options.append(((abs(q.LC()) != 1, i), i, x, sp.expand(-q.coeff_monomial(1) / q.LC())))
    if not options:
        s.step("Решаем совместно", "Исключаем одно неизвестное, комбинируя уравнения.", r",\quad ".join(f"{tex(sp.factor(p))} = 0" for p in polys))
        return
    _, i, x, value = min(options, key=lambda o: o[0])
    y = next(v for v in xs if v != x)
    s.step(f"Выражаем {x.name}", f"Из {'первого' if i == 0 else 'второго'} уравнения выражаем ${tex(x)}$ через ${tex(y)}$.", f"{tex(x)} = {tex(value)}")
    other = polys[1 - i]
    sub = sp.expand(other.subs(x, value))
    raw = tex(sp.Poly(other, x).as_expr().subs(x, sp.UnevaluatedExpr(value))) if other.has(x) else tex(other)
    s.step("Подставляем", "Подставляем выражение в другое уравнение: остаётся одно неизвестное.", rf"{raw} = 0 \;\Rightarrow\; {tex(sub)} = 0")
    if not sols:
        s.step("Делаем вывод", "Это уравнение не имеет подходящих действительных решений.", r"\varnothing")
        return
    ys = sorted({d[y] for d in sols}, key=float)
    s.step(f"Находим {y.name}", "Решаем уравнение с одним неизвестным.", r",\quad ".join(f"{tex(y)} = {tex(v)}" for v in ys))
    s.step(f"Находим {x.name}", "Возвращаемся к выражению из первого шага.", r",\quad ".join(f"{tex(x)} = {tex(sp.simplify(value.subs(y, v)))}" for v in ys))


def _gauss(s, polys, xs):
    a, b = sp.linear_eq_to_matrix(polys, *xs)
    m = a.row_join(b)
    s.step("Расширенная матрица", "Записываем коэффициенты при неизвестных и свободные члены.", tex(m))
    row = 0
    for c in range(len(xs)):
        piv = next((r for r in range(row, m.rows) if m[r, c] != 0), None)
        if piv is None:
            continue
        m.row_swap(row, piv)
        m[row, :] = m[row, :] / m[row, c]
        for r in range(m.rows):
            if r != row:
                m[r, :] = m[r, :] - m[r, c] * m[row, :]
        s.step(f"Исключаем {xs[c].name}", f"Делим ведущую строку на её первый коэффициент и вычитаем её из остальных, чтобы ${tex(xs[c])}$ осталось только в одной строке.", tex(m))
        row += 1
