"""Motor lookup over the YAML files in motors/ (see standardised_motor_data_format.yaml)."""

import re
from pathlib import Path
from typing import Dict, List, Tuple, Union

import yaml

from .motor import Motor, prune_non_linear_points
from .units import (
    current_units,
    efficiency_units,
    power_units,
    rpm_units,
    throttle_units,
    thrust_units,
    torque_units,
    unit_default_convertor,
    used_units,
    voltage_units,
)

type AllMotors = Dict[Tuple[str, int, str], Motor]

DEFAULT_DIRECTORY = Path(__file__).resolve().parent.parent / "motors"


class AmbiguousMotorError(LookupError):
    pass


def normalise(name: str) -> str:
    """'Xoar TA8015' / 'xoar_ta8015_kv100_30.yaml' -> lowercase alphanumerics only"""
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\.ya?ml$", "", name.strip().lower()))


class MotorLibrary:
    def __init__(self, directory: Union[str, Path, None] = None):
        self.directory = Path(directory) if directory else DEFAULT_DIRECTORY
        if not self.directory.exists():
            raise FileNotFoundError(f"Motors directory not found: {self.directory.resolve()}")
        self._files: Dict[str, Path] = {}
        for path in sorted(list(self.directory.glob("*.yaml")) + list(self.directory.glob("*.yml"))):
            self._files[normalise(path.stem)] = path
        self._cache: Dict[str, Motor] = {}

    def names(self) -> List[str]:
        return [p.stem for p in self._files.values()]

    def search(self, query: str) -> List[str]:
        """File stems matching the query: exact match first, then prefix, then substring."""
        q = normalise(query)
        exact = [q] if q in self._files else []
        prefix = [k for k in self._files if k.startswith(q) and k != q]
        contains = [k for k in self._files if q in k and k not in prefix and k != q]
        return [self._files[k].stem for k in exact + prefix + contains]

    def get(self, name: str) -> Motor:
        q = normalise(name)
        if q not in self._files:
            matches = self.search(name)
            if not matches:
                raise KeyError(f"No motor matching '{name}'")
            if len(matches) > 1:
                shown = ", ".join(matches[:12]) + (" ..." if len(matches) > 12 else "")
                raise AmbiguousMotorError(f"'{name}' matches several motors: {shown}")
            q = normalise(matches[0])
        if q not in self._cache:
            self._cache[q] = self.parse_file(self._files[q])
        return self._cache[q]

    def as_dict(self) -> AllMotors:
        """every motor keyed by (name, kv, propeller), as used by all_motors.py"""
        registry: AllMotors = {}
        for stem in self.names():
            motor = self.get(stem)
            if motor.key in registry:
                raise KeyError(f"Duplicate motor key found: {motor.key} in file {stem}")
            registry[motor.key] = motor
        return registry

    @staticmethod
    def parse_file(file_path: Path) -> Motor:
        with open(file_path, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f)

        meta = raw.get("metadata", {})
        units_raw = raw.get("units", {})
        data = raw.get("data", {})

        file_units = used_units(
            throttle=throttle_units(units_raw.get("throttle", "%")),
            voltage=voltage_units(units_raw.get("voltage", "V")),
            thrust=thrust_units(units_raw.get("thrust", "g")),
            torque=torque_units(units_raw.get("torque", "N*m")),
            current=current_units(units_raw.get("current", "A")),
            rpm=rpm_units(units_raw.get("rpm", "rpm")),
            power=power_units(units_raw.get("power", "W")),
            efficiency=efficiency_units(units_raw.get("efficiency", "g/W")),
        )

        required_fields = ["throttle", "voltage", "thrust", "current", "power"]
        for field in required_fields:
            if not data.get(field):
                raise ValueError(
                    f"File '{file_path.name}' is missing required data array: '{field}'"
                )

        n_samples = len(data["throttle"])
        for field in required_fields:
            if len(data[field]) != n_samples:
                raise ValueError(
                    f"Inconsistent array length in '{file_path.name}': "
                    f"'{field}' length ({len(data[field])}) != throttle length ({n_samples})"
                )

        throttle = unit_default_convertor.to_default_throttle(
            data["throttle"], file_units.throttle
        )
        voltage = data["voltage"]
        thrust = unit_default_convertor.to_default_thrust(
            data["thrust"], file_units.thrust
        )
        current = data["current"]
        power = unit_default_convertor.to_default_power(
            data["power"], file_units.power
        )

        rpm_raw = data.get("rpm", [])
        if rpm_raw and len(rpm_raw) == n_samples:
            rpm = unit_default_convertor.to_default_rpm(rpm_raw, file_units.rpm)
        else:
            rpm = [0.0] * n_samples

        torque_raw = data.get("torque", [])
        if torque_raw and len(torque_raw) == n_samples:
            torque = unit_default_convertor.to_default_torque(
                torque_raw, file_units.torque
            )
        else:
            torque = [0.0] * n_samples

        efficiency_raw = data.get("efficiency", [])
        if efficiency_raw and len(efficiency_raw) == n_samples:
            efficiency = unit_default_convertor.to_default_efficiency(
                efficiency_raw, file_units.efficiency
            )
        else:
            efficiency = [
                (t / p) if p != 0 else 0.0 for t, p in zip(thrust, power)
            ]

        motor = Motor(
            name=str(meta.get("name")),
            kv=int(meta.get("kv")),
            weight=float(meta.get("weight", 0.0)),
            propeller=str(meta.get("propeller")),
            altitude=float(meta.get("test_altitude_m", 0.0)),
            throttle=throttle,
            voltage=voltage,
            thrust=thrust,
            torque=torque,
            current=current,
            rpm=rpm,
            power=power,
            efficiency=efficiency,
            user_units=file_units,
            min_r_square=data.get("min_r_square", 0.99),
            id=file_path.stem,
        )

        return prune_non_linear_points(
            motor, float(data.get("min_r_square", 0.99))
        )
