"""Числовые выражения: по одному действию на шаг, с сохранением порядка действий."""
from __future__ import annotations

import sympy as sp

from ..mathparse import Node, Parsed, decimal, is_exact_decimal, plain, tex, to_latex, to_sympy
from .base import Solution


def _uses_decimals(n: Node) -> bool:
    return (n.kind == "num" and "." in n.value) or any(_uses_decimals(a) for a in n.args)


def _fmt(v, dec: bool) -> str:
    if dec and is_exact_decimal(v) and not v.is_Integer:
        return decimal(v, 10).replace(",", "{,}")
    return tex(v)


def _mixed(n: Node) -> list[Node]:
    return ([n] if n.kind == "mixed" else []) + [m for a in n.args for m in _mixed(a)]


def _leaf(n: Node) -> bool:
    return n.kind in ("num", "val", "const") or (n.kind == "neg" and n.args[0].kind in ("num", "val"))


def _is_fraction(n: Node) -> bool:
    """Несократимая дробь вида 3/4 — это число, а не действие."""
    if n.kind != "div" or not all(a.kind == "num" and "." not in a.value for a in n.args):
        return False
    a, b = (int(x.value) for x in n.args)
    return b > 1 and sp.igcd(a, b) == 1


def _prepare(n: Node) -> Node:
    if _is_fraction(n) or n.kind == "mixed":
        return Node("val", value=to_sympy(n))
    if n.kind == "neg":
        inner = _prepare(n.args[0])
        if _leaf(inner):
            return Node("val", value=-to_sympy(inner))
        return Node("neg", [inner])
    return Node(n.kind, [_prepare(a) for a in n.args], n.value, n.implicit)


ORDER = {"func": 0, "abs": 0, "pow": 1, "mul": 2, "div": 2, "neg": 2, "add": 3, "sub": 3}


def _next(n: Node, inside=0, path=()):
    """Кандидаты на вычисление: сначала скобки (глубже), затем старшинство, затем слева направо."""
    if _leaf(n):
        return []
    if all(_leaf(a) for a in n.args):
        return [(-inside, ORDER.get(n.kind, 0), path, n)]
    out = []
    for i, a in enumerate(n.args):
        bracket = (n.kind in ("mul", "neg", "pow", "div") and a.kind in ("add", "sub")) or n.kind in ("func", "abs") \
            or (n.kind in ("add", "sub") and i == 1 and a.kind in ("add", "sub"))
        out += _next(a, inside + bracket, path + (i,))
    return out


def _replace(n: Node, path, new: Node) -> Node:
    if not path:
        return new
    args = list(n.args)
    args[path[0]] = _replace(args[path[0]], path[1:], new)
    return Node(n.kind, args, n.value, n.implicit)


def _describe(n: Node, vals) -> tuple[str, str]:
    frac = any(isinstance(v, sp.Rational) and not v.is_Integer for v in vals)
    if n.kind in ("add", "sub"):
        word = "Сложение" if n.kind == "add" else "Вычитание"
        if frac and all(v.is_Rational for v in vals):
            d = sp.ilcm(*[v.q for v in vals])
            return word, f"Приводим к общему знаменателю ${d}$ и выполняем действие с числителями."
        return word, "Выполняем действие слева направо."
    if n.kind == "mul":
        return "Умножение", "Перемножаем числители и знаменатели, затем сокращаем." if frac else "Умножение выполняется раньше сложения и вычитания."
    if n.kind == "div":
        if frac:
            return "Деление", "Деление на дробь заменяем умножением на обратную дробь."
        return "Деление", "Делим и, если нужно, сокращаем дробь."
    if n.kind == "pow":
        return "Степень", "Степень вычисляем раньше умножения и деления."
    if n.kind == "abs":
        return "Модуль", "Модуль числа — это расстояние до нуля, он неотрицателен."
    names = {
        "sqrt": ("Корень", "Извлекаем квадратный корень."), "root": ("Корень", "Извлекаем корень."),
        "factorial": ("Факториал", "Перемножаем все натуральные числа до данного."),
        "percent": ("Процент", "Процент — это сотая часть числа."),
        "deg": ("Градусы в радианы", r"Используем $180^{\circ} = \pi$."),
        "ln": ("Логарифм", "Вычисляем логарифм по определению."), "lg": ("Логарифм", "Вычисляем логарифм по определению."),
        "log": ("Логарифм", "Вычисляем логарифм по определению."),
    }
    return names.get(n.value, ("Значение функции", "Подставляем табличное значение функции."))


def solve_arithmetic(p: Parsed) -> Solution:
    s = Solution("arithmetic", "Вычисление выражения", question_latex=p.latex)
    value = sp.nsimplify(p.expr) if p.expr.has(sp.Float) else sp.simplify(p.expr)
    if not value.is_finite or value.has(sp.zoo, sp.nan):
        from ..errors import EngineError
        raise EngineError("undefined", "Это выражение не имеет значения.")
    dec = _uses_decimals(p.node)
    tree = _prepare(p.node)

    def show(n: Node) -> str:
        if n.kind == "val":
            return _fmt(n.value, dec)
        return to_latex(n)

    # Для десятичных дробей подменяем вычисленные узлы на обычные числа с запятой.
    def make(v):
        if dec and is_exact_decimal(v) and not v.is_Integer and v > 0:
            return Node("num", value=decimal(v, 10).replace(",", "."))
        return Node("val", value=v)

    for m in _mixed(p.node):
        w, a, b = m.value
        s.step("Неправильная дробь", "Переводим смешанное число: целую часть умножаем на знаменатель и прибавляем числитель.",
               rf"{to_latex(m)} = \frac{{{w} \cdot {b} + {a}}}{{{b}}} = {tex(to_sympy(m))}")
    for _ in range(14):
        cand = sorted(_next(tree), key=lambda c: (c[0], c[1], c[2]))
        if not cand:
            break
        _, _, path, node = cand[0]
        vals = [to_sympy(a) for a in node.args]
        result = sp.simplify(to_sympy(node))
        title, why = _describe(node, vals)
        before = to_latex(node)
        after = _fmt(result, dec)
        tree = _replace(tree, path, make(result))
        if before != after:
            rest = "" if not path else rf" \;\Rightarrow\; {show(tree)}"
            s.step(title, why, f"{before} = {after}{rest}")
    if not s.steps:
        s.step("Запись числа", "Выражение уже вычислено.", tex(value))
    s.answer((decimal(value, 10) if dec and is_exact_decimal(value) else None) or plain(value), _fmt(value, dec))
    if value.is_Rational and not value.is_Integer:
        if dec:
            s.alternatives.append(tex(value))
        elif is_exact_decimal(value):
            s.alternatives.append(decimal(value, 10).replace(",", "{,}"))
        else:
            s.alternatives.append(r"\approx " + (decimal(value) or "0").replace(",", "{,}"))
        w, r = divmod(abs(int(value.p)), int(value.q))
        if w and not dec:
            s.alternatives.append(rf"{'-' if value < 0 else ''}{w}\frac{{{r}}}{{{value.q}}}")
    elif not value.is_Integer and decimal(value):
        s.alternatives.append(r"\approx " + decimal(value).replace(",", "{,}"))
    s.verified = abs(complex(sp.N(p.expr - value))) < 1e-9
    s.key = ("expr", value)
    return s


def solve_expression(p: Parsed, intent: str = "simplify") -> Solution:
    """Упрощение, раскрытие скобок и разложение на множители."""
    e = p.expr
    titles = {"simplify": "Упрощение выражения", "expand": "Раскрытие скобок", "factor": "Разложение на множители"}
    s = Solution(intent, titles[intent], question_latex=p.latex)
    if intent == "expand":
        res = sp.expand(e)
        s.step("Раскрываем скобки", "Умножаем каждое слагаемое одной скобки на каждое слагаемое другой и приводим подобные.", f"{p.latex} = {tex(res)}")
    elif intent == "factor":
        common = sp.gcd_terms(e)
        if common != e and common.is_Mul:
            s.step("Общий множитель", "Выносим за скобки то, что есть в каждом слагаемом.", f"{p.latex} = {tex(common)}")
        res = sp.factor(e)
        s.step("Раскладываем на множители", "Применяем формулы сокращённого умножения или корни многочлена.", f"{p.latex} = {tex(res)}")
        if res == sp.expand(e):
            s.warnings.append("Выражение не раскладывается на множители с рациональными коэффициентами.")
    else:
        num, den = sp.fraction(sp.together(e))
        if den.free_symbols:
            fn, fd = sp.factor(num), sp.factor(den)
            s.step("Приводим к одной дроби", "Записываем выражение одной дробью и раскладываем числитель и знаменатель на множители.", rf"\frac{{{tex(fn)}}}{{{tex(fd)}}}")
            res = sp.cancel(e)
            if sp.fraction(res)[1] != sp.expand(den):
                s.step("Сокращаем", "Делим числитель и знаменатель на общий множитель.", tex(res))
            bad = sp.fraction(sp.together(e))[1]
            sy = sorted(bad.free_symbols, key=str)
            if len(sy) == 1:
                zeros = [r for r in sp.solve(bad, sy[0]) if r.is_real]
                if zeros:
                    s.step("Область допустимых значений", "Знаменатель не может равняться нулю.", r",\; ".join(rf"{tex(sy[0])} \neq {tex(z)}" for z in zeros))
        else:
            ex = sp.expand(e)
            if tex(ex) != p.latex:
                s.step("Раскрываем скобки и приводим подобные", "Складываем слагаемые с одинаковой буквенной частью.", f"{p.latex} = {tex(ex)}")
            res = ex
            alt = sp.simplify(e)
            if e.has(sp.sin, sp.cos, sp.tan, sp.cot, sp.log, sp.Pow) and sp.count_ops(alt) < sp.count_ops(ex) and not ex.is_polynomial():
                res = alt
                why = "Применяем тождества тригонометрии." if e.has(sp.sin, sp.cos, sp.tan, sp.cot) else "Применяем свойства степеней и логарифмов."
                s.step("Упрощаем", why, f"{tex(ex)} = {tex(res)}")
        fac = sp.factor(res)
        if fac != res and fac.is_Mul:
            s.alternatives.append(tex(fac))
    if not s.steps:
        s.step("Проверяем", "Подобных слагаемых нет — выражение уже в простейшем виде.", tex(res))
    s.answer(plain(res), tex(res))
    s.key = ("expr", res)
    s.verified = sp.simplify(res - e) == 0
    return s
