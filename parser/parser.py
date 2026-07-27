from data import Motor
from data import (
    used_units,
    throttle_units,
    voltage_units,
    thrust_units,
    torque_units,
    current_units,
    rpm_units,
    power_units,
    efficiency_units,
    unit_default_convertor,
)
from pathlib import Path
from typing import Union, Dict, Tuple
import yaml

from data.data import prune_non_linear_points

type AllMotors = Dict[Tuple[str, int, str], Motor]


class MotorParser:
    def __init__(self, directory: Union[str, Path] = "./motors"):
        self.directory = Path(directory)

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
        )

        return prune_non_linear_points(
            motor, float(data.get("min_r_square", 0.99))
        )

    def load_all(self) -> AllMotors:
        """loads all YAML motor files from the directory into a registry dictionary."""
        if not self.directory.exists():
            raise FileNotFoundError(
                f"Motors directory not found: {self.directory.resolve()}"
            )

        motors_registry: AllMotors = {}

        yaml_files = list(self.directory.glob("*.yaml")) + list(
            self.directory.glob("*.yml")
        )
        for path in yaml_files:
            m = self.parse_file(path)
            if m.key in motors_registry:
                raise KeyError(
                    f"Duplicate motor key found: {m.key} in file {path.name}"
                )
            motors_registry[m.key] = m

        return motors_registry