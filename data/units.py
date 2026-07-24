import math
from dataclasses import dataclass
from typing import List
from enum import StrEnum

EMPTY_UNIT: str = "empty_unit_enum"
G_ACCEL: float = 9.80665

class throttle_units(StrEnum):
    percentage = "%"
    ratio = EMPTY_UNIT

class voltage_units(StrEnum):
    volts = "V"

class thrust_units(StrEnum):
    grams = "g"
    kilograms = "kg"
    newtons = "N"

class torque_units(StrEnum):
    newton_meter = "N*m"
    milli_newton_meter = "mN*m"

class current_units(StrEnum):
    ampere = "A"

class rpm_units(StrEnum):
    rpm = "rpm"
    rads_per_sec = "rad/sec"

class power_units(StrEnum):
    watts = "W"
    kilo_watts = "kW"

class efficiency_units(StrEnum):
    gram_per_watts = "g/W"
    newton_per_watts = "N/W"

@dataclass(frozen=True)
class used_units:
    throttle: throttle_units
    voltage: voltage_units
    thrust: thrust_units
    torque: torque_units
    current: current_units
    rpm: rpm_units
    power: power_units
    efficiency: efficiency_units

@dataclass(frozen=True)
class default_units(used_units):
    throttle: throttle_units = throttle_units.percentage
    voltage: voltage_units = voltage_units.volts
    thrust: thrust_units = thrust_units.grams
    torque: torque_units = torque_units.newton_meter
    current: current_units = current_units.ampere
    rpm: rpm_units = rpm_units.rpm
    power: power_units = power_units.watts
    efficiency: efficiency_units = efficiency_units.gram_per_watts

class unit_default_convertor:
    @staticmethod
    def to_default_throttle(
        values: List[float], unit: throttle_units
    ) -> List[float]:
        if unit == throttle_units.ratio:
            return [v * 100.0 for v in values]  # ratio -> %
        return values

    @staticmethod
    def to_default_thrust(
        values: List[float], unit: thrust_units
    ) -> List[float]:
        if unit == thrust_units.kilograms:
            return [v * 1000.0 for v in values]  # kg -> g
        elif unit == thrust_units.newtons:
            return [v * (1000.0 / G_ACCEL) for v in values]  # N -> g
        return values

    @staticmethod
    def to_default_torque(
        values: List[float], unit: torque_units
    ) -> List[float]:
        if unit == torque_units.milli_newton_meter:
            return [v / 1000.0 for v in values]  # mN*m -> N*m
        return values

    @staticmethod
    def to_default_rpm(values: List[float], unit: rpm_units) -> List[float]:
        if unit == rpm_units.rads_per_sec:
            return [v * (60.0 / (2.0 * math.pi)) for v in values]
        return values

    @staticmethod
    def to_default_power(values: List[float], unit: power_units) -> List[float]:
        if unit == power_units.kilo_watts:
            return [v * 1000.0 for v in values]  # kW -> W
        return values

    @staticmethod
    def to_default_efficiency(
        values: List[float], unit: efficiency_units
    ) -> List[float]:
        if unit == efficiency_units.newton_per_watts:
            return [v * (1000.0 / G_ACCEL) for v in values]  # N/W -> g/W
        return values

class unit_reverse_convertor:
    @staticmethod
    def throttle(val: float, target_unit: throttle_units) -> float:
        if target_unit == throttle_units.ratio:
            return val / 100.0  # % -> ratio
        return val  # Default %

    @staticmethod
    def thrust(val_g: float, target_unit: thrust_units) -> float:
        if target_unit == thrust_units.kilograms:
            return val_g / 1000.0  # g -> kg
        elif target_unit == thrust_units.newtons:
            return (val_g / 1000.0) * G_ACCEL  # g -> N
        return val_g  # Default g

    @staticmethod
    def torque(val_nm: float, target_unit: torque_units) -> float:
        if target_unit == torque_units.milli_newton_meter:
            return val_nm * 1000.0  # N*m -> mN*m
        return val_nm  # Default N*m

    @staticmethod
    def rpm(val_rpm: float, target_unit: rpm_units) -> float:
        if target_unit == rpm_units.rads_per_sec:
            return val_rpm * ((2.0 * math.pi) / 60.0)  # rpm -> rad/s
        return val_rpm  # Default rpm

    @staticmethod
    def power(val_w: float, target_unit: power_units) -> float:
        if target_unit == power_units.kilo_watts:
            return val_w / 1000.0  # W -> kW
        return val_w  # Default W

    @staticmethod
    def efficiency(val_gw: float, target_unit: efficiency_units) -> float:
        if target_unit == efficiency_units.newton_per_watts:
            return (val_gw / 1000.0) * G_ACCEL  # g/W -> N/W
        return val_gw  # Default g/W
