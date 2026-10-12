"""Checks against the real motor files.

    python -m unittest scaler.test_scaler
"""

import unittest

from misc.isa import ISA

from . import AmbiguousMotorError, MotorLibrary, NotAchievable

IITB = "vector_8015pro_kv100_iitb_tmotor_30"


class ScalerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = MotorLibrary()
        cls.motor = cls.lib.get(IITB)

    def test_all_files_parse(self):
        motors = self.lib.as_dict()
        self.assertEqual(len(motors), len(self.lib.names()))

    def test_lookup(self):
        self.assertEqual(self.lib.get(IITB).id, IITB)
        self.assertEqual(self.lib.get("Vector 8015pro kv100 IITB tmotor 30.yaml").id, IITB)
        with self.assertRaises(AmbiguousMotorError):
            self.lib.get("8015")
        with self.assertRaises(KeyError):
            self.lib.get("nonexistent")

    def test_voltage_scaling_keeps_throttle_voltage_product(self):
        a = self.motor.run(50.4, 0, 6666)
        b = self.motor.run(40.32, 0, 6666)
        self.assertAlmostEqual(a.throttle * 50.4, b.throttle * 40.32, places=6)
        self.assertAlmostEqual(a.power, b.power, places=6)

    def test_forward_altitude_scaling(self):
        s = (ISA.density(0) / ISA.density(5000)) ** 0.5
        a = self.motor.run(50.4, 0, 6666)
        b = self.motor.run(50.4, 5000, 6666)
        self.assertAlmostEqual(b.rpm / a.rpm, s, places=6)
        self.assertAlmostEqual(b.power / a.power, s, places=6)

    def test_inverse_round_trip(self):
        for altitude in (0, 5000):
            for voltage in (50.4, 40.32):
                fwd = self.motor.run(voltage, altitude, 6666)
                for kw in ({"rpm": fwd.rpm}, {"current": fwd.current}, {"throttle": fwd.throttle}):
                    back = self.motor.run(voltage, altitude, **kw)
                    self.assertAlmostEqual(back.thrust, 6666, places=4, msg=f"{altitude} m {voltage} V {kw}")

    def test_same_rpm_and_current_across_altitude(self):
        at5k = self.motor.run(50.4, 5000, 6666)
        same_rpm = self.motor.run(50.4, 0, rpm=at5k.rpm)
        same_current = self.motor.run(50.4, 0, current=at5k.current)
        self.assertGreater(same_rpm.thrust, 6666)  # denser air -> more thrust at the same RPM
        self.assertGreater(same_current.thrust, 6666)
        self.assertLess(same_current.thrust, same_rpm.thrust)  # T ~ rho^(1/3) vs T ~ rho
        self.assertAlmostEqual(same_current.current, at5k.current, places=6)

    def test_argument_validation(self):
        with self.assertRaises(ValueError):
            self.motor.run(50.4, 0)
        with self.assertRaises(ValueError):
            self.motor.run(50.4, 0, 6666, rpm=3000)
        with self.assertRaises(NotAchievable):
            self.motor.run(50.4, 0, 0)

    def test_motor_without_rpm_data(self):
        motor = self.lib.get("xoar_t8120_kv100_32")
        with self.assertRaises(NotAchievable):
            motor.run(50.4, 0, rpm=3000)


if __name__ == "__main__":
    unittest.main()
