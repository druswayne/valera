#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Скрипт для генерации JSON файла с заданиями для босса

Генерирует:
- 500 заданий на вычисление выражений (повышенная сложность, скобки, степени)
- 500 заданий на решение уравнений (повышенная сложность, больше шагов)
- 500 заданий на НОД и НОК (включая текстовые задачи)
- 500 заданий на приведение дробей к новому знаменателю
- 500 заданий на сокращение дробей
- 500 текстовых задач на нахождение части от целого (доли) (включая многошаговые)
- 500 текстовых задач на нахождение целого по его части (доли) (включая многошаговые)
- 500 задач: какую часть составляет одно от другого (включая изменения количества)
- 500 задач на движение (разные сюжеты и вопросы)
- 500 заданий на упрощение выражений с переменной (со скобками и множителями)
- 500 текстовых задач: сумма/разность двух неизвестных и задачи "в k раз больше"
"""

import json
import random
import math
import re
from fractions import Fraction
from typing import List, Dict, Tuple, Any, Optional

# Забавные названия для заданий
MATH_TITLES = [
    "Математический марафон",
    "Числовая головоломка",
    "Вычислительный вызов",
    "Арифметическая атака",
    "Числовой квест",
    "Математическая битва",
    "Вычислительный дуэль",
    "Числовая загадка",
    "Арифметический арсенал",
    "Математический микс",
    "Вычислительный взрыв",
    "Числовая миссия",
    "Арифметическая авантюра",
    "Математический марафон",
    "Числовая одиссея",
    "Вычислительный турнир",
    "Арифметический вызов",
    "Математическая миссия",
    "Числовая битва",
    "Вычислительный квест"
]

EXPRESSION_TITLES = [
    "Вычислительное приключение",
    "Арифметическая атака",
    "Числовая головоломка",
    "Вычислительный вызов",
    "Математический марафон",
    "Арифметический арсенал",
    "Числовая загадка",
    "Вычислительный дуэль",
    "Математическая битва",
    "Числовой квест"
]

EQUATION_TITLES = [
    "Уравнительный вызов",
    "Алгебраическая атака",
    "Уравнение-головоломка",
    "Математический детектив",
    "Алгебраический квест",
    "Уравнительный марафон",
    "Математическая загадка",
    "Алгебраический вызов",
    "Уравнение-приключение",
    "Математический поиск"
]

GCD_LCM_TITLES = [
    "Делительский вызов",
    "НОД-НОК головоломка",
    "Делительная атака",
    "Математический поиск делителей",
    "НОД-НОК квест",
    "Делительский марафон",
    "Математическая загадка делителей",
    "НОД-НОК вызов",
    "Делительное приключение",
    "Математический поиск общих делителей"
]

FRACTION_TITLES = [
    "Дробный вызов",
    "Фракционный квест",
    "Знаменательный марафон",
    "Дробная тренировка",
    "Преобразование дробей",
    "Дробная головоломка",
    "Знаменательный рывок",
    "Дробная миссия",
    "Фракционный турнир",
    "Дробный штурм"
]

REDUCE_FRACTION_TITLES = [
    "Сократи дробь",
    "Дроби без лишнего",
    "Несократимая победа",
    "Дробная чистка",
    "Сокращение в бой",
    "Фракционный минимум",
    "Дробный минимум",
    "Упростите дробь",
    "Сокращательный квест",
    "Дробное упрощение"
]

PART_OF_WHOLE_TITLES = [
    "Доли и части",
    "Найдите часть",
    "Задача на доли",
    "Часть от целого",
    "Дробная история",
    "Сколько осталось?",
    "Продажи по долям",
    "Доли в жизни",
    "Проценты без процентов",
    "Доля от количества"
]

WHOLE_FROM_PART_TITLES = [
    "Найди целое по части",
    "Сколько было всего?",
    "Целое и доля",
    "Задача на восстановление целого",
    "По части найти целое",
    "Доли наоборот",
    "Сколько было изначально?",
    "Целое по дроби",
    "Обратная задача на доли",
    "Найди первоначальное количество"
]

PART_FRACTION_TITLES = [
    "Какая это часть?",
    "Доля в виде дроби",
    "Часть от группы",
    "Найдите долю",
    "Какую часть составляют?",
    "Доли вокруг нас",
    "Доля без процентов",
    "Дробь из отношения",
    "Часть класса",
    "Доля группы"
]

MOTION_TITLES = [
    "Скорость, время, расстояние",
    "Движение в пути",
    "Встречное движение",
    "Движение вдогонку",
    "Движение по течению",
    "Движение против течения",
    "Маршрут и скорость",
    "Путешествие",
    "Движение и расстояния"
]

SIMPLIFY_X_TITLES = [
    "Упростите выражение",
    "Соберите подобные",
    "Алгебраическое упрощение",
    "Приведите подобные",
    "Упрощение с x",
    "Сложите коэффициенты",
    "Вынесите x",
    "Упрощение выражения",
    "Подобные слагаемые",
    "Алгебра: упрощение"
]

GEOMETRY_TITLES = [
    "Периметр и площадь",
    "Геометрический расчёт",
    "Фигуры и числа",
    "Площадь и стороны",
    "Геометрия на практике",
    "Прямоугольники и треугольники",
    "Размеры фигур",
    "Площадь многоугольника",
    "Периметр фигуры",
    "Геометрическая задача",
]

QUANTITIES_TITLES = [
    "Единицы измерения",
    "Перевод величин",
    "Время и длина",
    "Величины в действии",
    "Единицы длины и веса",
    "Площадь и время",
    "Размерности",
    "Перевод единиц",
    "Действия с величинами",
    "Величины",
]

MULTI_FRAC_TITLES = [
    "Несколько действий с дробями",
    "Дроби и смешанные числа",
    "Вычисления с дробями",
    "Цепочка дробей",
    "Сложение и вычитание дробей",
    "Дроби: несколько шагов",
    "Смешанные числа в действии",
    "Вычислите выражение",
    "Дроби с умножением и делением",
    "Многошаговые дроби",
]

PERCENT_TITLES = [
    "Проценты",
    "Процент от числа",
    "Число по проценту",
    "Задачи на проценты",
    "Процентные задачи",
    "Сколько процентов?",
    "Текстовые задачи: проценты",
    "Проценты в жизни",
    "Вычисления с процентами",
    "Процентные расчёты",
]

VARIABLE_EXPR_TITLES = [
    "Выражения с переменными",
    "Значение выражения",
    "Подстановка в выражение",
    "Вычислите значение",
    "Числовое значение выражения",
    "Выражение с буквами",
]

# Сводка тем по типам заданий (для вывода в генераторе)
TASK_THEMES = {
    "Вычисление выражений": EXPRESSION_TITLES,
    "Решение уравнений": EQUATION_TITLES,
    "Геометрия (территория)": GEOMETRY_TITLES,
    "Величины (территория)": QUANTITIES_TITLES,
    "Несколько действий с дробями (территория)": MULTI_FRAC_TITLES,
    "Проценты (территория)": PERCENT_TITLES,
    "Выражения с переменными (территория)": VARIABLE_EXPR_TITLES,
    "НОД и НОК": GCD_LCM_TITLES,
    "Приведение дробей к знаменателю": FRACTION_TITLES,
    "Сокращение дробей": REDUCE_FRACTION_TITLES,
    "Часть от целого (доли)": PART_OF_WHOLE_TITLES,
    "Целое по части (доли)": WHOLE_FROM_PART_TITLES,
    "Какую часть составляет (доля)": PART_FRACTION_TITLES,
    "Задачи на движение": MOTION_TITLES,
    "Упрощение выражений с переменной": SIMPLIFY_X_TITLES,
    "Две неизвестные (сумма/разность, части)": MATH_TITLES,
}


def print_task_themes() -> None:
    """Выводит в консоль темы задач по типам."""
    print("=" * 60)
    print("ТЕМЫ ЗАДАЧ В ГЕНЕРАТОРЕ (по типам)")
    print("=" * 60)
    for task_type, themes in TASK_THEMES.items():
        themes_unique = list(dict.fromkeys(themes))
        print(f"\n{task_type}:")
        for t in themes_unique:
            print(f"  • {t}")
    print("\n" + "=" * 60)


def gcd(a: int, b: int) -> int:
    """Находит НОД двух чисел"""
    while b:
        a, b = b, a % b
    return abs(a)

def lcm(a: int, b: int) -> int:
    """Находит НОК двух чисел"""
    return abs(a * b) // gcd(a, b) if a and b else 0


def _rand_coprime_fraction(den_min: int, den_max: int) -> Tuple[int, int]:
    den = random.randint(den_min, den_max)
    num = random.randint(1, den - 1)
    attempts = 0
    while gcd(num, den) != 1 and attempts < 50:
        num = random.randint(1, den - 1)
        attempts += 1
    return num, den


def _pick_multiple(k: int, min_val: int, max_val: int) -> int:
    lo = (min_val + k - 1) // k
    hi = max_val // k
    if lo > hi:
        return k * max(1, lo)
    return k * random.randint(lo, hi)


def _strip_meta(task: Dict[str, Any]) -> Dict[str, Any]:
    """Удаляет служебные поля (мета-данные) перед записью в JSON."""
    out = dict(task)
    out.pop("_meta", None)
    return out


# Верхний индекс для степеней (для генератора «Вычисления» в битве за территорию)
SUPERSCRIPT_DIGITS = "⁰¹²³⁴⁵⁶⁷⁸⁹"


def to_superscript(n: int) -> str:
    """Число в виде верхнего индекса (например, 2³⁵)."""
    return "".join(SUPERSCRIPT_DIGITS[int(d)] for d in str(n))


def _format_power(base_display: str, exp: int) -> Tuple[str, str]:
    """
    Возвращает (display, eval) для степени.
    display должен быть только со спецсимволами '²/³' (без '^'), eval всегда '**exp'.
    """
    if exp == 2:
        return f"{base_display}²", f"({base_display})**2"
    if exp == 3:
        return f"{base_display}³", f"({base_display})**3"
    # На текущий момент степени >3 не используем (для детей).
    # Если когда-нибудь понадобится, лучше расширить набор спец-символов,
    # а не вводить '^'.
    return f"{base_display}²", f"({base_display})**2"


def _format_power_territory(base_display: str, exp: int) -> Tuple[str, str]:
    """Степень для битвы за территорию: любой показатель в верхнем индексе (⁰¹²³⁴⁵⁶⁷⁸⁹)."""
    return f"{base_display}{to_superscript(exp)}", f"({base_display})**{exp}"


_EXPR_PREC = {"+": 1, "-": 1, "*": 2, "/": 2, "pow": 3}


def _render_arith_node(node, mul_sym: str = "×", parent_prec: int = 0, is_right: bool = False, parent_op: str = "") -> str:
    """Печатает выражение со скобками только там, где без них меняется порядок действий."""
    kind = node[0]
    if kind == "num":
        return str(node[1])
    if kind == "pow":
        base_node, exp = node[1], node[2]
        base = _render_arith_node(base_node, mul_sym, 3, False, "pow")
        if base_node[0] != "num":
            base = f"({base})"
        return f"{base}{to_superscript(exp)}"
    op, left, right = node[1], node[2], node[3]
    prec = _EXPR_PREC[op]
    left_s = _render_arith_node(left, mul_sym, prec, False, op)
    right_s = _render_arith_node(right, mul_sym, prec, True, op)
    sym = {"+": "+", "-": "-", "*": mul_sym, "/": ":"}[op]
    text = f"{left_s}{sym}{right_s}"
    need_paren = prec < parent_prec or (
        is_right and prec == parent_prec and parent_op in ("-", "/")
    )
    if need_paren and parent_prec > 0:
        return f"({text})"
    return text


# Сложность для генератора «Вычисления»: (ops_min, ops_max) по уровню игрока
# Числа и результат держатся в пределах письменного счёта без калькулятора.
# Сложность поднята примерно на 20% относительно прежней шкалы.
TERRITORY_COMPUTATIONS_OPS = {
    1: (2, 2),   # два действия
    2: (3, 4),   # 3–4 действия
    3: (4, 6),   # 4–6 действий
}


def _safe_eval_int(expr: str) -> int:
    """
    Безопасно вычисляет арифметическое выражение (int результат).
    Поддержка: + - * / ** скобки. Деление только если даёт целое.
    """
    import ast

    def _eval(node: ast.AST) -> int:
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            v = _eval(node.operand)
            return +v if isinstance(node.op, ast.UAdd) else -v
        if isinstance(node, ast.BinOp):
            left = _eval(node.left)
            right = _eval(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                if right == 0 or left % right != 0:
                    raise ValueError("Non-integer division")
                return left // right
            if isinstance(node.op, ast.Pow):
                # Степень допускаем только от 0 до 5 (включительно),
                # чтобы в условиях нигде не появлялись показатели > 5.
                if right < 0 or right > 5:
                    raise ValueError("Bad exponent")
                return left ** right
        raise ValueError("Unsupported expression")

    tree = ast.parse(expr, mode="eval")
    return _eval(tree)


def _expr_peak_abs(expr: str) -> int:
    """Наибольшее по модулю промежуточное значение при вычислении выражения."""
    import ast

    peak = 0

    def _eval(node: ast.AST) -> int:
        nonlocal peak
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int):
            peak = max(peak, abs(node.value))
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            v = _eval(node.operand)
            value = +v if isinstance(node.op, ast.UAdd) else -v
            peak = max(peak, abs(value))
            return value
        if isinstance(node, ast.BinOp):
            left = _eval(node.left)
            right = _eval(node.right)
            if isinstance(node.op, ast.Add):
                value = left + right
            elif isinstance(node.op, ast.Sub):
                value = left - right
            elif isinstance(node.op, ast.Mult):
                value = left * right
            elif isinstance(node.op, ast.Div):
                if right == 0 or left % right != 0:
                    raise ValueError("Non-integer division")
                value = left // right
            elif isinstance(node.op, ast.Pow):
                if right < 0 or right > 5:
                    raise ValueError("Bad exponent")
                value = left ** right
            else:
                raise ValueError("Unsupported expression")
            peak = max(peak, abs(value))
            return value
        raise ValueError("Unsupported expression")

    tree = ast.parse(expr, mode="eval")
    _eval(tree)
    return peak


def _expr_min_value(expr: str) -> int:
    """Наименьшее промежуточное значение при вычислении выражения."""
    import ast

    lowest = None

    def _eval(node: ast.AST) -> int:
        nonlocal lowest
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int):
            value = node.value
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            v = _eval(node.operand)
            value = +v if isinstance(node.op, ast.UAdd) else -v
        elif isinstance(node, ast.BinOp):
            left = _eval(node.left)
            right = _eval(node.right)
            if isinstance(node.op, ast.Add):
                value = left + right
            elif isinstance(node.op, ast.Sub):
                value = left - right
            elif isinstance(node.op, ast.Mult):
                value = left * right
            elif isinstance(node.op, ast.Div):
                if right == 0 or left % right != 0:
                    raise ValueError("Non-integer division")
                value = left // right
            elif isinstance(node.op, ast.Pow):
                if right < 0 or right > 5:
                    raise ValueError("Bad exponent")
                value = left ** right
            else:
                raise ValueError("Unsupported expression")
        else:
            raise ValueError("Unsupported expression")
        if lowest is None or value < lowest:
            lowest = value
        return value

    tree = ast.parse(expr, mode="eval")
    _eval(tree)
    return 0 if lowest is None else lowest

# Параметры сложности: (ops_min, ops_max, num_min, num_max, power_chance, paren_chance)
# Единая шкала: 1 — одно действие, 2 — 2–3 действия, 3 — 4–7 действий; результат — натуральное число
_EXPRESSION_DIFFICULTY = {
    1: (1, 1, 2, 20, 0.0, 0.0),   # одно действие, без степеней и скобок
    2: (2, 3, 2, 40, 0.1, 0.15),   # 2–3 действия
    3: (4, 7, 2, 60, 0.25, 0.4),   # 4–7 действий
}


def generate_expression_task(difficulty: int = 2) -> Dict[str, Any]:
    """Генерирует задание на вычисление выражения (со скобками и степенями).
    difficulty: 1 — лёгкий, 2 — средний, 3 — сложный."""
    params = _EXPRESSION_DIFFICULTY.get(difficulty, _EXPRESSION_DIFFICULTY[2])
    ops_min, ops_max, num_min, num_max, power_chance, paren_chance = params

    # Собираем выражение "снизу-вверх", одновременно считая значение (только целые).
    max_attempts = 300
    for _ in range(max_attempts):
        ops_count = random.randint(ops_min, ops_max)
        atoms = [random.randint(num_min, num_max) for _ in range(ops_count + 1)]
        nodes = []
        evals = []
        for value in atoms:
            if random.random() < power_chance:
                exp = random.choice([2, 3])
                nodes.append(("pow", ("num", value), exp))
                evals.append(f"({value})**{exp}")
            else:
                nodes.append(("num", value))
                evals.append(str(value))

        node = nodes[0]
        ev = evals[0]

        # Важно: деление делаем только "точное", чтобы ответ был целым.
        for i in range(ops_count):
            pow_weight = 5 if difficulty == 1 else (10 if difficulty == 2 else 15)
            op = random.choices(
                population=["+", "-", "*", "/", "pow_wrap"],
                weights=[22, 20, 30, 18, pow_weight],
                k=1,
            )[0]

            next_node = nodes[i + 1]
            next_ev = evals[i + 1]

            if op == "pow_wrap":
                exp = random.choice([2, 3])
                node = ("pow", node, exp)
                ev = f"({ev})**{exp}"
                continue

            node = ("op", op, node, next_node)
            ev = f"({ev}){'*' if op == '*' else ('/' if op == '/' else op)}({next_ev})"

        display = _render_arith_node(node, mul_sym="·")

        # Проверяем, что значение — натуральное и "разумного" размера
        try:
            result = _safe_eval_int(ev)
        except Exception:
            continue

        if result <= 0 or result > 1_000_000:
            continue

        title = random.choice(EXPRESSION_TITLES) + f" #{random.randint(1, 1000)}"
        description = (
            f"Найдите значение выражения {display}. "
            f"В ответ укажи просто число"
        )
        # Баллы зависят от размера дерева/операций и сложности
        base_points = 14 + difficulty * 2 + max(0, ops_count - 5) * 2
        points = base_points * 2
        return {
            "title": title,
            "description": description,
            "correct_answer": str(result),
            "points": points,
            "_meta": {"ev": ev, "display": display, "result": result, "ops": ops_count},
        }

    # Фоллбек (крайне редко)
    return generate_expression_task(difficulty=difficulty)


def generate_territory_computations(difficulty: int) -> Dict[str, Any]:
    """Генератор «Вычисления» для битвы за территорию.
    Выражения с +, -, *, :, скобками и степенью (степень в верхнем индексе).
    Степень считается за одно действие. Все действия дают натуральное число.
    difficulty 1: 2 действия; 2: 3–4 действия; 3: 4–6 действий.
    Результат и промежуточные числа остаются в пределах письменного счёта.
    Скобки ставятся только когда без них меняется порядок действий.
    """
    params = TERRITORY_COMPUTATIONS_OPS.get(difficulty, TERRITORY_COMPUTATIONS_OPS[2])
    ops_min, ops_max = params
    num_min, num_max = (2, 14) if difficulty == 1 else ((2, 18) if difficulty == 2 else (2, 14))
    result_cap = 200 if difficulty == 1 else (360 if difficulty == 2 else 600)
    # Степень только со 2-го уровня сложности (основание ≤ 5, показатель 2 или 3)
    power_weight = 0 if difficulty == 1 else (6 + (difficulty - 2) * 2)
    power_base_max = 0 if difficulty == 1 else 5

    max_attempts = 400
    for _ in range(max_attempts):
        ops_count = random.randint(ops_min, ops_max)
        # Все действия — только в цикле ниже (каждое +, -, *, :, степень = 1 действие)
        atoms = [random.randint(num_min, num_max) for _ in range(ops_count + 1)]

        node = ("num", atoms[0])
        ev = str(atoms[0])

        for i in range(ops_count):
            op = random.choices(
                population=["+", "-", "*", "/", "pow_wrap"],
                weights=[24, 22, 28, 16, power_weight],
                k=1,
            )[0]

            next_val = atoms[i + 1]
            next_node = ("num", next_val)
            next_ev = str(next_val)

            if op == "pow_wrap":
                try:
                    base_val = int(ev)
                except (ValueError, TypeError):
                    base_val = -1
                if base_val < 2 or base_val > power_base_max:
                    op = random.choice(["+", "-", "*", "/"])
                else:
                    exp = random.choice([2, 3])
                    node = ("pow", node, exp)
                    ev = f"({ev})**{exp}"
                    continue

            node = ("op", op, node, next_node)
            ev = f"({ev}){'*' if op == '*' else ('/' if op == '/' else op)}({next_ev})"

        display = _render_arith_node(node, mul_sym="×")

        try:
            result = _safe_eval_int(ev)
        except Exception:
            continue

        if result <= 0 or result > result_cap:
            continue
        if _expr_min_value(ev) < 0:
            continue
        if "×" not in display and ":" not in display and "²" not in display and "³" not in display:
            continue
        if re.search(r"(\d+):\1\b", display):
            continue
        if re.search(r"\+(\d+)-\1\b", display) or re.search(r"-(\d+)\+\1\b", display):
            continue
        if re.search(r"(\d+)-\1\b", display):
            continue
        if _expr_peak_abs(ev) > (220 if difficulty == 1 else (420 if difficulty == 2 else 720)):
            continue

        description = f"Найдите значение выражения: {display} = ? В ответ укажите одно число."
        base_points = 12 + difficulty * 2 + max(0, ops_count - 4)
        points = min(50, base_points * 2)
        return {
            "title": "Вычисления",
            "description": description,
            "correct_answer": str(result),
            "points": points,
        }

    # фоллбек — короткое задание с маленькими числами
    a = random.randint(3, 9)
    b = random.randint(2, 8)
    c = random.randint(2, 9)
    return {
        "title": "Вычисления",
        "description": f"Найдите значение выражения: {a}×{b}+{c} = ? В ответ укажите одно число.",
        "correct_answer": str(a * b + c),
        "points": 12,
    }


def generate_equation_task(difficulty: int = 3) -> Dict[str, Any]:
    """Генерирует линейное уравнение; решение x — натуральное число.
    difficulty 1: одно действие, a,b ≤ 20;
    2: 2–3 действия, a ≤ 5, b,c ≤ 50;
    3: многошаговые, коэффициенты ≤ 6, корень ≤ 20.
    """
    max_attempts = 400
    for _ in range(max_attempts):
        if difficulty == 1:
            x = random.randint(2, 20)
        elif difficulty == 2:
            x = random.randint(2, 20)
        else:
            x = random.randint(2, 20)

        # ——— Уровень 1: одно действие ———
        if difficulty == 1:
            pattern = random.choice(["L1_plus", "L1_minus", "L1_mult", "L1_div"])
            if pattern == "L1_plus":
                # x + a = b  →  x = b - a
                a = random.randint(1, min(20, x))
                b = x + a
                equation = f"x+{a}={b}"
                points = 10
            elif pattern == "L1_minus":
                # x - a = b  →  x = a + b
                a = random.randint(1, min(20, x - 1))
                b = x - a
                equation = f"x-{a}={b}"
                points = 10
            elif pattern == "L1_mult":
                a = random.randint(2, min(12, max(2, 20 // max(2, x))))
                b = a * x
                equation = f"{a}·x={b}"
                points = 12
            else:  # L1_div
                a = random.randint(2, 10)
                b = random.randint(2, min(10, max(2, 20 // a)))
                x = a * b
                if x > 20:
                    continue
                equation = f"x:{a}={b}"
                points = 12
            title = random.choice(EQUATION_TITLES) + f" #{random.randint(1, 1000)}"
            description = f"Найдите корень уравнения {equation}. В ответ укажи просто число"
            points *= 2
            return {
                "title": title,
                "description": description,
                "correct_answer": str(x),
                "points": points,
                "_meta": {"equation": equation, "x": x},
            }

        # ——— Уровень 2: 2–3 действия ———
        if difficulty == 2:
            pattern = random.choice(["L2_axb", "L2_axmb", "L2_xab", "L2_xamb", "L2_axpb", "L2_xpb"])
            if pattern == "L2_axb":
                # a·x + b = c  →  x = (c-b)/a
                a = random.randint(2, 5)
                b = random.randint(1, min(50, max(1, 50 - a * x)))
                c = a * x + b
                equation = f"{a}·x+{b}={c}"
                points = 16
            elif pattern == "L2_axmb":
                # a·x - b = c  →  x = (c+b)/a, c+b кратно a
                a = random.randint(2, 5)
                b = random.randint(1, min(50, a * x - 1))
                c = a * x - b
                if c <= 0:
                    continue
                equation = f"{a}·x-{b}={c}"
                points = 16
            elif pattern == "L2_xab":
                # (x + a) + b = c  →  x = c - a - b
                a = random.randint(1, min(50, x))
                b = random.randint(1, min(50, max(1, 50 - a)))
                c = x + a + b
                equation = f"(x+{a})+{b}={c}"
                points = 14
            elif pattern == "L2_xamb":
                # (x + a) - b = c  →  x = c + b - a
                a = random.randint(1, min(40, x))
                b = random.randint(1, min(40, x + a - 1))
                c = x + a - b
                if c <= 0:
                    continue
                equation = f"(x+{a})-{b}={c}"
                points = 14
            elif pattern == "L2_axpb":
                # a·(x + b) = c  →  x = c/a - b, c кратно a
                a = random.randint(2, 5)
                b = random.randint(1, min(50, max(1, 50 - x)))
                c = a * (x + b)
                equation = f"{a}·(x+{b})={c}"
                points = 18
            else:  # L2_xpb
                # (x + a) : b = c  →  x = c*b - a
                b = random.randint(2, 10)
                c_hi = min(40, (x + 20) // b)
                if c_hi < 2:
                    continue
                c = random.randint(2, c_hi)
                room = c * b - x
                if room < 0:
                    continue
                if room < 1:
                    continue
                a = random.randint(1, min(20, room))
                x = c * b - a
                if x < 1 or x > 20:
                    continue
                equation = f"(x+{a}):{b}={c}"
                points = 18
            title = random.choice(EQUATION_TITLES) + f" #{random.randint(1, 1000)}"
            description = f"Найдите корень уравнения {equation}. В ответ укажи просто число"
            points *= 2
            return {
                "title": title,
                "description": description,
                "correct_answer": str(x),
                "points": points,
                "_meta": {"equation": equation, "x": x},
            }

        # ——— Уровень 3: 4–7 действий ———
        pattern = random.choice(["p1", "p2", "p3", "p4", "p5"])

        if pattern == "p1":
            # ((a*x + b) : c) + d = e
            a = random.randint(2, 6)
            c = random.randint(2, 6)
            b = random.randint(1, 30)
            d = random.randint(1, 20)
            left_num = a * x + b
            if left_num % c != 0:
                b += (c - (left_num % c))
                left_num = a * x + b
            e = (left_num // c) + d
            equation = f"(( {a}·x+{b} ):{c})+{d}={e}".replace(" ", "")
            points = 22

        elif pattern == "p2":
            # a*(x+b) - c = d
            a = random.randint(2, 6)
            b = random.randint(1, 15)
            c = random.randint(1, 30)
            d = a * (x + b) - c
            if d <= 0:
                c = a * (x + b) - 1
                d = 1
            equation = f"{a}·(x+{b})-{c}={d}"
            points = 20

        elif pattern == "p3":
            # (x - a)*b + c = d
            a = random.randint(1, min(15, x - 1))
            b = random.randint(2, 6)
            c = random.randint(1, 30)
            d = (x - a) * b + c
            equation = f"(x-{a})·{b}+{c}={d}"
            points = 22

        elif pattern == "p4":
            # (a - x)*b + c = d  (следим, чтобы было натурально)
            b = random.randint(2, 6)
            a = random.randint(x + 1, x + 30)
            c = random.randint(1, 30)
            d = (a - x) * b + c
            equation = f"({a}-x)·{b}+{c}={d}"
            points = 24

        else:  # p5
            # ((x+a)*b - c) : d = e
            a = random.randint(1, 15)
            b = random.randint(2, 6)
            ddiv = random.randint(2, 6)
            c = random.randint(1, 30)
            temp = (x + a) * b - c
            if temp <= 0:
                c = (x + a) * b - 1
                temp = 1
            if temp % ddiv != 0:
                # корректируем c так, чтобы делилось
                r = temp % ddiv
                c -= r
                temp = (x + a) * b - c
                if temp <= 0 or temp % ddiv != 0:
                    continue
            if c < 1:
                continue
            e = temp // ddiv
            equation = f"((x+{a})·{b}-{c}):{ddiv}={e}"
            points = 26

        title = random.choice(EQUATION_TITLES) + f" #{random.randint(1, 1000)}"
        description = f"Найдите корень уравнения {equation}. В ответ укажи просто число"
        points *= 2

        # Внутренняя проверка (подстановка x в левую часть)
        try:
            left, right = equation.split("=", 1)
            left_eval = left.replace(":", "/").replace("·", "*")
            left_eval = left_eval.replace("x", str(x))
            right_val = int(right)
            lv = _safe_eval_int(left_eval)
            if lv != right_val:
                continue
        except Exception:
            continue

        return {
            "title": title,
            "description": description,
            "correct_answer": str(x),
            "points": points,
            "_meta": {"equation": equation, "x": x},
        }

    return generate_equation_task(difficulty)

def _generate_gcd_lcm_word_task() -> Dict[str, Any]:
    """Текстовые задачи на НОД/НОК (разные сюжеты)."""

    kind = random.choice(["gcd_crafts", "gcd_boxes", "gcd_ribbons", "lcm_steps", "lcm_bells", "lcm_schedule"])

    if kind.startswith("gcd"):
        # задача на "максимальное число одинаковых наборов"
        if kind == "gcd_crafts":
            a = random.randint(18, 90)
            b = random.randint(18, 96)
            c = random.randint(18, 108)
            # делаем числа "приятными": домножим на общий множитель
            k = random.randint(2, 6)
            a *= k
            b *= k
            c *= k
            ans = gcd(gcd(a, b), c)
            title = random.choice(GCD_LCM_TITLES) + f" #{random.randint(1, 1000)}"
            description = (
                f"Для изготовления поделок из природного материала использовали {a} желудей, {b} орехов и {c} сухих веточек. "
                f"Какое наибольшее число одинаковых поделок можно сделать, если в каждой поделке будет одинаковое количество "
                f"каждого вида материала? В ответ укажите только число"
            )
            points = 24
            return {"title": title, "description": description, "correct_answer": str(ans), "points": points * 2, "_meta": {"kind": kind, "a": a, "b": b, "c": c, "ans": ans}}

        if kind == "gcd_boxes":
            a = random.randint(24, 180)
            b = random.randint(24, 180)
            c = random.randint(24, 180)
            k = random.randint(2, 5)
            a *= k
            b *= k
            c *= k
            ans = gcd(gcd(a, b), c)
            title = random.choice(GCD_LCM_TITLES) + f" #{random.randint(1, 1000)}"
            description = (
                f"Есть {a} яблок, {b} груш и {c} апельсинов. Их хотят разложить в одинаковые наборы так, чтобы "
                f"каждый набор содержал одинаковое количество каждого фрукта и все фрукты были разложены. "
                f"Сколько наибольшее число наборов можно сделать? В ответ укажите только число"
            )
            points = 24
            return {"title": title, "description": description, "correct_answer": str(ans), "points": points * 2, "_meta": {"kind": kind, "a": a, "b": b, "c": c, "ans": ans}}

        # gcd_ribbons
        a = random.randint(30, 240)
        b = random.randint(30, 240)
        ans = gcd(a, b)
        title = random.choice(GCD_LCM_TITLES) + f" #{random.randint(1, 1000)}"
        description = (
            f"Есть две ленты длиной {a} см и {b} см. Их нужно разрезать на одинаковые по длине куски без остатка. "
            f"Какой наибольшей длины (в сантиметрах) могут быть куски? В ответ укажите только число"
        )
        points = 22
        return {"title": title, "description": description, "correct_answer": str(ans), "points": points * 2, "_meta": {"kind": kind, "a": a, "b": b, "ans": ans}}

    # LCM
    if kind == "lcm_steps":
        # шаги в сантиметрах, чтобы ответ был целым
        s1 = random.choice([50, 55, 60, 65, 70, 75, 80, 90])
        s2 = random.choice([40, 45, 50, 60, 72, 75, 84])
        s3 = random.choice([85, 90, 95, 100, 105, 110, 120])
        ans = lcm(lcm(s1, s2), s3)
        title = random.choice(GCD_LCM_TITLES) + f" #{random.randint(1, 1000)}"
        description = (
            f"Длина шага Вани равна {s1} см, Тани — {s2} см, а их папы — {s3} см. "
            f"Гуляя, все трое сделали целое число шагов. Какое наименьшее расстояние (в сантиметрах) они могли пройти? "
            f"В ответ укажите только число"
        )
        points = 26
        return {"title": title, "description": description, "correct_answer": str(ans), "points": points * 2, "_meta": {"kind": kind, "s1": s1, "s2": s2, "s3": s3, "ans": ans}}

    if kind == "lcm_bells":
        a = random.randint(6, 18)
        b = random.randint(8, 20)
        c = random.randint(10, 24)
        ans = lcm(lcm(a, b), c)
        title = random.choice(GCD_LCM_TITLES) + f" #{random.randint(1, 1000)}"
        description = (
            f"В школе три звонка звенят одновременно. Первый звенит каждые {a} минут, второй — каждые {b} минут, "
            f"третий — каждые {c} минут. Через сколько минут они снова прозвенят одновременно? В ответ укажите только число"
        )
        points = 24
        return {"title": title, "description": description, "correct_answer": str(ans), "points": points * 2, "_meta": {"kind": kind, "a": a, "b": b, "c": c, "ans": ans}}

    # lcm_schedule
    a = random.randint(7, 15)
    b = random.randint(9, 18)
    ans = lcm(a, b)
    title = random.choice(GCD_LCM_TITLES) + f" #{random.randint(1, 1000)}"
    description = (
        f"Автобус №1 отправляется каждые {a} минут, а автобус №2 — каждые {b} минут. "
        f"Сейчас они отправились одновременно. Через сколько минут они снова отправятся одновременно? "
        f"В ответ укажите только число"
    )
    points = 22
    return {"title": title, "description": description, "correct_answer": str(ans), "points": points * 2, "_meta": {"kind": kind, "a": a, "b": b, "ans": ans}}


def _lcm3(a: int, b: int, c: int) -> int:
    """НОК трёх чисел."""
    return lcm(lcm(a, b), c)


def _gcd3(a: int, b: int, c: int) -> int:
    """НОД трёх чисел."""
    return gcd(gcd(a, b), c)


def generate_territory_gcd_lcm_task(difficulty: int) -> Dict[str, Any]:
    """
    Генератор заданий «НОД и НОК» для битвы за территорию по уровням сложности.

    Уровень 1: два числа. НОД — числа до 40 (НОД ≠ 1). НОК — числа от 2 до 12.
    Уровень 2: два числа. НОД — числа до 60 (НОД ≠ 1). НОК — числа от 4 до 16.
    Уровень 3: три числа. НОД — числа до 48 (НОД ≠ 1). НОК — числа от 4 до 18, НОК ≤ 72.
    """
    difficulty = max(1, min(3, difficulty))
    task_kind = random.choice(['gcd', 'lcm'])

    if difficulty == 1:
        # Два числа. НОД: числа до 50, НОД ≠ 1. НОК: числа 2..15
        if task_kind == 'gcd':
            for _ in range(50):
                g = random.randint(2, 20)
                max_mult = 40 // g
                if max_mult < 2:
                    continue
                mults = [random.randint(2, max_mult) for _ in range(2)]
                if gcd(mults[0], mults[1]) != 1:
                    continue
                a, b = g * mults[0], g * mults[1]
                if a > 40 or b > 40 or a < 2 or b < 2 or a == b:
                    continue
                if a % b == 0 or b % a == 0:
                    continue
                result = gcd(a, b)
                desc = f"Найдите НОД({a}, {b}). В ответ укажите только число."
                break
            else:
                a, b = 12, 18
                result = gcd(a, b)
                desc = f"Найдите НОД({a}, {b}). В ответ укажите только число."
        else:
            for _lcm_try in range(40):
                a = random.randint(2, 12)
                b = random.randint(2, 12)
                if a == b:
                    continue
                result = lcm(a, b)
                if result != max(a, b) and result <= 60:
                    break
            else:
                a, b, result = 6, 8, 24
            desc = f"Найдите НОК({a}, {b}). В ответ укажите только число."
        title = random.choice(GCD_LCM_TITLES) + f" #{random.randint(1, 1000)}"
        points = 10
        return {
            "title": title,
            "description": desc,
            "correct_answer": str(result),
            "points": points,
            "_meta": {"kind": "territory_gcd_lcm", "difficulty": 1, "task_kind": task_kind},
        }

    if difficulty == 2:
        # Два числа. НОД: числа 50..100, НОД ≠ 1. НОК: числа 10..20
        if task_kind == 'gcd':
            for _ in range(50):
                g = random.randint(2, 30)
                lo = (20 + g - 1) // g
                hi = 60 // g
                if lo > hi or hi < 2:
                    continue
                m1 = random.randint(lo, hi)
                m2 = random.randint(lo, hi)
                if gcd(m1, m2) != 1:
                    continue
                a, b = g * m1, g * m2
                if a < 20 or b < 20 or a > 60 or b > 60 or a == b:
                    continue
                if a % b == 0 or b % a == 0:
                    continue
                result = gcd(a, b)
                desc = f"Найдите НОД({a}, {b}). В ответ укажите только число."
                break
            else:
                a, b = 36, 48
                result = gcd(a, b)
                desc = f"Найдите НОД({a}, {b}). В ответ укажите только число."
        else:
            for _lcm_try in range(40):
                a = random.randint(4, 16)
                b = random.randint(4, 16)
                if a == b:
                    b = (a % 13) + 4 if a < 16 else 4
                result = lcm(a, b)
                if a != b and result != max(a, b) and result <= 96:
                    break
            else:
                a, b, result = 8, 12, 24
            desc = f"Найдите НОК({a}, {b}). В ответ укажите только число."
        title = random.choice(GCD_LCM_TITLES) + f" #{random.randint(1, 1000)}"
        points = 14
        return {
            "title": title,
            "description": desc,
            "correct_answer": str(result),
            "points": points,
            "_meta": {"kind": "territory_gcd_lcm", "difficulty": 2, "task_kind": task_kind},
        }

    # difficulty == 3: три числа. НОД: 10..100 (НОД ≠ 1). НОК: 10..40
    if task_kind == 'gcd':
        for _ in range(80):
            g = random.randint(2, 24)
            lo = max(1, (6 + g - 1) // g)
            hi = 48 // g
            if lo > hi or hi < 2:
                continue
            m1 = random.randint(lo, hi)
            m2 = random.randint(lo, hi)
            m3 = random.randint(lo, hi)
            if _gcd3(m1, m2, m3) != 1:
                continue
            a, b, c = g * m1, g * m2, g * m3
            if not (6 <= a <= 48 and 6 <= b <= 48 and 6 <= c <= 48):
                continue
            if len({a, b, c}) < 3:
                continue
            if a % b == 0 or b % a == 0 or a % c == 0 or c % a == 0 or b % c == 0 or c % b == 0:
                continue
            result = _gcd3(a, b, c)
            if result in (a, b, c):
                continue
            desc = f"Найдите НОД({a}, {b}, {c}). В ответ укажите только число."
            break
        else:
            a, b, c = 18, 24, 30
            result = _gcd3(a, b, c)
            desc = f"Найдите НОД({a}, {b}, {c}). В ответ укажите только число."
    else:
        for _ in range(80):
            a = random.randint(4, 18)
            b = random.randint(4, 18)
            c = random.randint(4, 18)
            if len({a, b, c}) < 3:
                continue
            if a % b == 0 or b % a == 0 or a % c == 0 or c % a == 0 or b % c == 0 or c % b == 0:
                continue
            result = _lcm3(a, b, c)
            if 1 < result <= 72 and result != max(a, b, c):
                break
        else:
            a, b, c = 6, 8, 9
            result = _lcm3(a, b, c)
        desc = f"Найдите НОК({a}, {b}, {c}). В ответ укажите только число."
    title = random.choice(GCD_LCM_TITLES) + f" #{random.randint(1, 1000)}"
    points = 18
    return {
        "title": title,
        "description": desc,
        "correct_answer": str(result),
        "points": points,
        "_meta": {"kind": "territory_gcd_lcm", "difficulty": 3, "task_kind": task_kind},
    }


def generate_gcd_lcm_task() -> Dict[str, Any]:
    """Генерирует задание на НОД/НОК (числовое или текстовое)."""
    # Добавляем текстовые задачи, чтобы максимизировать разнообразие
    if random.random() < 0.45:
        return _generate_gcd_lcm_word_task()

    task_type = random.choice(['gcd2', 'lcm2', 'gcd3', 'lcm3'])
    
    if task_type == 'gcd2':
        # НОД двух чисел
        # Генерируем два числа с общим делителем
        common_factor = random.randint(2, 20)
        a_mult = random.randint(2, 15)
        b_mult = random.randint(2, 15)
        a = common_factor * a_mult
        b = common_factor * b_mult
        
        # Добавляем случайные множители для усложнения
        if random.random() < 0.5:
            extra_factor = random.randint(2, 5)
            a *= extra_factor
            b *= extra_factor
        
        result = gcd(a, b)
        description = f"Найдите НОД({a}, {b}). В ответ укажи просто число"
        
        # Points зависят от размера чисел
        if max(a, b) < 100:
            points = 5
        elif max(a, b) < 500:
            points = 10
        else:
            points = 15
    
    elif task_type == 'lcm2':
        # НОК двух чисел
        a = random.randint(10, 100)
        b = random.randint(10, 100)
        result = lcm(a, b)
        description = f"Найдите НОК({a}, {b}). В ответ укажи просто число"
        
        if max(a, b) < 50:
            points = 6
        elif max(a, b) < 100:
            points = 11
        else:
            points = 16
    
    elif task_type == 'gcd3':
        # НОД трех чисел
        common_factor = random.randint(2, 15)
        a_mult = random.randint(2, 10)
        b_mult = random.randint(2, 10)
        c_mult = random.randint(2, 10)
        a = common_factor * a_mult
        b = common_factor * b_mult
        c = common_factor * c_mult
        
        # Добавляем случайные множители
        if random.random() < 0.5:
            extra_factor = random.randint(2, 4)
            a *= extra_factor
            b *= extra_factor
            c *= extra_factor
        
        result = gcd(gcd(a, b), c)
        description = f"Найдите НОД({a}, {b}, {c}). В ответ укажи просто число"
        
        if max(a, b, c) < 100:
            points = 10
        elif max(a, b, c) < 300:
            points = 15
        else:
            points = 20
    
    else:  # lcm3
        # НОК трех чисел
        a = random.randint(10, 50)
        b = random.randint(10, 50)
        c = random.randint(10, 50)
        result = lcm(lcm(a, b), c)
        description = f"Найдите НОК({a}, {b}, {c}). В ответ укажи просто число"
        
        if max(a, b, c) < 30:
            points = 11
        elif max(a, b, c) < 50:
            points = 16
        else:
            points = 21
    
    title = random.choice(GCD_LCM_TITLES) + f" #{random.randint(1, 1000)}"

    points *= 2
    return {
        "title": title,
        "description": description,
        "correct_answer": str(result),
        "points": points,
        "_meta": {"kind": "numeric", "task_type": task_type, "result": result},
    }

def generate_fraction_task() -> Dict[str, Any]:
    """Генерирует задание на приведение дроби к новому знаменателю"""
    # Базовая правильная дробь a/b
    b = random.randint(2, 20)
    a = random.randint(1, b - 1)
    # Чтобы ответ был однозначнее, стараемся брать несократимую дробь
    attempts = 0
    while gcd(a, b) != 1 and attempts < 20:
        a = random.randint(1, b - 1)
        attempts += 1

    k = random.randint(2, 12)
    new_den = b * k
    new_num = a * k

    title = random.choice(FRACTION_TITLES) + f" #{random.randint(1, 1000)}"
    description = (
        f"Приведите дробь {a}/{b} к дроби со знаменателем {new_den}. "
        f"В ответ укажите дробь в формате 1/2 без пробелов"
    )

    # Баллы от сложности (чем больше множитель/знаменатель, тем дороже)
    if new_den <= 60:
        points = 8
    elif new_den <= 150:
        points = 12
    else:
        points = 16

    points *= 2
    return {
        "title": title,
        "description": description,
        "correct_answer": f"{new_num}/{new_den}",
        "points": points,
        "_meta": {"a": a, "b": b, "k": k, "new_num": new_num, "new_den": new_den},
    }

def generate_reduce_fraction_task() -> Dict[str, Any]:
    """Генерирует задание на сокращение дроби (до несократимой)"""
    # Сначала берём несократимую дробь p/q, затем умножаем на k>1
    q = random.randint(2, 25)
    p = random.randint(1, q - 1)
    attempts = 0
    while gcd(p, q) != 1 and attempts < 30:
        p = random.randint(1, q - 1)
        attempts += 1

    k = random.randint(2, 15)
    a = p * k
    b = q * k

    title = random.choice(REDUCE_FRACTION_TITLES) + f" #{random.randint(1, 1000)}"
    description = (
        f"Сократите дробь {a}/{b}. "
        f"В ответ укажи несократимую дробь в формате 1/2 без пробелов"
    )

    if b <= 80:
        points = 8
    elif b <= 180:
        points = 12
    else:
        points = 16

    points *= 2
    return {
        "title": title,
        "description": description,
        "correct_answer": f"{p}/{q}",
        "points": points,
        "_meta": {"a": a, "b": b, "p": p, "q": q, "k": k},
    }


def _format_fraction_display(integer_part: int, numerator: int, denominator: int) -> str:
    """Форматирует дробь для отображения: целая часть, числитель, знаменатель (нормальный вид)."""
    if integer_part != 0 and numerator != 0:
        return f"{integer_part} {numerator}/{denominator}"
    if integer_part != 0:
        return str(integer_part)
    return f"{numerator}/{denominator}"


def _format_fraction_html(integer_part: int, numerator: int, denominator: int) -> str:
    """Вертикальное отображение дроби как на изображении: числитель над чертой, знаменатель под чертой; при смешанном числе — целая часть слева."""
    num = str(numerator)
    den = str(denominator)
    frac_inner = f'<span class="frac-num">{num}</span><span class="frac-line"></span><span class="frac-den">{den}</span>'
    if integer_part != 0 and numerator != 0:
        return f'<span class="mixed-frac"><span class="frac-int">{integer_part}</span><span class="frac">{frac_inner}</span></span>'
    if integer_part != 0:
        return f'<span class="frac-int-only">{integer_part}</span>'
    return f'<span class="frac">{frac_inner}</span>'


def generate_fraction_property_task(difficulty: int) -> Dict[str, Any]:
    """Генератор «Основное свойство дроби» для битвы за территорию.
    Задания: приведение к новому знаменателю и сокращение дроби.
    Ответ и отображение: целая часть, числитель, знаменатель (три поля).
    difficulty 1: приведение — знам. исходной 1-значный, новый 2-значный; сокращение — 2-значные.
    difficulty 2: приведение — знам. исходной 1-значный, новый 3-значный; сокращение — 2–3-значные.
    difficulty 3: приведение — знам. исходной 3-значный, новый 2-значный; сокращение — 3-значные.
    """
    task_type = random.choice(["to_denominator", "reduce"])
    points = 12 + difficulty * 4

    if task_type == "to_denominator":
        # Приведение дроби к новому знаменателю
        if difficulty == 1:
            # Исходный знаменатель 2–8, новый не больше 36
            b = random.randint(2, 8)
            k_min = 2
            k_max = max(2, 36 // b)
            k = random.randint(k_min, k_max)
            new_den = b * k
        elif difficulty == 2:
            # Исходный знаменатель 2–9, новый не больше 60
            b = random.randint(2, 9)
            k_min = 3
            k_max = max(3, 60 // b)
            k = random.randint(k_min, k_max)
            new_den = b * k
        else:
            # Исходный знаменатель 6–12, новый не больше 72
            b = random.randint(6, 12)
            k_min = 2
            k_max = max(2, 72 // b)
            k = random.randint(k_min, k_max)
            new_den = b * k

        a = random.randint(1, b - 1)
        attempts = 0
        while gcd(a, b) != 1 and attempts < 30:
            a = random.randint(1, b - 1)
            attempts += 1
        new_num = a * k

        # Ответ — дробь с указанным знаменателем (числитель и знаменатель), т.е. new_num/new_den
        correct_answer = f"{new_num}|{new_den}"

        # Отображение исходной дроби вертикально (как на изображении)
        int_a = a // b
        num_a = a % b
        den_a = b
        frac_html = _format_fraction_html(int_a, num_a, den_a)
        description = (
            f"Приведите дробь {frac_html} к дроби со знаменателем {new_den}. "
            f"В ответ укажите числитель и знаменатель."
        )
        return {
            "title": "Основное свойство дроби",
            "description": description,
            "correct_answer": correct_answer,
            "points": points,
            "answer_type": "fraction",
            "_meta": {"a": a, "b": b, "new_num": new_num, "new_den": new_den},
        }

    # Сокращение дроби
    if difficulty == 1:
        q = random.randint(3, 12)
        p = random.randint(1, q - 1)
        while gcd(p, q) != 1:
            p = random.randint(1, q - 1)
        k = random.randint(2, 4)
        a, b = p * k, q * k
    elif difficulty == 2:
        q = random.randint(4, 16)
        p = random.randint(1, q - 1)
        while gcd(p, q) != 1:
            p = random.randint(1, q - 1)
        k = random.randint(2, 6)
        a, b = p * k, q * k
    else:
        q = random.randint(6, 18)
        p = random.randint(1, q - 1)
        while gcd(p, q) != 1:
            p = random.randint(1, q - 1)
        k = random.randint(3, 6)
        a, b = p * k, q * k

    # Ответ — только числитель и знаменатель несократимой дроби p/q
    correct_answer = f"{p}|{q}"

    frac_html = _format_fraction_html(a // b, a % b, b)
    description = (
        f"Сократите дробь {frac_html}. "
        f"В ответ укажите числитель и знаменатель полученной несократимой дроби."
    )
    return {
        "title": "Основное свойство дроби",
        "description": description,
        "correct_answer": correct_answer,
        "points": points,
        "answer_type": "fraction",
        "_meta": {"a": a, "b": b, "p": p, "q": q},
    }


def generate_common_denominator_task(difficulty: int) -> Dict[str, Any]:
    """Генератор «Общий знаменатель»: две дроби, в ответ — две дроби с наименьшим общим знаменателем.
    Ответ: num1|den|num2|den (числитель первой, общий знам., числитель второй, общий знам.).
    difficulty 1: знаменатели взаимно простые, от 2 до 20.
    difficulty 2: знаменатели не взаимно простые, от 20 до 99.
    difficulty 3: знаменатели не взаимно простые, от 100 до 1000.
    """
    points = 14 + difficulty * 4
    max_attempts = 100
    for _ in range(max_attempts):
        if difficulty == 1:
            b = random.randint(2, 10)
            d = random.randint(2, 10)
            if b == d or gcd(b, d) != 1:
                continue
            lcd_cap = 40
        elif difficulty == 2:
            b = random.randint(4, 16)
            d = random.randint(4, 16)
            if b == d or gcd(b, d) == 1:
                continue
            lcd_cap = 48
        else:
            b = random.randint(6, 18)
            d = random.randint(6, 18)
            if b == d or gcd(b, d) == 1:
                continue
            lcd_cap = 72

        a = random.randint(1, b - 1)
        c = random.randint(1, d - 1)
        if gcd(a, b) != 1 or gcd(c, d) != 1:
            continue
        common_den = lcm(b, d)
        if common_den > lcd_cap or common_den == b or common_den == d:
            continue
        num1 = a * (common_den // b)
        num2 = c * (common_den // d)
        correct_answer = f"{num1}|{common_den}|{num2}|{common_den}"

        frac1_html = _format_fraction_html(a // b, a % b, b)
        frac2_html = _format_fraction_html(c // d, c % d, d)
        description = "Приведите к наименьшему общему знаменателю. В ответ укажите новые дроби в полях ниже."
        return {
            "title": "Общий знаменатель",
            "description": description,
            "correct_answer": correct_answer,
            "points": points,
            "answer_type": "common_denominator",
            "display_frac1": frac1_html,
            "display_frac2": frac2_html,
            "_meta": {"a": a, "b": b, "c": c, "d": d, "common_den": common_den, "num1": num1, "num2": num2},
        }
    # фоллбек
    return generate_common_denominator_task(min(difficulty, 2))


def generate_proper_improper_fraction_task(difficulty: int) -> Dict[str, Any]:
    """Генератор «Правильные/неправильные дроби».
    Два типа заданий наугад:
    1) Смешанное число (целая + правильная несократимая дробь) -> представить в виде неправильной дроби. Ответ: num|den.
    2) Неправильная несократимая дробь -> выделить целую и дробную часть (смешанное число). Ответ: int|num|den.
    Уровень 1: целая 1–10, числитель и знаменатель 1–20.
    Уровень 2: целая 11–20, числитель и знаменатель 21–50.
    Уровень 3: целая от 21, числитель и знаменатель от 51.
    """
    task_type = random.choice(["mixed_to_improper", "improper_to_mixed"])
    points = 12 + difficulty * 4

    if difficulty == 1:
        int_lo, int_hi = 1, 5
        den_lo, den_hi = 2, 8
    elif difficulty == 2:
        int_lo, int_hi = 2, 8
        den_lo, den_hi = 3, 12
    else:
        int_lo, int_hi = 3, 10
        den_lo, den_hi = 4, 15

    if task_type == "mixed_to_improper":
        # Смешанное число -> неправильная дробь
        int_part = random.randint(int_lo, int_hi)
        den = random.randint(den_lo, den_hi)
        num = random.randint(1, den - 1)
        attempts = 0
        while gcd(num, den) != 1 and attempts < 30:
            num = random.randint(1, den - 1)
            attempts += 1
        improper_num = int_part * den + num
        improper_den = den
        correct_answer = f"{improper_num}|{improper_den}"
        frac_html = _format_fraction_html(int_part, num, den)
        description = f"Представьте смешанное число {frac_html} в виде неправильной дроби."
        return {
            "title": "Правильные/неправильные дроби",
            "description": description,
            "correct_answer": correct_answer,
            "points": points,
            "answer_type": "fraction",
            "_meta": {"task_type": "mixed_to_improper", "int_part": int_part, "num": num, "den": den},
        }

    # improper_to_mixed: неправильная дробь -> смешанное число (num > den, дробь не целое число)
    for _ in range(100):
        den = random.randint(max(2, den_lo), den_hi)
        if den < 2:
            continue
        num_lo = den * int_lo + 1
        num_hi = den * (int_hi + 1) - 1
        num_hi = max(num_hi, num_lo)
        num = random.randint(num_lo, num_hi)
        if num % den == 0:
            continue
        attempts = 0
        while gcd(num, den) != 1 and attempts < 50:
            num = random.randint(num_lo, num_hi)
            if num % den == 0:
                break
            attempts += 1
        if gcd(num, den) != 1 or num % den == 0:
            continue
        int_part = num // den
        rem_num = num % den
        rem_den = den
        correct_answer = f"{int_part}|{rem_num}|{rem_den}"
        frac_html = _format_fraction_html(0, num, den)
        description = "Выделите целую и дробную часть. Представьте неправильную дробь в виде смешанного числа."
        return {
            "title": "Правильные/неправильные дроби",
            "description": description,
            "correct_answer": correct_answer,
            "points": points,
            "answer_type": "mixed_fraction",
            "display_frac": frac_html,
            "_meta": {"task_type": "improper_to_mixed", "num": num, "den": den},
        }
    return generate_proper_improper_fraction_task(difficulty)


def _to_mixed_irreducible(num: int, den: int) -> Tuple[int, int, int]:
    """Привести дробь num/den к несократимому виду и выделить целую часть. Возвращает (целая, числитель, знаменатель)."""
    if den <= 0:
        den = 1
    g = gcd(num, den)
    num, den = num // g, den // g
    if den < 0:
        num, den = -num, -den
    int_part = num // den
    rem_num = num % den
    rem_den = den
    return int_part, rem_num, rem_den


def generate_add_sub_fractions_task(difficulty: int) -> Dict[str, Any]:
    """Генератор «Сложение и вычитание дробей» для битвы за территорию.
    Сумма или разность двух обыкновенных дробей. Разность — только положительная.
    Ответ: несократимая дробь с выделенной целой частью (int|num|den).
    На каждом шаге числитель и знаменатель не более двух знаков (≤ 99).
    1 уровень: одинаковые знаменатели (2–20).
    2 уровень: взаимно простые знаменатели, b,d до 9, b*d ≤ 99.
    3 уровень: разные не взаимно простые знаменатели, b,d до 11, b*d ≤ 99.
    """
    instruction = "Вычислите выражение выше. В ответе укажите несократимую дробь и выделите целую часть, если это возможно."
    points = 12 + difficulty * 4
    is_sum = random.choice([True, False])

    if difficulty == 1:
        # Одинаковые знаменатели: результат (a±c)/b, нужны a±c ≤ 99 и b ≤ 99
        a = c = 1
        b = 5
        num = 2
        for _ in range(80):
            b = random.randint(3, min(20, MAX_FRAC_NUM_DEN))
            coprime = [n for n in range(1, b) if gcd(n, b) == 1]
            if len(coprime) < 2:
                continue
            if is_sum:
                a, c = random.sample(coprime, 2)
                if a + c > MAX_FRAC_NUM_DEN:
                    continue
                num = a + c
            else:
                a = random.choice([n for n in coprime if n >= 2] or coprime)
                smaller = [n for n in coprime if n < a]
                if not smaller:
                    continue
                c = random.choice(smaller)
                num = a - c
            d = b
            den = b
            break
        else:
            a, b, c, d = (2, 5, 1, 5) if is_sum else (4, 5, 1, 5)
            num = a + c if is_sum else a - c
            den = b
    elif difficulty == 2:
        # Взаимно простые знаменатели: b*d ≤ 99, a*d + c*b ≤ 99. Уровень 2 — знаменатели до 9.
        ok = False
        den_max = 9
        for _ in range(100):
            b = random.randint(2, den_max)
            d = random.randint(2, den_max)
            if gcd(b, d) != 1 or b * d > MAX_FRAC_NUM_DEN:
                continue
            a = random.randint(1, b - 1)
            c = random.randint(1, d - 1)
            if gcd(a, b) != 1 or gcd(c, d) != 1:
                continue
            if is_sum:
                num = a * d + c * b
                if num > MAX_FRAC_NUM_DEN:
                    continue
            else:
                if a * d <= c * b:
                    a, c = c, a
                    b, d = d, b
                num = a * d - c * b
                if num > MAX_FRAC_NUM_DEN or num <= 0:
                    continue
            den = b * d
            ok = True
            break
        if not ok:
            b, d = 4, 9
            a_max = min(b - 1, (MAX_FRAC_NUM_DEN - b) // d)
            a = random.randint(1, max(1, a_max))
            c_max = min(d - 1, (MAX_FRAC_NUM_DEN - a * d) // b)
            c = random.randint(1, max(1, c_max))
            if is_sum:
                num = a * d + c * b
                den = b * d
            else:
                if a * d <= c * b:
                    a, c = c, a
                    b, d = d, b
                num = a * d - c * b
                den = b * d
    else:
        # Уровень 3: три дроби (+/−), пример: 2/3 + 1/4 − 1/6
        for _ in range(200):
            fracs = []
            for _f in range(3):
                den = random.randint(2, 11)
                num = random.randint(1, den - 1)
                if gcd(num, den) != 1:
                    continue
                fracs.append((num, den))
            if len(fracs) != 3:
                continue
            values = [Fraction(n, d) for n, d in fracs]
            if len(set(values)) < 3:
                continue
            ops3 = [random.choice(["+", "-"]) for _ in range(2)]
            if all(o == "-" for o in ops3):
                ops3[0] = "+"
            result = values[0]
            ok_mid = True
            for idx, op3 in enumerate(ops3):
                f_next = values[idx + 1]
                if op3 == "+":
                    result += f_next
                else:
                    result -= f_next
                if result <= 0:
                    ok_mid = False
                    break
                if result.numerator > MAX_FRAC_NUM_DEN or result.denominator > MAX_FRAC_NUM_DEN:
                    ok_mid = False
                    break
            if not ok_mid or result <= 0 or result in values:
                continue
            a, b = fracs[0]
            c, d = fracs[1]
            e_num, f_den = fracs[2]
            int_part, rem_num, rem_den = _to_mixed_irreducible(result.numerator, result.denominator)
            operands_mixed = [(0, a, b), (0, c, d), (0, e_num, f_den)]
            expr_html = _build_multi_frac_expr_html(operands_mixed, ops3)
            return {
                "title": "Сложение и вычитание дробей",
                "description": instruction,
                "correct_answer": f"{int_part}|{rem_num}|{rem_den}",
                "points": points,
                "answer_type": "add_sub_fractions",
                "display_frac1": expr_html,
                "display_frac2": "",
                "display_operator": "",
                "int_part_zero": (int_part == 0),
                "multi_frac_expression": True,
                "_meta": {"three_fracs": True, "ops": ops3},
            }
        # запасной вариант — две дроби
        b = 6
        d = 9
        a, c = 2, 1
        num = a * d + c * b
        den = b * d

    int_part, rem_num, rem_den = _to_mixed_irreducible(num, den)
    correct_answer = f"{int_part}|{rem_num}|{rem_den}"

    frac1_html = _format_fraction_html(0, a, b)
    frac2_html = _format_fraction_html(0, c, d)
    description = instruction

    return {
        "title": "Сложение и вычитание дробей",
        "description": description,
        "correct_answer": correct_answer,
        "points": points,
        "answer_type": "add_sub_fractions",
        "display_frac1": frac1_html,
        "display_frac2": frac2_html,
        "display_operator": "+" if is_sum else "−",
        "int_part_zero": (int_part == 0),
        "_meta": {"a": a, "b": b, "c": c, "d": d, "is_sum": is_sum},
    }


def generate_mul_div_fractions_task(difficulty: int) -> Dict[str, Any]:
    """Генератор «Умножение и деление дробей» для битвы за территорию.
    Умножение или деление двух обыкновенных дробей; на ур. 2 — дробь × целое; на ур. 3 — цепочка из 3 множителей.
    Ответ: несократимая дробь с целой частью (int|num|den). Промежуточные числитель/знаменатель ≤ 99.
    """
    instruction = "Вычислите выражение выше. В ответе укажите несократимую дробь и выделите целую часть, если это возможно."
    points = 12 + difficulty * 4

    if difficulty == 3:
        # Цепочка: дробь × смешанное ÷ дробь (пример: 2/3 × 1 1/2 ÷ 5/6)
        den_lo, den_hi = 2, 9
        int_max = 2
        for _ in range(200):
            def _one_mixed() -> Tuple[int, int, int]:
                den = random.randint(den_lo, den_hi)
                num = random.randint(1, den - 1)
                while gcd(num, den) != 1:
                    num = random.randint(1, den - 1)
                return random.randint(0, int_max), num, den

            mixed = [_one_mixed() for _ in range(3)]
            ops_chain = ["*", ":"]
            fracs = [_mixed_to_fraction(i, n, d) for i, n, d in mixed]
            if any(f == 1 for f in fracs) or len(set(fracs)) < 3:
                continue
            try:
                result, within = _eval_chain_check_max_digits(fracs, ops_chain, MAX_FRAC_NUM_DEN)
            except ZeroDivisionError:
                continue
            if not within or result <= 0 or result in fracs:
                continue
            int_part, rem_num, rem_den = _to_mixed_irreducible(result.numerator, result.denominator)
            expr_html = _build_multi_frac_expr_html(mixed, ops_chain)
            return {
                "title": "Умножение и деление дробей",
                "description": instruction,
                "correct_answer": f"{int_part}|{rem_num}|{rem_den}",
                "points": points,
                "answer_type": "add_sub_fractions",
                "display_frac1": expr_html,
                "display_frac2": "",
                "display_operator": "",
                "int_part_zero": (int_part == 0),
                "multi_frac_expression": True,
                "_meta": {"chain": True},
            }

    is_mul = random.choice([True, False])
    if difficulty == 1:
        low, high = 2, 5
    elif difficulty == 2:
        low, high = 2, 7
    else:
        low, high = 2, 9

    use_whole = difficulty == 2 and is_mul and random.random() < 0.45
    frac2_is_whole = False
    whole_c = 0

    for _ in range(100):
        a = random.randint(low, high)
        b = random.randint(low, high)
        if a == b or gcd(a, b) != 1:
            continue
        if use_whole:
            whole_c = random.randint(2, min(9, MAX_FRAC_NUM_DEN // max(1, a)))
            c = whole_c
            d = 1
            num = a * c
            den = b
            frac2_is_whole = True
        else:
            c = random.randint(low, high)
            d = random.randint(low, high)
            if c == d or gcd(c, d) != 1:
                continue
            if a == c and b == d:
                continue
            if is_mul:
                num = a * c
                den = b * d
            else:
                num = a * d
                den = b * c
        if num <= MAX_FRAC_NUM_DEN and den <= MAX_FRAC_NUM_DEN and den > 0:
            break
    else:
        a, b, c, d = 2, 3, 4, 5
        if is_mul:
            num, den = a * c, b * d
        else:
            num, den = a * d, b * c
        if den <= 0:
            den = 1

    if den <= 0:
        den = 1
    int_part, rem_num, rem_den = _to_mixed_irreducible(num, den)
    correct_answer = f"{int_part}|{rem_num}|{rem_den}"

    frac1_html = _format_fraction_html(0, a, b)
    if frac2_is_whole:
        frac2_html = f'<span class="frac-int-only">{whole_c}</span>'
    else:
        frac2_html = _format_fraction_html(0, c, d)

    return {
        "title": "Умножение и деление дробей",
        "description": instruction,
        "correct_answer": correct_answer,
        "points": points,
        "answer_type": "add_sub_fractions",
        "display_frac1": frac1_html,
        "display_frac2": frac2_html,
        "display_operator": "×" if is_mul else "÷",
        "int_part_zero": (int_part == 0),
        "_meta": {"a": a, "b": b, "c": c, "d": d, "is_mul": is_mul, "whole": frac2_is_whole},
    }


def generate_mixed_numbers_task(difficulty: int) -> Dict[str, Any]:
    """Генератор «Смешанные числа» для битвы за территорию.
    Сложение, вычитание, умножение или деление двух смешанных чисел.
    Смешанное число: целая часть + правильная дробь (числитель/знаменатель).
    Ответ: несократимая дробь с целой частью, если есть (int|num|den).
    1 уровень: знаменатели 2–10, целые части 0–2.
    2 уровень: знаменатели 11–20, целые части 0–4.
    3 уровень: знаменатели 21–50, целые части 0–6.
    """
    instruction = "Вычислите выражение выше. В ответе укажите несократимую дробь и выделите целую часть, если это возможно."
    points = 12 + difficulty * 4

    if difficulty == 1:
        den_lo, den_hi = 2, 6
        int_max = 2
    elif difficulty == 2:
        den_lo, den_hi = 2, 8
        int_max = 3
    else:
        den_lo, den_hi = 3, 9
        int_max = 3

    def one_mixed(max_int: int) -> Tuple[int, int, int]:
        b = random.randint(den_lo, den_hi)
        a = random.randint(1, b - 1)
        g = gcd(a, b)
        while g != 1 and b > 1:
            a = random.randint(1, b - 1)
            g = gcd(a, b)
        if difficulty >= 3:
            int_p = random.randint(1, max_int)
        elif difficulty == 2:
            int_p = random.randint(0, max_int)
        else:
            int_p = random.randint(0, max_int)
        return int_p, a, b

    op = "add"
    i1 = n1 = d1 = i2 = n2 = d2 = 1
    num1 = num2 = 1
    res_num, res_den = 1, 1
    for _ in range(80):
        op = random.choice(["add", "sub", "mul", "div"])
        # Умножение и деление смешанных чисел держим на маленьких целых частях
        use_int = 1 if op in ("mul", "div") else int_max
        i1, n1, d1 = one_mixed(use_int)
        i2, n2, d2 = one_mixed(use_int)
        if i1 == 0 and i2 == 0:
            continue
        if difficulty >= 3 and (i1 == 0 or i2 == 0):
            continue
        num1 = i1 * d1 + n1
        num2 = i2 * d2 + n2
        if op in ("div", "sub") and num1 * d2 == num2 * d1:
            continue
        if op == "add":
            res_num = num1 * d2 + num2 * d1
            res_den = d1 * d2
        elif op == "sub":
            if num1 * d2 < num2 * d1:
                num1, num2, d1, d2 = num2, num1, d2, d1
                i1, n1, i2, n2 = i2, n2, i1, n1
            res_num = num1 * d2 - num2 * d1
            res_den = d1 * d2
        elif op == "mul":
            res_num = num1 * num2
            res_den = d1 * d2
        else:
            res_num = num1 * d2
            res_den = d1 * num2
        if res_den <= 0 or res_num <= 0:
            continue
        if max(res_num, res_den, num1, num2) <= 120:
            break
    else:
        op = "add"
        i1, n1, d1 = 1, 1, 2
        i2, n2, d2 = 2, 1, 3
        num1, num2 = 3, 7
        res_num, res_den = 3 * 3 + 7 * 2, 6

    int_part, rem_num, rem_den = _to_mixed_irreducible(res_num, res_den)
    correct_answer = f"{int_part}|{rem_num}|{rem_den}"

    frac1_html = _format_fraction_html(i1, n1, d1)
    frac2_html = _format_fraction_html(i2, n2, d2)
    op_char = {"add": "+", "sub": "−", "mul": "×", "div": "÷"}[op]

    return {
        "title": "Смешанные числа",
        "description": instruction,
        "correct_answer": correct_answer,
        "points": points,
        "answer_type": "add_sub_fractions",
        "display_frac1": frac1_html,
        "display_frac2": frac2_html,
        "display_operator": op_char,
        "int_part_zero": (int_part == 0),
        "_meta": {"i1": i1, "n1": n1, "d1": d1, "i2": i2, "n2": n2, "d2": d2, "op": op},
    }


def generate_part_of_whole_word_task(difficulty: Optional[int] = None) -> Dict[str, Any]:
    """Усложнённые текстовые задачи на 'часть от целого' (в т.ч. многошаговые)."""

    if difficulty == 1:
        variants = ["simple_part"]
    elif difficulty == 2:
        variants = ["simple_part", "remaining_after_part", "remove_from_fraction"]
    elif difficulty == 3:
        variants = ["remaining_after_part", "price_change", "remove_from_fraction", "rectangle", "two_step_remaining"]
    else:
        variants = ["simple_part", "remaining_after_part", "price_change", "remove_from_fraction", "rectangle", "two_step_remaining"]

    variant = random.choice(variants)
    title = random.choice(PART_OF_WHOLE_TITLES) + f" #{random.randint(1, 1000)}"

    if variant == "simple_part":
        den_max = 6 if difficulty == 1 else 8
        n, d = _rand_coprime_fraction(2, den_max)
        total_hi = 48 if difficulty == 1 else (96 if difficulty == 2 else 144)
        total = _pick_multiple(d, 12 if difficulty == 1 else 24, total_hi)
        part = total * n // d
        unit, obj = random.choice([
            ("кг", "яблок"),
            ("шт.", "яблок"),
            ("кг", "конфет"),
            ("шт.", "конфет"),
            ("л", "сока"),
            ("руб.", "денег"),
        ])
        description = (
            f"Дано {total} {unit} {obj}. Найдите {n}/{d} от этого количества. "
            f"В ответ укажите только число без единиц измерения"
        )
        points = 18
        return {"title": title, "description": description, "correct_answer": str(part), "points": points * 2, "_meta": {"variant": variant, "n": n, "d": d, "total": total, "ans": part}}

    if variant == "remaining_after_part":
        n, d = _rand_coprime_fraction(2, 8)
        total = _pick_multiple(d, 24, 96)
        remaining = total * (d - n) // d
        unit, obj = random.choice([
            ("кг", "овощей"),
            ("кг", "фруктов"),
            ("л", "воды"),
            ("шт.", "карандашей"),
        ])
        action = random.choice(["потратили", "продали", "израсходовали", "убрали"])
        description = (
            f"Было {total} {unit} {obj}. {action.capitalize()} {n}/{d} от всего количества. "
            f"Сколько осталось? В ответ укажите только число без единиц измерения"
        )
        points = 20
        return {"title": title, "description": description, "correct_answer": str(remaining), "points": points * 2, "_meta": {"variant": variant, "n": n, "d": d, "total": total, "ans": remaining}}

    if variant == "price_change":
        # Цена снизилась на n1/d1 от исходной, затем выросла на n2/d2 от новой
        n1, d1 = _rand_coprime_fraction(2, 6)
        n2, d2 = _rand_coprime_fraction(2, 6)
        # Чтобы всё было целым: price кратна d1, а после снижения кратна d2
        base = _pick_multiple(d1, 40, 180)
        after_down = base * (d1 - n1) // d1
        # подгоняем base, чтобы after_down делился на d2
        attempts = 0
        while after_down % d2 != 0 and attempts < 80 and base <= 180:
            base += d1
            after_down = base * (d1 - n1) // d1
            attempts += 1
        if after_down % d2 != 0 or base > 180:
            return generate_part_of_whole_word_task(difficulty=difficulty)
        after_up = after_down + (after_down * n2 // d2)
        description = (
            f"Стоимость товара снизилась на {n1}/{d1}, а затем подорожала на {n2}/{d2} от новой стоимости. "
            f"Найдите итоговую стоимость, если вначале товар стоил {base} руб. "
            f"В ответ укажите только число"
        )
        points = 24
        return {"title": title, "description": description, "correct_answer": str(after_up), "points": points * 2, "_meta": {"variant": variant, "n1": n1, "d1": d1, "n2": n2, "d2": d2, "base": base, "ans": after_up}}

    if variant == "remove_from_fraction":
        total = random.randint(24, 72)
        n, d = _rand_coprime_fraction(2, 8)
        total = _pick_multiple(d, max(24, total), 96)
        red = total * n // d
        if red < 2:
            return generate_part_of_whole_word_task(difficulty=difficulty)
        removed = random.randint(1, min(8, red - 1))
        remaining = red - removed
        description = (
            f"В коробке {total} {_ru_count_word(total, 'карандаш', 'карандаша', 'карандашей')}, "
            f"{n}/{d} — красные. Убрали {removed} {_ru_count_word(removed, 'красный', 'красных', 'красных')}. "
            f"Сколько красных осталось? В ответ укажите только число"
        )
        points = 22
        return {"title": title, "description": description, "correct_answer": str(remaining), "points": points * 2, "_meta": {"variant": variant, "total": total, "n": n, "d": d, "removed": removed, "ans": remaining}}

    if variant == "rectangle":
        n, d = random.choice([(7, 4), (5, 3), (3, 2), (4, 3), (5, 4)])
        width = _pick_multiple(d, 12, 36)  # длина больше ширины и остаётся целой
        length = width * n // d
        perim = 2 * (width + length)
        description = (
            f"Ширина прямоугольника {width} м, а длина составляет {n}/{d} его ширины. "
            f"Найдите периметр прямоугольника. В ответ укажите только число"
        )
        points = 24
        return {"title": title, "description": description, "correct_answer": str(perim), "points": points * 2, "_meta": {"variant": variant, "width": width, "n": n, "d": d, "ans": perim}}

    if variant == "two_step_remaining":
        n1, d1 = random.choice([(2, 5), (1, 3), (3, 5)])
        n2, d2 = random.choice([(1, 3), (1, 4), (2, 5)])
        for _ in range(80):
            total = random.randint(30, 90)
            total = _pick_multiple(d1, max(30, total), 120)
            after_first = total * (d1 - n1) // d1
            if after_first <= 0 or after_first % d2 != 0:
                continue
            taken_second = after_first * n2 // d2
            remaining = after_first - taken_second
            if remaining <= 0:
                continue
            description = (
                f"В книге {total} {_ru_count_word(total, 'страница', 'страницы', 'страниц')}. Сначала прочитали {n1}/{d1} всех страниц, "
                f"затем {n2}/{d2} от оставшихся. Сколько страниц осталось прочитать? "
                f"В ответ укажите только число"
            )
            points = 26
            return {
                "title": title,
                "description": description,
                "correct_answer": str(remaining),
                "points": points * 2,
                "_meta": {"variant": variant, "total": total, "remaining": remaining},
            }
        return generate_part_of_whole_word_task(difficulty=2)

    return generate_part_of_whole_word_task(difficulty=difficulty or 1)


def generate_whole_from_part_word_task(difficulty: Optional[int] = None) -> Dict[str, Any]:
    """Усложнённые задачи: найти исходное целое по части/результату."""

    if difficulty == 1:
        return generate_part_of_whole_word_task(difficulty=1)
    if difficulty == 2:
        variant = random.choice(["classic_part", "classic_remaining"])
    else:
        variant = random.choice(["classic_part", "classic_remaining", "reverse_operations"])
    title = random.choice(WHOLE_FROM_PART_TITLES) + f" #{random.randint(1, 1000)}"

    if variant == "classic_part":
        n, d = _rand_coprime_fraction(2, 8)
        total = _pick_multiple(d, 24, 120)
        part = total * n // d
        obj = random.choice(["яблок", "книг", "рублей", "карандашей"])
        action = random.choice(["продали", "потратили", "использовали", "убрали"])
        description = (
            f"Сначала было некоторое количество {obj}. Потом {action} {part}. "
            f"Это {n}/{d} от всего количества. Сколько было всего? "
            f"В ответ укажите только число"
        )
        points = 24
        return {"title": title, "description": description, "correct_answer": str(total), "points": points * 2, "_meta": {"variant": variant, "n": n, "d": d, "total": total, "part": part, "ans": total}}

    if variant == "classic_remaining":
        n, d = _rand_coprime_fraction(2, 8)
        total = _pick_multiple(d, 24, 120)
        rem_num = d - n
        rem_den = d
        g = gcd(rem_num, rem_den)
        rem_num //= g
        rem_den //= g
        remaining = total * rem_num // rem_den
        obj_forms = random.choice([
            ("фрукт", "фрукта", "фруктов"),
            ("карандаш", "карандаша", "карандашей"),
            ("рубль", "рубля", "рублей"),
            ("книга", "книги", "книг"),
        ])
        description = (
            f"После изменений осталось {remaining} {_ru_count_word(remaining, *obj_forms)}. "
            f"Это {rem_num}/{rem_den} от всего количества. "
            f"Сколько было всего? В ответ укажите только число"
        )
        points = 26
        return {"title": title, "description": description, "correct_answer": str(total), "points": points * 2, "_meta": {"variant": variant, "rem_num": rem_num, "rem_den": rem_den, "remaining": remaining, "ans": total}}

    # reverse_operations (пример из запроса)
    # x*mul -> берём n/d -> получаем res
    mul = random.randint(2, 9)
    n, d = _rand_coprime_fraction(2, 10)
    # подбираем x, чтобы res был целым и "приятным"
    x = random.randint(4, 24)
    value = x * mul
    if (value * n) % d != 0:
        # корректируем x кратностью d
        x = _pick_multiple(d, 4, 36)
        value = x * mul
    res = value * n // d
    description = (
        f"Число умножили на {mul}, затем взяли {n}/{d} от результата и получили {res}. "
        f"Какое было число? В ответ укажите только число"
    )
    points = 28
    return {"title": title, "description": description, "correct_answer": str(x), "points": points * 2, "_meta": {"variant": variant, "mul": mul, "n": n, "d": d, "res": res, "ans": x}}

def generate_part_fraction_word_task(difficulty: Optional[int] = None) -> Dict[str, Any]:
    """Усложнённая задача: какую часть составляет одна группа от другой/от общего (ответ — несократимая дробь)."""
    def plural_ru(n: int, one: str, two: str, five: str) -> str:
        # one: 1 (книга), two: 2-4 (книги), five: 5+ (книг)
        n_abs = abs(n)
        n10 = n_abs % 10
        n100 = n_abs % 100
        if 11 <= n100 <= 14:
            return five
        if n10 == 1:
            return one
        if 2 <= n10 <= 4:
            return two
        return five

    contexts = [
        {
            "place": "В классе",
            "total_forms": ("ученик", "ученика", "учеников"),
            "cat1_forms": ("мальчик", "мальчика", "мальчиков"),
            "cat1_nom": "мальчики",
            "cat1_gen": "мальчиков",
            "cat2_nom": "девочки",
        },
        {
            "place": "В коробке",
            "total_forms": ("конфета", "конфеты", "конфет"),
            "cat1_forms": ("шоколадная конфета", "шоколадные конфеты", "шоколадных конфет"),
            "cat1_acc": ("шоколадную конфету", "шоколадные конфеты", "шоколадных конфет"),
            "cat1_nom": "шоколадные конфеты",
            "cat1_gen": "шоколадных конфет",
            "cat2_nom": "карамельные конфеты",
        },
        {
            "place": "В корзине",
            "total_forms": ("яблоко", "яблока", "яблок"),
            "cat1_forms": ("красное яблоко", "красных яблока", "красных яблок"),
            "cat1_acc": ("красное яблоко", "красных яблока", "красных яблок"),
            "cat1_nom": "красные яблоки",
            "cat1_gen": "красных яблок",
            "cat2_nom": "зелёные яблоки",
        },
        {
            "place": "В библиотеке",
            "total_forms": ("книга", "книги", "книг"),
            "cat1_forms": ("учебник", "учебника", "учебников"),
            "cat1_acc": ("учебник", "учебника", "учебников"),
            "cat1_nom": "учебники",
            "cat1_gen": "учебников",
            "cat2_nom": "художественные книги",
        },
    ]

    ctx = random.choice(contexts)
    if difficulty == 1:
        total0 = random.randint(12, 60)
        change = False
    else:
        total0 = random.randint(20, 120)
        change = difficulty >= 2 and (difficulty >= 3 or random.random() < 0.35)
    part10 = random.randint(1, total0 - 1)

    total_one, total_two, total_five = ctx["total_forms"]
    cat1_one, cat1_two, cat1_five = ctx["cat1_forms"]

    # Усложнение: возможны изменения (добавили/убрали) ТОЛЬКО первой категории
    delta = 0
    total = total0
    part1 = part10
    if change:
        # меняем только первую категорию и общий итог
        delta = random.randint(-min(10, part1 - 1), min(12, (total - part1) - 1))
        if delta == 0:
            delta = 1
        part1_new = part1 + delta
        total_new = total + delta
        if part1_new <= 0 or part1_new >= total_new:
            change = False
        else:
            part1, total = part1_new, total_new

    # 1) спрашиваем долю первой группы
    # 2) спрашиваем долю второй группы (оставшихся)
    ask_complement = random.random() < 0.4

    if ask_complement:
        asked_nom = ctx["cat2_nom"]
        asked_count = total - part1
        points = 14
    else:
        asked_nom = ctx["cat1_nom"]
        asked_count = part1
        points = 12

    g = gcd(asked_count, total)
    num = asked_count // g
    den = total // g

    title = random.choice(PART_FRACTION_TITLES) + f" #{random.randint(1, 1000)}"
    total_phrase = plural_ru(total0, total_one, total_two, total_five)
    part1_phrase0 = plural_ru(part10, cat1_one, cat1_two, cat1_five)
    if change:
        delta_abs = abs(delta)
        if ctx["place"] == "В классе":
            if delta > 0:
                verb = "пришёл" if delta_abs == 1 else "пришло"
                change_sentence = f"Затем {verb} ещё {delta_abs} {plural_ru(delta_abs, cat1_one, cat1_two, cat1_five)}."
            else:
                verb = "ушёл" if delta_abs == 1 else "ушло"
                change_sentence = f"Затем {verb} {delta_abs} {plural_ru(delta_abs, cat1_one, cat1_two, cat1_five)}."
        else:
            acc_one, acc_two, acc_five = ctx.get("cat1_acc", (cat1_one, cat1_two, cat1_five))
            if delta > 0:
                change_sentence = f"Затем добавили ещё {delta_abs} {plural_ru(delta_abs, acc_one, acc_two, acc_five)}."
            else:
                change_sentence = f"Затем убрали {delta_abs} {plural_ru(delta_abs, acc_one, acc_two, acc_five)}."
        description = (
            f"{ctx['place']} было {total0} {total_phrase}, из них {part10} {part1_phrase0}. "
            f"{change_sentence} "
            f"Теперь всего стало {total} {plural_ru(total, total_one, total_two, total_five)}, "
            f"а {ctx['cat1_gen']} стало {part1}. "
            f"Какую часть всех {total_five} составляют {asked_nom}? "
            f"В ответ укажите несократимую дробь в формате 5/6 без пробелов"
        )
    else:
        description = (
            f"{ctx['place']} {total} {plural_ru(total, total_one, total_two, total_five)}, из них {part1} {plural_ru(part1, cat1_one, cat1_two, cat1_five)}. "
            f"Какую часть всех {total_five} составляют {asked_nom}? "
            f"В ответ укажите несократимую дробь в формате 5/6 без пробелов"
        )

    points *= 2
    return {
        "title": title,
        "description": description,
        "correct_answer": f"{num}/{den}",
        "points": points,
        "_meta": {"total": total, "asked_count": asked_count, "num": num, "den": den, "ask_complement": ask_complement, "changed": change, "delta": delta},
    }


def generate_territory_fraction_word_task(difficulty: int) -> Dict[str, Any]:
    """Генератор «Задачи на дроби» для битвы за территорию.
    Объединяет три типа: часть от целого, целое по части, какую часть составляет.
    Уровень 1: часть от целого (простые) + какую часть составляет.
    Уровень 2: целое по части, часть с остатком, какую часть (с изменениями).
    Уровень 3: все варианты, включая комбинированные.
    """
    difficulty = max(1, min(3, difficulty))
    if difficulty == 1:
        choice = random.choice(["part_of_whole", "part_fraction"])
    elif difficulty == 2:
        choice = random.choice(["whole_from_part", "part_of_whole", "part_fraction"])
    else:
        choice = random.choice(["part_of_whole", "whole_from_part", "part_fraction"])
    if choice == "part_of_whole":
        task = generate_part_of_whole_word_task(difficulty=difficulty)
    elif choice == "whole_from_part":
        task = generate_whole_from_part_word_task(difficulty=difficulty)
    else:
        task = generate_part_fraction_word_task(difficulty=difficulty)
    return {
        "title": "Задачи на дроби",
        "description": task["description"],
        "correct_answer": task["correct_answer"],
        "points": 12 + difficulty * 4,
        "_meta": task.get("_meta", {}),
    }


def generate_motion_task(motion_type: str, difficulty: int = 2) -> Dict:
    """Генерирует задачу на движение. Все входные данные и ответ — натуральные числа.
    Скорости и расстояния подобраны так, чтобы задачу можно было решить на листе.
    """
    difficulty = max(1, min(3, int(difficulty or 2)))
    speed_hi = 12 if difficulty == 1 else (20 if difficulty == 2 else 30)
    time_hi = 4 if difficulty == 1 else 6
    title = random.choice(MOTION_TITLES) + f" #{random.randint(1, 1000)}"

    def _pick_multiple(k: int, min_val: int, max_val: int) -> int:
        lo = (min_val + k - 1) // k
        hi = max_val // k
        if lo > hi:
            return k * max(1, lo)
        return k * random.randint(lo, hi)

    def _hours_word(n: int) -> str:
        # для текста, если нужно
        n10 = n % 10
        n100 = n % 100
        if 11 <= n100 <= 14:
            return "часов"
        if n10 == 1:
            return "час"
        if 2 <= n10 <= 4:
            return "часа"
        return "часов"

    # Встречное движение
    if motion_type == "meet":
        v1 = random.randint(4, speed_hi)
        v2 = random.randint(4, speed_hi)
        variant = random.random()
        if variant < 0.45:
            # Найти расстояние
            t = random.randint(1, time_hi)
            s = (v1 + v2) * t
            description = (
                f"Из двух пунктов навстречу друг другу одновременно выехали два автомобиля. "
                f"Скорость первого {v1} км/ч, скорость второго {v2} км/ч. "
                f"Сколько километров будет между пунктами, если они встретятся через {t} {_hours_word(t)}? "
                f"В ответ укажите только число"
            )
            correct_answer = str(s)
        elif variant < 0.8:
            # Найти время встречи
            sum_v = v1 + v2
            s = _pick_multiple(sum_v, sum_v, sum_v * time_hi)
            t = s // sum_v
            description = (
                f"Расстояние между двумя пунктами {s} км. "
                f"Навстречу друг другу одновременно выехали два автомобиля со скоростями {v1} км/ч и {v2} км/ч. "
                f"Через сколько часов они встретятся? В ответ укажите только число"
            )
            correct_answer = str(t)
        else:
            # Найти скорость второго по расстоянию/времени/скорости первого
            t = random.randint(2, time_hi)
            sum_v = v1 + v2
            s = sum_v * t
            description = (
                f"Два автомобиля выехали навстречу друг другу. Скорость первого {v1} км/ч. "
                f"Они встретились через {t} {_hours_word(t)}, а расстояние между пунктами равно {s} км. "
                f"Найдите скорость второго автомобиля (км/ч). В ответ укажите только число"
            )
            correct_answer = str(v2)
        points = 18

    # В противоположных направлениях (разъезжаются)
    elif motion_type == "opposite":
        v1 = random.randint(3, speed_hi)
        v2 = random.randint(3, speed_hi)
        variant = random.random()
        if variant < 0.55:
            t = random.randint(1, time_hi)
            dist = (v1 + v2) * t
            description = (
                f"Из пункта A одновременно в противоположных направлениях выехали два велосипедиста. "
                f"Скорость первого {v1} км/ч, скорость второго {v2} км/ч. "
                f"Какое расстояние будет между ними через {t} {_hours_word(t)}? В ответ укажите только число"
            )
            correct_answer = str(dist)
        elif variant < 0.85:
            sum_v = v1 + v2
            dist = _pick_multiple(sum_v, sum_v, sum_v * time_hi)
            t = dist // sum_v
            description = (
                f"Из пункта A в противоположных направлениях выехали два велосипедиста со скоростями "
                f"{v1} км/ч и {v2} км/ч. Через сколько часов расстояние между ними станет {dist} км? "
                f"В ответ укажите только число"
            )
            correct_answer = str(t)
        else:
            # Найти скорость одного по расстоянию/времени/скорости другого
            t = random.randint(2, time_hi)
            dist = (v1 + v2) * t
            description = (
                f"Из пункта A одновременно в противоположных направлениях выехали два велосипедиста. "
                f"Скорость второго {v2} км/ч. Через {t} {_hours_word(t)} расстояние между ними стало {dist} км. "
                f"Найдите скорость первого велосипедиста (км/ч). В ответ укажите только число"
            )
            correct_answer = str(v1)
        points = 18

    # Вдогонку
    elif motion_type == "catchup":
        # Подбираем так, чтобы время догонялки было целым
        attempts = 0
        while True:
            v_slow = random.randint(4, max(6, speed_hi // 2))
            v_fast = random.randint(v_slow + 2, v_slow + max(6, speed_hi // 2))
            delay = random.randint(1, 3)
            head_start = v_slow * delay
            rel = v_fast - v_slow
            if rel > 0 and head_start % rel == 0:
                t = head_start // rel
                if 1 <= t <= 8:
                    break
            attempts += 1
            if attempts > 200:
                # запасной простой вариант
                v_slow, v_fast, delay = 6, 10, 2
                head_start = v_slow * delay
                rel = v_fast - v_slow
                t = head_start // rel
                break

        variant = random.random()
        if variant < 0.45:
            description = (
                f"Из пункта A выехал велосипедист со скоростью {v_slow} км/ч. "
                f"Через {delay} {_hours_word(delay)} вслед за ним выехал мотоциклист со скоростью {v_fast} км/ч. "
                f"Через сколько часов после выезда мотоциклист догонит велосипедиста? В ответ укажите только число"
            )
            correct_answer = str(t)
        elif variant < 0.8:
            dist_to_catch = v_fast * t
            description = (
                f"Из пункта A выехал велосипедист со скоростью {v_slow} км/ч. "
                f"Через {delay} {_hours_word(delay)} вслед за ним выехал мотоциклист со скоростью {v_fast} км/ч. "
                f"Сколько километров проедет мотоциклист до момента, когда догонит велосипедиста? "
                f"В ответ укажите только число"
            )
            correct_answer = str(dist_to_catch)
        else:
            # Вариант: известно расстояние форы, найти время догонялки
            head_start = v_slow * delay
            description = (
                f"Мотоциклист едет со скоростью {v_fast} км/ч и догоняет велосипедиста со скоростью {v_slow} км/ч. "
                f"В момент старта мотоциклиста велосипедист был впереди на {head_start} км. "
                f"Через сколько часов мотоциклист догонит велосипедиста? В ответ укажите только число"
            )
            correct_answer = str(t)
        points = 20

    # По течению
    elif motion_type == "downstream":
        u = random.randint(1, 4)  # скорость течения
        v = random.randint(u + 3, u + 12)  # скорость лодки в стоячей воде
        t = random.randint(1, time_hi)
        v_down = v + u
        s = v_down * t

        variant = random.random()
        if variant < 0.5:
            description = (
                f"Скорость лодки в стоячей воде {v} км/ч, скорость течения {u} км/ч. "
                f"Лодка плыла по течению {t} {_hours_word(t)}. Какое расстояние (в км) она проплыла? "
                f"В ответ укажите только число"
            )
            correct_answer = str(s)
        else:
            # скорость в стоячей воде по известным s, t, u
            v_down_known = s // t
            v_still = v_down_known - u
            description = (
                f"Лодка плыла по течению {s} км за {t} {_hours_word(t)}. "
                f"Скорость течения {u} км/ч. Найдите скорость лодки в стоячей воде (км/ч). "
                f"В ответ укажите только число"
            )
            correct_answer = str(v_still)
        points = 22

    # Против течения
    elif motion_type == "upstream":
        u = random.randint(1, 4)
        v = random.randint(u + 4, u + 14)  # v > u обязательно
        t = random.randint(1, time_hi)
        v_up = v - u
        s = v_up * t

        variant = random.random()
        if variant < 0.5:
            description = (
                f"Скорость лодки в стоячей воде {v} км/ч, скорость течения {u} км/ч. "
                f"Лодка плыла против течения {t} {_hours_word(t)}. Какое расстояние (в км) она проплыла? "
                f"В ответ укажите только число"
            )
            correct_answer = str(s)
        else:
            v_up_known = s // t
            v_still = v_up_known + u
            description = (
                f"Лодка плыла против течения {s} км за {t} {_hours_word(t)}. "
                f"Скорость течения {u} км/ч. Найдите скорость лодки в стоячей воде (км/ч). "
                f"В ответ укажите только число"
            )
            correct_answer = str(v_still)
        points = 22

    else:
        # неизвестный тип
        return generate_motion_task(random.choice(["meet", "opposite", "catchup", "downstream", "upstream"]), difficulty)

    # Гарантия натуральности ответа
    if not correct_answer.isdigit() or int(correct_answer) <= 0:
        return generate_motion_task(motion_type, difficulty)

    points *= 2
    return {
        "title": title,
        "description": description,
        "correct_answer": correct_answer,
        "points": points,
        "_meta": {"motion_type": motion_type, "expected": int(correct_answer)},
    }


def generate_territory_motion_task(difficulty: int) -> Dict[str, Any]:
    """Генератор «Задачи на движение» для битвы за территорию.
    Использует те же типы задач, что и generate_motion_task; difficulty влияет на выбор типа:
    1 — встречное и в противоположных направлениях;
    2 — + вдогонку;
    3 — все типы (в т.ч. по течению / против течения).
    Ответ: одно число (текстовый ввод).
    """
    if difficulty == 1:
        motion_type = random.choice(["meet", "opposite"])
    elif difficulty == 2:
        motion_type = random.choice(["meet", "opposite", "catchup"])
    else:
        motion_type = random.choice(["catchup", "downstream", "upstream", "downstream", "upstream"])
    task = generate_motion_task(motion_type, difficulty)
    return {
        "title": "Задачи на движение",
        "description": task["description"],
        "correct_answer": task["correct_answer"],
        "points": 12 + difficulty * 4,
        "_meta": task.get("_meta", {}),
    }


def generate_simplify_x_expression_task() -> Dict[str, Any]:
    """
    Генерирует задание на упрощение выражения, состоящего только из одночленов с переменной x.

    Требования:
    - только переменная x (английская буква)
    - коэффициенты натуральные
    - при последовательном упрощении (слева направо) промежуточный коэффициент остаётся натуральным
    """
    # Усложнение: выражение содержит группы в скобках и множители.
    # ВАЖНО: это задания для детей, поэтому НЕ допускаем отрицательных одночленов
    # (никаких "-11y", "-3n" и т.п.). То есть внутри выражения используем только сложение
    # положительных одночленов (скобки и множители остаются).
    var = random.choice(list("xyzabcmnt"))  # разные латинские переменные

    def _term(c: int) -> str:
        return var if c == 1 else f"{c}{var}"

    max_attempts = 300
    for _ in range(max_attempts):
        group_count = random.randint(2, 4)
        total_coeff = 0
        expr_parts: List[str] = []

        for gi in range(group_count):
            mult = random.randint(2, 8) if random.random() < 0.8 else 1
            inner_terms = random.randint(2, 7)
            coeffs = [random.randint(1, 15) for _ in range(inner_terms)]
            inner_sum = sum(coeffs)

            inside = "+".join(_term(c) for c in coeffs)
            group_str = f"({inside})"  # всегда скобки для сложности
            piece = group_str if mult == 1 else f"{mult}{group_str}"

            if gi == 0:
                expr_parts.append(piece)
            else:
                expr_parts.append("+" + piece)

            total_coeff += mult * inner_sum

        if total_coeff <= 0 or total_coeff > 900:
            continue

        expression = "".join(expr_parts)
        simplified = var if total_coeff == 1 else f"{total_coeff}{var}"

        title = random.choice(SIMPLIFY_X_TITLES) + f" #{random.randint(1, 1000)}"
        description = (
            f"Упростите выражение {expression}. "
            f"В ответ укажите получившееся выражение, например 10{var} ({var} — английская буква). "
            f"Пишите без пробелов"
        )

        # Баллы от количества групп/длины
        if group_count <= 2:
            points = 24
        elif group_count <= 3:
            points = 28
        else:
            points = 32

        points *= 2
        return {
            "title": title,
            "description": description,
            "correct_answer": simplified,
            "points": points,
            "_meta": {"var": var, "total_coeff": total_coeff, "expression": expression},
        }

    return generate_simplify_x_expression_task()


def generate_two_unknowns_word_task(difficulty: Optional[int] = None) -> Dict[str, Any]:
    """
    Текстовые задачи на две неизвестные величины.
    difficulty 1: ratio_sum (k=2,3), сумма ≤ 50
    difficulty 2: ratio_diff (k≤5), числа ≤ 100
    difficulty 3: sum_diff или дробное отношение (2/3)
    """

    title = random.choice(MATH_TITLES) + f" #{random.randint(1, 1000)}"

    if difficulty == 1:
        variant = "ratio_sum"
    elif difficulty == 2:
        variant = "ratio_diff"
    elif difficulty == 3:
        variant = random.choice(["sum_diff_money", "sum_diff_generic", "ratio_fraction"])
    else:
        variant = random.choice(["sum_diff_money", "sum_diff_generic", "ratio_sum", "ratio_diff"])

    if variant == "ratio_fraction":
        # Меньшее составляет 2/3 большего, известна сумма
        n, d = 2, 3
        y = random.randint(4, 16) * 3  # большее
        x = (y * n) // d  # меньшее
        t = x + y
        ask_big = random.random() >= 0.25
        ans = y if ask_big else x
        description = (
            f"Сумма двух чисел равна {t}. Меньшее число составляет {n}/{d} большего. "
            f"Найдите {'большее' if ask_big else 'меньшее'} число. В ответ укажите только число"
        )
        return {
            "title": title,
            "description": description,
            "correct_answer": str(ans),
            "points": 52,
            "_meta": {"variant": variant, "x": x, "y": y, "t": t, "ans": ans},
        }

    # 1) Сумма и разность: x + y = T, x - y = D (x > y)
    if variant in ("sum_diff_money", "sum_diff_generic"):
        contexts = [
            {
                "kind": "money",
                "unit": "руб.",
                "items": [
                    ("Бита", "мяч", "бита", "мяч", "биты"),
                    ("Книга", "тетрадь", "книга", "тетрадь", "книги"),
                    ("Ручка", "карандаш", "ручка", "карандаш", "ручки"),
                    ("Куртка", "шапка", "куртка", "шапка", "куртки"),
                ],
            },
            {
                "kind": "length",
                "unit": "см",
                # элементы в родительном падеже (чтобы не склонять в шаблоне)
                "items": [("первой ленты", "второй ленты"), ("первого отрезка", "второго отрезка")],
            },
            {
                "kind": "weight",
                "unit": "кг",
                # также используем родительный падеж
                "items": [("большой тыквы", "маленькой тыквы"), ("первого мешка", "второго мешка")],
            },
            {
                "kind": "pages",
                "unit": "стр.",
                # предл. падеж: "в альбоме", "в тетради" и т.п.
                "items": [("в первой книге", "во второй книге"), ("в альбоме", "в тетради")],
            },
        ]

        ctx = random.choice(contexts)
        item = random.choice(ctx["items"])
        if ctx["kind"] == "money":
            item_big_nom, item_small_nom, item_big, item_small, item_big_gen = item
        else:
            item_big, item_small = item
            item_big_nom = item_small_nom = item_big_gen = ""

        # Подбираем x,y так, чтобы (T ± D) были целыми и >0
        y = random.randint(6, 40)
        d = random.randint(4, min(24, y + 10))
        x = y + d
        t = x + y

        # Ограничиваем размеры для "денежных" и "длина/вес"
        if ctx["unit"] == "руб." and t > 2000:
            scale = max(1, t // 2000 + 1)
            x //= scale
            y //= scale
            if y <= 0:
                y = 5
            x = y + d // scale if d // scale > 0 else y + 1
            t = x + y
            d = x - y

        ask_big = True  # чаще спрашиваем "большую/дорогую"
        if random.random() < 0.25:
            ask_big = False

        # Разность задаём как "меньше" (детям обычно понятнее "дешевле/короче/легче")
        if d <= 0:
            return generate_two_unknowns_word_task()

        ask_item = item_big if ask_big else item_small
        kind = ctx["kind"]
        unit = ctx["unit"]

        if kind == "money":
            # ВАЖНО: unit уже содержит точку ("руб."), поэтому не ставим "руб.." в конце предложения.
            description = (
                f"{item_big_nom} и {item_small_nom} стоят {t} {unit} "
                f"{item_small_nom.capitalize()} на {d} {unit} дешевле {item_big_gen}. "
                f"Сколько стоит {ask_item}? В ответ укажите только число"
            )
        elif kind == "length":
            description = (
                f"Сумма длин {item_big} и {item_small} равна {t} {unit}. "
                f"Длина {item_small} на {d} {unit} меньше длины {item_big}. "
                f"Чему равна длина {ask_item}? В ответ укажите только число"
            )
        elif kind == "weight":
            description = (
                f"Сумма масс {item_big} и {item_small} равна {t} {unit}. "
                f"Масса {item_small} на {d} {unit} меньше массы {item_big}. "
                f"Чему равна масса {ask_item}? В ответ укажите только число"
            )
        else:  # pages
            description = (
                f"{item_big.capitalize()} и {item_small} вместе {t} {unit} "
                f"(здесь {unit} — это страницы). "
                f"{item_small.capitalize()} на {d} {unit} меньше, чем {item_big}. "
                f"Сколько страниц {ask_item}? В ответ укажите только число"
            )

        ans = x if ask_big else y
        if ans <= 0:
            return generate_two_unknowns_word_task()

        points = 26
        return {
            "title": title,
            "description": description,
            "correct_answer": str(ans),
            "points": points * 2,
            "_meta": {"variant": variant, "x": x, "y": y, "t": t, "d": d, "ask_big": ask_big, "ans": ans},
        }

    # 2) Задачи на части: в k раз больше, известна сумма
    if variant == "ratio_sum":
        k = random.randint(2, 3 if difficulty == 1 else 5)
        small_max = 50 // (k + 1) if difficulty == 1 else 20
        small = random.randint(3, max(3, small_max))
        big = k * small
        total = big + small
        if difficulty == 1 and total > 50:
            small = random.randint(3, max(3, 50 // (k + 1)))
            big = k * small
            total = big + small

        contexts = [
            {"forms": ("фрукт", "фрукта", "фруктов"), "one": "одной", "other": "другой", "where_sg": "корзине", "where_pl": "корзинах", "bigger": "большей корзине"},
            {"forms": ("книга", "книги", "книг"), "one": "одной", "other": "другой", "where_sg": "коробке", "where_pl": "коробках", "bigger": "большей коробке"},
            {"forms": ("карандаш", "карандаша", "карандашей"), "one": "одном", "other": "другом", "where_sg": "пенале", "where_pl": "пеналах", "bigger": "большем пенале"},
            {"forms": ("конфета", "конфеты", "конфет"), "one": "одном", "other": "другом", "where_sg": "пакете", "where_pl": "пакетах", "bigger": "большем пакете"},
        ]
        ctx = random.choice(contexts)
        what = _ru_count_word(total, *ctx["forms"])
        times = "раза" if k in (2, 3, 4) else "раз"
        description = (
            f"В {ctx['one']} {ctx['where_sg']} в {k} {times} больше {_ru_count_word(5, *ctx['forms'])}, чем в {ctx['other']}. "
            f"В двух {ctx['where_pl']} {total} {what}. "
            f"Сколько {_ru_count_word(5, *ctx['forms'])} в {ctx['bigger']}? В ответ укажите только число"
        )
        ans = big
        points = 24
        return {
            "title": title,
            "description": description,
            "correct_answer": str(ans),
            "points": points * 2,
            "_meta": {"variant": variant, "k": k, "small": small, "big": big, "total": total, "ans": ans},
        }

    # 3) Задачи на части: в k раз больше, известна разность
    k = random.randint(2, 5)
    small_max = 20 if difficulty == 2 else 16
    small = random.randint(3, max(3, small_max))
    big = k * small
    diff = big - small
    if big > 60:
        small = random.randint(3, max(3, 60 // k))
        big = k * small
        diff = big - small

    contexts = [
        {"forms": ("фрукт", "фрукта", "фруктов"), "one": "одной", "other": "другой", "where_sg": "корзине", "bigger": "большей корзине"},
        {"forms": ("марка", "марки", "марок"), "acc": ("марку", "марки", "марок"), "one": "одном", "other": "другом", "where_sg": "альбоме", "bigger": "большем альбоме"},
        {"forms": ("шарик", "шарика", "шариков"), "one": "одной", "other": "другой", "where_sg": "коробке", "bigger": "большей коробке"},
        {"forms": ("орех", "ореха", "орехов"), "one": "одном", "other": "другом", "where_sg": "пакете", "bigger": "большем пакете"},
    ]
    ctx = random.choice(contexts)
    many = _ru_count_word(5, *ctx["forms"])
    times = "раза" if k in (2, 3, 4) else "раз"
    description = (
        f"В {ctx['one']} {ctx['where_sg']} в {k} {times} больше {many}, чем в {ctx['other']}. "
        f"В {ctx['bigger']} на {diff} {_ru_count_word(diff, *(ctx.get('acc') or ctx['forms']))} больше. "
        f"Сколько {many} в {ctx['bigger']}? В ответ укажите только число"
    )
    ans = big
    points = 26
    return {
        "title": title,
        "description": description,
        "correct_answer": str(ans),
        "points": points * 2,
        "_meta": {"variant": variant, "k": k, "small": small, "big": big, "diff": diff, "ans": ans},
    }


def _ru_count_word(n: int, one: str, two: str, five: str) -> str:
    n_abs = abs(n)
    n10 = n_abs % 10
    n100 = n_abs % 100
    if 11 <= n100 <= 14:
        return five
    if n10 == 1:
        return one
    if 2 <= n10 <= 4:
        return two
    return five


def _time_unit_word(n: int, unit: str) -> str:
    """Склонение единицы времени: unit in ('day', 'hour', 'min') -> день/дня/дней и т.п."""
    n_abs = abs(n)
    n10 = n_abs % 10
    n100 = n_abs % 100
    if 11 <= n100 <= 14:
        return {"day": "дней", "hour": "часов", "min": "минут"}[unit]
    if n10 == 1:
        return {"day": "день", "hour": "час", "min": "минуту"}[unit]
    if 2 <= n10 <= 4:
        return {"day": "дня", "hour": "часа", "min": "минуты"}[unit]
    return {"day": "дней", "hour": "часов", "min": "минут"}[unit]


# Шаблоны задач «Совместная работа» для 2–3 уровня сложности (трубы, бригады, насосы, мастер/ученик)
JOINT_WORK_TEMPLATES_L2 = [
    {
        "description": "Через первую трубу бассейн можно наполнить за 3 ч, через вторую — за 6 ч. Какую часть бассейна наполняют две трубы за 1 ч? В ответ укажите несократимую дробь в формате 5/6.",
        "correct_answer": "1/2",
    },
    {
        "description": "Через первую трубу можно наполнить бак за 4 мин, через вторую — за 12 мин. За сколько минут можно наполнить бак через две трубы? В ответ укажите только число (мин).",
        "correct_answer": "3",
    },
    {
        "description": "Одна бригада может выполнить работу за 6 дней, а другая — за 12 дней. За сколько дней две бригады выполнят ту же работу вместе? В ответ укажите только число (дней).",
        "correct_answer": "4",
    },
    {
        "description": "Через одну трубу резервуар наполняется за 30 ч, через другую — за 6 ч. Сколько времени займёт наполнение резервуара, если одновременно задействовать обе трубы? В ответ укажите только число (часов).",
        "correct_answer": "5",
    },
]

def _joint_work_l3_template() -> Dict[str, str]:
    """Случайный шаблон уровня 3 с разными числами, без повторяющихся фиксированных условий."""
    kind = random.choice(["pumps", "master", "pipes"])
    if kind == "pumps":
        for _ in range(60):
            t1 = random.choice([3, 4, 5, 6, 8, 10])
            t2 = random.choice([8, 10, 12, 15, 16, 20, 24])
            hours = random.randint(2, 4)
            if t1 == t2 or t2 <= t1:
                continue
            part = Fraction(hours, t1) + Fraction(hours, t2)
            if 0 < part < 1:
                return {
                    "description": (
                        f"Если использовать большой насос, то цистерна наполнится за {t1} ч, "
                        f"а если маленький — за {t2} ч. Какая часть цистерны будет заполнена, "
                        f"если оба насоса включить одновременно на {hours} ч? "
                        f"В ответ укажите несократимую дробь в формате 5/6."
                    ),
                    "correct_answer": f"{part.numerator}/{part.denominator}",
                }
    elif kind == "master":
        for _ in range(60):
            together = random.randint(3, 8)
            master = random.randint(together + 1, together + 12)
            if (master * together) % (master - together) != 0:
                continue
            apprentice = (master * together) // (master - together)
            if apprentice <= master or apprentice > 30:
                continue
            return {
                "description": (
                    f"Мастер может обработать партию деталей за {master} ч, "
                    f"а его ученик — за {apprentice} ч. За сколько часов они обработают партию вместе? "
                    f"В ответ укажите только число (ч)."
                ),
                "correct_answer": str(together),
            }
    for _ in range(60):
        t1 = random.choice([4, 5, 6, 8, 10, 12])
        t2 = random.choice([9, 10, 12, 15, 16, 18, 20])
        hours = random.randint(2, 3)
        if t1 == t2:
            continue
        part = Fraction(hours, t1) + Fraction(hours, t2)
        if 0 < part < 1:
            return {
                "description": (
                    f"Через одну трубу бассейн наполняется водой за {t1} ч, через другую — за {t2} ч. "
                    f"Какая часть бассейна будет заполнена, если одновременно открыть краны на обеих трубах "
                    f"на {hours} ч? В ответ укажите несократимую дробь в формате 5/6."
                ),
                "correct_answer": f"{part.numerator}/{part.denominator}",
            }
    return {
        "description": "Через одну трубу бассейн наполняется водой за 6 ч, через другую — за 15 ч. Какая часть бассейна будет заполнена, если одновременно открыть краны на обеих трубах на 2 ч? В ответ укажите несократимую дробь в формате 5/6.",
        "correct_answer": "7/15",
    }


def generate_joint_work_task(difficulty: int) -> Dict[str, Any]:
    """Генератор «Совместная работа» для битвы за территорию.
    Задачи на совместную работу: 2 или 3 исполнителя (бригады, трубы, комбайны, мастер и ученик).
    Вопрос: какую часть работы за 1 единицу времени выполняют вместе, или за сколько времени выполнят всю работу.
    Ответ: дробь вида num/den (часть за 1 ед. времени) или одно число (время).
    Для сложности 2 и 3 используются в том числе фиксированные шаблоны задач.
    """
    points = 12 + difficulty * 4

    # Для 2–3 уровня с вероятностью 50% выдаём шаблонную задачу
    if difficulty == 2 and JOINT_WORK_TEMPLATES_L2 and random.random() < 0.25:
        t = random.choice(JOINT_WORK_TEMPLATES_L2)
        return {
            "title": "Совместная работа",
            "description": t["description"],
            "correct_answer": t["correct_answer"],
            "points": points,
            "_meta": {"template": True, "difficulty": 2},
        }
    if difficulty == 3 and random.random() < 0.25:
        t = _joint_work_l3_template()
        return {
            "title": "Совместная работа",
            "description": t["description"],
            "correct_answer": t["correct_answer"],
            "points": points,
            "_meta": {"template": True, "difficulty": 3},
        }

    num_workers = 2 if difficulty == 1 else random.choice([2, 3])
    ask_part = random.choice([True, False])

    # Уровень 3: обратная задача — известно совместное время и время первого исполнителя
    if difficulty == 3 and num_workers == 2 and not ask_part and random.random() < 0.35:
        ctx = random.choice([
            {"names": ["Первая бригада", "Вторая бригада"], "object": "дорогу", "action": "отремонтировать", "unit": "day"},
            {"names": ["Первая труба", "Вторая труба"], "object": "бассейн", "object_gen": "бассейна", "action": "наполнить водой", "unit": "hour"},
            {"names": ["Мастер", "Ученик"], "object": "работу", "object_gen": "работы", "action": "выполнить", "unit": "hour"},
        ])
        unit_key = ctx["unit"]
        unit_word = {"day": "дней", "hour": "ч", "min": "мин"}[unit_key]
        for _ in range(60):
            T = random.randint(2, 8)
            t1 = random.randint(T + 1, T + 12)
            if (t1 - T) <= 0 or (t1 * T) % (t1 - T) != 0:
                continue
            t2 = (t1 * T) // (t1 - T)
            if t2 <= 0 or t2 > 24:
                continue
            time_word_t = _time_unit_word(T, unit_key)
            time_word_1 = _time_unit_word(t1, unit_key)
            time_word_2 = _time_unit_word(t2, unit_key)
            alone_first = "один" if ctx["names"][0] in ("Мастер", "Ученик") else "одна"
            alone_second = "один" if ctx["names"][1] in ("Мастер", "Ученик") else "одна"
            desc = (
                f"{ctx['names'][0]} и {ctx['names'][1].lower()} вместе могут {ctx['action']} {ctx['object']} "
                f"за {T} {time_word_t}. {ctx['names'][0]} {alone_first} выполняет эту работу за {t1} {time_word_1}. "
                f"За сколько времени ({unit_word}) {ctx['names'][1].lower()} выполнит работу {alone_second}? "
                f"В ответ укажите только число"
            )
            return {
                "title": "Совместная работа",
                "description": desc,
                "correct_answer": str(t2),
                "points": points,
                "_meta": {"reverse": True, "T": T, "t1": t1, "t2": t2},
            }

    # Контексты: object — винительный (отремонтировать что? дорогу), object_gen — родительный (часть чего? дороги)
    if num_workers == 2:
        contexts = [
            {"names": ["Первая бригада", "Вторая бригада"], "object": "дорогу", "object_gen": "дороги", "action": "отремонтировать", "action_plural": "отремонтируют", "unit": "day"},
            {"names": ["Первый комбайн", "Второй комбайн"], "object": "поле", "object_gen": "поля", "action": "обработать", "action_plural": "обработают", "unit": "hour"},
            {"names": ["Первая труба", "Вторая труба"], "object": "емкость", "object_gen": "емкости", "action": "наполнить водой", "action_plural": "наполнят водой", "unit": "min"},
            {"names": ["Первая труба", "Вторая труба"], "object": "бассейн", "object_gen": "бассейна", "action": "наполнить водой", "action_plural": "наполнят водой", "unit": "hour"},
            {"names": ["Мастер", "Ученик"], "object": "работу", "object_gen": "работы", "action": "выполнить", "action_plural": "выполнят", "unit": "hour"},
        ]
    else:
        contexts = [
            {"names": ["Первая труба", "Вторая труба", "Третья труба"], "object": "емкость", "object_gen": "емкости", "action": "наполнить водой", "action_singular": "наполняет водой", "action_plural": "наполнят водой", "unit": "min"},
            {"names": ["Первая труба", "Вторая труба", "Третья труба"], "object": "бассейн", "object_gen": "бассейна", "action": "наполнить водой", "action_singular": "наполняет водой", "action_plural": "наполнят водой", "unit": "hour"},
        ]

    ctx = random.choice(contexts)
    unit_key = ctx["unit"]
    unit_word = {"day": "дней", "hour": "ч", "min": "мин"}[unit_key]

    if num_workers == 2:
        if ask_part:
            # Любые целые t1, t2; часть = 1/t1 + 1/t2 = (t1+t2)/(t1*t2)
            if difficulty == 1:
                t1 = random.randint(2, 8)
                t2 = random.randint(2, 8)
                if t1 == t2:
                    t2 = 3 if t1 != 3 else 4
            elif difficulty == 2:
                t1 = random.randint(3, 12)
                t2 = random.randint(3, 12)
            else:
                t1 = random.randint(3, 12)
                t2 = random.randint(4, 15)
            sum_rates_num = t1 + t2
            sum_rates_den = t1 * t2
            g = gcd(sum_rates_num, sum_rates_den)
            num = sum_rates_num // g
            den = sum_rates_den // g
            if num >= den:
                t1 = max(t1, 3)
                t2 = max(t2, 3)
                sum_rates_num = t1 + t2
                sum_rates_den = t1 * t2
                g = gcd(sum_rates_num, sum_rates_den)
                num = sum_rates_num // g
                den = sum_rates_den // g
            correct_answer = f"{num}/{den}"
            time_word_1 = _time_unit_word(t1, unit_key)
            time_word_2 = _time_unit_word(t2, unit_key)
            one_unit = "день" if unit_key == "day" else ("час" if unit_key == "hour" else "минуту")
            desc = (
                f"{ctx['names'][0]} может {ctx['action']} {ctx['object']} за {t1} {time_word_1}, "
                f"а {ctx['names'][1].lower()} — за {t2} {time_word_2}. "
                f"Какую часть {ctx['object_gen']} {ctx['action_plural']} за 1 {one_unit} при совместной работе? "
                f"В ответ укажите несократимую дробь в формате 5/6"
            )
        else:
            # Подбираем t1, t2 так, чтобы T = t1*t2/(t1+t2) было целым: T задаём, A = t1, B = A*T/(A-T)
            for _ in range(50):
                T = random.randint(2, 8) if difficulty == 1 else random.randint(2, 12)
                A = random.randint(T + 1, min(24, 2 * T + 6))
                if (A - T) <= 0:
                    continue
                if (A * T) % (A - T) != 0:
                    continue
                B = (A * T) // (A - T)
                if B <= 0 or B == A or B > 24:
                    continue
                t1, t2 = A, B
                break
            else:
                t1, t2 = 6, 3  # 2 ч
            T = (t1 * t2) // (t1 + t2)
            correct_answer = str(T)
            time_word_1 = _time_unit_word(t1, unit_key)
            time_word_2 = _time_unit_word(t2, unit_key)
            desc = (
                f"{ctx['names'][0]} может {ctx['action']} {ctx['object']} за {t1} {time_word_1}, "
                f"{ctx['names'][1].lower()} — за {t2} {time_word_2}. "
                f"За какое время {ctx['action_plural']} {ctx['object']} при совместной работе? "
                f"В ответ укажите только число ({unit_word})"
            )
    else:
        # 3 workers
        if ask_part:
            for _part_try in range(40):
                if difficulty == 1:
                    times = [random.randint(2, 6) for _ in range(3)]
                else:
                    times = [random.randint(2, 8) for _ in range(3)]
                t1, t2, t3 = times
                num_rate = t2 * t3 + t1 * t3 + t1 * t2
                den_rate = t1 * t2 * t3
                g = gcd(num_rate, den_rate)
                num = num_rate // g
                den = den_rate // g
                if den <= 60 and num < den:
                    break
            else:
                t1, t2, t3 = 4, 6, 12
                num_rate = t2 * t3 + t1 * t3 + t1 * t2
                den_rate = t1 * t2 * t3
                g = gcd(num_rate, den_rate)
                num = num_rate // g
                den = den_rate // g
            one_unit = "час" if unit_key == "hour" else "минуту"
            correct_answer = f"{num}/{den}"
            desc = (
                f"{ctx['names'][0]} {ctx['action_singular']} {ctx['object']} за {t1} {unit_word}, "
                f"{ctx['names'][1].lower()} — за {t2} {unit_word}, "
                f"{ctx['names'][2].lower()} — за {t3} {unit_word}. "
                f"Какую часть {ctx['object_gen']} {ctx['action_plural']} за 1 {one_unit} все три, работая одновременно? "
                f"В ответ укажите несократимую дробь в формате 5/6"
            )
        else:
            # Подбираем (t1,t2,t3) так, чтобы T = 1/(1/t1+1/t2+1/t3) было целым
            # T = t1*t2*t3 / (t1*t2 + t1*t3 + t2*t3)
            predefined_triples = [
                (6, 3, 2),   # 1/(1/6+1/3+1/2)=1, 6*3*2/(18+12+6)=36/36=1
                (10, 6, 15), # 1500/(60+150+90)=1500/300=5
                (2, 5, 10),  # 100/(10+20+50)=100/80 - no
                (2, 3, 6),   # 36/(6+12+18)=36/36=1
                (4, 6, 12),  # 288/(24+48+72)=288/144=2
                (3, 4, 6),   # 72/(12+18+24)=72/54 - no
                (6, 8, 12),  # 576/(48+72+96)=576/216 - no
                (5, 10, 10), # 500/(50+50+100)=500/200 - no
                (6, 10, 15), # 900/(60+90+150)=900/300=3
            ]
            for _ in range(30):
                if difficulty == 1 and predefined_triples:
                    t1, t2, t3 = random.choice(predefined_triples[:4])
                else:
                    t1 = random.randint(2, 8)
                    t2 = random.randint(2, 8)
                    t3 = random.randint(2, 8)
                s = t1 * t2 + t1 * t3 + t2 * t3
                if s == 0:
                    continue
                T_num = t1 * t2 * t3
                if T_num % s != 0:
                    continue
                T = T_num // s
                if T >= 1:
                    break
            else:
                t1, t2, t3 = 6, 3, 2
                T = 1
            correct_answer = str(T)
            desc = (
                f"{ctx['names'][0]} {ctx['action_singular']} {ctx['object']} за {t1} {unit_word}, "
                f"{ctx['names'][1].lower()} — за {t2} {unit_word}, "
                f"{ctx['names'][2].lower()} — за {t3} {unit_word}. "
                f"За какое время {ctx['action_plural']} {ctx['object']}, если одновременно задействовать все три? "
                f"В ответ укажите только число ({unit_word})"
            )

    return {
        "title": "Совместная работа",
        "description": desc,
        "correct_answer": correct_answer,
        "points": points,
        "_meta": {"num_workers": num_workers, "ask_part": ask_part},
    }


def generate_territory_geometry_task(difficulty: int) -> Dict[str, Any]:
    """Генератор «Геометрия» для битвы за территорию.

    Задачи: периметр многоугольников; площадь прямоугольника, квадрата, прямоугольного треугольника.
    - Прямые: найти площадь/периметр по данным сторонам.
    - Обратные: по площади/периметру найти неизвестную сторону.
    - Со связанными неизвестными: несколько величин, одну нужно найти (ответ — одно число).

    difficulty 1: простые прямые (P, S по данным).
    difficulty 2: обратные (найти сторону по S или P), два шага.
    difficulty 3: связанные неизвестные (например, прямоугольник — одна сторона в k раз другой, найти сторону/периметр/площадь).
    Ответ всегда — одно натуральное число.
    """
    difficulty = max(1, min(3, difficulty))
    direct_kinds = ["perimeter_direct", "area_rect_direct", "area_square_direct", "area_triangle_direct"]
    if difficulty >= 2:
        direct_kinds.append("area_triangle_bh_direct")
    all_kinds = direct_kinds + ["perimeter_inverse", "area_inverse", "linked_unknowns"]
    if difficulty == 1:
        pool = direct_kinds
    elif difficulty == 2:
        pool = ["perimeter_inverse", "area_inverse", "area_triangle_bh_inverse", "area_triangle_bh_direct"]
    else:
        pool = ["perimeter_inverse", "area_inverse", "area_triangle_bh_inverse", "linked_unknowns", "rect_area_side_perimeter"]
    task_kind = random.choice(pool)
    # На сложности 3 чаще связанные
    if difficulty == 3 and random.random() < 0.55:
        task_kind = random.choice(["linked_unknowns", "rect_area_side_perimeter"])

    points = 10 + difficulty * 4
    title = random.choice(GEOMETRY_TITLES) + f" #{random.randint(1, 1000)}"
    side_hi = 10 if difficulty == 1 else (14 if difficulty == 2 else 18)
    square_hi = 8 if difficulty == 1 else 12

    # --- Периметр: прямые задачи ---
    if task_kind == "perimeter_direct":
        shape = random.choice(["square", "rectangle", "triangle"])
        if shape == "square":
            a = random.randint(2, square_hi)
            P = 4 * a
            desc = f"Сторона квадрата равна {a} см. Найдите его периметр (в см). В ответ укажите одно число."
            return {"title": title, "description": desc, "correct_answer": str(P), "points": points}
        if shape == "rectangle":
            a = random.randint(2, side_hi)
            b = random.randint(2, side_hi)
            if a == b:
                b = a + random.randint(1, 5)
            P = 2 * (a + b)
            desc = f"Стороны прямоугольника равны {a} см и {b} см. Найдите периметр (в см). В ответ укажите одно число."
            return {"title": title, "description": desc, "correct_answer": str(P), "points": points}
        # triangle
        a = random.randint(3, side_hi)
        b = random.randint(3, side_hi)
        c = random.randint(max(abs(a - b), 1) + 1, a + b - 1)
        P = a + b + c
        desc = f"Стороны треугольника равны {a} см, {b} см и {c} см. Найдите периметр (в см). В ответ укажите одно число."
        return {"title": title, "description": desc, "correct_answer": str(P), "points": points}

    # --- Площадь: прямые ---
    if task_kind == "area_rect_direct":
        a = random.randint(2, side_hi)
        b = random.randint(2, side_hi)
        if a == b:
            b = a + 1 if a < side_hi else a - 1
        S = a * b
        desc = f"Стороны прямоугольника равны {a} см и {b} см. Найдите площадь (в см²). В ответ укажите одно число."
        return {"title": title, "description": desc, "correct_answer": str(S), "points": points}
    if task_kind == "area_square_direct":
        a = random.randint(2, square_hi)
        S = a * a
        desc = f"Сторона квадрата равна {a} см. Найдите площадь (в см²). В ответ укажите одно число."
        return {"title": title, "description": desc, "correct_answer": str(S), "points": points}
    if task_kind == "area_triangle_direct":
        leg1 = random.randint(2, side_hi)
        leg2 = random.randint(2, side_hi)
        if (leg1 * leg2) % 2:
            leg2 += 1
        S = (leg1 * leg2) // 2
        desc = f"Катеты прямоугольного треугольника равны {leg1} см и {leg2} см. Найдите площадь (в см²). В ответ укажите одно число."
        return {"title": title, "description": desc, "correct_answer": str(S), "points": points}

    if task_kind == "area_triangle_bh_direct":
        base = random.randint(4, side_hi)
        height = random.randint(2, side_hi)
        if (base * height) % 2:
            height += 1
        S = (base * height) // 2
        desc = (
            f"Основание треугольника равно {base} см, высота — {height} см. "
            f"Найдите площадь (в см²). В ответ укажите одно число."
        )
        return {"title": title, "description": desc, "correct_answer": str(S), "points": points}

    if task_kind == "area_triangle_bh_inverse":
        base = random.randint(4, side_hi)
        height = random.randint(2, side_hi)
        if (base * height) % 2:
            height += 1
        S = (base * height) // 2
        ask = random.choice(["base", "height"])
        if ask == "base":
            desc = (
                f"Площадь треугольника равна {S} см², высота равна {height} см. "
                f"Найдите длину основания (в см). В ответ укажите одно число."
            )
            ans = base
        else:
            desc = (
                f"Площадь треугольника равна {S} см², основание равно {base} см. "
                f"Найдите высоту (в см). В ответ укажите одно число."
            )
            ans = height
        return {"title": title, "description": desc, "correct_answer": str(ans), "points": points}

    if task_kind == "rect_area_side_perimeter":
        side = random.randint(4, side_hi)
        other = random.randint(4, side_hi)
        if side == other:
            other += random.randint(1, 4)
        S = side * other
        P = 2 * (side + other)
        desc = (
            f"Площадь прямоугольника равна {S} см², одна из сторон равна {side} см. "
            f"Найдите периметр (в см). В ответ укажите одно число."
        )
        return {"title": title, "description": desc, "correct_answer": str(P), "points": points}

    # --- Обратные: по периметру/площади найти сторону ---
    if task_kind == "perimeter_inverse":
        variant = random.choice(["square_side", "rectangle_side"])
        if variant == "square_side":
            a = random.randint(3, square_hi)
            P = 4 * a
            desc = f"Периметр квадрата равен {P} см. Найдите длину его стороны (в см). В ответ укажите одно число."
            return {"title": title, "description": desc, "correct_answer": str(a), "points": points}
        # rectangle: дана одна сторона и P
        a = random.randint(2, side_hi)
        b = random.randint(2, side_hi)
        if a == b:
            b = a + random.randint(1, 8)
        P = 2 * (a + b)
        desc = f"Периметр прямоугольника равен {P} см, одна из сторон равна {a} см. Найдите другую сторону (в см). В ответ укажите одно число."
        return {"title": title, "description": desc, "correct_answer": str(b), "points": points}

    if task_kind == "area_inverse":
        variant = random.choice(["square_side", "rect_side"])
        if variant == "square_side":
            a = random.randint(2, square_hi)
            S = a * a
            desc = f"Площадь квадрата равна {S} см². Найдите длину стороны (в см). В ответ укажите одно число."
            return {"title": title, "description": desc, "correct_answer": str(a), "points": points}
        # rect: S и одна сторона
        a = random.randint(2, side_hi)
        b = random.randint(2, side_hi)
        S = a * b
        desc = f"Площадь прямоугольника равна {S} см², одна из сторон равна {a} см. Найдите другую сторону (в см). В ответ укажите одно число."
        return {"title": title, "description": desc, "correct_answer": str(b), "points": points}

    # --- Связанные неизвестные (несколько величин, найти одну) ---
    # Примеры: прямоугольник — ширина в 2 раза меньше длины, периметр 60 → найти длину/ширину/площадь;
    #          квадрат и прямоугольник с общей стороной; площадь прямоугольного тр-ка, катеты отличаются на k.
    for _ in range(80):
        sub = random.choice(["rect_length_width_ratio", "rect_perimeter_one_side", "square_perimeter_then_area", "rect_area_width_half"])
        if sub == "rect_length_width_ratio":
            # Длина в k раз больше ширины, периметр P. Найти длину или ширину или площадь.
            k = random.randint(2, 5)
            times = "раза" if k in (2, 3, 4) else "раз"
            w = random.randint(3, 10)
            length = k * w
            P = 2 * (length + w)
            ask = random.choice(["width", "length", "area"])
            if ask == "width":
                desc = f"Прямоугольник имеет периметр {P} см. Длина в {k} {times} больше ширины. Найдите ширину (в см). В ответ укажите одно число."
                ans = w
            elif ask == "length":
                desc = f"Прямоугольник имеет периметр {P} см. Длина в {k} {times} больше ширины. Найдите длину (в см). В ответ укажите одно число."
                ans = length
            else:
                desc = f"Прямоугольник имеет периметр {P} см. Длина в {k} {times} больше ширины. Найдите площадь (в см²). В ответ укажите одно число."
                ans = length * w
            return {"title": title, "description": desc, "correct_answer": str(ans), "points": points}
        if sub == "rect_perimeter_one_side":
            # Периметр P, одна сторона a. Найти другую.
            a = random.randint(2, side_hi)
            b = random.randint(2, side_hi)
            if a == b:
                b = a + random.randint(1, 6)
            P = 2 * (a + b)
            desc = f"Периметр прямоугольника равен {P} см, одна из сторон равна {a} см. Найдите вторую сторону (в см). В ответ укажите одно число."
            return {"title": title, "description": desc, "correct_answer": str(b), "points": points}
        if sub == "square_perimeter_then_area":
            # Периметр квадрата P. Найти площадь.
            a = random.randint(3, square_hi)
            P = 4 * a
            S = a * a
            desc = f"Периметр квадрата равен {P} см. Найдите его площадь (в см²). В ответ укажите одно число."
            return {"title": title, "description": desc, "correct_answer": str(S), "points": points}
        if sub == "rect_area_width_half":
            # Площадь S, ширина в 2 раза меньше длины. Найти длину или ширину.
            w = random.randint(2, 10)
            length = 2 * w
            S = length * w
            ask = random.choice(["width", "length"])
            if ask == "width":
                desc = f"Площадь прямоугольника равна {S} см². Длина в 2 раза больше ширины. Найдите ширину (в см). В ответ укажите одно число."
                ans = w
            else:
                desc = f"Площадь прямоугольника равна {S} см². Длина в 2 раза больше ширины. Найдите длину (в см). В ответ укажите одно число."
                ans = length
            return {"title": title, "description": desc, "correct_answer": str(ans), "points": points}
    # fallback
    a = random.randint(4, square_hi)
    P = 4 * a
    desc = f"Периметр квадрата равен {P} см. Найдите его площадь (в см²). В ответ укажите одно число."
    return {"title": title, "description": desc, "correct_answer": str(a * a), "points": points}


def _year_to_century(year: int) -> int:
    """Номер века по году: 856 -> 9, 1900 -> 19, 1901 -> 20."""
    return (year - 1) // 100 + 1


def generate_territory_quantities_task(difficulty: int) -> Dict[str, Any]:
    """Генератор «Величины» для битвы за территорию.

    Задачи: перевод единиц (длина, вес, площадь, время); действия с составными величинами
    (например 3 ч 5 мин : 5 + 2 ч 56 мин); определение века по году (856 год — какой век?).
    Ответ — одно натуральное число в указанных единицах.

    difficulty 1: простой перевод в одну единицу (м→см, кг→г, ч мин→мин, м²→см² и т.д.).
    difficulty 2: перевод с большими числами или сложение двух величин (ответ в базовой единице).
    difficulty 3: действия с делением/сложением (3ч5мин:5+2ч56мин), определение века по году.
    """
    difficulty = max(1, min(3, difficulty))
    points = 10 + difficulty * 4
    title = random.choice(QUANTITIES_TITLES) + f" #{random.randint(1, 1000)}"

    # Собираем допустимые типы по сложности
    if difficulty == 1:
        task_types = ["convert_time", "convert_length", "convert_weight", "convert_area"]
    elif difficulty == 2:
        task_types = ["ops_time_sum", "ops_length", "ops_weight", "convert_time", "convert_length"]
    else:
        task_types = ["ops_time_div_add", "century", "convert_days_hours"]
    task_kind = random.choice(task_types)

    # --- Перевод времени: X ч Y мин в минутах ---
    if task_kind == "convert_time":
        h = random.randint(1, 5 if difficulty == 1 else 12)
        m = random.randint(0, 59) if difficulty >= 2 else random.choice([0, 15, 30, 45])
        total_min = h * 60 + m
        if m == 0:
            desc = f"Выразите {h} ч в минутах. В ответ укажите одно число."
        else:
            desc = f"Выразите {h} ч {m} мин в минутах. В ответ укажите одно число."
        return {"title": title, "description": desc, "correct_answer": str(total_min), "points": points}

    # --- Перевод длины: м и см в см; км и м в м ---
    if task_kind == "convert_length":
        variant = random.choice(["m_cm_to_cm", "km_m_to_m", "dm_cm_to_cm"])
        if variant == "m_cm_to_cm":
            metr = random.randint(1, 12)
            cm = random.choice([0, 10, 20, 25, 50]) if difficulty == 1 else random.randint(0, 99)
            total = metr * 100 + cm
            desc = (
                f"Выразите {metr} м в сантиметрах. В ответ укажите одно число."
                if cm == 0
                else f"Выразите {metr} м {cm} см в сантиметрах. В ответ укажите одно число."
            )
        elif variant == "km_m_to_m":
            km = random.randint(1, 6)
            metr = random.choice([0, 50, 100, 200, 500]) if difficulty == 1 else random.randint(0, 900)
            total = km * 1000 + metr
            desc = (
                f"Выразите {km} км в метрах. В ответ укажите одно число."
                if metr == 0
                else f"Выразите {km} км {metr} м в метрах. В ответ укажите одно число."
            )
        else:
            dm = random.randint(1, 50)
            cm = random.randint(0, 9)
            total = dm * 10 + cm
            desc = (
                f"Выразите {dm} дм в сантиметрах. В ответ укажите одно число."
                if cm == 0
                else f"Выразите {dm} дм {cm} см в сантиметрах. В ответ укажите одно число."
            )
        return {"title": title, "description": desc, "correct_answer": str(total), "points": points}

    # --- Перевод веса: кг и г в г; т и кг в кг ---
    if task_kind == "convert_weight":
        if random.random() < 0.6:
            kg = random.randint(1, 8)
            g = random.choice([0, 50, 100, 200, 250, 500]) if difficulty == 1 else random.randint(0, 900)
            total = kg * 1000 + g
            desc = (
                f"Выразите {kg} кг в граммах. В ответ укажите одно число."
                if g == 0
                else f"Выразите {kg} кг {g} г в граммах. В ответ укажите одно число."
            )
        else:
            t = random.randint(1, 4)
            kg = random.choice([0, 50, 100, 250, 500]) if difficulty == 1 else random.randint(0, 900)
            total = t * 1000 + kg
            desc = (
                f"Выразите {t} т в килограммах. В ответ укажите одно число."
                if kg == 0
                else f"Выразите {t} т {kg} кг в килограммах. В ответ укажите одно число."
            )
        return {"title": title, "description": desc, "correct_answer": str(total), "points": points}

    # --- Перевод площади: м² в см²; дм² в см²; а в м²; га в м² ---
    if task_kind == "convert_area":
        if difficulty == 1:
            variant = random.choice(["dm2_to_cm2", "a_to_m2"])
        else:
            variant = random.choice(["m2_to_cm2", "dm2_to_cm2", "a_to_m2", "ha_to_m2"])
        if variant == "m2_to_cm2":
            m2 = random.randint(1, 5)
            total = m2 * 10000
            desc = f"Выразите {m2} м² в см². В ответ укажите одно число."
        elif variant == "dm2_to_cm2":
            dm2 = random.randint(1, 20)
            total = dm2 * 100
            desc = f"Выразите {dm2} дм² в см². В ответ укажите одно число."
        elif variant == "a_to_m2":
            a = random.randint(1, 12)
            total = a * 100
            desc = f"Выразите {a} а (ар) в м². В ответ укажите одно число."
        else:
            ha = random.randint(1, 5)
            total = ha * 10000
            desc = f"Выразите {ha} га в м². В ответ укажите одно число."
        return {"title": title, "description": desc, "correct_answer": str(total), "points": points}

    # --- Сложение времени: A ч B мин + C ч D мин, ответ в минутах ---
    if task_kind == "ops_time_sum":
        h1 = random.randint(0, 3)
        m1 = random.randint(0, 59)
        h2 = random.randint(0, 3)
        m2 = random.randint(0, 59)
        if h1 == 0 and m1 == 0:
            m1 = 15
        if h2 == 0 and m2 == 0:
            m2 = 20
        total = (h1 * 60 + m1) + (h2 * 60 + m2)
        def _hm(h, m):
            if h and m:
                return f"{h} ч {m} мин"
            if h:
                return f"{h} ч"
            return f"{m} мин"
        desc = f"Найдите сумму: {_hm(h1, m1)} + {_hm(h2, m2)}. Ответ дайте в минутах (одно число)."
        return {"title": title, "description": desc, "correct_answer": str(total), "points": points}

    # --- Сложение длин: A м B см + C м D см, ответ в см ---
    if task_kind == "ops_length":
        a_m = random.randint(0, 5)
        a_cm = random.randint(0, 99)
        b_m = random.randint(0, 5)
        b_cm = random.randint(0, 99)
        if a_m == 0 and a_cm == 0:
            a_cm = 15
        if b_m == 0 and b_cm == 0:
            b_cm = 20
        total = (a_m * 100 + a_cm) + (b_m * 100 + b_cm)
        def _mlen(metr, cm):
            if metr and cm:
                return f"{metr} м {cm} см"
            if metr:
                return f"{metr} м"
            return f"{cm} см"
        desc = f"Найдите сумму: {_mlen(a_m, a_cm)} + {_mlen(b_m, b_cm)}. Ответ дайте в сантиметрах (одно число)."
        return {"title": title, "description": desc, "correct_answer": str(total), "points": points}

    # --- Сложение весов: A кг B г + C г или A кг B г + D кг E г, ответ в г ---
    if task_kind == "ops_weight":
        kg1 = random.randint(0, 3)
        g1 = random.choice([0, 100, 200, 250, 500])
        kg2 = random.randint(0, 3)
        g2 = random.choice([0, 100, 200, 250, 500])
        total = (kg1 * 1000 + g1) + (kg2 * 1000 + g2)
        def _mass(kg, grams):
            if kg and grams:
                return f"{kg} кг {grams} г"
            if kg:
                return f"{kg} кг"
            return f"{grams} г"
        if kg1 == 0 and g1 == 0:
            g1 = 100
        if kg2 == 0 and g2 == 0:
            g2 = 200
        total = (kg1 * 1000 + g1) + (kg2 * 1000 + g2)
        desc = f"Найдите сумму: {_mass(kg1, g1)} + {_mass(kg2, g2)}. Ответ дайте в граммах (одно число)."
        return {"title": title, "description": desc, "correct_answer": str(total), "points": points}

    # --- Действие с делением: (A ч B мин) : k + C ч D мин, ответ в минутах ---
    if task_kind == "ops_time_div_add":
        for _ in range(50):
            div = random.choice([2, 3, 5, 6, 10])
            total_min1 = random.randint(20, 180)  # минимум 20 мин чтобы было что делить
            total_min1 = (total_min1 // div) * div  # делится нацело
            h1 = total_min1 // 60
            m1 = total_min1 % 60
            h2 = random.randint(0, 4)
            m2 = random.randint(0, 59)
            part2 = h2 * 60 + m2
            result = (total_min1 // div) + part2
            if total_min1 <= 0 or part2 <= 0 or result <= 0 or result > 600:
                continue
            def _hm_div(h, m):
                if h and m:
                    return f"{h} ч {m} мин"
                if h:
                    return f"{h} ч"
                return f"{m} мин"
            part1_str = _hm_div(h1, m1)
            part2_str = _hm_div(h2, m2)
            desc = f"Найдите значение: ({part1_str}) : {div} + {part2_str}. Ответ дайте в минутах (одно число)."
            return {"title": title, "description": desc, "correct_answer": str(result), "points": points}
        # fallback
        desc = "Найдите значение: (2 ч 30 мин) : 2 + 1 ч. Ответ дайте в минутах (одно число)."
        return {"title": title, "description": desc, "correct_answer": "135", "points": points}

    # --- Сутки и часы → часы ---
    if task_kind == "convert_days_hours":
        days = random.randint(1, 5)
        hours = random.randint(0, 23)
        total = days * 24 + hours
        if hours == 0:
            desc = f"Выразите {days} сут в часах. В ответ укажите одно число."
        else:
            desc = f"Выразите {days} сут {hours} ч в часах. В ответ укажите одно число."
        return {"title": title, "description": desc, "correct_answer": str(total), "points": points}

    # --- Век по году ---
    if task_kind == "century":
        # Год: желательно не круглый 1900/2000 чтобы не путать век
        year = random.randint(100, 2100)
        # Избегаем границ столетий для однозначности
        if year % 100 == 0:
            year += random.choice([-1, 1])
        cent = _year_to_century(year)
        desc = f"{year} год — какой это век? В ответ укажите номер века (одно число)."
        return {"title": title, "description": desc, "correct_answer": str(cent), "points": points}

    # fallback: простая конвертация времени
    h = random.randint(1, 5)
    m = random.choice([0, 15, 30, 45])
    total = h * 60 + m
    desc = (
        f"Выразите {h} ч в минутах. В ответ укажите одно число."
        if m == 0
        else f"Выразите {h} ч {m} мин в минутах. В ответ укажите одно число."
    )
    return {"title": title, "description": desc, "correct_answer": str(total), "points": points}


# Проценты по уровням (v2.1): все промежуточные и ответы — целые
PERCENT_VALUES_L1 = [10, 20, 25, 50]
PERCENT_VALUES_L2 = [10, 20, 25, 30, 40, 50, 60, 70, 75, 80, 90]
PERCENT_VALUES_L3 = [10, 15, 20, 25, 30, 40, 50]
PERCENT_VALUES = PERCENT_VALUES_L1  # совместимость


def _ns_for_percent(p: int, lo: int, hi: int) -> List[int]:
    """N из [lo, hi], для которых N*p/100 целое."""
    if p <= 0 or hi < lo:
        return []
    step = 100 // gcd(p, 100)
    start = ((lo + step - 1) // step) * step
    return list(range(start, hi + 1, step))


def _percent_int_multipliers(p: int):
    """Обратная совместимость: допустимые N для p% (целое)."""
    return _ns_for_percent(p, 4, 300)


def generate_territory_percent_task(difficulty: int) -> Dict[str, Any]:
    """Генератор «Проценты» для битвы за территорию (и PvP дуэли). v2.1

    Ур.1: проценты 10/20/25/50; найти p% от N; число по p%. N ≤ 200.
    Ур.2: расширенный набор процентов; текстовые задачи; какой % A от B. N ≤ 500.
    Ур.3: любые целые % 1–99; числа подбираются так, что все результаты целые.
    """
    difficulty = max(1, min(3, difficulty))
    points = 10 + difficulty * 4
    title = random.choice(PERCENT_TITLES) + f" #{random.randint(1, 1000)}"

    if difficulty == 1:
        kind = random.choice(["pct_of_number", "number_by_pct"])
        p = random.choice(PERCENT_VALUES_L1)
        if kind == "pct_of_number":
            allowed_N = [n for n in _ns_for_percent(p, 10, 120) if n * p // 100 >= 2]
            N = random.choice(allowed_N) if allowed_N else 40
            ans = N * p // 100
            desc = random.choice([
                f"Найдите {p}% от числа {N}. В ответ укажите одно число.",
                f"Сколько будет составлять {p}% от {N}? В ответ укажите одно число.",
                f"Число равно {N}. Найдите {p}% этого числа. В ответ укажите одно число.",
                f"Найдите, чему равны {p}% от величины {N}. В ответ укажите одно число.",
            ])
            return {"title": title, "description": desc, "correct_answer": str(ans), "points": points}
        R = random.randint(2, 50)
        whole = R * 100 // p
        if whole <= 0 or whole > 120:
            allowed_N = _ns_for_percent(p, 10, 120)
            whole = random.choice(allowed_N) if allowed_N else 100
            R = whole * p // 100
        desc = random.choice([
            f"{p}% от неизвестного числа равны {R}. Найдите это число. В ответ укажите одно число.",
            f"{R} — это {p}% некоторого числа. Найдите это число. В ответ укажите одно число.",
            f"Некоторое число. {p}% от него равны {R}. Чему равно исходное число? В ответ укажите одно число.",
        ])
        return {"title": title, "description": desc, "correct_answer": str(whole), "points": points}

    if difficulty == 2:
        templates = []
        for _ in range(4):
            p = random.choice(PERCENT_VALUES_L2)
            allowed_N = [n for n in _ns_for_percent(p, 20, 200) if n * p // 100 >= 1]
            if not allowed_N:
                continue
            N = random.choice(allowed_N)
            ans = N * p // 100
            templates.append({
                "desc": random.choice([
                    f"В классе {N} {_ru_count_word(N, 'ученик', 'ученика', 'учеников')}. {p}% из них участвовали в олимпиаде. Сколько учеников участвовали? В ответ укажите одно число.",
                    f"В корзине {N} {_ru_count_word(N, 'яблоко', 'яблока', 'яблок')}. {p}% из них зелёные. Сколько зелёных яблок? В ответ укажите одно число.",
                    f"Цена товара {N} {_ru_count_word(N, 'рубль', 'рубля', 'рублей')}. Скидка {p}%. Сколько рублей скидка? В ответ укажите одно число.",
                    f"На счёт положили {N} {_ru_count_word(N, 'рубль', 'рубля', 'рублей')}. Начислили {p}% годовых. Сколько рублей составят проценты за год? В ответ укажите одно число.",
                    f"Турист прошёл {N} км. {p}% пути он шёл по лесу. Сколько километров он прошёл по лесу? В ответ укажите одно число.",
                ]),
                "ans": str(ans),
            })
            final_price = N - ans
            if final_price > 0:
                templates.append({
                    "desc": random.choice([
                        f"Телефон стоит {N} {_ru_count_word(N, 'рубль', 'рубля', 'рублей')}. На него сделали скидку {p}%. Сколько рублей будет стоить телефон после скидки? В ответ укажите одно число.",
                        f"Товар стоит {N} {_ru_count_word(N, 'рубль', 'рубля', 'рублей')}. Скидка {p}%. Сколько рублей покупатель заплатит за товар после скидки? В ответ укажите одно число.",
                    ]),
                    "ans": str(final_price),
                })
        for _ in range(2):
            p = random.choice(PERCENT_VALUES_L2)
            allowed_N = [n for n in _ns_for_percent(p, 20, 200) if 2 <= n * p // 100 <= 120]
            if not allowed_N:
                continue
            whole = random.choice(allowed_N)
            R = whole * p // 100
            templates.append({
                "desc": random.choice([
                    f"{R} {_ru_count_word(R, 'ученик', 'ученика', 'учеников')} — это {p}% класса. Сколько всего учеников в классе? В ответ укажите одно число.",
                    f"{p}% от некоторой суммы равны {R} {_ru_count_word(R, 'рублю', 'рублям', 'рублям')}. Найдите эту сумму. В ответ укажите одно число.",
                    f"{R} — это {p}% некоторой величины. Найдите эту величину. В ответ укажите одно число.",
                ]),
                "ans": str(whole),
            })
        p = random.choice(PERCENT_VALUES_L2)
        allowed_N = _ns_for_percent(p, 40, 200)
        N = random.choice(allowed_N) if allowed_N else 100
        sold = N * p // 100
        rest = N - sold
        if rest > 0:
            templates.append({
                "desc": random.choice([
                    f"В магазине было {N} кг яблок. Продали {p}% от этого количества. Сколько килограммов яблок осталось? В ответ укажите одно число.",
                    f"Было {N} {_ru_count_word(N, 'страница', 'страницы', 'страниц')}. Прочитали {p}%. Сколько страниц осталось прочитать? В ответ укажите одно число.",
                    f"На складе было {N} т продукции. Продали {p}%. Сколько тонн продукции осталось продать? В ответ укажите одно число.",
                ]),
                "ans": str(rest),
            })
        for _ in range(8):
            p = random.choice(PERCENT_VALUES_L2)
            allowed_B = [n for n in _ns_for_percent(p, 20, 200) if n * p // 100 >= 1]
            if not allowed_B:
                continue
            B = random.choice(allowed_B)
            A = B * p // 100
            templates.append({
                "desc": random.choice([
                    f"Сколько процентов составляет число {A} от числа {B}? В ответ укажите только число (без знака %).",
                    f"Какой процент от {B} составляет {A}? В ответ укажите одно число.",
                ]),
                "ans": str(p),
            })
        if not templates:
            templates = [{"desc": "Найдите 25% от 40. В ответ укажите одно число.", "ans": "10"}]
        choice = random.choice(templates)
        return {"title": title, "description": choice["desc"], "correct_answer": choice["ans"], "points": points}

    # --- Уровень 3: два шага с удобными процентами, все результаты целые ---
    templates_l3 = []
    for _ in range(12):
        p = random.choice(PERCENT_VALUES_L3)
        q = random.choice(PERCENT_VALUES_L3)
        # N кратно 100/gcd(100+p, 100), чтобы N*(100+p)/100 было целым
        step_up = 100 // gcd(100 + p, 100)
        candidates = []
        for N in range(step_up, 201, step_up):
            first = N * (100 + p) // 100
            if first * (100 - q) % 100 != 0:
                continue
            second = first * (100 - q) // 100
            if second > 0:
                candidates.append((N, first, second))
            if len(candidates) >= 8:
                break
        if candidates:
            N, first, second = random.choice(candidates)
            templates_l3.append({
                "desc": f"Число {N} увеличили на {p}%, затем полученный результат уменьшили на {q}%. Какое число получилось? В ответ укажите одно число.",
                "ans": str(second),
            })
        # Уменьшили, затем увеличили
        step_down = 100 // gcd(p, 100)
        candidates2 = []
        for N in range(max(40, step_down), 201, step_down):
            first = N * (100 - p) // 100
            if first <= 0 or first * (100 + q) % 100 != 0:
                continue
            second = first * (100 + q) // 100
            if second > 0:
                candidates2.append((N, second))
            if len(candidates2) >= 8:
                break
        if candidates2:
            N, second = random.choice(candidates2)
            templates_l3.append({
                "desc": f"Число {N} уменьшили на {p}%, затем результат увеличили на {q}%. Какое число получилось? В ответ укажите одно число.",
                "ans": str(second),
            })

    for _ in range(6):
        p = random.choice(PERCENT_VALUES_L3)
        q = random.choice(PERCENT_VALUES_L3)
        step1 = 100 // gcd(p, 100)
        for N in range(max(40, step1), 201, step1):
            a = N * p // 100
            rest = N - a
            if rest <= 0 or rest * q % 100 != 0:
                continue
            b = rest * q // 100
            templates_l3.append({
                "desc": (
                    f"В магазине было {N} кг муки. Продали {p}% от всей муки, затем {q}% от остатка. "
                    f"Сколько всего килограммов муки продали? В ответ укажите одно число."
                ),
                "ans": str(a + b),
            })
            break

    for _ in range(5):
        p = random.choice([10, 15, 20, 25, 30])
        q = random.choice([10, 15, 20, 25, 30])
        step = 100 // gcd(p, 100)
        for base in range(max(80, step), 241, step):
            after1 = base * (100 - p) // 100
            if after1 * (100 - q) % 100 != 0:
                continue
            after2 = after1 * (100 - q) // 100
            if after2 <= 0:
                continue
            templates_l3.append({
                "desc": (
                    f"Товар стоил {base} {_ru_count_word(base, 'рубль', 'рубля', 'рублей')}. Сначала его цену снизили на {p}%, затем ещё раз снизили на {q}%. "
                    f"Сколько рублей стал стоить товар? В ответ укажите одно число."
                ),
                "ans": str(after2),
            })
            templates_l3.append({
                "desc": (
                    f"Товар сначала подешевел на {p}%, затем ещё на {q}% и стал стоить {after2} {_ru_count_word(after2, 'рубль', 'рубля', 'рублей')}. "
                    f"Сколько рублей стоил товар изначально? В ответ укажите одно число."
                ),
                "ans": str(base),
            })
            break

    if not templates_l3:
        templates_l3 = [{"desc": "Найдите 25% от 80. В ответ укажите одно число.", "ans": "20"}]
    choice = random.choice(templates_l3)
    return {"title": title, "description": choice["desc"], "correct_answer": choice["ans"], "points": points}


# --- Десятичные дроби (генераторы 19–22) ---

DECIMAL_CONV_TITLES = [
    "Перевод дробей",
    "Десятичные и обыкновенные",
    "Перевод десятичных дробей",
]
DECIMAL_ADD_SUB_TITLES = [
    "Сложение и вычитание десятичных",
    "Десятичные: сумма и разность",
]
DECIMAL_MUL_DIV_TITLES = [
    "Умножение и деление десятичных",
    "Десятичные: произведение и частное",
]
DECIMAL_WORD_TITLES = [
    "Задачи на десятичные дроби",
    "Десятичные дроби: текстовые задачи",
]


def _finite_denominators(max_den: int) -> List[int]:
    """Знаменатели вида 2^a * 5^b, 2 ≤ den ≤ max_den."""
    dens = []
    a = 0
    while (1 << a) <= max_den:
        b = 0
        while True:
            d = (1 << a) * (5 ** b)
            if d > max_den:
                break
            if d >= 2:
                dens.append(d)
            b += 1
        a += 1
    return sorted(set(dens))


def _is_finite_decimal(f: Fraction) -> bool:
    d = abs(f.denominator)
    while d % 2 == 0:
        d //= 2
    while d % 5 == 0:
        d //= 5
    return d == 1


def _frac_to_decimal_str(f: Fraction, max_places: int = 4) -> str:
    """Конечная десятичная запись Fraction без лишних нулей.

    Если нужно больше max_places знаков — ValueError (вызывающий код подбирает другие числа).
    """
    if not _is_finite_decimal(f):
        raise ValueError("infinite decimal")
    sign = "-" if f < 0 else ""
    f = abs(f)
    int_part = f.numerator // f.denominator
    rem = f.numerator % f.denominator
    if rem == 0:
        return sign + str(int_part)
    digits = []
    den = f.denominator
    while rem != 0:
        if len(digits) >= max_places:
            raise ValueError("too many decimal places")
        rem *= 10
        digits.append(str(rem // den))
        rem %= den
    s = "".join(digits).rstrip("0")
    if not s:
        return sign + str(int_part)
    return sign + f"{int_part}.{s}"


def _random_finite_fraction(max_den: int, allow_improper: bool = True) -> Fraction:
    dens = _finite_denominators(max_den)
    den = random.choice(dens)
    if allow_improper:
        num = random.randint(1, den * 4)
    else:
        num = random.randint(1, den - 1) if den > 1 else 1
    f = Fraction(num, den)
    return f


def _format_decimal_html(dec_str: str) -> str:
    """Оформление десятичной дроби в условии задачи (с запятой)."""
    display = str(dec_str).replace(".", ",")
    return f'<span class="task-decimal">{display}</span>'


def _format_fraction_value_html(f: Fraction) -> str:
    """Обыкновенная/смешанная дробь в HTML (вертикальная запись)."""
    ip, rn, rd = _to_mixed_irreducible(f.numerator, f.denominator)
    if rn == 0:
        return f'<span class="frac-int-only">{ip}</span>'
    return _format_fraction_html(ip, rn, rd)


def _op_html(op: str) -> str:
    symbols = {"+": "+", "-": "−", "*": "×", "×": "×", ":": "÷", "÷": "÷", "/": "÷"}
    return f'<span class="task-add-sub-op">{symbols.get(op, op)}</span>'


def generate_decimal_fraction_conversion(difficulty: int) -> Dict[str, Any]:
    """Генератор «Перевод дробей»: десятичная ↔ обыкновенная (конечные)."""
    difficulty = max(1, min(3, difficulty))
    points = 12 + difficulty * 4
    title = "Перевод дробей"
    max_den = {1: 10, 2: 20, 3: 25}[difficulty]
    max_int = {1: 0, 2: 2, 3: 4}[difficulty]
    direction = random.choice(["dec_to_frac", "frac_to_dec"])

    if direction == "frac_to_dec":
        for _ in range(40):
            dens = [d for d in _finite_denominators(max_den) if d <= max_den]
            den = random.choice(dens)
            if difficulty == 1:
                num = random.choice([1, den // 2 if den > 2 else 1, den - 1] + list(range(1, den)))
                num = max(1, min(num, den - 1)) if den > 1 else 1
                f = Fraction(num, den)
            else:
                int_p = random.randint(1 if difficulty >= 3 else 0, max_int)
                num = random.randint(1, den - 1) if den > 1 else 1
                f = Fraction(int_p * den + num, den)
            if not _is_finite_decimal(f):
                continue
            try:
                dec = _frac_to_decimal_str(f, max_places=3 if difficulty >= 2 else 2)
            except ValueError:
                continue
            places = len(dec.split(".")[1]) if "." in dec else 0
            if places > (2 if difficulty == 1 else 3):
                continue
            if difficulty >= 3 and places < 2:
                continue
            g = gcd(f.numerator, f.denominator)
            f = Fraction(f.numerator // g, f.denominator // g)
            frac_html = _format_fraction_value_html(f)
            desc = random.choice([
                f"Переведите обыкновенную дробь {frac_html} в десятичную. В ответ укажите одно число.",
                f"Запишите дробь {frac_html} в виде десятичной дроби. В ответ укажите одно число.",
            ])
            return {
                "title": title,
                "description": desc,
                "correct_answer": dec,
                "points": points,
                "answer_hint": "decimal",
            }

    # dec → frac
    for _ in range(40):
        dens = _finite_denominators(max_den)
        den = random.choice(dens)
        int_p = random.randint(1 if difficulty >= 3 else 0, max_int)
        num = random.randint(1, den - 1) if den > 1 else 1
        f = Fraction(int_p * den + num, den)
        if not _is_finite_decimal(f):
            continue
        try:
            dec = _frac_to_decimal_str(f, max_places=3 if difficulty >= 2 else 2)
        except ValueError:
            continue
        places = len(dec.split(".")[1]) if "." in dec else 0
        if places > (2 if difficulty == 1 else 3):
            continue
        if difficulty >= 3 and places < 2:
            continue
        ip, rn, rd = _to_mixed_irreducible(f.numerator, f.denominator)
        if rn == 0:
            continue
        dec_html = _format_decimal_html(dec)
        desc = (
            f"Переведите десятичную дробь {dec_html} в обыкновенную (смешанную) несократимую дробь. "
            f"В ответе укажите целую часть, числитель и знаменатель."
        )
        return {
            "title": title,
            "description": desc,
            "correct_answer": f"{ip}|{rn}|{rd}",
            "points": points,
            "answer_type": "mixed_fraction",
            "display_frac": dec_html,
            "display_kind": "decimal",
            "int_part_zero": (ip == 0),
        }
    fallback_dec = "4.75" if difficulty >= 3 else ("1.25" if difficulty == 2 else "0.5")
    fallback_ans = "4|3|4" if difficulty >= 3 else ("1|1|4" if difficulty == 2 else "0|1|2")
    return {
        "title": title,
        "description": (
            f"Переведите десятичную дробь {_format_decimal_html(fallback_dec)} в обыкновенную (смешанную) несократимую дробь. "
            f"В ответе укажите целую часть, числитель и знаменатель."
        ),
        "correct_answer": fallback_ans,
        "points": points,
        "answer_type": "mixed_fraction",
        "display_frac": _format_decimal_html(fallback_dec),
        "display_kind": "decimal",
        "int_part_zero": difficulty == 1,
    }


def generate_decimal_add_sub(difficulty: int) -> Dict[str, Any]:
    """Генератор «Сложение и вычитание десятичных»."""
    difficulty = max(1, min(3, difficulty))
    points = 12 + difficulty * 4
    title = "Сложение и вычитание десятичных"
    instruction = (
        "Вычислите выражение ниже. В ответ укажите одно число (десятичную дробь или целое)."
    )

    def rnd_dec(places: int, lo: float = 0.1, hi: float = 99.0) -> Fraction:
        scale = 10 ** places
        lo_i = max(1, int(lo * scale))
        hi_i = int(hi * scale)
        choices = [n for n in range(lo_i, hi_i + 1) if n % scale != 0]
        if not choices:
            choices = [lo_i]
        return Fraction(random.choice(choices), scale)

    def dec_h(f: Fraction) -> str:
        return _format_decimal_html(_frac_to_decimal_str(f))

    def frac_h(f: Fraction) -> str:
        return _format_fraction_value_html(f)

    for attempt in range(50):
        try:
            if difficulty == 1:
                places = 1
                a = rnd_dec(places, 0.1, 20)
                b = rnd_dec(places, 0.1, 20)
                if random.choice([True, False]):
                    expr_html = f"{dec_h(a)} {_op_html('+')} {dec_h(b)}"
                    res = a + b
                else:
                    if a < b:
                        a, b = b, a
                    if a == b:
                        continue
                    expr_html = f"{dec_h(a)} {_op_html('-')} {dec_h(b)}"
                    res = a - b
                    if res <= 0:
                        continue
            elif difficulty == 2:
                kind = random.choice(["dec_dec", "dec_frac", "frac_dec"])
                if kind == "dec_dec":
                    a = rnd_dec(random.randint(1, 3), 0.05, 40)
                    b = rnd_dec(random.randint(1, 3), 0.05, 40)
                    if random.choice([True, False]):
                        expr_html = f"{dec_h(a)} {_op_html('+')} {dec_h(b)}"
                        res = a + b
                    else:
                        if a < b:
                            a, b = b, a
                        if a == b:
                            continue
                        expr_html = f"{dec_h(a)} {_op_html('-')} {dec_h(b)}"
                        res = a - b
                        if res <= 0:
                            continue
                else:
                    a = rnd_dec(random.randint(1, 3), 0.1, 20)
                    fr = _random_finite_fraction(20, allow_improper=False)
                    if random.choice([True, False]):
                        expr_html = f"{dec_h(a)} {_op_html('+')} {frac_h(fr)}"
                        res = a + fr
                    else:
                        if a < fr:
                            expr_html = f"{frac_h(fr)} {_op_html('-')} {dec_h(a)}"
                            res = fr - a
                        else:
                            expr_html = f"{dec_h(a)} {_op_html('-')} {frac_h(fr)}"
                            res = a - fr
            else:
                kind = random.choice(["three", "parens", "mul_in"])
                a = rnd_dec(1, 0.5, 15)
                b = _random_finite_fraction(16, allow_improper=False)
                c = rnd_dec(2, 0.1, 10)
                if kind == "three":
                    expr_html = f"{frac_h(b)} {_op_html('+')} {dec_h(a)} {_op_html('-')} {dec_h(c)}"
                    res = b + a - c
                elif kind == "parens":
                    expr_html = (
                        f"<span class=\"task-multi-frac-group\">({dec_h(a)} {_op_html('+')} {frac_h(b)})</span> "
                        f"{_op_html('-')} {dec_h(c)}"
                    )
                    res = a + b - c
                else:
                    k = random.randint(2, 5)
                    expr_html = f"{dec_h(a)} {_op_html('×')} {k} {_op_html('-')} {frac_h(b)}"
                    res = a * k - b
                if res <= 0:
                    continue
            if not _is_finite_decimal(res):
                continue
            ans = _frac_to_decimal_str(res, max_places=3)
            return {
                "title": title,
                "description": instruction,
                "correct_answer": ans,
                "points": points,
                "display_frac1": expr_html,
                "multi_frac_expression": True,
                "answer_hint": "decimal",
            }
        except ValueError:
            continue

    return {
        "title": title,
        "description": instruction,
        "correct_answer": "5.7",
        "points": points,
        "display_frac1": f"{_format_decimal_html('2.5')} {_op_html('+')} {_format_decimal_html('3.2')}",
        "multi_frac_expression": True,
        "answer_hint": "decimal",
    }


def generate_decimal_mul_div(difficulty: int) -> Dict[str, Any]:
    """Генератор «Умножение и деление десятичных»."""
    difficulty = max(1, min(3, difficulty))
    points = 12 + difficulty * 4
    title = "Умножение и деление десятичных"
    instruction = (
        "Вычислите выражение ниже. В ответ укажите одно число (десятичную дробь или целое)."
    )

    def rnd_dec(places: int, lo: int, hi: int) -> Fraction:
        scale = 10 ** places
        choices = [n for n in range(lo, hi + 1) if n % scale != 0]
        if not choices:
            choices = [lo]
        return Fraction(random.choice(choices), scale)

    def dec_h(f: Fraction) -> str:
        return _format_decimal_html(_frac_to_decimal_str(f))

    def frac_h(f: Fraction) -> str:
        return _format_fraction_value_html(f)

    for _ in range(60):
        try:
            if difficulty == 1:
                kind = random.choice(["shift10", "shift01", "mul_nat", "div_nat"])
                a = rnd_dec(1, 11, 49)
                if kind == "shift10":
                    k = random.choice([10, 100])
                    if random.choice([True, False]):
                        expr_html = f"{dec_h(a)} {_op_html('×')} {k}"
                        res = a * k
                    else:
                        expr_html = f"{dec_h(a)} {_op_html('÷')} {k}"
                        res = a / k
                elif kind == "shift01":
                    k = Fraction(1, random.choice([10, 100]))
                    if random.choice([True, False]):
                        expr_html = f"{dec_h(a)} {_op_html('×')} {dec_h(k)}"
                        res = a * k
                    else:
                        expr_html = f"{dec_h(a)} {_op_html('÷')} {dec_h(k)}"
                        res = a / k
                elif kind == "mul_nat":
                    n = random.randint(2, 9)
                    expr_html = f"{dec_h(a)} {_op_html('×')} {n}"
                    res = a * n
                else:
                    n = random.choice([2, 4, 5, 8])
                    a = Fraction(random.randint(2, 40) * n, 10)
                    if a.denominator == 1:
                        continue
                    expr_html = f"{dec_h(a)} {_op_html('÷')} {n}"
                    res = a / n
            elif difficulty == 2:
                kind = random.choice(["mul_dec", "div_dec", "mul_frac"])
                if kind == "mul_dec":
                    a = rnd_dec(1, 11, 50)
                    b = rnd_dec(1, 1, 9)
                    expr_html = f"{dec_h(a)} {_op_html('×')} {dec_h(b)}"
                    res = a * b
                elif kind == "div_dec":
                    res_target = Fraction(random.randint(2, 40), random.choice([1, 2, 4, 5, 10]))
                    b = rnd_dec(2, 5, 50)
                    a = res_target * b
                    if not _is_finite_decimal(a) or not _is_finite_decimal(b):
                        continue
                    expr_html = f"{dec_h(a)} {_op_html('÷')} {dec_h(b)}"
                    res = res_target
                else:
                    a = rnd_dec(2, 10, 90)
                    fr = _random_finite_fraction(10, allow_improper=False)
                    expr_html = f"{dec_h(a)} {_op_html('×')} {frac_h(fr)}"
                    res = a * fr
            else:
                kind = random.choice(["chain", "mixed", "div_add"])
                a = rnd_dec(1, 15, 40)
                b = rnd_dec(1, 2, 8)
                c = rnd_dec(1, 2, 10)
                fr = _random_finite_fraction(8, allow_improper=False)
                if kind == "chain":
                    if b == c:
                        continue
                    expr_html = (
                        f"<span class=\"task-multi-frac-group\">({dec_h(a)} {_op_html('×')} {dec_h(b)})</span> "
                        f"{_op_html('÷')} {dec_h(c)}"
                    )
                    res = (a * b) / c
                elif kind == "mixed":
                    if a == b:
                        continue
                    expr_html = f"{frac_h(fr)} {_op_html('×')} {dec_h(a)} {_op_html('÷')} {dec_h(b)}"
                    res = fr * a / b
                else:
                    res_div = Fraction(random.randint(2, 20), 1)
                    b = rnd_dec(2, 5, 40)
                    a = res_div * b
                    c = rnd_dec(1, 1, 20)
                    expr_html = f"{dec_h(a)} {_op_html('÷')} {dec_h(b)} {_op_html('+')} {dec_h(c)}"
                    res = res_div + c
            if res <= 0 or not _is_finite_decimal(res):
                continue
            if "," not in expr_html and "frac" not in expr_html:
                continue
            ans = _frac_to_decimal_str(res, max_places=3)
            return {
                "title": title,
                "description": instruction,
                "correct_answer": ans,
                "points": points,
                "display_frac1": expr_html,
                "multi_frac_expression": True,
                "answer_hint": "decimal",
            }
        except ValueError:
            continue

    return {
        "title": title,
        "description": instruction,
        "correct_answer": "25",
        "points": points,
        "display_frac1": f"{_format_decimal_html('2.5')} {_op_html('×')} 10",
        "multi_frac_expression": True,
        "answer_hint": "decimal",
    }


def generate_decimal_word_tasks(difficulty: int) -> Dict[str, Any]:
    """Генератор «Задачи на десятичные дроби»."""
    difficulty = max(1, min(3, difficulty))
    points = 12 + difficulty * 4
    title = "Задачи на десятичные дроби"
    parts = [
        Fraction(1, 10), Fraction(2, 10), Fraction(3, 10), Fraction(4, 10), Fraction(5, 10),
        Fraction(1, 5), Fraction(2, 5), Fraction(1, 4), Fraction(3, 4), Fraction(1, 2),
        Fraction(1, 8), Fraction(3, 8), Fraction(1, 20), Fraction(1, 25),
    ]

    def d(f: Fraction) -> str:
        return _format_decimal_html(_frac_to_decimal_str(f))

    for _ in range(50):
        try:
            p = random.choice(parts)
            if difficulty == 1:
                if random.choice([True, False]):
                    candidates = [n for n in range(10, 101) if (Fraction(n) * p).denominator == 1]
                    if not candidates:
                        continue
                    N = random.choice(candidates)
                    ans_f = Fraction(N) * p
                    desc = random.choice([
                        f"Найдите {d(p)} от {N}. В ответ укажите одно число.",
                        f"Чему равны {d(p)} числа {N}? В ответ укажите одно число.",
                    ])
                else:
                    candidates = [n for n in range(10, 101) if (Fraction(n) * p).denominator == 1]
                    if not candidates:
                        continue
                    X = random.choice(candidates)
                    part_val = Fraction(X) * p
                    ans_f = Fraction(X)
                    desc = random.choice([
                        f"{d(p)} числа равны {d(part_val)}. Найдите это число. В ответ укажите одно число.",
                        f"Известно, что {d(p)} неизвестного числа составляют {d(part_val)}. Найдите число.",
                    ])
            elif difficulty == 2:
                kind = random.choice(["part_of_dec", "whole_by_part_dec", "diff"])
                if kind == "part_of_dec":
                    base = Fraction(random.randint(12, 96), 10)
                    ans_f = base * p
                    if not _is_finite_decimal(ans_f):
                        continue
                    desc = f"Найдите {d(p)} от {d(base)}. В ответ укажите одно число."
                elif kind == "whole_by_part_dec":
                    X = Fraction(random.randint(10, 50), 1)
                    part_val = X * p
                    if not _is_finite_decimal(part_val):
                        continue
                    ans_f = X
                    desc = (
                        f"{d(p)} числа равны {d(part_val)}. "
                        f"Найдите это число. В ответ укажите одно число."
                    )
                else:
                    a = Fraction(random.randint(25, 90), 10)
                    b = Fraction(random.randint(10, 40), 10)
                    if a <= b:
                        continue
                    ans_f = a - b
                    desc = (
                        f"Одно число равно {d(a)}, другое — {d(b)}. "
                        f"На сколько первое больше второго? В ответ укажите одно число."
                    )
            else:
                p = random.choice([Fraction(1, 4), Fraction(1, 5), Fraction(3, 10), Fraction(2, 5)])
                q = random.choice([Fraction(1, 5), Fraction(3, 10), Fraction(1, 4), Fraction(2, 5)])
                found = []
                for N in range(40, 201, 4):
                    sold1 = Fraction(N) * p
                    rest = Fraction(N) - sold1
                    sold2 = rest * q
                    left = rest - sold2
                    if left <= 0:
                        continue
                    ok = True
                    for x in (sold1, sold2, left):
                        if not _is_finite_decimal(x):
                            ok = False
                            break
                        s = _frac_to_decimal_str(x, 2)
                        if "." in s and len(s.split(".")[1]) > 1:
                            ok = False
                            break
                    if ok:
                        found.append((N, left))
                if not found:
                    continue
                N, left = random.choice(found)
                ans_f = left
                desc = (
                    f"В корзине {N} кг яблок. Продали {d(p)} всех яблок, "
                    f"а затем {d(q)} остатка. Сколько килограммов яблок осталось? "
                    f"В ответ укажите одно число."
                )

            if ans_f <= 0 or not _is_finite_decimal(ans_f):
                continue
            ans = _frac_to_decimal_str(ans_f, max_places=2)
            return {
                "title": title,
                "description": desc,
                "correct_answer": ans,
                "points": points,
                "answer_hint": "decimal",
            }
        except ValueError:
            continue

    return {
        "title": title,
        "description": f"Найдите {_format_decimal_html('0.3')} от 20. В ответ укажите одно число.",
        "correct_answer": "6",
        "points": points,
        "answer_hint": "decimal",
    }


def _mixed_to_fraction(int_part: int, num: int, den: int) -> Fraction:
    """Смешанное число (целая часть, числитель, знаменатель) в Fraction."""
    return Fraction(int_part * den + num, den)


def _mixed_display(int_part: int, num: int, den: int) -> str:
    """Строка для отображения смешанного числа: 1 1/2 или 2/3."""
    if int_part != 0 and num != 0:
        return f"{int_part} {num}/{den}"
    if int_part != 0:
        return str(int_part)
    return f"{num}/{den}"


# Максимум числитель/знаменатель в дробях (не больше двух знаков) для генераторов 4, 5, 7
MAX_FRAC_NUM_DEN = 99


def _eval_chain(operands: List[Fraction], ops: List[str]) -> Fraction:
    """Вычисление цепочки с приоритетом: сначала * и :, затем + и - (слева направо)."""
    if not operands:
        return Fraction(0)
    if len(operands) == 1:
        return operands[0]
    # Разбиваем на "слагаемые": каждое слагаемое — произведение/частное
    terms: List[Fraction] = []
    term_ops: List[str] = []
    i = 0
    current = operands[0]
    while i < len(ops):
        op = ops[i]
        if op in ("*", ":"):
            next_val = operands[i + 1]
            if op == "*":
                current = current * next_val
            else:
                if next_val == 0:
                    raise ZeroDivisionError
                current = current / next_val
            i += 1
        else:
            terms.append(current)
            term_ops.append(op)
            current = operands[i + 1]
            i += 1
    terms.append(current)
    # Суммируем: terms[0] + terms[1] - terms[2] + ...
    result = terms[0]
    for j, op in enumerate(term_ops):
        if op == "+":
            result += terms[j + 1]
        else:
            result -= terms[j + 1]
    return result


def _eval_chain_check_max_digits(
    operands: List[Fraction], ops: List[str], max_num_den: int = MAX_FRAC_NUM_DEN
) -> Tuple[Fraction, bool]:
    """Как _eval_chain, но проверяет: на каждом шаге числитель и знаменатель ≤ max_num_den. Возвращает (результат, True) или (Fraction(0), False)."""
    if not operands:
        return Fraction(0), True
    if len(operands) == 1:
        f = operands[0]
        if f.numerator <= max_num_den and f.denominator <= max_num_den:
            return f, True
        return Fraction(0), False
    terms: List[Fraction] = []
    term_ops: List[str] = []
    i = 0
    current = operands[0]
    if current.numerator > max_num_den or current.denominator > max_num_den:
        return Fraction(0), False
    while i < len(ops):
        op = ops[i]
        if op in ("*", ":"):
            next_val = operands[i + 1]
            if next_val.numerator > max_num_den or next_val.denominator > max_num_den:
                return Fraction(0), False
            if op == "*":
                current = current * next_val
            else:
                if next_val == 0:
                    raise ZeroDivisionError
                current = current / next_val
            if current.numerator > max_num_den or current.denominator > max_num_den:
                return Fraction(0), False
            i += 1
        else:
            terms.append(current)
            term_ops.append(op)
            current = operands[i + 1]
            if current.numerator > max_num_den or current.denominator > max_num_den:
                return Fraction(0), False
            i += 1
    terms.append(current)
    result = terms[0]
    for j, op in enumerate(term_ops):
        if op == "+":
            result += terms[j + 1]
        else:
            result -= terms[j + 1]
        if result.numerator > max_num_den or result.denominator > max_num_den:
            return Fraction(0), False
    return result, True


def _build_multi_frac_expr_display(operands_display: List[str], ops: List[str]) -> str:
    """Собирает строку выражения. Для смешанных +/− и ×/: оборачивает блоки ×/: в скобки."""
    op_symbols = {"+": "+", "-": "−", "*": "×", ":": ":"}
    has_mul_div = "*" in ops or ":" in ops
    has_add_sub = "+" in ops or "-" in ops
    if has_mul_div and has_add_sub:
        # Разбиваем на «слагаемые»: каждое — одно число или цепочка ×/:
        terms_display: List[str] = []
        term_ops: List[str] = []
        i = 0
        seg = [operands_display[0]]
        while i < len(ops):
            if ops[i] in ("*", ":"):
                seg.append(op_symbols[ops[i]])
                seg.append(operands_display[i + 1])
                i += 1
            else:
                term_ops.append(ops[i])
                terms_display.append(("(" + " ".join(seg) + ")") if len(seg) > 1 else seg[0])
                seg = [operands_display[i + 1]]
                i += 1
        terms_display.append(("(" + " ".join(seg) + ")") if len(seg) > 1 else seg[0])
        out = [terms_display[0]]
        for j, o in enumerate(term_ops):
            out.append(" " + op_symbols.get(o, o) + " ")
            out.append(terms_display[j + 1])
        return "".join(out)
    parts = [operands_display[0]]
    for i, op in enumerate(ops):
        parts.append(" " + op_symbols.get(op, op) + " ")
        parts.append(operands_display[i + 1])
    return "".join(parts)


def _build_multi_frac_expr_html(operands_mixed: List[Tuple[int, int, int]], ops: List[str]) -> str:
    """Собирает HTML выражения: дроби через _format_fraction_html (числитель над чертой, знаменатель под чертой)."""
    op_symbols = {"+": "+", "-": "−", "*": "×", ":": ":"}
    op_span = '<span class="task-add-sub-op">{}</span>'
    operands_html = [_format_fraction_html(i, n, d) for i, n, d in operands_mixed]
    has_mul_div = "*" in ops or ":" in ops
    has_add_sub = "+" in ops or "-" in ops
    if has_mul_div and has_add_sub:
        terms_html: List[str] = []
        term_ops: List[str] = []
        idx = 0
        seg_html = [operands_html[0]]
        seg_ops: List[str] = []
        while idx < len(ops):
            if ops[idx] in ("*", ":"):
                seg_ops.append(op_symbols[ops[idx]])
                seg_html.append(operands_html[idx + 1])
                idx += 1
            else:
                term_ops.append(ops[idx])
                if len(seg_html) > 1:
                    inner = seg_html[0]
                    for s in range(len(seg_ops)):
                        inner += " " + op_span.format(seg_ops[s]) + " " + seg_html[s + 1]
                    terms_html.append('<span class="task-multi-frac-group">(' + inner + ')</span>')
                else:
                    terms_html.append(seg_html[0])
                seg_html = [operands_html[idx + 1]]
                seg_ops = []
                idx += 1
        if len(seg_html) > 1:
            inner = seg_html[0]
            for s in range(len(seg_ops)):
                inner += " " + op_span.format(seg_ops[s]) + " " + seg_html[s + 1]
            terms_html.append('<span class="task-multi-frac-group">(' + inner + ')</span>')
        else:
            terms_html.append(seg_html[0])
        out = [terms_html[0]]
        for j, o in enumerate(term_ops):
            out.append(" " + op_span.format(op_symbols.get(o, o)) + " ")
            out.append(terms_html[j + 1])
        return "".join(out)
    parts = [operands_html[0]]
    for i, op in enumerate(ops):
        parts.append(" " + op_span.format(op_symbols.get(op, op)) + " ")
        parts.append(operands_html[i + 1])
    return "".join(parts)


def generate_territory_variable_expr_task(difficulty: int) -> Dict[str, Any]:
    """Генератор «Выражения с переменными» для битвы за территорию и PvP дуэлей.

    Найти значение выражения при заданных значениях переменных.
    Уровень 1: одна переменная, 2–3 действия, числа до 50.
    Уровень 2: две переменные, 4–6 действий, числа до 50.
    Уровень 3: 3–4 переменные, 6–8 действий, числа больше 50.
    Каждое действие при решении даёт натуральный результат (промежуточные суммы положительные).
    """
    difficulty = max(1, min(3, difficulty))
    points = 10 + difficulty * 4
    title = random.choice(VARIABLE_EXPR_TITLES) + f" #{random.randint(1, 1000)}"
    VAR_NAMES = ["x", "y", "z", "w"]

    if difficulty == 3 and random.random() < 0.35:
        v1, v2, v3 = random.sample(["a", "b", "x", "y"], 3)
        val1 = random.randint(2, 9)
        val2 = random.randint(2, 9)
        val3 = random.randint(2, 8)
        coef = random.randint(2, 5)
        ans = val1 * val1 + val2 * val2 + coef * val3
        expr = f"{v1}²+{v2}²+{coef}{v3}"
        desc = (
            f"Найдите значение выражения при заданных значениях переменных.\n\n"
            f"{expr}\n\nпри {v1}={val1}, {v2}={val2}, {v3}={val3}"
        )
        return {
            "title": title,
            "description": desc,
            "correct_answer": str(ans),
            "points": points,
        }

    if difficulty == 1:
        n_vars = 1
        n_terms = random.randint(2, 3)
        coef_min, coef_max = 1, 9
        value_min, value_max = 1, 9
    elif difficulty == 2:
        n_vars = 2
        n_terms = random.randint(4, 5)
        coef_min, coef_max = 1, 12
        value_min, value_max = 1, 12
    else:
        n_vars = 3
        n_terms = random.randint(5, 6)
        coef_min, coef_max = 1, 15
        value_min, value_max = 1, 12

    var_names = VAR_NAMES[:n_vars]
    max_attempts = 100
    for _ in range(max_attempts):
        # Слагаемые: (коэффициент, имя переменной или None для константы)
        terms = []
        for v in var_names:
            c = random.randint(coef_min, coef_max)
            if random.random() < 0.5:
                c = -c
            terms.append((c, v))
        for _ in range(n_terms - n_vars):
            if random.random() < 0.3:
                terms.append((random.randint(coef_min, coef_max) * (1 if random.random() < 0.7 else -1), None))
            else:
                v = random.choice(var_names)
                c = random.randint(coef_min, coef_max) * (1 if random.random() < 0.7 else -1)
                terms.append((c, v))

        # Случайные значения переменных
        values = {v: random.randint(value_min, value_max) for v in var_names}

        def term_value(t):
            c, v = t
            return c * (values[v] if v else 1)

        term_values = [term_value(t) for t in terms]
        total = sum(term_values)
        if total <= 0:
            continue

        # Упорядочиваем слагаемые так, чтобы при вычислении слева направо промежуточная сумма была натуральной
        positive = [(i, term_values[i]) for i in range(len(terms)) if term_values[i] > 0]
        negative = [(i, term_values[i]) for i in range(len(terms)) if term_values[i] < 0]
        positive.sort(key=lambda x: -x[1])
        negative.sort(key=lambda x: x[1])  # наименее отрицательные первые
        order = [x[0] for x in positive] + [x[0] for x in negative]
        running = 0
        ok = True
        for i in order:
            running += term_values[i]
            if running < 1:
                ok = False
                break
        if not ok:
            continue

        # Собираем выражение в нужном порядке (слева направо — натуральные промежуточные суммы)
        ordered_terms = [terms[i] for i in order]
        parts = []
        for i, (c, v) in enumerate(ordered_terms):
            var_str = v if v else ""
            coef_str = "" if v and abs(c) == 1 else str(abs(c))
            if i == 0:
                if c < 0:
                    parts.append("-" + coef_str + var_str)
                else:
                    parts.append(coef_str + var_str)
            else:
                if c >= 0:
                    parts.append("+" + coef_str + var_str)
                else:
                    parts.append("-" + coef_str + var_str)
        expr = "".join(parts)
        cond = ", ".join(f"{v}={values[v]}" for v in var_names)
        desc = f"Найдите значение выражения при заданных значениях переменных.\n\n{expr}\n\nпри {cond}"
        return {
            "title": title,
            "description": desc,
            "correct_answer": str(total),
            "points": points,
        }

    # запасной вариант: только положительные коэффициенты
    terms = []
    for v in var_names:
        terms.append((random.randint(1, coef_max), v))
    for _ in range(n_terms - n_vars):
        if random.random() < 0.4:
            terms.append((random.randint(1, coef_max), None))
        else:
            terms.append((random.randint(1, coef_max), random.choice(var_names)))
    values = {v: random.randint(value_min, value_max) for v in var_names}
    total = sum((c * (values[v] if v else 1) for c, v in terms))
    def _coef_txt(c, v):
        if v and c == 1:
            return v
        return str(c) + (v or "")
    parts = [_coef_txt(terms[0][0], terms[0][1])]
    for (c, v) in terms[1:]:
        parts.append("+" + _coef_txt(c, v))
    expr = "".join(parts)
    cond = ", ".join(f"{v}={values[v]}" for v in var_names)
    desc = f"Найдите значение выражения при заданных значениях переменных.\n\n{expr}\n\nпри {cond}"
    return {"title": title, "description": desc, "correct_answer": str(total), "points": points}


def generate_territory_multi_frac_task(difficulty: int) -> Dict[str, Any]:
    """Генератор «Несколько действий с дробями» для битвы за территорию.

    Выражения из дробей/смешанных чисел с операциями +, −, ×, : и скобками.
    Все результаты положительные. Ответ: несократимая дробь с целой частью (int|num|den).
    На каждом шаге вычисления числитель и знаменатель не более двух знаков (≤ 99).

    Уровень 1: только + и −, 3–4 действия, знаменатели 2–9, смешанные числа.
    Уровень 2: +, −, × и скобки, 3–5 действий, знаменатели 2–9.
    Уровень 3: +, −, ×, : и скобки, 4–6 действий, знаменатели 2–9.
    """
    difficulty = max(1, min(3, difficulty))
    points = 12 + difficulty * 4
    title = random.choice(MULTI_FRAC_TITLES) + f" #{random.randint(1, 1000)}"
    instruction = "Вычислите выражение ниже. В ответе укажите несократимую дробь и выделите целую часть, если это возможно."

    # Знаменатели 2–9, чтобы промежуточные дроби укладывались в ≤ 99
    den_lo, den_hi = 2, 9
    if difficulty == 1:
        ops_min, ops_max = 3, 4
        allowed_ops = ["+", "-"]
        int_max = 3
    elif difficulty == 2:
        ops_min, ops_max = 3, 5
        allowed_ops = ["+", "-", "*"]
        int_max = 4
    else:
        ops_min, ops_max = 4, 6
        allowed_ops = ["+", "-", "*", ":"]
        int_max = 5

    def one_mixed() -> Tuple[int, int, int]:
        den = random.randint(den_lo, den_hi)
        num = random.randint(1, den - 1)
        g = gcd(num, den)
        while g != 1 and den > 1:
            num = random.randint(1, den - 1)
            g = gcd(num, den)
        int_p = random.randint(0, int_max)
        return int_p, num, den

    max_attempts = 250
    for _ in range(max_attempts):
        n_ops = random.randint(ops_min, ops_max)
        n_operands = n_ops + 1
        operands_mixed = [one_mixed() for _ in range(n_operands)]
        ops = [random.choice(allowed_ops) for _ in range(n_ops)]

        # Для уровня 1: стараемся, чтобы сумма положительных слагаемых была больше суммы отрицательных
        if difficulty == 1:
            plus_count = sum(1 for o in ops if o == "+")
            minus_count = sum(1 for o in ops if o == "-")
            if minus_count > plus_count and random.random() < 0.7:
                ops = [random.choice(["+", "-"]) for _ in range(n_ops)]
                if all(o == "-" for o in ops):
                    ops[0] = "+"

        operands_frac = [_mixed_to_fraction(i, n, d) for i, n, d in operands_mixed]
        if len(set(operands_frac)) < len(operands_frac):
            continue
        try:
            result, within_limit = _eval_chain_check_max_digits(
                operands_frac, ops, max_num_den=MAX_FRAC_NUM_DEN
            )
        except ZeroDivisionError:
            continue
        if not within_limit or result <= 0 or result.denominator > MAX_FRAC_NUM_DEN:
            continue

        # Приводим к смешанному несократимому виду
        num_val = result.numerator
        den_val = result.denominator
        if den_val <= 0:
            continue
        int_part, rem_num, rem_den = _to_mixed_irreducible(num_val, den_val)
        correct_answer = f"{int_part}|{rem_num}|{rem_den}"

        expr_html = _build_multi_frac_expr_html(operands_mixed, ops)

        return {
            "title": title,
            "description": instruction,
            "correct_answer": correct_answer,
            "points": points,
            "answer_type": "add_sub_fractions",
            "display_frac1": expr_html,
            "display_frac2": "",
            "display_operator": "",
            "int_part_zero": (int_part == 0),
            "multi_frac_expression": True,
            "_meta": {"difficulty": difficulty, "n_ops": n_ops},
        }

    # Fallback: несколько действий, чтобы уровень не проседал до одной суммы
    fallback_ops = ["+", "-", "+"] if difficulty == 1 else (["+", "*", "-"] if difficulty == 2 else ["*", ":", "+", "-"])
    operands_mixed = [one_mixed() for _ in range(len(fallback_ops) + 1)]
    operands_frac = [_mixed_to_fraction(i, n, d) for i, n, d in operands_mixed]
    try:
        result, _within = _eval_chain_check_max_digits(operands_frac, fallback_ops, max_num_den=MAX_FRAC_NUM_DEN)
    except ZeroDivisionError:
        result = Fraction(0)
    if result <= 0:
        operands_mixed = [(1, 1, 2), (2, 1, 3), (1, 1, 4), (0, 1, 5)]
        fallback_ops = ["+", "-", "+"]
        operands_frac = [_mixed_to_fraction(i, n, d) for i, n, d in operands_mixed]
        result, _within = _eval_chain_check_max_digits(operands_frac, fallback_ops, max_num_den=MAX_FRAC_NUM_DEN)
    int_part, rem_num, rem_den = _to_mixed_irreducible(result.numerator, result.denominator)
    expr_html = _build_multi_frac_expr_html(operands_mixed, fallback_ops)
    return {
        "title": title,
        "description": instruction,
        "correct_answer": f"{int_part}|{rem_num}|{rem_den}",
        "points": points,
        "answer_type": "add_sub_fractions",
        "display_frac1": expr_html,
        "display_frac2": "",
        "display_operator": "",
        "int_part_zero": (int_part == 0),
        "multi_frac_expression": True,
        "_meta": {"difficulty": difficulty},
    }


def generate_territory_two_unknowns_task(difficulty: int) -> Dict[str, Any]:
    """Генератор «сумма/разность и части» для битвы за территорию."""
    task = generate_two_unknowns_word_task(difficulty=difficulty)
    return {
        "title": "сумма/разность и части",
        "description": task["description"],
        "correct_answer": task["correct_answer"],
        "points": 12 + difficulty * 4,
        "_meta": task.get("_meta", {}),
    }


def verify_task(task: Dict[str, Any], task_type: str) -> bool:
    """Проверяет правильность ответа и согласованность условия максимально надёжно."""
    try:
        meta = task.get("_meta", {})

        if task_type == "expression":
            ev = meta.get("ev")
            if not isinstance(ev, str):
                return False
            result = _safe_eval_int(ev)
            return result > 0 and task.get("correct_answer") == str(result) and "выражения" in task.get("description", "")
        
        elif task_type == "equation":
            equation = meta.get("equation")
            if not isinstance(equation, str):
                return False
            x = int(task["correct_answer"])
            left, right = equation.split("=", 1)
            left_eval = left.replace(":", "/").replace("·", "*").replace("x", str(x))
            lv = _safe_eval_int(left_eval)
            rv = int(right)
            return lv == rv and "уравнения" in task.get("description", "")
        
        elif task_type == "gcd_lcm":
            kind = meta.get("kind")
            if kind == "numeric":
                # Числовой вариант: доверяем meta.result
                result = int(meta.get("result"))
                return task.get("correct_answer") == str(result) and ("НОД" in task.get("description", "") or "НОК" in task.get("description", ""))
            # Текстовые: мета содержит ans
            ans = meta.get("ans")
            if ans is None:
                return False
            return task.get("correct_answer") == str(int(ans))

        elif task_type == "fraction":
            new_num = meta.get("new_num")
            new_den = meta.get("new_den")
            if not isinstance(new_num, int) or not isinstance(new_den, int) or new_den <= 0:
                return False
            return task.get("correct_answer") == f"{new_num}/{new_den}" and "знаменателем" in task.get("description", "")

        elif task_type == "reduce_fraction":
            p = meta.get("p")
            q = meta.get("q")
            a = meta.get("a")
            b = meta.get("b")
            if not all(isinstance(x, int) for x in [p, q, a, b]) or q <= 0 or b <= 0:
                return False
            if gcd(p, q) != 1:
                return False
            if a * q != b * p:
                return False
            return task.get("correct_answer") == f"{p}/{q}" and "Сократите дробь" in task.get("description", "")

        elif task_type == "part_word":
            ans = meta.get("ans")
            if ans is None:
                return False
            return task.get("correct_answer") == str(int(ans)) and isinstance(task.get("description"), str)

        elif task_type == "whole_from_part_word":
            ans = meta.get("ans")
            if ans is None:
                return False
            return task.get("correct_answer") == str(int(ans)) and "Сколько" in task.get("description", "")

        elif task_type == "part_fraction_word":
            num = meta.get("num")
            den = meta.get("den")
            if not isinstance(num, int) or not isinstance(den, int) or den <= 0:
                return False
            if gcd(num, den) != 1:
                return False
            return task.get("correct_answer") == f"{num}/{den}"

        elif task_type == "motion":
            ca = task.get("correct_answer", "")
            if not isinstance(ca, str) or not ca.isdigit() or int(ca) <= 0:
                return False
            expected = meta.get("expected")
            if not isinstance(expected, int) or expected <= 0:
                return False
            return ca == str(expected) and isinstance(task.get("description"), str)

        elif task_type == "simplify_x":
            var = meta.get("var")
            total_coeff = meta.get("total_coeff")
            if not isinstance(var, str) or not isinstance(total_coeff, int) or total_coeff <= 0:
                return False
            expected = var if total_coeff == 1 else f"{total_coeff}{var}"
            return task.get("correct_answer") == expected and task.get("description", "").startswith("Упростите выражение ")

        elif task_type == "two_unknowns_word":
            ans = meta.get("ans")
            if ans is None:
                return False
            ca = task.get("correct_answer")
            if ca != str(int(ans)):
                return False
            desc = task.get("description", "")
            if not isinstance(desc, str) or len(desc) < 20:
                return False
            # Минимальные маркеры: есть "В ответ укажите только число"
            return "В ответ укажите только число" in desc
    except Exception as e:
        # Ошибка при проверке - считаем задание неверным
        return False
    return False

def main():
    """Генерирует JSON файл с заданиями"""
    tasks = []
    per_type = 500

    print_task_themes()
    print()

    print("Генерация заданий на вычисление выражений...")
    for i in range(per_type):
        task = generate_expression_task()
        # Проверяем правильность
        if verify_task(task, "expression"):
            tasks.append(_strip_meta(task))
            print(f"  [OK] Задание {i+1}/{per_type} создано")
        else:
            # Если не прошло проверку, генерируем заново
            attempts = 0
            while not verify_task(task, "expression") and attempts < 10:
                task = generate_expression_task()
                attempts += 1
            if verify_task(task, "expression"):
                tasks.append(_strip_meta(task))
                print(f"  [OK] Задание {i+1}/{per_type} создано (после {attempts+1} попыток)")
            else:
                print(f"  [ERROR] Ошибка при создании задания {i+1}/{per_type}")
    
    print("\nГенерация заданий на решение уравнений...")
    for i in range(per_type):
        task = generate_equation_task()
        # Проверяем правильность
        if verify_task(task, "equation"):
            tasks.append(_strip_meta(task))
            print(f"  [OK] Задание {i+per_type+1}/{per_type*10} создано")
        else:
            # Если не прошло проверку, генерируем заново
            attempts = 0
            while not verify_task(task, "equation") and attempts < 10:
                task = generate_equation_task()
                attempts += 1
            if verify_task(task, "equation"):
                tasks.append(_strip_meta(task))
                print(f"  [OK] Задание {i+per_type+1}/{per_type*10} создано (после {attempts+1} попыток)")
            else:
                print(f"  [ERROR] Ошибка при создании задания {i+per_type+1}/{per_type*10}")
    
    print("\nГенерация заданий на НОД и НОК...")
    for i in range(per_type):
        task = generate_gcd_lcm_task()
        # Проверяем правильность
        if verify_task(task, "gcd_lcm"):
            tasks.append(_strip_meta(task))
            print(f"  [OK] Задание {i+per_type*2+1}/{per_type*10} создано")
        else:
            # Если не прошло проверку, генерируем заново
            attempts = 0
            while not verify_task(task, "gcd_lcm") and attempts < 10:
                task = generate_gcd_lcm_task()
                attempts += 1
            if verify_task(task, "gcd_lcm"):
                tasks.append(_strip_meta(task))
                print(f"  [OK] Задание {i+per_type*2+1}/{per_type*10} создано (после {attempts+1} попыток)")
            else:
                print(f"  [ERROR] Ошибка при создании задания {i+per_type*2+1}/{per_type*10}")

    print("\nГенерация заданий на дроби (приведение к знаменателю)...")
    for i in range(per_type):
        task = generate_fraction_task()
        if verify_task(task, "fraction"):
            tasks.append(_strip_meta(task))
            print(f"  [OK] Задание {i+per_type*3+1}/{per_type*10} создано")
        else:
            attempts = 0
            while not verify_task(task, "fraction") and attempts < 10:
                task = generate_fraction_task()
                attempts += 1
            if verify_task(task, "fraction"):
                tasks.append(_strip_meta(task))
                print(f"  [OK] Задание {i+per_type*3+1}/{per_type*10} создано (после {attempts+1} попыток)")
            else:
                print(f"  [ERROR] Ошибка при создании задания {i+per_type*3+1}/{per_type*10}")

    print("\nГенерация заданий на дроби (сокращение)...")
    for i in range(per_type):
        task = generate_reduce_fraction_task()
        if verify_task(task, "reduce_fraction"):
            tasks.append(_strip_meta(task))
            print(f"  [OK] Задание {i+per_type*4+1}/{per_type*10} создано")
        else:
            attempts = 0
            while not verify_task(task, "reduce_fraction") and attempts < 10:
                task = generate_reduce_fraction_task()
                attempts += 1
            if verify_task(task, "reduce_fraction"):
                tasks.append(_strip_meta(task))
                print(f"  [OK] Задание {i+per_type*4+1}/{per_type*10} создано (после {attempts+1} попыток)")
            else:
                print(f"  [ERROR] Ошибка при создании задания {i+per_type*4+1}/{per_type*10}")

    print("\nГенерация текстовых задач на доли (часть от целого)...")
    for i in range(per_type):
        task = generate_part_of_whole_word_task()
        if verify_task(task, "part_word"):
            tasks.append(_strip_meta(task))
            print(f"  [OK] Задание {i+per_type*5+1}/{per_type*10} создано")
        else:
            attempts = 0
            while not verify_task(task, "part_word") and attempts < 10:
                task = generate_part_of_whole_word_task()
                attempts += 1
            if verify_task(task, "part_word"):
                tasks.append(_strip_meta(task))
                print(f"  [OK] Задание {i+per_type*5+1}/{per_type*10} создано (после {attempts+1} попыток)")
            else:
                print(f"  [ERROR] Ошибка при создании задания {i+per_type*5+1}/{per_type*10}")

    print("\nГенерация текстовых задач на доли (найти целое по части)...")
    for i in range(per_type):
        task = generate_whole_from_part_word_task()
        if verify_task(task, "whole_from_part_word"):
            tasks.append(_strip_meta(task))
            print(f"  [OK] Задание {i+per_type*6+1}/{per_type*10} создано")
        else:
            attempts = 0
            while not verify_task(task, "whole_from_part_word") and attempts < 10:
                task = generate_whole_from_part_word_task()
                attempts += 1
            if verify_task(task, "whole_from_part_word"):
                tasks.append(_strip_meta(task))
                print(f"  [OK] Задание {i+per_type*6+1}/{per_type*10} создано (после {attempts+1} попыток)")
            else:
                print(f"  [ERROR] Ошибка при создании задания {i+per_type*6+1}/{per_type*10}")

    print("\nГенерация задач на долю (какую часть составляет группа)...")
    for i in range(per_type):
        task = generate_part_fraction_word_task()
        if verify_task(task, "part_fraction_word"):
            tasks.append(_strip_meta(task))
            print(f"  [OK] Задание {i+per_type*7+1}/{per_type*10} создано")
        else:
            attempts = 0
            while not verify_task(task, "part_fraction_word") and attempts < 10:
                task = generate_part_fraction_word_task()
                attempts += 1
            if verify_task(task, "part_fraction_word"):
                tasks.append(_strip_meta(task))
                print(f"  [OK] Задание {i+per_type*7+1}/{per_type*10} создано (после {attempts+1} попыток)")
            else:
                print(f"  [ERROR] Ошибка при создании задания {i+per_type*7+1}/{per_type*10}")

    print("\nГенерация задач на движение...")
    # Ровно 500 задач: по 100 каждого вида
    motion_types = (["meet"] * 100) + (["opposite"] * 100) + (["catchup"] * 100) + (["downstream"] * 100) + (["upstream"] * 100)
    random.shuffle(motion_types)
    for i in range(per_type):
        task = generate_motion_task(motion_types[i])
        if verify_task(task, "motion"):
            tasks.append(_strip_meta(task))
            print(f"  [OK] Задание {i+per_type*8+1}/{per_type*10} создано")
        else:
            attempts = 0
            while not verify_task(task, "motion") and attempts < 10:
                task = generate_motion_task(motion_types[i])
                attempts += 1
            if verify_task(task, "motion"):
                tasks.append(_strip_meta(task))
                print(f"  [OK] Задание {i+per_type*8+1}/{per_type*10} создано (после {attempts+1} попыток)")
            else:
                print(f"  [ERROR] Ошибка при создании задания {i+per_type*8+1}/{per_type*10}")

    print("\nГенерация заданий на упрощение выражений с x...")
    for i in range(per_type):
        task = generate_simplify_x_expression_task()
        if verify_task(task, "simplify_x"):
            tasks.append(_strip_meta(task))
            print(f"  [OK] Задание {i+per_type*9+1}/{per_type*10} создано")
        else:
            attempts = 0
            while not verify_task(task, "simplify_x") and attempts < 10:
                task = generate_simplify_x_expression_task()
                attempts += 1
            if verify_task(task, "simplify_x"):
                tasks.append(_strip_meta(task))
                print(f"  [OK] Задание {i+per_type*9+1}/{per_type*10} создано (после {attempts+1} попыток)")
            else:
                print(f"  [ERROR] Ошибка при создании задания {i+per_type*9+1}/{per_type*10}")

    print("\nГенерация текстовых задач на две неизвестные (сумма/разность, части)...")
    for i in range(per_type):
        task = generate_two_unknowns_word_task()
        if verify_task(task, "two_unknowns_word"):
            tasks.append(_strip_meta(task))
            print(f"  [OK] Задание {i+per_type*10+1}/{per_type*11} создано")
        else:
            attempts = 0
            while not verify_task(task, "two_unknowns_word") and attempts < 10:
                task = generate_two_unknowns_word_task()
                attempts += 1
            if verify_task(task, "two_unknowns_word"):
                tasks.append(_strip_meta(task))
                print(f"  [OK] Задание {i+per_type*10+1}/{per_type*11} создано (после {attempts+1} попыток)")
            else:
                print(f"  [ERROR] Ошибка при создании задания {i+per_type*10+1}/{per_type*11}")
    
    # Сохраняем в JSON
    output = {
        "tasks": tasks
    }
    
    filename = "boss_tasks.json"
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    
    print(f"\n[OK] Создано {len(tasks)} заданий")
    print(f"[OK] Файл сохранен: {filename}")
    
    # Статистика
    expected_total = per_type * 11
    if len(tasks) != expected_total:
        print(f"[WARN] Ожидалось {expected_total} заданий, фактически {len(tasks)}")

    # Счётчики задаём по этапам генерации (так надёжнее любых эвристик по тексту)
    expression_count = per_type
    equation_count = per_type
    gcd_lcm_count = per_type
    fraction_count = per_type
    reduce_fraction_count = per_type
    part_word_count = per_type
    whole_from_part_count = per_type
    part_fraction_count = per_type
    motion_count = per_type
    simplify_x_count = per_type
    two_unknowns_count = per_type
    
    print(f"\nСтатистика:")
    print(f"  - Выражения: {expression_count}")
    print(f"  - Уравнения: {equation_count}")
    print(f"  - НОД/НОК: {gcd_lcm_count}")
    print(f"  - Дроби: {fraction_count}")
    print(f"  - Сокращение дробей: {reduce_fraction_count}")
    print(f"  - Текстовые задачи на доли: {part_word_count}")
    print(f"  - Найти целое по части: {whole_from_part_count}")
    print(f"  - Доля как дробь: {part_fraction_count}")
    print(f"  - Задачи на движение: {motion_count}")
    print(f"  - Упрощение выражений с x: {simplify_x_count}")
    print(f"  - Две неизвестные (текстовые): {two_unknowns_count}")

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Генератор заданий для босса (JSON)')
    parser.add_argument('--show-themes', action='store_true', help='Показать темы задач по типам и выйти')
    args = parser.parse_args()
    if args.show_themes:
        print_task_themes()
    else:
        main()
