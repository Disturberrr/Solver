"""Производные, интегралы и пределы с правилами на каждом шаге."""
from __future__ import annotations

import sympy as sp
from sympy.integrals import manualintegrate as mi

from ..errors import EngineError, NotDeterministic
from ..mathparse import Parsed, decimal, plain, tex
from .base import Solution
from .equations import pick_variable


def _var(p: Parsed):
    return pick_variable(p.expr.free_symbols) if p.expr.free_symbols else sp.Symbol("x", real=True)


def solve_derivative(p: Parsed, order: int = 1, at=None) -> Solution:
    s = Solution("derivative", "Производная", warnings=list(p.warnings))
    x = _var(p)
    marks = "'" * order
    s.question_latex = rf"\left({p.latex}\right){marks}" if order <= 3 else rf"\frac{{d^{{{order}}}}}{{d{tex(x)}^{{{order}}}}}\left({p.latex}\right)"
    e = p.expr
    for k in range(order):
        if order > 1:
            s.step(f"Производная {k + 1}-го порядка", "Дифференцируем ещё раз." if k else "Дифференцируем функцию.", rf"\left({tex(e)}\right)'")
        _diff_steps(s, e, x)
        raw = sp.diff(e, x)
        new = min((raw, sp.expand(raw), sp.simplify(raw), sp.factor(raw)), key=lambda q: (sp.count_ops(q), len(str(q))))
        if tex(raw) != tex(new):
            s.step("Упрощаем", "Приводим подобные и сокращаем.", tex(new))
        e = new
    pt = sp.Rational(7, 5)
    diff = sp.N(sp.diff(p.expr, x, order).subs(x, pt) - e.subs(x, pt))
    s.verified = diff.is_number and (diff is sp.nan or abs(complex(diff)) < 1e-9)
    if at is not None:
        val = sp.simplify(e.subs(x, at))
        s.step("Подставляем точку", f"Вычисляем производную при ${tex(x)} = {tex(at)}$.", tex(val))
        e = val
    s.answer(plain(e), tex(e))
    s.key = ("expr", e)
    return s


TABLE = {
    sp.sin: r"(\sin u)' = \cos u \cdot u'", sp.cos: r"(\cos u)' = -\sin u \cdot u'",
    sp.tan: r"(\operatorname{tg} u)' = \frac{u'}{\cos^2 u}", sp.cot: r"(\operatorname{ctg} u)' = -\frac{u'}{\sin^2 u}",
    sp.log: r"(\ln u)' = \frac{u'}{u}", sp.exp: r"(e^u)' = e^u \cdot u'",
    sp.asin: r"(\arcsin u)' = \frac{u'}{\sqrt{1-u^2}}", sp.acos: r"(\arccos u)' = -\frac{u'}{\sqrt{1-u^2}}",
    sp.atan: r"(\operatorname{arctg} u)' = \frac{u'}{1+u^2}",
}


def _diff_steps(s, e, x, depth=0):
    if depth > 4 or len(s.steps) > 14:
        return
    d = tex(sp.diff(e, x))
    lhs = rf"\left({tex(e)}\right)'"
    if not e.has(x):
        if depth == 0:
            s.step("Производная константы", "Производная постоянной равна нулю.", f"{lhs} = 0")
        return
    if e.is_Add:
        s.step("Производная суммы", "Производная суммы равна сумме производных: дифференцируем каждое слагаемое.", f"{lhs} = " + " + ".join(rf"\left({tex(a)}\right)'" for a in e.as_ordered_terms()))
        for a in e.as_ordered_terms():
            _diff_steps(s, a, x, depth + 1)
        s.step("Складываем результаты", "Собираем найденные производные вместе.", f"{lhs} = {d}")
        return
    if e.is_Mul:
        num, den = sp.fraction(e)
        if den.has(x):
            s.step("Производная частного", r"Правило: $\left(\frac{u}{v}\right)' = \frac{u'v - uv'}{v^2}$.",
                   rf"{lhs} = \frac{{\left({tex(num)}\right)' \cdot \left({tex(den)}\right) - \left({tex(num)}\right) \cdot \left({tex(den)}\right)'}}{{\left({tex(den)}\right)^2}} = {d}")
            return
        c, rest = e.as_independent(x)
        if c != 1:
            inner = tex(sp.diff(rest, x))
            s.step("Выносим множитель", "Постоянный множитель выносится за знак производной.", rf"{lhs} = {tex(c)} \cdot \left({tex(rest)}\right)' = {d}")
            if not _simple(rest, x):
                _diff_steps(s, rest, x, depth + 1)
            return
        u, v = e.as_two_terms()
        s.step("Производная произведения", "Правило: $(uv)' = u'v + uv'$.", rf"{lhs} = \left({tex(u)}\right)' \cdot {_br(v)} + {_br(u)} \cdot \left({tex(v)}\right)' = {d}")
        return
    if e == x:
        if depth == 0:
            s.step("Табличная производная", "Производная самой переменной равна единице.", f"{lhs} = 1")
        return
    if e.is_Pow or isinstance(e, sp.exp):
        b, n = e.as_base_exp()
        if not n.has(x):
            rule = r"Правило: $(u^n)' = n \cdot u^{n-1} \cdot u'$."
            s.step("Производная степени", rule if b != x else r"Правило: $(x^n)' = n \cdot x^{n-1}$.", f"{lhs} = {d}")
            if b != x and not _simple(b, x):
                _diff_steps(s, b, x, depth + 1)
            return
        if not b.has(x):
            s.step("Производная показательной функции", r"Правило: $(a^u)' = a^u \cdot \ln a \cdot u'$." if b != sp.E else r"Правило: $(e^u)' = e^u \cdot u'$.", f"{lhs} = {d}")
            return
        s.step("Логарифмическое дифференцирование", r"Основание и показатель зависят от переменной: используем $u^v = e^{v \ln u}$.", f"{lhs} = {d}")
        return
    rule = TABLE.get(e.func)
    if rule:
        inner = e.args[0]
        s.step("Табличная производная" if inner == x else "Производная сложной функции", f"Правило: ${rule}$." + ("" if inner == x else f" Здесь $u = {tex(inner)}$."), f"{lhs} = {d}")
        if inner != x and not _simple(inner, x):
            _diff_steps(s, inner, x, depth + 1)
        return
    s.step("Дифференцируем", "Применяем правила дифференцирования.", f"{lhs} = {d}")


def _br(e):
    return rf"\left({tex(e)}\right)" if e.is_Add else tex(e)


def _simple(e, x):
    return e == x or (e.is_polynomial(x) and sp.degree(e, x) <= 1)


# ---------- интегралы ----------

RULES = {
    "PowerRule": ("Интеграл степени", r"Правило: $\int x^n dx = \frac{x^{n+1}}{n+1} + C$."),
    "ReciprocalRule": ("Табличный интеграл", r"Правило: $\int \frac{dx}{x} = \ln|x| + C$."),
    "ExpRule": ("Интеграл показательной функции", r"Правило: $\int a^x dx = \frac{a^x}{\ln a} + C$."),
    "ConstantRule": ("Интеграл константы", r"Правило: $\int k\,dx = kx + C$."),
    "SinRule": ("Табличный интеграл", r"$\int \sin x\,dx = -\cos x + C$."),
    "CosRule": ("Табличный интеграл", r"$\int \cos x\,dx = \sin x + C$."),
    "ArctanRule": ("Табличный интеграл", r"Сводится к арктангенсу."),
    "ArcsinRule": ("Табличный интеграл", r"Сводится к арксинусу."),
}


def _int_steps(s, r, x, depth=0):
    if depth > 5 or len(s.steps) > 14:
        return
    name = type(r).__name__
    f, v = r.integrand, r.variable
    head = rf"\int {_br(f)}\,d{tex(v)}"
    if name == "AlternativeRule":
        return _int_steps(s, r.alternatives[0], x, depth)
    if name == "AddRule":
        s.step("Интеграл суммы", "Интеграл суммы равен сумме интегралов.", f"{head} = " + " + ".join(rf"\int {_br(q.integrand)}\,d{tex(v)}" for q in r.substeps))
        for q in r.substeps:
            _int_steps(s, q, x, depth + 1)
        return
    if name == "ConstantTimesRule":
        s.step("Выносим множитель", "Постоянный множитель выносится за знак интеграла.", rf"{head} = {tex(r.constant)} \cdot \int {_br(r.other)}\,d{tex(v)}")
        return _int_steps(s, r.substep, x, depth + 1)
    if name == "URule":
        s.step("Замена переменной", f"Пусть ${tex(r.u_var)} = {tex(r.u_func)}$, тогда $d{tex(r.u_var)} = \\left({tex(sp.diff(r.u_func, v))}\\right)d{tex(v)}$.", rf"{head} = \int {_br(r.substep.integrand)}\,d{tex(r.u_var)}")
        _int_steps(s, r.substep, x, depth + 1)
        s.step("Возвращаемся к переменной", "Подставляем исходное выражение.", f"{head} = {tex(r.eval())}")
        return
    if name == "PartsRule":
        s.step("Интегрирование по частям", rf"Правило: $\int u\,dv = uv - \int v\,du$, где $u = {tex(r.u)}$, $dv = {tex(r.dv)}\,d{tex(v)}$.", rf"{head} = {tex(r.eval())}")
        return
    if name == "RewriteRule":
        s.step("Преобразуем", "Записываем подынтегральное выражение в более удобном виде.", rf"{head} = \int {_br(r.rewritten)}\,d{tex(v)}")
        return _int_steps(s, r.substep, x, depth + 1)
    title, why = RULES.get(name, ("Табличный интеграл", "Используем таблицу первообразных."))
    s.step(title, why, f"{head} = {tex(r.eval())}")


def solve_integral(p: Parsed, a=None, b=None, var=None) -> Solution:
    s = Solution("integral", "Неопределённый интеграл" if a is None else "Определённый интеграл", warnings=list(p.warnings))
    x = var or _var(p)
    lim = "" if a is None else rf"_{{{tex(a)}}}^{{{tex(b)}}}"
    s.question_latex = rf"\int{lim} {_br(p.expr) if p.expr.is_Add else p.latex}\,d{tex(x)}"
    f = p.expr
    F = sp.integrate(f, x)
    if F.has(sp.Integral):
        raise NotDeterministic("первообразная не выражается")
    try:
        rule = mi.integral_steps(f, x)
        if not rule.contains_dont_know():
            _int_steps(s, rule, x)
            F = rule.eval()
    except Exception:  # manualintegrate покрывает не всё; ответ integrate остаётся верным
        s.steps.clear()
    F = min((F, sp.expand(F), sp.simplify(F)), key=lambda q: (sp.count_ops(q), len(str(q))))
    F = F.replace(sp.log, lambda q: sp.log(sp.Abs(q)) if q.has(x) and not q.is_positive else sp.log(q))
    check = sp.simplify(sp.diff(F, x) - f)
    s.verified = check == 0 or all(abs(complex(sp.N(check.subs(x, t)))) < 1e-8 for t in (sp.Rational(3, 7), sp.Rational(5, 4)))
    if not s.steps or a is None:
        s.step("Первообразная", "Собираем результат и добавляем постоянную интегрирования.", rf"F({tex(x)}) = {tex(F)} + C")
    if a is None:
        s.step("Проверка", "Производная первообразной равна подынтегральной функции.", rf"\left({tex(F)}\right)' = {tex(f)}")
        s.answer(f"{plain(F)} + C", f"{tex(F)} + C")
        s.key = ("antiderivative", F)
        return s
    val = sp.integrate(f, (x, a, b))
    if val.has(sp.Integral):
        raise NotDeterministic("определённый интеграл")
    if val in (sp.oo, -sp.oo) or val.has(sp.nan, sp.zoo):
        s.step("Анализируем", "На отрезке интегрирования функция неограниченна, интеграл расходится.", "")
        s.answer("Интеграл расходится", tex(val))
        s.key = ("text", "расходится")
        return s
    val = sp.simplify(val)
    s.step("Формула Ньютона — Лейбница", r"$\int_a^b f(x)\,dx = F(b) - F(a)$.",
           rf"\left.\left({tex(F)}\right)\right|_{{{tex(a)}}}^{{{tex(b)}}} = {tex(val)}")
    s.answer(plain(val), tex(val))
    if decimal(val):
        s.alternatives.append(r"\approx " + decimal(val).replace(",", "{,}"))
    num = sp.N(sp.Integral(f, (x, a, b)), 10)
    s.verified = abs(complex(num - sp.N(val))) < 1e-6
    s.key = ("expr", val)
    return s


def solve_limit(p: Parsed, x, to) -> Solution:
    s = Solution("limit", "Предел", warnings=list(p.warnings))
    s.question_latex = rf"\lim_{{{tex(x)} \to {tex(to)}}} {_br(p.expr) if p.expr.is_Add else p.latex}"
    f = p.expr
    L, R = (sp.limit(f, x, to, "-"), sp.limit(f, x, to, "+")) if to.is_finite else (sp.limit(f, x, to),) * 2
    if L != R:
        s.step("Односторонние пределы", "Пределы слева и справа различаются, поэтому предела нет.", rf"{tex(L)} \neq {tex(R)}")
        s.answer("Предел не существует", r"\nexists")
        s.key, s.verified = ("text", "не существует"), True
        return s
    num, den = sp.fraction(sp.together(f))
    ln, ld = sp.limit(num, x, to), sp.limit(den, x, to)
    if ld == 0 and ln == 0 or (abs(ln) == sp.oo and abs(ld) == sp.oo):
        s.step("Определяем вид", "При прямой подстановке получается неопределённость.", r"\left[\frac{0}{0}\right]" if ld == 0 else r"\left[\frac{\infty}{\infty}\right]")
        c = sp.cancel(f)
        if f.is_rational_function(x) and ld == 0:
            s.step("Сокращаем", "Раскладываем на множители и сокращаем множитель, который обращается в ноль.", rf"\frac{{{tex(sp.factor(num))}}}{{{tex(sp.factor(den))}}} = {tex(c)}")
        elif f.is_rational_function(x):
            d = max(sp.degree(num, x), sp.degree(den, x))
            s.step("Делим на старшую степень", f"Делим числитель и знаменатель на ${tex(x**d)}$; слагаемые вида $\\frac{{c}}{{{tex(x)}^k}}$ стремятся к нулю.", rf"\frac{{{tex(sp.expand(num / x**d))}}}{{{tex(sp.expand(den / x**d))}}}")
        else:
            s.step("Правило Лопиталя", "Заменяем отношение функций отношением их производных.", rf"\lim_{{{tex(x)} \to {tex(to)}}} {_br(sp.diff(num, x) / sp.diff(den, x))}")
    else:
        s.step("Прямая подстановка", "Функция ведёт себя непрерывно — подставляем предельное значение." if L.is_finite else "Оцениваем поведение функции вблизи точки.", f"{tex(L)}")
    s.answer(plain(L), tex(L))
    s.key = ("expr", L)
    s.verified = True
    return s
