"""RPM and torque of every APC electric ('E') pitch at a given diameter, thrust from a drag polar.

Required thrust is the drag from a quadratic polar in angle of attack:

    C_D = C_D0 + eps * alpha^2        (alpha in DEGREES, eps in 1/deg^2)
    T = D = 0.5 * rho * V^2 * S_ref * C_D

so the thrust changes with density (altitude) and airspeed. Each thrust is handed to the APC
lookup (apc.performance.solve), which returns RPM / torque / power at that altitude.

Run from the project root:

    python -m apc.drag_polar_sweep --diameter 10 --alpha-deg 5 --velocity 20 --altitude 0 1500 5000

The airframe numbers below are PLACEHOLDERS; edit them (or pass --ref-area/--cd0/...).
"""

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import List

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:  # allow running this file directly as well as with -m
    sys.path.insert(0, str(_ROOT))

from apc.library import PropLibrary  # noqa: E402
from apc.performance import ThrustNotAchievable, solve  # noqa: E402
from misc.isa import ISA  # noqa: E402

G = 9.80665
PROP_SUFFIX = "E"  # APC electric props only: 10x7E yes; 10x12WE, 10x14EP, 11x7E-3 no


@dataclass
class Airframe:
    """PLACEHOLDER values - replace with the real aircraft."""

    ref_area: float = 1.2  # m^2, area the drag coefficient is referenced to
    cd0: float = 0.037338  # C_D at alpha = 0
    epsilon: float = 0.000413  # C_D = cd0 + epsilon * alpha^2, alpha in degrees -> 1/deg^2
    stall_angle: float = 10.0  # deg, upper limit of validity of the polar


@dataclass
class DragState:
    altitude: float  # m
    velocity: float  # m/s
    density: float  # kg/m^3
    dynamic_pressure: float  # Pa
    alpha: float  # deg
    cd: float
    thrust: float  # N (= drag)


def drag_state(airframe: Airframe, alpha: float, altitude: float, velocity: float) -> DragState:
    rho = ISA.density(altitude)
    q = 0.5 * rho * velocity**2
    cd = airframe.cd0 + airframe.epsilon * alpha**2
    return DragState(altitude, velocity, rho, q, alpha, cd, q * airframe.ref_area * cd)


def electric_props(library: PropLibrary, diameter_in: float) -> List[str]:
    """Names like '10x5E' ... '10x10E' for the diameter, sorted by pitch."""
    token = f"{diameter_in:g}".replace(".", "")
    pattern = re.compile(rf"^{token}x\d+{PROP_SUFFIX}$", re.IGNORECASE)
    names = [n for n in library.names() if pattern.match(n)]
    return sorted(names, key=lambda n: (library.get(n).pitch_in or 0.0, n))


def run_sweep(
    airframe: Airframe,
    diameter_in: float,
    alpha: float,  # deg
    altitudes: List[float],
    velocities: List[float],
) -> None:
    library = PropLibrary()
    names = electric_props(library, diameter_in)
    if not names:
        sys.exit(f"No APC '{PROP_SUFFIX}' propellers with a {diameter_in:g} in diameter")

    print(
        f"APC {diameter_in:g} in electric props: {', '.join(names)}\n"
        f"Polar: CD = {airframe.cd0:g} + {airframe.epsilon:g}*alpha^2 (deg), S_ref = {airframe.ref_area:g} m^2,"
        f" alpha = {alpha:g} deg (stall {airframe.stall_angle:g} deg)"
    )

    header = (
        f"{'Prop':<8} | {'Pitch':>5} | {'RPM':>7} | {'Torque (Nm)':>11} | {'Power (W)':>9} |"
        f" {'J':>5} | {'Ct':>6} | {'Cp':>6} | {'Eff':>5} | {'TipM':>4} | Notes"
    )
    for velocity in velocities:
        for altitude in altitudes:
            s = drag_state(airframe, alpha, altitude, velocity)
            print(f"\n{'=' * len(header)}")
            print(
                f" Alt {altitude:.0f} m | rho {s.density:.3f} | V {velocity:.1f} m/s | q {s.dynamic_pressure:.1f} Pa |"
                f" CD {s.cd:.4f} | Thrust = Drag = {s.thrust:.2f} N ({s.thrust / G * 1000:.0f} g)"
            )
            print("=" * len(header))
            print(header)
            print("-" * len(header))
            for name in names:
                prop = library.get(name)
                pitch = f"{prop.pitch_in:g}" if prop.pitch_in is not None else "?"
                try:
                    r = solve(prop, s.thrust, velocity, altitude)
                except ThrustNotAchievable as e:
                    print(f"{name:<8} | {pitch:>5} | {str(e)[len(name) + 2:]}")
                    continue
                print(
                    f"{name:<8} | {pitch:>5} | {r.rpm:>7.0f} | {r.torque:>11.4f} | {r.power:>9.1f} |"
                    f" {r.advance_ratio:>5.2f} | {r.ct:>6.4f} | {r.cp:>6.4f} |"
                    f" {r.propulsive_efficiency:>5.2f} | {r.tip_mach:>4.2f} | {'; '.join(r.warnings)}"
                )


def main(argv: List[str] = None) -> None:
    d = Airframe()
    parser = argparse.ArgumentParser(
        prog="python -m apc.drag_polar_sweep",
        description="RPM/torque of all APC electric pitches at one diameter, thrust from a drag polar.",
    )
    parser.add_argument("--diameter", type=float, default=10.0, help="propeller diameter in inches")
    parser.add_argument("--alpha-deg", type=float, required=True, help="angle of attack, deg (must not exceed stall)")
    parser.add_argument("--altitude", type=float, nargs="+", default=[0.0, 1500.0, 5000.0], help="m (ISA)")
    parser.add_argument("--velocity", type=float, nargs="+", default=[22.5], help="true airspeed, m/s")
    parser.add_argument("--ref-area", type=float, default=d.ref_area, help="drag reference area, m^2")
    parser.add_argument("--cd0", type=float, default=d.cd0)
    parser.add_argument("--epsilon", type=float, default=d.epsilon, help="CD = CD0 + eps*alpha^2, alpha in degrees (1/deg^2)")
    parser.add_argument("--stall-deg", type=float, default=d.stall_angle, help="stall angle, deg")
    args = parser.parse_args(argv)

    if args.alpha_deg > args.stall_deg:
        parser.error(f"alpha {args.alpha_deg:g} deg exceeds the stall angle {args.stall_deg:g} deg")

    airframe = Airframe(
        ref_area=args.ref_area,
        cd0=args.cd0,
        epsilon=args.epsilon,
        stall_angle=args.stall_deg,
    )
    run_sweep(airframe, args.diameter, args.alpha_deg, args.altitude, args.velocity)


if __name__ == "__main__":
    main()
