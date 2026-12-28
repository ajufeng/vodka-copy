"""python -I test_by_rule.py"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import by_rule  # noqa: E402

NOUGHT = "0.000000e+00"


def text(check, product="fmul fast float %1, %2"):
    lines = [f"  {l}" for l in check] + [f"  %20 = {product}", f"  %21 = select i1 %10, float {NOUGHT}, float %20"]
    return "\n".join(lines) + "\n"


def goes(*args):
    return "select i1 false" in by_rule.zero(text(*args))


class Zero(unittest.TestCase):
    def test_a_check_of_a_factor_goes(self):
        self.assertTrue(goes([f"%10 = fcmp fast oeq float %1, {NOUGHT}"]))
        self.assertTrue(goes([f"%10 = fcmp fast oeq float %2, {NOUGHT}  ; a note"]))
        both = [f"%8 = fcmp fast oeq float %1, {NOUGHT}", f"%9 = fcmp fast ueq float %2, {NOUGHT}", "%10 = or i1 %8, %9"]
        self.assertTrue(goes(both))

    def test_a_check_of_another_number_stays(self):
        self.assertFalse(goes([f"%10 = fcmp fast oeq float %3, {NOUGHT}"]))
        self.assertFalse(goes([f"%8 = fcmp fast oeq float %1, {NOUGHT}", f"%9 = fcmp fast oeq float %3, {NOUGHT}", "%10 = or i1 %8, %9"]))

    def test_other_checks_and_other_values_stay(self):
        self.assertFalse(goes(["%10 = fcmp fast oeq float %1, 1.000000e+00"]))
        self.assertFalse(goes([f"%10 = fcmp fast olt float %1, {NOUGHT}"]))
        self.assertFalse(goes([f"%8 = fcmp fast oeq float %1, {NOUGHT}", "%9 = icmp eq i32 %4, 0", "%10 = or i1 %8, %9"]))
        self.assertFalse(goes([f"%10 = fcmp fast oeq float %1, {NOUGHT}"], "fadd fast float %1, %2"))

    def test_sign_and_size_do_not_matter(self):
        size = "%5 = call float @dx.op.unary.f32(i32 6, float %1)  ; FAbs(value)"
        self.assertTrue(goes([size, f"%10 = fcmp fast oeq float %5, {NOUGHT}"]))
        self.assertTrue(goes([size, f"%10 = fcmp fast oeq float %1, {NOUGHT}"], "fmul fast float %5, %2"))


if __name__ == "__main__":
    unittest.main()
