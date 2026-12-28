"""Уравнения с одной переменной: рациональные, корни, модули, показательные, логарифмические, тригонометрические."""
from __future__ import annotations

from dataclasses import dataclass

import sympy as sp

from ..errors import NotDeterministic
from ..mathparse import LogB, Parsed, plain, tex, var_latex
from .base import Solution, defined, is_zero, set_roots

T = sp.Symbol("t", real=True)
N = sp.Symbol("n", integer=True)
PREFERRED = ["x", "y", "z", "t", "a", "b", "k", "m", "n"]


def pick_variable(symbols, only=None):
    if only:
        for q in symbols:
            if q.name == only:
                return q
    return sorted(symbols, key=lambda q: (PREFERRED.index(q.name) if q.name in PREFERRED else 99, q.name))[0]


@dataclass
class Family:
    """Бесконечная серия корней тригонометрического уравнения."""
    latex: str
    text: str
    samples: list


def solve_equation(lhs: Parsed, rhs: Parsed, only: str | None = None) -> Solution:
    s = Solution("equation", "Уравнение", question_latex=f"{lhs.latex} = {rhs.latex}")
    s.warnings = lhs.warnings + rhs.warnings
    expr = lhs.expr - rhs.expr
    s.isolated = (lhs.expr, rhs.expr)
    symbols = lhs.expr.free_symbols | rhs.expr.free_symbols
    if not symbols:
        ok = sp.simplify(expr) == 0
        s.topic_title = "Проверка равенства"
        s.step("Вычисляем обе части", "Сравниваем значения слева и справа.", f"{tex(sp.simplify(lhs.expr))} {'=' if ok else chr(92) + 'neq'} {tex(sp.simplify(rhs.expr))}")
        s.answer("Равенство верно" if ok else "Равенство неверно", s.steps[0]["formula"])
        s.verified, s.key = True, ("text", s.short_answer)
        return s
    x = pick_variable(symbols, only)
    if len(symbols) > 1:
        return _literal(s, lhs, rhs, expr, x)

    if sp.simplify(expr) == 0:
        s.step("Упрощаем", "После переноса всё взаимно уничтожается: равенство верно при любом допустимом значении.", "0 = 0")
        s.answer(f"{x.name} — любое число", rf"{var_latex(x.name)} \in \mathbb{{R}}")
        s.verified, s.key = True, ("text", "любое число")
        return s

    num, den = sp.fraction(sp.together(expr))
    if num.is_polynomial(x):
        roots = _rational(s, lhs, rhs, expr, sp.expand(num), sp.expand(den), x)
    else:
        roots = _transcendental(s, expr, x, 0)

    families = [r for r in roots if isinstance(r, Family)]
    if families:
        ok = all(is_zero(expr, x, v) and defined(lhs.node, x, v) and defined(rhs.node, x, v) for f in families for v in f.samples)
        if not ok:
            raise NotDeterministic("серия корней не прошла проверку")
        finite = [r for r in roots if not isinstance(r, Family)]
        name = var_latex(x.name)
        s.answer(
            "; ".join([f"{x.name} = {f.text}" for f in families] + [f"{x.name} = {plain(r)}" for r in finite]) + ", n ∈ ℤ",
            r" \\ ".join([f"{name} = {f.latex}" for f in families] + [f"{name} = {tex(r)}" for r in finite]) + r",\quad n \in \mathbb{Z}",
        )
        if len(families) + len(finite) > 1:
            s.answer_latex = r"\begin{gathered}" + s.answer_latex + r"\end{gathered}"
        s.key = ("families", families)
        s.verified = True
        return s

    uniq = []
    for r in roots:
        if not any(sp.simplify(r - q) == 0 for q in uniq):
            uniq.append(r)
    good = [r for r in uniq if is_zero(expr, x, r) and defined(lhs.node, x, r) and defined(rhs.node, x, r)]
    bad = [r for r in uniq if r not in good]
    good.sort(key=lambda r: float(r))
    name = var_latex(x.name)
    if bad:
        s.step("Отбрасываем посторонние корни", "Эти значения не подходят: при подстановке равенство неверно или выражение не определено.",
               r",\; ".join(rf"{name} \neq {tex(r)}" for r in bad))
    set_roots(s, x, good)
    if good and not good[0].has(sp.Float):
        shown = good[0]
        left = sp.simplify(lhs.expr.subs(x, shown))
        s.step("Проверка", f"Подставляем ${name} = {tex(shown)}$ в исходное уравнение: левая и правая части равны.",
               f"{tex(left)} = {tex(sp.simplify(rhs.expr.subs(x, shown)))}")
    s.verified = True
    return s


# ---------- рациональные ----------

def _rational(s, lhs, rhs, expr, num, den, x):
    name = var_latex(x.name)
    # общий знаменатель берём из исходных частей: при переносе одинаковые дроби могли сократиться
    full = sp.lcm(sp.fraction(sp.together(lhs.expr))[1], sp.fraction(sp.together(rhs.expr))[1])
    if full.has(x) and full.is_polynomial(x):
        den = full
    if den.has(x):
        s.topic, s.topic_title = "rational_equation", "Дробно-рациональное уравнение"
        zeros = [z for z in sp.roots(sp.Poly(den, x)) if z.is_real]
        if zeros:
            s.step("Область допустимых значений", "Знаменатель не должен обращаться в ноль.", r",\; ".join(rf"{name} \neq {tex(z)}" for z in zeros))
        s.step("Избавляемся от дробей", f"Переносим всё влево и умножаем на общий знаменатель ${tex(sp.factor(den))}$.", f"{tex(num)} = 0")
        return _polynomial(s, num, x)
    poly = sp.Poly(num, x)
    factors = [f.base if f.is_Pow else f for f in sp.Mul.make_args(lhs.expr) if f.has(x)]
    if rhs.expr == 0 and len(factors) > 1:
        s.topic, s.topic_title = "zero_product", "Произведение равно нулю"
        return _zero_product(s, factors, x)
    if poly.degree() < 1:
        s.topic, s.topic_title = "linear_equation", "Линейное уравнение"
    if poly.degree() == 1:
        return _linear(s, lhs, rhs, x)
    scale = "" if den == 1 else f" и умножаем обе части на ${tex(den)}$"
    if s.question_latex != f"{tex(num)} = 0":
        s.step("Приводим к стандартному виду", f"Переносим всё в левую часть{scale}, раскрываем скобки и приводим подобные.", f"{tex(num)} = 0")
    return _polynomial(s, num, x)


def _linear(s, lhs, rhs, x):
    s.topic, s.topic_title = "linear_equation", "Линейное уравнение"
    name = var_latex(x.name)
    l, r = sp.expand(lhs.expr), sp.expand(rhs.expr)
    dens = [c.q for e in (l, r) for c in sp.Poly(e, x).coeffs() if c.is_Rational]
    m = sp.ilcm(1, *dens) if dens else 1
    if m > 1:
        l, r = sp.expand(l * m), sp.expand(r * m)
        s.step("Избавляемся от дробей", f"Умножаем обе части на общий знаменатель ${m}$.", f"{tex(l)} = {tex(r)}")
    elif {tex(l), tex(r)} != {lhs.latex, rhs.latex} and (sp.srepr(l) != sp.srepr(lhs.expr) or sp.srepr(r) != sp.srepr(rhs.expr) or "(" in lhs.latex + rhs.latex):
        s.step("Упрощаем обе части", "Раскрываем скобки и приводим подобные слагаемые.", f"{tex(l)} = {tex(r)}")
    a1, b1 = l.coeff(x, 1), l.coeff(x, 0)
    a2, b2 = r.coeff(x, 1), r.coeff(x, 0)
    if a1 == 0:  # неизвестное только справа — удобнее поменять части местами
        a1, b1, a2, b2 = a2, b2, a1, b1
        s.step("Меняем части местами", "Записываем неизвестное слева.", f"{tex(a1 * x + b1)} = {tex(a2 * x + b2)}")
    if a2 != 0 or b1 != 0:
        def terms(*items):
            out = ""
            for v in items:
                if v == 0:
                    continue
                t = tex(v)
                out += t if not out else (f" - {t[1:].strip()}" if t.startswith("-") else f" + {t}")
            return out or "0"
        moved = f"{terms(a1 * x, -a2 * x)} = {terms(b2, -b1)}"
        s.step("Собираем неизвестные слева, числа справа", "При переносе через знак равенства слагаемое меняет знак.", moved)
        s.step("Приводим подобные", "Выполняем вычисления в каждой части.", f"{tex((a1 - a2) * x)} = {tex(b2 - b1)}")
    a, b = a1 - a2, b2 - b1
    root = sp.nsimplify(b / a)
    if a != 1:
        s.step(f"Делим на {plain(a)}", f"Делим обе части на коэффициент при ${name}$.", f"{name} = {tex(b)} : {tex(a) if a > 0 else '(' + tex(a) + ')'} = {tex(root)}"
               if a.is_Rational and b.is_Rational else f"{name} = {tex(root)}")
    return [root]


def _zero_product(s, factors, x):
    s.step("Произведение равно нулю", "Произведение равно нулю, когда хотя бы один из множителей равен нулю.",
           r" \;\text{;}\; ".join(f"{tex(f)} = 0" for f in factors))
    roots = []
    for f in factors:
        roots += _polynomial(s, f, x)
    return roots


def _polynomial(s, num, x):
    poly = sp.Poly(num, x)
    content, prim = poly.primitive() if poly.domain.is_ZZ or poly.domain.is_QQ else (1, poly)
    if poly.LC().is_negative:
        prim = -prim
    if prim != poly:
        s.step("Упрощаем коэффициенты", "Делим обе части на общий множитель коэффициентов.", f"{tex(prim.as_expr())} = 0")
    deg = prim.degree()
    name = var_latex(x.name)
    if deg == 0:
        s.step("Решений нет", "Получилось неверное равенство.", f"{tex(prim.as_expr())} \\neq 0")
        return []
    if deg == 1:
        a, b = prim.all_coeffs()
        s.step("Решаем линейное уравнение", "Переносим число вправо и делим на коэффициент.", f"{name} = {tex(-b / a)}")
        return [-b / a]
    if deg == 2:
        return _quadratic(s, prim, x)
    e = prim.as_expr()
    coeffs = prim.all_coeffs()
    if deg == 4 and coeffs[2] != 0 and coeffs[1] == coeffs[3] == 0 and coeffs[4] != 0:
        s.topic, s.topic_title = "biquadratic_equation", "Биквадратное уравнение"
        s.step("Замена переменной", f"Пусть $t = {name}^2$, причём $t \\geq 0$.", f"{tex(coeffs[0] * T**2 + coeffs[2] * T + coeffs[4])} = 0")
        ts = _quadratic(s, sp.Poly([coeffs[0], coeffs[2], coeffs[4]], T), T, inner=True)
        roots = []
        for t in ts:
            if t.is_negative:
                s.step("Обратная замена", "Квадрат числа не бывает отрицательным — корней нет.", rf"{name}^2 = {tex(t)}")
            else:
                r = sp.sqrt(t)
                s.step("Обратная замена", "Извлекаем корень с двумя знаками.", rf"{name}^2 = {tex(t)} \;\Rightarrow\; {name} = " + (rf"\pm {tex(r)}" if r != 0 else "0"))
                roots += [r, -r] if r != 0 else [r]
        return roots
    s.topic, s.topic_title = "polynomial_equation", f"Уравнение {deg}-й степени"
    factors = [f for f, _ in sp.factor_list(e)[1]]
    if coeffs[-1] != 0 and not any(coeffs[1:-1]):
        c = -coeffs[-1] / coeffs[0]
        if deg % 2 == 0 and c < 0:
            s.step("Анализируем", "Чётная степень не может равняться отрицательному числу.", f"{name}^{{{deg}}} = {tex(c)}")
            return []
        r = sp.real_root(c, deg)
        s.step("Извлекаем корень", "Выражаем степень и извлекаем корень.", rf"{name}^{{{deg}}} = {tex(c)} \;\Rightarrow\; {name} = {'' if deg % 2 else chr(92) + 'pm '}{tex(r)}")
        return [r] if deg % 2 else [r, -r]
    if len(factors) > 1 or factors[0] != e:
        s.step("Раскладываем на множители", "Произведение равно нулю, когда хотя бы один множитель равен нулю.", f"{tex(sp.factor(e))} = 0")
        roots = []
        for f in factors:
            fp = sp.Poly(f, x)
            if fp.degree() == 1:
                r = -fp.all_coeffs()[1] / fp.all_coeffs()[0]
                s.step("Приравниваем множитель к нулю", "Решаем простое уравнение.", rf"{tex(f)} = 0 \;\Rightarrow\; {name} = {tex(r)}")
                roots.append(r)
            elif fp.degree() == 2:
                roots += _quadratic(s, fp, x, inner=True)
            else:
                roots += _numeric_poly(s, fp, x)
        return roots
    return _numeric_poly(s, prim, x)


def _numeric_poly(s, poly, x):
    rs = [sp.Float(str(sp.N(r, 12))) for r in sp.real_roots(poly)]
    if not rs:
        s.step("Действительных корней нет", "Многочлен не пересекает ось абсцисс.", f"{tex(poly.as_expr())} \\neq 0")
        return []
    s.step("Численное решение", "Рациональных корней нет, поэтому находим корни приближённо.", r",\; ".join(rf"{var_latex(x.name)} \approx {tex(sp.N(r, 6))}" for r in rs))
    s.warnings.append("Корни найдены приближённо.")
    return [r for r in sp.real_roots(poly)] if poly.degree() <= 2 else [sp.N(r, 30) for r in sp.real_roots(poly)]


def _quadratic(s, poly, x, inner=False):
    if not inner and s.topic == "equation":
        s.topic, s.topic_title = "quadratic_equation", "Квадратное уравнение"
    a, b, c = poly.all_coeffs()
    name = var_latex(x.name)
    if b == 0:
        q = sp.nsimplify(-c / a)
        s.step("Выражаем квадрат", "Переносим число и делим на коэффициент.", f"{name}^2 = {tex(q)}")
        if q.is_negative:
            s.step("Делаем вывод", "Квадрат действительного числа не бывает отрицательным.", rf"{name}^2 \geq 0")
            return []
        r = sp.sqrt(q)
        s.step("Извлекаем корень", "Учитываем оба знака.", f"{name} = " + (rf"\pm {tex(r)}" if r != 0 else "0"))
        return [r, -r] if r != 0 else [r]
    if c == 0:
        s.step("Выносим общий множитель", "Произведение равно нулю, когда один из множителей равен нулю.", f"{tex(sp.factor(poly.as_expr()))} = 0")
        return [sp.Integer(0), sp.nsimplify(-b / a)]
    D = sp.simplify(b * b - 4 * a * c)
    s.step("Коэффициенты", "Сравниваем с общим видом $ax^2 + bx + c = 0$.", f"a = {tex(a)},\\; b = {tex(b)},\\; c = {tex(c)}")
    pb = f"({tex(b)})" if b < 0 else tex(b)
    pc = f"({tex(c)})" if c < 0 else tex(c)
    pa = f"({tex(a)})" if a < 0 else tex(a)
    s.step("Дискриминант", "Знак дискриминанта показывает число корней.", rf"D = b^2 - 4ac = {pb}^2 - 4 \cdot {pa} \cdot {pc} = {tex(D)}")
    if D.is_negative:
        s.step("Делаем вывод", "Дискриминант отрицательный, поэтому действительных корней нет.", "D < 0")
        return []
    if D == 0:
        r = sp.nsimplify(-b / (2 * a))
        s.step("Единственный корень", "При $D = 0$ корень один.", rf"{name} = \frac{{-b}}{{2a}} = {tex(r)}")
        return [r]
    r1, r2 = [sp.simplify((-b - k * sp.sqrt(D)) / (2 * a)) for k in (1, -1)]
    root = tex(sp.sqrt(D))
    s.step("Формула корней", "Подставляем найденные значения.", rf"{name}_{{1,2}} = \frac{{-b \pm \sqrt{{D}}}}{{2a}} = \frac{{{tex(-b)} \pm {root}}}{{{tex(2 * a)}}}")
    s.step("Вычисляем корни", "Берём знак минус и знак плюс.", rf"{name}_1 = {tex(r1)},\quad {name}_2 = {tex(r2)}")
    return [r1, r2]


# ---------- нерациональные ----------

KERNELS = (LogB, sp.sin, sp.cos, sp.tan, sp.cot, sp.log, sp.exp, sp.Abs, sp.asin, sp.acos, sp.atan)


def _transcendental(s, expr, x, depth):
    if depth > 2:
        raise NotDeterministic("слишком глубокая вложенность")
    name = var_latex(x.name)
    _name_topic(s, expr, x)

    if any(l.has(x) for l in expr.atoms(sp.log)):
        expr = _unify_logs(s, expr, x)
    if expr.has(sp.sin, sp.cos, sp.tan, sp.cot):
        expr = _unify_trig(s, expr, x)

    expr = _unify_exponents(s, expr, x)
    direct = _single_kernel(expr, x)
    if direct and sp.Poly(direct[1], T).degree() <= 2:
        return _by_kernel(s, *direct, x, depth)
    factored = sp.factor(expr)
    parts = [f for f in sp.Mul.make_args(sp.fraction(sp.together(factored))[0]) if f.has(x)]
    parts = [f.base if f.is_Pow and f.exp.is_Integer and f.exp > 0 else f for f in parts]
    if len(parts) > 1:
        s.step("Раскладываем на множители", "Произведение равно нулю, когда хотя бы один множитель равен нулю.", f"{tex(factored)} = 0")
        roots = []
        for f in parts:
            if f.is_polynomial(x):
                roots += _polynomial(s, f, x)
            elif not (f.func == sp.exp or (f.is_Pow and not f.base.has(x))):  # степень числа не обращается в ноль
                roots += _transcendental(s, f, x, depth + 1)
        return roots

    kernels = _kernels(expr, x)
    if len(kernels) == 1:
        k = kernels[0]
        replaced = expr.subs(k, T)
        num = sp.expand(sp.fraction(sp.together(replaced))[0])
        if not num.has(x) and num.is_polynomial(T):
            return _by_kernel(s, k, num, x, depth)
        if k.is_Pow and k.exp == sp.Rational(1, 2):
            return _radical(s, k, num, x)
        if isinstance(k, sp.Abs):
            return _modulus(s, k, replaced, x)
    # общий случай: точное множество решений SymPy, если оно конечно
    sol = sp.solveset(expr, x, sp.S.Reals)
    if isinstance(sol, sp.FiniteSet):
        roots = list(sol)
        s.step("Решаем уравнение", "Приводим уравнение к простейшему виду и находим корни.", r",\; ".join(f"{name} = {tex(r)}" for r in roots))
        return roots
    if sol is sp.S.EmptySet:
        s.step("Анализируем", "Ни одно действительное число не удовлетворяет уравнению.", r"\varnothing")
        return []
    raise NotDeterministic("нет подходящего метода")


def _single_kernel(expr, x):
    """(ядро, многочлен от t), если уравнение — многочлен от одной функции."""
    kernels = _kernels(expr, x)
    if len(kernels) != 1:
        return None
    num = sp.expand(sp.fraction(sp.together(expr.subs(kernels[0], T)))[0])
    return (kernels[0], num) if num.is_polynomial(T) and not num.has(x) and num.has(T) else None


def _unify_logs(s, expr, x):
    """Все логарифмы — к одному основанию, затем в один логарифм, если это сумма."""
    dens = {l.args[0] for l in expr.atoms(sp.log) if not l.has(x) and sp.sympify(l.args[0]).is_Integer
            and any(p.is_Pow and p.exp == -1 and p.base == l for p in expr.atoms(sp.Pow))}
    base = min(dens) if dens else sp.E
    new = expr.replace(lambda e: isinstance(e, sp.log) and e.has(x), lambda e: LogB(e.args[0], base) * sp.log(base))
    ratios = {sp.log(b): sp.nsimplify(sp.log(b) / sp.log(base), rational=False) for b in dens if b != base}
    for lg, r in ratios.items():
        rational = sp.simplify(r).is_Rational or sp.nsimplify(sp.N(r, 20), rational=True, tolerance=1e-15).q < 20
        if rational:
            new = new.subs(lg, sp.nsimplify(sp.N(r, 20), rational=True, tolerance=1e-15) * sp.log(base))
    new = sp.expand(sp.simplify(new))
    logs = [l for l in new.atoms(LogB) if l.has(x)]
    if len(logs) > 1:
        syms = {l: sp.Dummy() for l in logs}
        e = new.subs(syms)
        if e.is_polynomial(*syms.values()) and sp.Poly(e, *syms.values()).total_degree() == 1:
            coef = {l: e.coeff(d) for l, d in syms.items()}
            rest = e.subs({d: 0 for d in syms.values()})
            if all(c.is_Integer for c in coef.values()) and not rest.has(x):
                arg = sp.Mul(*[l.args[0] ** c for l, c in coef.items()])
                new = LogB(arg, base) + rest
                s.step("Объединяем логарифмы", "Сумма логарифмов равна логарифму произведения, разность — логарифму частного. Все выражения под логарифмами должны быть положительны.",
                       f"{tex(LogB(arg, base))} = {tex(sp.simplify(-rest))}")
    return new


def _name_topic(s, expr, x):
    if s.topic != "equation":
        return
    for fs, key, title in (
        ((sp.sin, sp.cos, sp.tan, sp.cot), "trig_equation", "Тригонометрическое уравнение"),
        ((sp.log,), "log_equation", "Логарифмическое уравнение"),
        ((sp.Abs,), "abs_equation", "Уравнение с модулем"),
        ((sp.exp,), "exp_equation", "Показательное уравнение"),
    ):
        if expr.has(*fs):
            s.topic, s.topic_title = key, title
            return
    if any(p.exp.has(x) for p in expr.atoms(sp.Pow)):
        s.topic, s.topic_title = "exp_equation", "Показательное уравнение"
    else:
        s.topic, s.topic_title = "radical_equation", "Иррациональное уравнение"


def _kernels(expr, x):
    """Минимальный набор неполиномиальных подвыражений, содержащих x."""
    out = []

    def walk(e):
        if not e.has(x) or e == x:
            return
        if isinstance(e, KERNELS) or (e.is_Pow and (e.exp.has(x) or not e.exp.is_Integer)):
            if e not in out:
                out.append(e)
            return
        for a in e.args:
            walk(a)

    walk(expr)
    return out


def _unify_trig(s, expr, x):
    args = {f.args[0] for f in expr.atoms(sp.sin, sp.cos, sp.tan, sp.cot) if f.has(x)}
    if len(args) == 2:
        a, b = sorted(args, key=sp.count_ops)
        big, small = (a, b) if sp.simplify(a - 2 * b) == 0 else (b, a)
        if sp.simplify(big - 2 * small) == 0:
            cosine = 1 - 2 * sp.sin(small) ** 2 if not expr.has(sp.cos(small)) else 2 * sp.cos(small) ** 2 - 1
            new = sp.expand(expr.subs({sp.sin(big): 2 * sp.sin(small) * sp.cos(small), sp.cos(big): cosine}))
            s.step("Формулы двойного угла", "Приводим все функции к одному аргументу.", f"{tex(new)} = 0")
            expr = new
            args = {small}
    if len(args) != 1:
        return expr
    u = args.pop()
    sn, cs = sp.sin(u), sp.cos(u)
    if expr.has(sn) and expr.has(cs):
        S, C = sp.symbols("S C")
        e = sp.expand(expr.subs({sn: S, cs: C}))
        if e.is_polynomial(S, C):
            p = sp.Poly(e, S, C)
            if all(m[1] % 2 == 0 for m in p.monoms()):
                new = sp.expand(e.subs(C**2, 1 - S**2).subs(C**4, (1 - S**2) ** 2)).subs(S, sn)
            elif all(m[0] % 2 == 0 for m in p.monoms()):
                new = sp.expand(e.subs(S**2, 1 - C**2).subs(S**4, (1 - C**2) ** 2)).subs(C, cs)
            elif sorted(p.monoms()) == [(0, 1), (1, 0)]:
                k = -p.coeff_monomial(C) / p.coeff_monomial(S)
                s.step("Делим на косинус", r"Если $\cos = 0$, то и $\sin = 0$, что невозможно одновременно, поэтому делить можно.", f"{tex(sp.tan(u))} = {tex(k)}")
                return sp.tan(u) - k
            else:
                return expr
            new = new.subs({S: sn, C: cs})
            s.step("Основное тождество", r"Используем $\sin^2 \alpha + \cos^2 \alpha = 1$, чтобы осталась одна функция.", f"{tex(new)} = 0")
            return new
    return expr


def _unify_exponents(s, expr, x):
    """4^x − 3·2^x + 2 → (2^x)² − 3·2^x + 2; 2^(x+1) → 2·2^x."""
    pows = [p for p in expr.atoms(sp.Pow, sp.exp) if p.exp.has(x)]
    if not pows:
        return expr
    bases = {}
    for p in pows:
        b, e = p.base, p.exp
        if b.is_Rational and b.q == 1 and b > 1:
            root = sp.perfect_power(b)
            bases[p] = (sp.Integer(root[0]), e * root[1]) if root else (b, e)
        elif b.is_Rational and b.p == 1:
            root = sp.perfect_power(b.q)
            bases[p] = (sp.Integer(root[0]), -e * root[1]) if root else (sp.Integer(b.q), -e)
        else:
            bases[p] = (b, e)
    if len({b for b, _ in bases.values()}) != 1:
        return expr
    base = next(iter(bases.values()))[0]
    exps = [sp.expand(e) for _, e in bases.values()]
    if any(sp.degree(e, x) != 1 if e.is_polynomial(x) else True for e in exps):
        return expr
    ks = [e.coeff(x, 1) for e in exps]
    g = ks[0]
    for k in ks[1:]:
        g = sp.gcd(g, k)
    if all(k.is_negative for k in ks):
        g = -abs(g)
    else:
        g = abs(g)
    kern = sp.Pow(base, g * x)
    U = sp.Symbol("U", positive=True)
    new = expr.subs({p: base ** (e.coeff(x, 0)) * U ** (e.coeff(x, 1) / g) for p, e in zip(bases, exps)}, simultaneous=True)
    new = sp.expand(new).subs(U, kern)
    if len(pows) > 1:
        s.step("Приводим к одному основанию", f"Выражаем все степени через ${tex(kern)}$.", f"{tex(new)} = 0")
    return new


def _by_kernel(s, k, num, x, depth):
    name = var_latex(x.name)
    poly = sp.Poly(num, T)
    if poly.degree() == 1:
        a, b = poly.all_coeffs()
        ts = [sp.simplify(-b / a)]
        line = f"{tex(k)} = {tex(ts[0])}"
        same = s.isolated[0] == k and s.isolated[1] == ts[0]
        logs = isinstance(k, LogB) and s.isolated[0].func == sp.log or s.isolated[0].is_Mul and isinstance(k, LogB) and len(s.isolated[0].args) == 2 and s.isolated[1] == ts[0]
        if line != s.question_latex and not same and not logs and not (s.steps and s.steps[-1]["formula"] == line):
            s.step("Выражаем функцию", "Оставляем слева только выражение с неизвестным.", line)
    else:
        s.step("Замена переменной", f"Обозначим $t = {tex(k)}$.", f"{tex(num)} = 0")
        ts = _polynomial(s, num, T)
        s.step("Обратная замена", "Возвращаемся к исходной переменной.", r",\quad ".join(f"{tex(k)} = {tex(t)}" for t in ts) or r"\varnothing")
    roots = []
    for t in ts:
        roots += _invert(s, k, t, x, depth)
    return roots


def _invert(s, k, t, x, depth):
    name = var_latex(x.name)
    if isinstance(k, (sp.sin, sp.cos, sp.tan, sp.cot)):
        return _trig_family(s, k, t, x)
    u = k.args[0] if not k.is_Pow or k.func == sp.exp else None

    def inner(value, title, why):
        s.step(title, why, f"{tex(target)} = {tex(value)}")
        eq = target - value
        if target == x:
            return [value]
        num, den = sp.fraction(sp.together(eq))
        if num.is_polynomial(x):
            return _polynomial(s, sp.expand(num), x)
        return _transcendental(s, eq, x, depth + 1)

    if isinstance(k, LogB):
        target = u
        return inner(sp.simplify(k.args[1] ** t), "По определению логарифма", "Аргумент логарифма равен основанию в степени значения логарифма.")
    if k.is_Pow or isinstance(k, sp.exp):
        base, e = k.as_base_exp()
        if e.has(x) and not base.has(x):
            if not t.is_positive:
                s.step("Анализируем", "Степень положительного числа всегда больше нуля — решений нет.", f"{tex(k)} = {tex(t)}")
                return []
            target = e
            val = sp.simplify(sp.log(t) / sp.log(base))
            if val.has(sp.log) and base != sp.E:
                val = LogB(t, base)
            return inner(val, "Сравниваем показатели", "Логарифмируем обе части: показатель равен логарифму правой части.")
        if not base.has(x) or not e.is_Rational:
            raise NotDeterministic("степень")
        if e.q % 2 == 0 and t.is_negative:
            s.step("Анализируем", "Корень чётной степени неотрицателен — решений нет.", f"{tex(k)} = {tex(t)}")
            return []
        target = base
        return inner(sp.simplify(t ** (1 / e)), "Возводим в степень", "Возводим обе части в степень, чтобы убрать корень.")
    if isinstance(k, sp.Abs):
        if t.is_negative:
            s.step("Анализируем", "Модуль неотрицателен — решений нет.", f"{tex(k)} = {tex(t)}")
            return []
        target = u
        if t == 0:
            return inner(t, "Раскрываем модуль", "Модуль равен нулю, только когда выражение под ним равно нулю.")
        return inner(t, "Первый случай", "Выражение под модулем равно правой части.") + inner(-t, "Второй случай", "Выражение под модулем равно правой части с противоположным знаком.")
    if isinstance(k, (sp.asin, sp.acos, sp.atan)):
        target = u
        return inner({sp.asin: sp.sin, sp.acos: sp.cos, sp.atan: sp.tan}[k.func](t), "Применяем обратную функцию", "По определению аркфункции.")
    raise NotDeterministic("неизвестная функция")


def _radical(s, k, num, x):
    """√u = v(x): уединяем корень, возводим в квадрат, проверяем корни подстановкой."""
    p = sp.Poly(num, T)
    if p.degree() != 1:
        raise NotDeterministic("несколько степеней корня")
    v = sp.simplify(-p.coeff_monomial(1) / p.coeff_monomial(T))
    u = k.base
    line = f"{tex(k)} = {tex(v)}"
    if line != s.question_latex:
        s.step("Уединяем корень", "Оставляем корень в одной части.", line)
    s.step("Возводим в квадрат", "После возведения могут появиться посторонние корни, поэтому нужна проверка.", f"{tex(u)} = {tex(sp.expand(v**2))}")
    eq = sp.expand(sp.fraction(sp.together(v**2 - u))[0])
    s.step("Приводим к стандартному виду", "Переносим всё в одну часть.", f"{tex(eq)} = 0")
    return _polynomial(s, eq, x)


def _modulus(s, k, replaced, x):
    u = k.args[0]
    roots = []
    for sign, title in ((1, "Случай 1: выражение под модулем неотрицательно"), (-1, "Случай 2: выражение под модулем отрицательно")):
        eq = sp.expand(sp.fraction(sp.together(replaced.subs(T, sign * u)))[0])
        s.step(title, f"При ${tex(u)} {chr(92) + 'geq' if sign > 0 else '<'} 0$ раскрываем модуль со знаком «{'плюс' if sign > 0 else 'минус'}».", f"{tex(eq)} = 0")
        if eq.is_polynomial(x) and eq.has(x):
            for r in _polynomial(s, eq, x):
                val = u.subs(x, r)
                if (sign > 0 and val >= 0) or (sign < 0 and val < 0):
                    roots.append(r)
                else:
                    s.step("Проверяем условие", "Корень не удовлетворяет условию этого случая.", rf"{var_latex(x.name)} \neq {tex(r)}")
    return roots


def _trig_family(s, k, a, x):
    u = k.args[0]
    name = var_latex(x.name)
    up = sp.Poly(u, x) if u.is_polynomial(x) else None
    if up is None or up.degree() != 1:
        raise NotDeterministic("сложный аргумент")
    kx, c = up.all_coeffs()
    f = k.func
    if f in (sp.sin, sp.cos) and not (-1 <= sp.N(a) <= 1):
        s.step("Анализируем", "Синус и косинус принимают значения только от $-1$ до $1$ — решений нет.", f"{tex(k)} = {tex(a)}")
        return []
    ut = tex(u)

    def fam(base, period, pm=False, alt=False):
        """u = base + period·n → x"""
        shift, step = sp.nsimplify(-c / kx), sp.nsimplify(period / abs(kx))
        b = sp.simplify(base / kx)
        ns = tex(step * N)
        sh, sht = ("", "") if shift == 0 else ((" - " if shift.could_extract_minus_sign() else " + ") + tex(abs(shift)), (" − " if shift.could_extract_minus_sign() else " + ") + plain(abs(shift)))
        if pm:
            b = abs(b)
            return Family(rf"\pm {tex(b)}{sh} + {ns}", f"±{plain(b)}{sht} + {plain(step * N)}", [sg * b + shift + step * j for sg in (1, -1) for j in (-1, 0, 1, 2)])
        if alt:
            return Family(rf"(-1)^n \cdot {tex(b) if not b.could_extract_minus_sign() else '(' + tex(b) + ')'}{sh} + {ns}",
                          f"(−1)ⁿ·{plain(b) if not b.could_extract_minus_sign() else '(' + plain(b) + ')'}{sht} + {plain(step * N)}",
                          [(-1) ** j * b + shift + step * j for j in (-2, -1, 0, 1, 2)])
        total = sp.simplify(b + shift)
        if total == 0:
            return Family(ns, plain(step * N), [step * j for j in (-1, 0, 1, 2)])
        return Family(f"{tex(total)} + {ns}", f"{plain(total)} + {plain(step * N)}", [total + step * j for j in (-1, 0, 1, 2)])

    if f == sp.sin:
        if a == 0:
            general, res = r"\pi n", fam(sp.Integer(0), sp.pi)
        elif abs(a) == 1:
            general, res = rf"{tex(a * sp.pi / 2)} + 2\pi n", fam(a * sp.pi / 2, 2 * sp.pi)
        else:
            general, res = rf"(-1)^n \arcsin\left({tex(a)}\right) + \pi n", fam(sp.asin(a), sp.pi, alt=True)
    elif f == sp.cos:
        if a == 0:
            general, res = r"\frac{\pi}{2} + \pi n", fam(sp.pi / 2, sp.pi)
        elif a == 1:
            general, res = r"2\pi n", fam(sp.Integer(0), 2 * sp.pi)
        elif a == -1:
            general, res = r"\pi + 2\pi n", fam(sp.pi, 2 * sp.pi)
        else:
            general, res = rf"\pm \arccos\left({tex(a)}\right) + 2\pi n", fam(sp.acos(a), 2 * sp.pi, pm=True)
    else:
        inv = sp.atan(a) if f == sp.tan else sp.acot(a) if a != 0 else sp.pi / 2
        nm = "arctg" if f == sp.tan else "arcctg"
        general, res = rf"\operatorname{{{nm}}}\left({tex(a)}\right) + \pi n", fam(inv, sp.pi)
    s.step("Общая формула решений", r"Функция периодична, поэтому записываем все решения сразу; $n \in \mathbb{Z}$.", f"{ut} = {general}")
    s.step(f"Находим {x.name}", "Подставляем табличное значение и выражаем неизвестное.", f"{name} = {res.latex}")
    return [res]


# ---------- с параметрами ----------

def _literal(s, lhs, rhs, expr, x):
    s.topic, s.topic_title = "literal_equation", f"Выражаем {x.name}"
    name = var_latex(x.name)
    num, den = sp.fraction(sp.together(expr))
    if not num.is_polynomial(x):
        raise NotDeterministic("параметрическое уравнение")
    p = sp.Poly(sp.expand(num), x)
    if p.degree() not in (1, 2):
        raise NotDeterministic("параметрическое уравнение")
    s.warnings.append(f"В уравнении несколько букв — выражаем {x.name} через остальные.")
    if p.degree() == 1:
        a, b = p.all_coeffs()
        s.step(f"Группируем слагаемые с {x.name}", "Переносим всё, что не содержит искомую букву, вправо.", f"{tex(a * x)} = {tex(-b)}")
        r = sp.simplify(-b / a)
        cond = f" (при ${tex(a)} \\neq 0$)" if a.free_symbols else ""
        s.step("Делим на коэффициент", f"Делим обе части{cond}.", f"{name} = {tex(r)}")
        roots = [r]
    else:
        roots = [sp.simplify(r) for r in sp.solve(num, x)]
        a, b, c = p.all_coeffs()
        s.step("Дискриминант", f"Решаем как квадратное относительно ${name}$.", f"D = {tex(sp.simplify(b * b - 4 * a * c))}")
        s.step("Корни", "Применяем формулу корней.", r",\quad ".join(f"{name} = {tex(r)}" for r in roots))
    s.answer("; ".join(f"{x.name} = {plain(r)}" for r in roots), r",\quad ".join(f"{name} = {tex(r)}" for r in roots))
    s.key = ("expr", roots[0]) if len(roots) == 1 else ("roots", roots)
    s.verified = all(sp.simplify(num.subs(x, r)) == 0 for r in roots)
    return s
