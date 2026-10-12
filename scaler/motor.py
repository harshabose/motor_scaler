import math
from copy import deepcopy
from dataclasses import dataclass, field, replace
from typing import List, Optional, Tuple
from misc.isa import ISA
from .units import used_units, unit_reverse_convertor, default_units
from .fit import LinearExtrapolation


class NotAchievable(ValueError):
    pass


@dataclass
class RunResult:
    voltage: float
    altitude: float

    thrust: float
    throttle: float
    rpm: float
    current: float
    power: float
    efficiency: float

    units: used_units
    warnings: List[str] = field(default_factory=list)

    def convert_run_result(self, target_units: used_units) -> 'RunResult':
        return replace(self,
            voltage=self.voltage,
            altitude=self.altitude,
            thrust=unit_reverse_convertor.thrust(self.thrust, target_units.thrust),
            throttle=unit_reverse_convertor.throttle(self.throttle, target_units.throttle),
            rpm=unit_reverse_convertor.rpm(self.rpm, target_units.rpm),
            current=self.current,
            power=unit_reverse_convertor.power(self.power, target_units.power),
            efficiency=unit_reverse_convertor.efficiency(self.efficiency, target_units.efficiency),
            units=target_units,
        )

@dataclass
class Motor:
    name: str
    kv: int
    weight: float
    propeller: str
    altitude: float
    voltage: List[float]
    throttle: List[float]
    thrust: List[float]
    torque: List[float]
    current: List[float]
    rpm: List[float]
    power: List[float]
    efficiency: List[float]
    user_units: used_units
    min_r_square: float
    id: str = ""  # file stem, unique and shell friendly (set by MotorLibrary)

    @property
    def key(self) -> Tuple[str, int, str]:
        """unique hash key tuple: (name, kv, propeller)"""
        return self.name, self.kv, self.propeller

    def run(
        self,
        voltage: float,
        altitude: float,
        thrust: Optional[float] = None,
        *,
        rpm: Optional[float] = None,
        current: Optional[float] = None,
        throttle: Optional[float] = None,
    ) -> RunResult:
        """Operating point at (voltage, altitude) for exactly one of: thrust (g), rpm, current (A), throttle (%).

        All four are monotonic in thrust under the scaled fits, so the three non-thrust inputs are first
        inverted to a thrust and everything else follows from the forward path.
        """
        given = {k: v for k, v in (("thrust", thrust), ("rpm", rpm), ("current", current), ("throttle", throttle)) if v is not None}
        if len(given) != 1:
            raise ValueError(f"give exactly one of thrust, rpm, current, throttle (got {sorted(given) or 'none'})")

        scaled_motor: "Motor" = self.scale_voltage(voltage).scale_altitude(altitude)

        throttle_vs_thrust: LinearExtrapolation = LinearExtrapolation(scaled_motor.thrust, scaled_motor.throttle, self.min_r_square)
        power_vs_thrust: LinearExtrapolation = LinearExtrapolation([t**1.5 for t in scaled_motor.thrust], scaled_motor.power, self.min_r_square)

        has_rpm = any(r > 0 for r in scaled_motor.rpm)
        rpm_square_vs_thrust: Optional[LinearExtrapolation] = None
        if has_rpm:
            rpm_square_vs_thrust = LinearExtrapolation(
                scaled_motor.thrust,
                [r * r for r in scaled_motor.rpm],
                self.min_r_square,
            )

        if thrust is not None:
            req_thrust = thrust
        elif throttle is not None:
            req_thrust = throttle_vs_thrust.x(throttle)
        elif rpm is not None:
            if rpm_square_vs_thrust is None:
                raise NotAchievable(f"'{self.name}' has no RPM data")
            req_thrust = rpm_square_vs_thrust.x(rpm * rpm)
        else:  # current: P = V * I, and P is linear in thrust^1.5
            thrust_1_5 = power_vs_thrust.x(current * voltage)
            req_thrust = thrust_1_5 ** (2 / 3) if thrust_1_5 > 0 else 0.0

        if req_thrust <= 0:
            what = "required thrust" if thrust is not None else f"thrust for {next(iter(given))}={next(iter(given.values())):g}"
            raise NotAchievable(f"{what} cannot be less than or equal to zero (got {req_thrust:g} g)")

        res_throttle: float = throttle_vs_thrust.y(req_thrust)
        power: float = power_vs_thrust.y(req_thrust ** 1.5)
        res_rpm: float = math.sqrt(max(0.0, rpm_square_vs_thrust.y(req_thrust))) if rpm_square_vs_thrust else 0.0

        warnings: List[str] = []
        lo, hi = min(self.thrust), max(self.thrust)
        if not lo <= req_thrust <= hi:
            warnings.append(f"thrust {req_thrust:.0f}g outside tested {lo:.0f}-{hi:.0f}g (extrapolated)")
        if res_throttle > 100.0:
            warnings.append("throttle > 100%")
        elif res_throttle < 0.0:
            warnings.append("throttle < 0%")

        return RunResult(
            voltage=voltage,
            altitude=altitude,
            thrust=req_thrust,
            throttle=res_throttle,
            rpm=res_rpm,
            current=power / voltage,
            power=power,
            efficiency=req_thrust / power,
            units=default_units(),
            warnings=warnings,
        ).convert_run_result(self.user_units)

    def scale_voltage(self, scale_to: float) -> "Motor":
        if scale_to <= 0:
            raise ValueError("voltage cannot be less than or equal to zero")

        scalars: List[float] = [v / scale_to for v in self.voltage]

        scaled_voltage = [scale_to] * len(self.voltage)
        scaled_throttle = [throttle * scalar for throttle, scalar in zip(self.throttle, scalars)]
        scaled_current = [current * scalar for current, scalar in zip(self.current, scalars)]

        return replace(
            self,
            voltage=scaled_voltage,
            throttle=scaled_throttle,
            current=scaled_current,
        )

    def scale_altitude(self, scale_to: float) -> "Motor":
        if scale_to < 0:
            raise ValueError("altitude cannot be less than zero")

        scalar: float = math.sqrt(ISA.density(self.altitude) / ISA.density(scale_to))

        scaled_throttle = [throttle * scalar for throttle in self.throttle]
        scaled_rpm = [rpm * scalar for rpm in self.rpm]
        scaled_power = [power * scalar for power in self.power]
        scaled_current = [current * scalar for current in self.current]
        scaled_efficiency = [thrust / power for thrust, power in zip(self.thrust, scaled_power)]

        return replace(
            self,
            altitude=scale_to,
            throttle=scaled_throttle,
            current=scaled_current,
            rpm=scaled_rpm,
            power=scaled_power,
            efficiency=scaled_efficiency
        )

def prune_non_linear_points(motor: Motor, min_r_square: float = 0.99):
    copy: Motor = deepcopy(motor)

    while len(copy.throttle) > 2:
        r_square_throttle_vs_thrust: float = LinearExtrapolation.calc_r_square(x=copy.thrust, y=copy.throttle).r_square
        r_square_power_vs_thrust: float = LinearExtrapolation.calc_r_square(x=[t**1.5 for t in copy.thrust], y=copy.power).r_square

        if (
            r_square_throttle_vs_thrust >= min_r_square and
            r_square_power_vs_thrust >= min_r_square
        ):
            return replace(
                motor,
                throttle=copy.throttle,
                voltage=copy.voltage,
                thrust=copy.thrust,
                torque=copy.torque,
                current=copy.current,
                rpm=copy.rpm,
                power=copy.power,
                efficiency=copy.efficiency,
            )

        copy.voltage.pop()
        copy.throttle.pop()
        copy.thrust.pop()
        copy.torque.pop()
        copy.current.pop()
        copy.rpm.pop()
        copy.power.pop()
        copy.efficiency.pop()

    raise ValueError(
        f"Unable to achieve r_square >= {min_r_square} for motor '{motor.name}' even after pruning down to {len(copy.throttle)} points"
    )