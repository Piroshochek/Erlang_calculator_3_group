
# -*- coding: utf-8 -*-
"""Ядро калькулятора моносервисной модели Эрланга с отказами.

Модель M/M/v/0: пуассоновский поток заявок интенсивностью lambda,
v единиц ресурса, экспоненциальное обслуживание, заявка при занятости
всех каналов теряется.  Основные характеристики:

    p = E(v, a) = (a^v / v!) / sum_{k=0}^{v} (a^k / k!)
    m = a * (1 - p)
    delta = m / v

где a = lambda / mu — интенсивность предложенного трафика (Эрл).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict

MAX_V = 1_000_000
MAX_A = 1_000_000.0
EPS = 1e-12

#: Описание шести типовых задач: id -> (заголовок, известные, искомые)
TASKS = {
    1: ("Оценка характеристик", ("v", "a"), ("p", "m")),
    2: ("Допустимый трафик", ("v", "p"), ("a", "m")),
    3: ("Оценка нагрузки по занятости", ("v", "m"), ("a", "p")),
    4: ("Планирование ресурса", ("a", "p"), ("v", "m")),
    5: ("Ресурс по занятости", ("a", "m"), ("v", "p")),
    6: ("Ресурс и трафик по потерям", ("p", "m"), ("v", "a")),
}

PARAM_NAMES = {
    "v": "Число каналов v",
    "a": "Трафик a, Эрл",
    "p": "Доля потерь p",
    "m": "Занятые каналы m",
}


def erlang_b(v: int, a: float) -> float:
    """Вероятность потерь E(v, a) по рекуррентной формуле Эрланга.

    E(0, a) = 1;  E(r, a) = a*E(r-1, a) / (r + a*E(r-1, a)).
    Сложность O(v), вычисление численно устойчиво.
    """
    if v < 0:
        raise ValueError("Число каналов v не может быть отрицательным")
    if a < 0:
        raise ValueError("Трафик a не может быть отрицательным")
    if a == 0:
        return 0.0 if v > 0 else 1.0
    p = 1.0
    for r in range(1, v + 1):
        p = a * p / (r + a * p)
    return p


def mean_busy(v: int, a: float, p: float | None = None) -> float:
    """Среднее число занятых каналов m = a(1 - p)."""
    if p is None:
        p = erlang_b(v, a)
    return a * (1.0 - p)


def utilisation(v: int, m: float) -> float:
    """Коэффициент использования единицы ресурса delta = m / v."""
    return m / v if v else 0.0


def find_a_for_v_p(v: int, p: float) -> float:
    """Решение уравнения E(v, a) = p относительно a (метод бисекции)."""
    if not 0.0 < p < 1.0:
        raise ValueError("Доля потерь p должна быть в интервале (0; 1)")
    lo, hi = 0.0, max(1.0, float(v))
    while erlang_b(v, hi) < p:
        hi *= 2.0
        if hi > MAX_A:
            raise ValueError("Не удалось подобрать трафик a: p слишком велика")
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if erlang_b(v, mid) < p:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-13 * max(1.0, hi):
            break
    return 0.5 * (lo + hi)


def find_a_for_v_m(v: int, m: float) -> float:
    """Решение уравнения a(1 - E(v, a)) = m относительно a (бисекция)."""
    if m <= 0:
        raise ValueError("Среднее число занятых каналов m должно быть > 0")
    if m >= v:
        raise ValueError("Должно выполняться m < v")
    f = lambda a: a * (1.0 - erlang_b(v, a)) - m
    lo, hi = m, max(1.0, float(v))
    while f(hi) < 0:
        hi *= 2.0
        if hi > MAX_A:
            raise ValueError("Не удалось подобрать трафик a")
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if f(mid) < 0:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-13 * max(1.0, hi):
            break
    return 0.5 * (lo + hi)


def find_min_v(a: float, p: float, v_max: int = 200_000) -> int:
    """Минимальное v, при котором E(v, a) <= p (инкрементальная рекурсия)."""
    if a <= 0:
        raise ValueError("Трафик a должен быть > 0")
    if not 0.0 < p < 1.0:
        raise ValueError("Доля потерь p должна быть в интервале (0; 1)")
    e = 1.0
    v = 0
    while v < v_max:
        v += 1
        e = a * e / (v + a * e)
        if e <= p:
            return v
    raise ValueError("Требуемое число каналов превышает допустимый предел")


@dataclass
class Result:
    v: int
    a: float
    p: float
    m: float
    delta: float
    task: int

    def as_dict(self) -> Dict[str, float]:
        return {"v": self.v, "a": self.a, "p": self.p,
                "m": self.m, "delta": self.delta, "task": self.task}


def solve(task: int, **params) -> Result:
    """Решение одной из шести типовых задач.

    task=1: v, a -> p, m        task=4: a, p -> v, m
    task=2: v, p -> a, m        task=5: a, m -> v, p
    task=3: v, m -> a, p        task=6: p, m -> v, a
    """
    if task not in TASKS:
        raise ValueError("Неизвестный тип задачи")
    if task == 1:
        v, a = int(params["v"]), float(params["a"])
        p = erlang_b(v, a)
        m = mean_busy(v, a, p)
    elif task == 2:
        v, p = int(params["v"]), float(params["p"])
        a = find_a_for_v_p(v, p)
        m = mean_busy(v, a, p)
    elif task == 3:
        v, m = int(params["v"]), float(params["m"])
        a = find_a_for_v_m(v, m)
        p = erlang_b(v, a)
    elif task == 4:
        a, p = float(params["a"]), float(params["p"])
        v = find_min_v(a, p)
        m = mean_busy(v, a, p)
    elif task == 5:
        a, m = float(params["a"]), float(params["m"])
        if m >= a:
            raise ValueError("Должно выполняться m < a")
        p = 1.0 - m / a
        v = find_min_v(a, p)
        m = mean_busy(v, a, p)
    else:  # task == 6
        p, m = float(params["p"]), float(params["m"])
        a = m / (1.0 - p)
        v = find_min_v(a, p)
        m = mean_busy(v, a, p)
    if not (1 <= v <= MAX_V):
        raise ValueError("Число каналов вне допустимого диапазона")
    if not (0.0 < p < 1.0):
        raise ValueError("Доля потерь вне интервала (0; 1)")
    return Result(v=v, a=a, p=p, m=m, delta=utilisation(v, m), task=task)


def validate(task: int, **params) -> None:
    """Проверка корректности исходных данных задачи."""
    names = TASKS[task][1]
    for name in names:
        if name not in params:
            raise ValueError("Не задан параметр " + name)
    if "v" in params:
        v = params["v"]
        if not float(v).is_integer() or v < 1:
            raise ValueError("Число каналов v должно быть целым положительным")
        if v > MAX_V:
            raise ValueError("Число каналов v слишком велико")
    if "a" in params:
        a = float(params["a"])
        if not (0 < a <= MAX_A):
            raise ValueError("Трафик a должен быть в интервале (0; 10^6]")
    if "p" in params:
        p = float(params["p"])
        if not (0 < p < 1):
            raise ValueError("Доля потерь p должна быть в интервале (0; 1)")
    if "m" in params:
        m = float(params["m"])
        if m <= 0:
            raise ValueError("Среднее число занятых каналов m должно быть > 0")
        if "v" in params and m >= params["v"]:
            raise ValueError("Должно выполняться m < v")
        if "a" in params and m >= params["a"]:
            raise ValueError("Должно выполняться m < a")
