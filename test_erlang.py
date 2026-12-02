
# -*- coding: utf-8 -*-
"""Модульные тесты калькулятора модели Эрланга."""

import unittest

import erlang_core as core


class ErlangFormulaTest(unittest.TestCase):
    def test_known_values(self):
        self.assertAlmostEqual(core.erlang_b(0, 5.0), 1.0)
        self.assertAlmostEqual(core.erlang_b(1, 1.0), 0.5)
        self.assertAlmostEqual(core.erlang_b(2, 1.0), 0.2)
        self.assertAlmostEqual(core.erlang_b(3, 1.0), 0.0625)
        self.assertAlmostEqual(core.erlang_b(5, 1.0), 0.003067, places=6)
        self.assertAlmostEqual(core.erlang_b(10, 5.0), 0.018385, places=6)
        self.assertAlmostEqual(core.erlang_b(30, 20.0), 0.008457, places=6)

    def test_monotonicity(self):
        prev = 0.0
        for a in range(1, 20):
            cur = core.erlang_b(10, float(a))
            self.assertGreater(cur, prev)
            prev = cur

    def test_mean_busy(self):
        p = core.erlang_b(10, 5.0)
        self.assertAlmostEqual(core.mean_busy(10, 5.0), 5.0 * (1 - p))


class SixTasksTest(unittest.TestCase):
    def check_invariants(self, res, exact_p=True):
        self.assertGreaterEqual(res.v, 1)
        self.assertGreater(res.a, 0)
        self.assertTrue(0 < res.p < 1)
        p_actual = core.erlang_b(res.v, res.a)
        if exact_p:
            self.assertAlmostEqual(res.p, p_actual, places=9)
        else:
            # для задач 4-6 p - заданная норма, фактическая доля потерь не выше нормы
            self.assertLessEqual(p_actual, res.p + 1e-12)
        self.assertAlmostEqual(res.m, res.a * (1 - res.p), places=7)
        self.assertAlmostEqual(res.delta, res.m / res.v)

    def test_task1(self):
        res = core.solve(1, v=10, a=5.0)
        self.assertEqual(res.v, 10)
        self.assertAlmostEqual(res.p, 0.018385, places=6)
        self.assertAlmostEqual(res.m, 4.908, places=3)
        self.check_invariants(res)

    def test_task2(self):
        res = core.solve(2, v=20, p=0.02)
        self.assertAlmostEqual(res.a, 13.1815, places=3)
        self.assertAlmostEqual(core.erlang_b(20, res.a), 0.02, places=9)
        self.check_invariants(res)

    def test_task3(self):
        res = core.solve(3, v=20, m=18.0)
        self.assertAlmostEqual(res.m, 18.0, places=6)
        self.assertAlmostEqual(res.a, 24.983, places=2)
        self.check_invariants(res)

    def test_task4(self):
        res = core.solve(4, a=10.0, p=0.05)
        self.assertEqual(res.v, 15)
        self.assertLessEqual(core.erlang_b(15, 10.0), 0.05)
        self.assertGreater(core.erlang_b(14, 10.0), 0.05)
        self.check_invariants(res, exact_p=False)

    def test_task5(self):
        res = core.solve(5, a=8.0, m=7.0)
        self.assertEqual(res.v, 10)
        self.assertAlmostEqual(res.p, 0.125, places=9)
        self.check_invariants(res, exact_p=False)

    def test_task6(self):
        res = core.solve(6, p=0.02, m=18.0)
        self.assertAlmostEqual(res.a, 18.367, places=3)
        self.assertLessEqual(core.erlang_b(res.v, res.a), 0.02)
        self.assertGreater(core.erlang_b(res.v - 1, res.a), 0.02)
        self.check_invariants(res, exact_p=False)

    def test_round_trip(self):
        """Прямая задача -> обратные -> исходные параметры восстанавливаются."""
        base = core.solve(1, v=25, a=20.0)
        r2 = core.solve(2, v=25, p=base.p)
        self.assertAlmostEqual(r2.a, 20.0, places=6)
        r3 = core.solve(3, v=25, m=base.m)
        self.assertAlmostEqual(r3.a, 20.0, places=5)
        r4 = core.solve(4, a=20.0, p=base.p)
        self.assertEqual(r4.v, 25)
        r5 = core.solve(5, a=20.0, m=base.m)
        self.assertEqual(r5.v, 25)
        r6 = core.solve(6, p=base.p, m=base.m)
        self.assertEqual(r6.v, 25)
        self.assertAlmostEqual(r6.a, 20.0, places=5)


class ValidationTest(unittest.TestCase):
    def test_bad_v(self):
        with self.assertRaises(ValueError):
            core.validate(1, v=0, a=5.0)
        with self.assertRaises(ValueError):
            core.validate(1, v=2.5, a=5.0)

    def test_bad_p(self):
        for p in (0.0, 1.0, -0.1, 1.5):
            with self.assertRaises(ValueError):
                core.validate(2, v=10, p=p)

    def test_bad_m(self):
        with self.assertRaises(ValueError):
            core.validate(3, v=10, m=10)
        with self.assertRaises(ValueError):
            core.validate(5, a=8, m=9)


if __name__ == "__main__":
    unittest.main(verbosity=2)