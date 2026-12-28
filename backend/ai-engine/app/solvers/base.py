from __future__ import annotations

from dataclasses import dataclass, field

import sympy as sp

from ..mathparse import Node, decimal, is_exact_decimal, plain, tex, to_sympy, var_latex


@dataclass
class Solution:
    topic: str  # ключ темы, по нему выбираются подсказки
    topic_title: str
    subject: str = "mathematics"
    question_latex: str = ""
    short_answer: str = ""
    answer_latex: str = ""
    steps: list[dict] = field(default_factory=list)
    alternatives: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    confidence: float = 0.99
    verified: bool = False
    isolated: tuple = ()  # исходные части уравнения
    key: object = None  # машинная форма ответа для проверки ответа ученика

    def step(self, title: str, explanation: str, formula: str = "") -> None:
        self.steps.append({"title": title, "explanation": explanation, "formula": formula})

    def answer(self, short: str, latex: str) -> None:
        self.short_answer, self.answer_latex = short, latex


def set_roots(s: Solution, x: sp.Symbol, roots: list) -> None:
    """Записывает конечный набор корней как ответ."""
    name = var_latex(x.name)
    if not roots:
        s.answer("Нет действительных решений", r"\varnothing")
        s.key = ("roots", [])
        return
    s.key = ("roots", list(roots))
    if any(r.has(sp.Float) for r in roots):  # корни известны только приближённо
        idx = [f"_{{{i + 1}}}" if len(roots) > 1 else "" for i in range(len(roots))]
        vals = [decimal(r) or plain(sp.N(r, 5)) for r in roots]
        s.answer("; ".join(f"{x.name} ≈ {v}" for v in vals),
                 r",\quad ".join(rf"{name}{i} \approx {v.replace(',', '{,}')}" for i, v in zip(idx, vals)))
        return
    if len(roots) == 1:
        s.answer(f"{x.name} = {plain(roots[0])}", f"{name} = {tex(roots[0])}")
    else:
        sub = "₁₂₃₄₅₆₇₈₉"
        s.answer(
            "; ".join(f"{x.name}{sub[i]} = {plain(r)}" for i, r in enumerate(roots[:9])),
            r",\quad ".join(f"{name}_{{{i + 1}}} = {tex(r)}" for i, r in enumerate(roots[:9])),
        )
    approx = [decimal(r) for r in roots]
    if any(approx):
        exact = all(is_exact_decimal(r) for r in roots)
        sign = "=" if exact else r"\approx"
        s.alternatives.append(r",\quad ".join(
            f"{name}{f'_{{{i + 1}}}' if len(roots) > 1 else ''} {sign if a else '='} {(a or tex(r)).replace(',', '{,}')}"
            for i, (r, a) in enumerate(zip(roots, approx))
        ))


def is_zero(expr, x, value) -> bool:
    """Численная подстановка: независимая проверка найденного корня."""
    try:
        v = sp.N(expr.subs(x, value), 30)
        return bool(v.is_finite) and abs(complex(v)) < 1e-9
    except (TypeError, ValueError):
        return False


def defined(node: Node, x, value) -> bool:
    """ОДЗ по исходной записи: SymPy мог уже сократить дробь или логарифм, где значение не определено."""
    if not all(defined(a, x, value) for a in node.args):
        return False
    k, f = node.kind, node.value

    def num(n):
        return complex(sp.N(to_sympy(n).subs(x, value), 20))

    try:
        if k == "div":
            return abs(num(node.args[1])) > 1e-12
        if k == "func" and f in ("ln", "lg", "log"):
            return num(node.args[0]).real > 1e-12
        if k == "func" and (f == "sqrt" or f == "root" and num(node.args[1]).real % 2 == 0):
            return num(node.args[0]).real > -1e-12
        if k == "func" and f in ("tg", "tan", "ctg", "cot"):
            return abs(num(node)) < 1e12
        if k == "pow" and num(node.args[1]).real < 0:
            return abs(num(node.args[0])) > 1e-12
    except (TypeError, ValueError, OverflowError):
        return False
    return True
