"""Required RPM / torque / power for a given thrust and airspeed, scaled to altitude.

APC's tables give Ct and Cp versus advance ratio J = V/(nD) at ISA sea-level density.
Holding the coefficients fixed (Reynolds/Mach effects ignored), density enters only as

    T = Ct * rho * n^2 * D^4        P = Cp * rho * n^3 * D^5        Q = P / (2*pi*n)

so a required thrust T at density rho is the same RPM/J operating point as a sea-level
thrust of T * rho0/rho.
"""

import math
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from misc.isa import ISA

from .parser import Propeller

GAMMA_AIR = 1.4
RPM_SCAN_STEP = 10.0
LOW_RPM_FRACTION = 0.1  # search down to this fraction of the lowest tabulated RPM
TIP_MACH_WARNING = 0.75
TABLE_LIMIT_WARNING = 0.95


class ThrustNotAchievable(ValueError):
    pass


@dataclass
class OperatingPoint:
    prop: str
    altitude: float  # m
    density: float  # kg/m^3
    velocity: float  # m/s (true airspeed)
    thrust: float  # N
    rpm: float
    advance_ratio: float
    ct: float
    cp: float
    torque: float  # N*m
    power: float  # W (shaft power absorbed by the propeller)
    tip_mach: float
    sea_level_thrust: float  # N, the equivalent thrust in APC's sea-level tables
    warnings: List[str] = field(default_factory=list)

    @property
    def propulsive_efficiency(self) -> float:
        return self.thrust * self.velocity / self.power if self.power > 0 else 0.0

    @property
    def thrust_per_power(self) -> float:
        """g of thrust per W (matches the units used by the manufacturer-scaling tool)."""
        return self.thrust / 9.80665 * 1000.0 / self.power if self.power > 0 else 0.0


def coefficients(prop: Propeller, rpm: float, j: float) -> Optional[Tuple[float, float, bool]]:
    """(Ct, Cp, extrapolated) at (rpm, J); None above the tabulated RPM or beyond J range.

    Between tabulated RPMs the coefficients are interpolated linearly in RPM; below the lowest
    tabulated RPM the lowest table is reused (flagged as extrapolated).
    """
    tables = prop.tables
    if rpm > tables[-1].rpm:
        return None
    if rpm <= tables[0].rpm:
        c = tables[0].at(j)
        return (c[0], c[1], rpm < tables[0].rpm) if c else None
    for lo, hi in zip(tables, tables[1:]):
        if lo.rpm <= rpm <= hi.rpm:
            c_lo, c_hi = lo.at(j), hi.at(j)
            if c_lo is None or c_hi is None:
                return None
            w = (rpm - lo.rpm) / (hi.rpm - lo.rpm)
            return (
                c_lo[0] + w * (c_hi[0] - c_lo[0]),
                c_lo[1] + w * (c_hi[1] - c_lo[1]),
                False,
            )
    return None


def _forces(prop: Propeller, rpm: float, velocity: float, rho: float):
    """(thrust N, power W, Ct, Cp, J, extrapolated) or None when outside the tables."""
    n = rpm / 60.0
    j = velocity / (n * prop.diameter)
    c = coefficients(prop, rpm, j)
    if c is None:
        return None
    ct, cp, extrapolated = c
    d = prop.diameter
    return ct * rho * n**2 * d**4, cp * rho * n**3 * d**5, ct, cp, j, extrapolated


def _thrust_or_zero(prop: Propeller, rpm: float, velocity: float, rho: float) -> float:
    f = _forces(prop, rpm, velocity, rho)
    return max(f[0], 0.0) if f else 0.0


def speed_of_sound(altitude: float) -> float:
    return math.sqrt(GAMMA_AIR * ISA.R * (ISA.T_0 + ISA.L * altitude))


def evaluate(prop: Propeller, rpm: float, velocity: float, altitude: float = 0.0) -> OperatingPoint:
    """Forward calculation: what the propeller produces at a given RPM, airspeed and altitude."""
    rho = ISA.density(altitude)
    f = _forces(prop, rpm, velocity, rho)
    if f is None:
        raise ThrustNotAchievable(
            f"{prop.name}: RPM {rpm:.0f} / V {velocity:.1f} m/s is outside the APC tables"
        )
    return _build(prop, rpm, velocity, altitude, rho, f)


def solve(prop: Propeller, thrust: float, velocity: float, altitude: float = 0.0) -> OperatingPoint:
    """Operating point producing `thrust` (N) at true airspeed `velocity` (m/s) and `altitude` (m)."""
    if thrust <= 0:
        raise ValueError("thrust must be positive")
    if velocity < 0:
        raise ValueError("velocity must be non-negative")

    rho = ISA.density(altitude)
    rpm_lo = prop.tables[0].rpm * LOW_RPM_FRACTION
    rpm_hi = prop.tables[-1].rpm

    # Lowest RPM at which the thrust curve crosses the requirement.
    prev_rpm, prev_t = rpm_lo, _thrust_or_zero(prop, rpm_lo, velocity, rho)
    best_rpm, best_t = prev_rpm, prev_t
    bracket = None
    rpm = rpm_lo
    while rpm < rpm_hi:
        rpm = min(rpm + RPM_SCAN_STEP, rpm_hi)
        t = _thrust_or_zero(prop, rpm, velocity, rho)
        if t > best_t:
            best_rpm, best_t = rpm, t
        if prev_t < thrust <= t:
            bracket = (prev_rpm, rpm)
            break
        prev_rpm, prev_t = rpm, t

    if bracket is None:
        raise ThrustNotAchievable(
            f"{prop.name}: max thrust in APC tables at {velocity:.1f} m/s, {altitude:.0f} m is "
            f"{best_t:.2f} N (at {best_rpm:.0f} RPM), requested {thrust:.2f} N"
        )

    lo, hi = bracket
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if _thrust_or_zero(prop, mid, velocity, rho) < thrust:
            lo = mid
        else:
            hi = mid
    rpm = 0.5 * (lo + hi)
    return _build(prop, rpm, velocity, altitude, rho, _forces(prop, rpm, velocity, rho))


def _build(prop: Propeller, rpm: float, velocity: float, altitude: float, rho: float, f) -> OperatingPoint:
    thrust, power, ct, cp, j, extrapolated = f
    n = rpm / 60.0
    tip_speed = math.hypot(math.pi * n * prop.diameter, velocity)
    tip_mach = tip_speed / speed_of_sound(altitude)

    warnings = []
    if extrapolated:
        warnings.append(f"RPM below lowest tabulated ({prop.tables[0].rpm:.0f}); coefficients held constant")
    if rpm > TABLE_LIMIT_WARNING * prop.tables[-1].rpm:
        warnings.append(f"near APC's tabulated RPM limit ({prop.tables[-1].rpm:.0f})")
    if tip_mach > TIP_MACH_WARNING:
        warnings.append(f"tip Mach {tip_mach:.2f} at altitude; compressibility not modelled")

    return OperatingPoint(
        prop=prop.name,
        altitude=altitude,
        density=rho,
        velocity=velocity,
        thrust=thrust,
        rpm=rpm,
        advance_ratio=j,
        ct=ct,
        cp=cp,
        torque=power / (2.0 * math.pi * n),
        power=power,
        tip_mach=tip_mach,
        sea_level_thrust=thrust * ISA.RHO_0 / rho,
        warnings=warnings,
    )
