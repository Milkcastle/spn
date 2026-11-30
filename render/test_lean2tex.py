import unittest

from lean2tex import lean2tex as t


class T(unittest.TestCase):
    def test_sqrt2(self):
        self.assertEqual(t("¬∃ q p, 0 < q ∧ p * p = 2 * (q * q)"),
                         r"\neg \exists q,p,\ 0 \lt q \land p^{2} = 2q^{2}")

    def test_floor_square(self):
        self.assertEqual(t("p / 2 * (p / 2) = 2 * (q / 2 * (q / 2))"),
                         r"\left\lfloor p/2\right\rfloor^{2} = 2\left\lfloor q/2\right\rfloor^{2}")

    def test_binder_types(self):
        self.assertEqual(t("∀ (l : List Nat), l ++ [] = l"),
                         r"\forall l\in \mathrm{List}\,\mathbb{N},\ l \mathbin{+\!\!+} [\,] = l")

    def test_precedence(self):
        self.assertEqual(t("a + b * c = (a + b) * c"), r"a + b \cdot c = \left(a + b\right) \cdot c")
        self.assertEqual(t("¬p = q"), r"p \neq q")
        self.assertEqual(t("¬(p ∧ q)"), r"\neg \left(p \land q\right)")

    def test_projection(self):
        self.assertEqual(t("x_1.succ + x = (x_1 + x).succ"), r"x_{1} + 1 + x = \left(x_{1} + x\right) + 1")

    def test_fallback(self):
        self.assertTrue(t("x ⊆ y").startswith(r"\texttt{"))

    def test_no_raw_lt(self):  # MathJax 안에서 '<' 는 HTML 태그로 오인된다
        self.assertNotIn("<", t("∀ (q : Nat), q < 2 → q ≤ 1"))


if __name__ == "__main__":
    unittest.main()
