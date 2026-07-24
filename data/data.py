import math
from dataclasses import dataclass, replace
from typing import List, Tuple
from misc.isa import ISA
from .units import used_units, unit_reverse_convertor, default_units
from .stats import LinearExtrapolation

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

    def convert_run_result(self, target_units: used_units) -> RunResult:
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

    @property
    def key(self) -> Tuple[str, int, str]:
        """unique hash key tuple: (name, kv, propeller)"""
        return self.name, self.kv, self.propeller

    def run(self, voltage: float, altitude: float, req_thrust: float) -> RunResult: # voltage in volts; altitude in m, req_thrust in g;
        if req_thrust <= 0:
            raise ValueError("required thrust cannot be less than zero")
        scale_motr: "Motor" = self.scale_voltage(voltage)
        scaled_motor: "Motor" = self.scale_voltage(voltage).scale_altitude(altitude)

        throttle_vs_thrust: LinearExtrapolation = LinearExtrapolation(scaled_motor.thrust, scaled_motor.throttle, self.min_r_square)
        rpm_square_vs_thrust: LinearExtrapolation = LinearExtrapolation(scaled_motor.thrust, [rpm * rpm for rpm in scaled_motor.rpm], self.min_r_square)
        power_vs_rpm_cubed: LinearExtrapolation = LinearExtrapolation([rpm * rpm * rpm for rpm in scaled_motor.rpm], scaled_motor.power, self.min_r_square)

        throttle: float = throttle_vs_thrust.y(req_thrust)
        rpm: float = math.sqrt(max(0.0, rpm_square_vs_thrust.y(req_thrust)))
        power: float = power_vs_rpm_cubed.y(rpm * rpm * rpm)

        return RunResult(
            voltage=voltage,
            altitude=altitude,
            thrust=req_thrust,
            throttle=throttle,
            rpm=rpm,
            current= power / voltage,
            power=power,
            efficiency=req_thrust / power,
            units=default_units(),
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
    copy: Motor = motor

    while len(copy.throttle) > 2:
        r_square_throttle_vs_thrust: float = LinearExtrapolation.calc_r_square(x=copy.thrust, y=copy.throttle).r_square
        r_square_rpm_square_vs_thrust: float = LinearExtrapolation.calc_r_square(x=copy.thrust, y=[rpm * rpm for rpm in copy.rpm]).r_square
        r_square_power_vs_rpm_cubed: float = LinearExtrapolation.calc_r_square(x=[rpm * rpm * rpm for rpm in copy.rpm], y=copy.power).r_square

        if (
            r_square_throttle_vs_thrust >= min_r_square and
            r_square_rpm_square_vs_thrust >= min_r_square and
            r_square_power_vs_rpm_cubed >= min_r_square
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

        print("pruning non linear data")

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