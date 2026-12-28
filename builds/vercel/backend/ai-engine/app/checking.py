"""Проверка ответа ученика и подсказки, не раскрывающие решение."""
from __future__ import annotations

import re

import sympy as sp

from .errors import NotDeterministic, ParseError
from .interpret import _relation, solve_text
from .mathparse import normalize, parse, tex

HINTS = {
    "linear_equation": ("Соберите всё с неизвестным в одной части, а числа — в другой.", r"ax + b = c \;\Rightarrow\; x = \frac{c - b}{a}", "Что произойдёт со знаком слагаемого при переносе через «=»?"),
    "quadratic_equation": ("Приведите уравнение к виду «всё равно нулю» и найдите дискриминант.", r"D = b^2 - 4ac,\quad x = \frac{-b \pm \sqrt{D}}{2a}", "Чему равны a, b и c в вашем уравнении? Не потеряйте знаки."),
    "biquadratic_equation": ("Замените квадрат неизвестного новой буквой.", r"t = x^2,\quad t \geq 0", "Каким станет уравнение после замены?"),
    "zero_product": ("Произведение равно нулю, когда хотя бы один множитель равен нулю.", r"A \cdot B = 0 \;\Rightarrow\; A = 0 \text{ или } B = 0", "Какие уравнения получатся из каждого множителя?"),
    "polynomial_equation": ("Попробуйте вынести общий множитель или угадать целый корень среди делителей свободного члена.", r"P(a) = 0 \;\Rightarrow\; P(x) = (x-a)Q(x)", "Какие делители есть у свободного члена?"),
    "rational_equation": ("Сначала выпишите, при каких значениях знаменатель равен нулю, потом умножьте на общий знаменатель.", r"\frac{A}{B} = 0 \;\Rightarrow\; A = 0,\; B \neq 0", "Какие значения придётся исключить?"),
    "radical_equation": ("Оставьте корень один в части уравнения и возведите обе части в квадрат. Затем проверьте корни.", r"\sqrt{A} = B \;\Rightarrow\; A = B^2,\; B \geq 0", "Почему после возведения в квадрат нужна проверка?"),
    "abs_equation": ("Рассмотрите два случая: выражение под модулем неотрицательно и отрицательно.", r"|A| = c \;\Rightarrow\; A = c \text{ или } A = -c", "Может ли модуль равняться отрицательному числу?"),
    "exp_equation": ("Приведите степени к одному основанию.", r"a^{u} = a^{v} \;\Rightarrow\; u = v", "Можно ли записать обе части как степени одного числа?"),
    "log_equation": ("Используйте определение логарифма и помните про область допустимых значений.", r"\log_a x = c \;\Rightarrow\; x = a^c,\; x > 0", "Каким должно быть выражение под логарифмом?"),
    "trig_equation": ("Приведите уравнение к виду «функция равна числу» и вспомните общую формулу корней.", r"\sin x = a \;\Rightarrow\; x = (-1)^n \arcsin a + \pi n", "Какой период у этой функции?"),
    "literal_equation": ("Считайте все остальные буквы обычными числами.", r"ax = b \;\Rightarrow\; x = \frac{b}{a}", "Какие слагаемые содержат искомую букву?"),
    "system": ("Выразите одно неизвестное из более простого уравнения и подставьте в другое.", r"y = f(x) \;\Rightarrow\; g(x, f(x)) = 0", "В каком уравнении коэффициент при неизвестном равен единице?"),
    "inequality": ("Решайте как уравнение, но следите за знаком при делении на отрицательное число.", r"-ax < b \;\Rightarrow\; x > -\frac{b}{a}", "Не нужно ли развернуть знак неравенства?"),
    "inequality_system": ("Решите каждое неравенство отдельно и найдите общую часть на числовой прямой.", r"x \in A \cap B", "Где промежутки пересекаются?"),
    "quadratic_inequality": ("Найдите корни и определите знаки на промежутках.", r"a(x - x_1)(x - x_2) \gtrless 0", "Входят ли граничные точки в ответ?"),
    "polynomial_inequality": ("Разложите на множители и примените метод интервалов.", r"(x - x_1)(x - x_2) \cdots \gtrless 0", "Как меняется знак при переходе через корень?"),
    "rational_inequality": ("Перенесите всё влево и примените метод интервалов. На знаменатель умножать нельзя.", r"\frac{A(x)}{B(x)} \gtrless 0", "Какие точки всегда выколоты?"),
    "derivative": ("Определите внешнюю структуру: сумма, произведение, частное или сложная функция.", r"(uv)' = u'v + uv',\quad (f(g))' = f'(g) \cdot g'", "Какое правило применить первым?"),
    "integral": ("Разбейте интеграл на табличные. Если не выходит, попробуйте замену переменной.", r"\int x^n dx = \frac{x^{n+1}}{n+1} + C", "Производная какой функции даёт подынтегральное выражение?"),
    "limit": ("Сначала подставьте предельное значение и посмотрите, какая получилась неопределённость.", r"\lim_{x \to 0} \frac{\sin x}{x} = 1", "Можно ли сократить множитель, дающий ноль?"),
    "arithmetic": ("Соблюдайте порядок действий: скобки, степени, умножение и деление, сложение и вычитание.", r"a + b \cdot c = a + (b \cdot c)", "Какое действие выполняется первым?"),
    "simplify": ("Раскройте скобки и приведите подобные слагаемые или сократите дробь.", r"(a \pm b)^2 = a^2 \pm 2ab + b^2", "Есть ли одинаковые множители?"),
    "factor": ("Ищите общий множитель, затем формулы сокращённого умножения.", r"a^2 - b^2 = (a - b)(a + b)", "Похоже ли выражение на разность квадратов?"),
    "expand": ("Умножьте каждое слагаемое первой скобки на каждое слагаемое второй.", r"(a + b)(c + d) = ac + ad + bc + bd", "Сколько слагаемых получится до приведения подобных?"),
    "evaluate": ("Сначала упростите выражение, потом подставляйте число.", "", "Не забыли ли вы взять отрицательное число в скобки?"),
    "chem_balance": ("Начните с элемента, который встречается реже всего; кислород и водород оставьте на конец.", r"\sum \text{атомов слева} = \sum \text{атомов справа}", "Какой элемент сейчас не уравнен?"),
    "molar_mass": ("Сложите атомные массы всех атомов с учётом индексов.", r"M = \sum n_i \cdot A_i", "Сколько атомов каждого элемента в формуле?"),
    "formula": ("Выпишите, что дано и что нужно найти, переведите единицы и подберите формулу, связывающую эти величины.", "", "Все ли величины в одной системе единиц?"),
}


def hint(text: str) -> dict:
    s = solve_text(text)
    idea, formula, question = HINTS.get(s.topic, HINTS["arithmetic"])
    if s.topic == "formula":
        formula = next((q["formula"] for q in s.steps if q["title"] == "Выбираем формулу"), "")
    return {"topic_title": s.topic_title, "subject": s.subject, "idea": idea, "formula": formula, "question": question, "question_latex": s.question_latex}


def _values(answer: str) -> list:
    t = re.sub(r"(?i)\b(ответ|или|и)\b|[a-zхy]\s*_?[₁₂₃₄1-4]?\s*(?:=|≈)", ";", answer)
    t = re.sub(r",\s+", ";", t)
    out = []
    for q in t.split(";"):
        q = q.strip(" .()")
        if not q:
            continue
        if q.startswith("±"):
            v = parse(q[1:]).expr
            out += [v, -v]
        else:
            out.append(parse(q).expr)
    return out


def _same(a, b) -> bool:
    try:
        d = sp.simplify(a - b)
        if d == 0:
            return True
        if d.is_number:
            tol = 5e-3 * max(1.0, abs(float(a))) if not sp.sympify(b).is_Integer else 1e-9
            return abs(complex(sp.N(d))) < tol
    except (TypeError, ValueError):
        pass
    return False


def check(text: str, answer: str) -> dict:
    s = solve_text(text)
    kind, key = s.key
    no = re.search(r"(?i)нет\s+(решен|корн)|∅|не имеет", answer)
    note = ""
    if kind in ("roots", "system") and (no or not key):
        ok = bool(no) and not key
        note = "" if ok else ("Решения есть — проверьте вычисления." if key else "Проверьте, может ли это уравнение вообще иметь решения.")
    elif kind == "roots":
        vals = _values(answer)
        if not vals:
            raise ParseError("ответ пуст")
        right = [v for v in vals if any(_same(v, k) for k in key)]
        ok = len(right) == len(vals) and all(any(_same(v, k) for v in vals) for k in key)
        if not ok:
            wrong = [v for v in vals if v not in right]
            if wrong:
                note = f"Значение ${tex(wrong[0])}$ не подходит: подставьте его в исходное уравнение и сравните обе части."
            else:
                note = "Пока верно, но это не все решения."
    elif kind == "expr":
        a = re.sub(r"^\s*[A-Za-zА-Яа-яₖₚρλ]\w?\s*=\s*", "", answer)
        a = re.sub(r"\s*(?:г/моль|кг/м³|м/с²|м/с|[а-яА-Я]{1,3}[²³]?)\s*$", "", a)
        ok = _same(parse(a).expr, key)
        note = "" if ok else "Результат не совпадает. Перепроверьте знаки и порядок действий."
    elif kind == "antiderivative":
        a = parse(re.sub(r"\+\s*[CcСс]\s*$", "", answer)).expr
        x = sorted(key.free_symbols, key=str)[0]
        ok = sp.simplify(sp.diff(a - key, x)) == 0
        note = "Верно. Не забывайте постоянную $C$." if ok and not re.search(r"[CС]\s*$", answer) else "" if ok else "Производная вашего ответа не равна подынтегральной функции."
    elif kind == "set":
        ok, note = _check_set(answer, key)
    elif kind == "system":
        vals = _values(answer)
        want = [list(d[x] for x in sorted(d, key=str)) for d in key]
        ok = len(vals) == len(want) * len(want[0]) and all(any(all(_same(a, b) for a, b in zip(vals[i:i + len(w)], w)) for w in want) for i in range(0, len(vals), len(want[0])))
        note = "" if ok else "Подставьте пару чисел в оба уравнения — хотя бы одно не выполняется или найдены не все решения."
    elif kind == "reaction":
        got = [int(m or 1) for m in re.findall(r"(?:^|[+=→>])\s*(\d*)\s*(?=[A-ZА-Я(])", answer)]
        ok = got == list(key)
        note = "" if ok else "Число атомов слева и справа пока не совпадает."
    else:
        raise NotDeterministic("проверка этого типа ответа")
    return {"correct": bool(ok), "feedback": note or ("Верно!" if ok else "Пока неверно."), "topic_title": s.topic_title}


def _check_set(answer, key):
    from .solvers.inequalities import REL
    a = answer.replace("бесконечность", "∞").replace("U", "∪")
    if re.search(r"(?i)нет\s+решен|∅", a):
        got = sp.S.EmptySet
    elif re.search(r"[(\[].*[;,].*[)\]]", a) and not re.search(r"[<>≤≥]", a):
        got = sp.S.EmptySet
        for lb, lo, hi, rb in re.findall(r"([(\[])\s*([^;,()\[\]]+)\s*[;,]\s*([^;()\[\]]+)\s*([)\]])", a):
            got = sp.Union(got, sp.Interval(parse(lo).expr, parse(hi).expr, lb == "(", rb == ")"))
    else:
        got = sp.S.EmptySet
        for part in re.split(r"(?i)\bили\b|;", a):
            sides, rels = _relation(part)
            if not rels:
                raise ParseError("нужен промежуток или неравенство")
            piece = sp.S.Reals
            for r, l, q in zip(rels, sides, sides[1:]):
                rel = REL[r](parse(l, True).expr, parse(q, True).expr)
                piece = piece.intersect(rel.as_set())
            got = sp.Union(got, piece)
    ok = got == key or sp.simplify(got.symmetric_difference(key)) == sp.S.EmptySet
    if ok:
        return True, ""
    if got.closure == key.closure:
        return False, "Границы найдены верно, но проверьте, входят ли крайние точки в ответ."
    return False, "Промежуток не совпадает. Проверьте знак неравенства и граничные точки."
