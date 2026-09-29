"""Checks against the real APC files (run `python -m apc download` first).

    python -m unittest apc.test_apc
"""

import unittest

from misc.isa import ISA

from . import PropLibrary, ThrustNotAchievable, evaluate, solve
from .parser import MPH


class ApcTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = PropLibrary()

    def test_all_files_parse(self):
        for name in self.lib.names():
            prop = self.lib.get(name)
            self.assertGreater(prop.diameter, 0.05, name)
            self.assertGreaterEqual(len(prop.tables), 2, name)

    def test_lookup_variants(self):
        self.assertEqual(self.lib.get("APC 10x7E").name, "10x7E")
        self.assertEqual(self.lib.get("10.5x4.5").name, "105x45")
        self.assertEqual(self.lib.get("10x7").name, "10x7")  # exact match wins over 10x7E / 10x7SF
        with self.assertRaises(KeyError):
            self.lib.get("nonexistent")

    def test_reproduces_file_rows(self):
        """Solving for a thrust/velocity taken from the file returns that row's RPM, power and torque."""
        prop = self.lib.get("10x10")
        # PER3_10x10.dat, RPM 10000 row: V=10.36 mph ... the file lists thrust/power/torque in SI.
        cases = []
        with open(self.lib.directory / "PER3_10x10.dat") as f:
            rpm = None
            for line in f:
                if "PROP RPM" in line:
                    rpm = float(line.split("=")[1])
                    continue
                parts = line.split()
                if rpm in (4000.0, 10000.0) and len(parts) == 15 and parts[0] != "V":
                    try:
                        v = [float(p) for p in parts]
                    except ValueError:
                        continue
                    if v[7 + 3] > 0.5 and 0.2 < v[1] < 0.8:  # thrust_N, mid-range J
                        cases.append((rpm, v[0] * MPH, v[10], v[8], v[9]))
        self.assertTrue(cases)
        for rpm, vel, thrust_n, power_w, torque_nm in cases:
            r = solve(prop, thrust_n, vel, 0.0)
            self.assertAlmostEqual(r.rpm / rpm, 1.0, delta=0.01)
            self.assertAlmostEqual(r.power / power_w, 1.0, delta=0.02)
            self.assertAlmostEqual(r.torque / torque_nm, 1.0, delta=0.03)

    def test_density_scaling(self):
        prop = self.lib.get("12x6E")
        rho = ISA.density(3000.0)
        alt = solve(prop, 8.0, 12.0, 3000.0)
        sea = solve(prop, 8.0 * ISA.RHO_0 / rho, 12.0, 0.0)
        self.assertAlmostEqual(alt.rpm, sea.rpm, places=3)
        self.assertAlmostEqual(alt.power * ISA.RHO_0 / rho, sea.power, places=3)
        self.assertAlmostEqual(alt.torque * ISA.RHO_0 / rho, sea.torque, places=4)

    def test_solve_evaluate_round_trip(self):
        prop = self.lib.get("16x10E")
        point = evaluate(prop, 5000.0, 20.0, 1500.0)
        back = solve(prop, point.thrust, 20.0, 1500.0)
        self.assertAlmostEqual(back.rpm, 5000.0, delta=1.0)
        self.assertAlmostEqual(back.power, point.power, delta=0.01 * point.power)

    def test_unachievable(self):
        with self.assertRaises(ThrustNotAchievable):
            solve(self.lib.get("10x7E"), 1000.0, 15.0)


if __name__ == "__main__":
    unittest.main()
