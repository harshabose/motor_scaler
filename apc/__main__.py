"""Command line interface:  python -m apc {download,search,info,solve} ...  (run from the project root)"""

import argparse
import sys
from typing import List

from .download import ensure_data
from .library import AmbiguousPropellerError, PropLibrary
from .performance import ThrustNotAchievable, solve

G = 9.80665
THRUST_UNITS = {"g": G / 1000.0, "kg": G, "n": 1.0, "lbf": 4.4482216}
SPEED_UNITS = {"m/s": 1.0, "km/h": 1 / 3.6, "kt": 0.514444, "mph": 0.44704}


def cmd_download(args) -> None:
    path = ensure_data(force=args.force)
    print(f"APC PER3 files ready in {path} ({len(list(path.glob('PER3_*.dat')))} propellers)")


def cmd_search(args) -> None:
    matches = PropLibrary().search(args.query)
    print("\n".join(matches) if matches else f"No APC propeller matching '{args.query}'")


def cmd_info(args) -> None:
    prop = PropLibrary().get(args.prop)
    lo, hi = prop.rpm_range
    print(f"APC {prop.name}")
    print(f"  diameter : {prop.diameter_in:.2f} in ({prop.diameter * 1000:.0f} mm)")
    if prop.pitch_in is not None:
        print(f"  pitch    : {prop.pitch_in:.2f} in (from file name)")
    print(f"  RPM range: {lo:.0f} - {hi:.0f}")
    print(f"  data     : {prop.version}, simulated {prop.sim_date}")


def cmd_solve(args) -> None:
    library = PropLibrary()
    thrust = args.thrust * THRUST_UNITS[args.thrust_unit]
    velocity = args.velocity * SPEED_UNITS[args.velocity_unit]

    header = (
        f"{'Propeller':<16} | {'Alt (m)':>7} | {'Rho':>6} | {'RPM':>7} | {'Torque':>9} | {'Power':>8} |"
        f" {'J':>5} | {'Ct':>6} | {'Cp':>6} | {'Eff':>5} | {'g/W':>5} | {'TipM':>4} | Notes"
    )
    print(
        f"\nThrust {args.thrust:g} {args.thrust_unit} ({thrust:.2f} N) at "
        f"{args.velocity:g} {args.velocity_unit} ({velocity:.2f} m/s)\n"
    )
    print(header)
    print("-" * len(header))

    for name in args.props:
        try:
            prop = library.get(name)
        except (KeyError, AmbiguousPropellerError) as e:
            print(f"{name:<16} | {e}")
            continue
        for altitude in args.altitude:
            try:
                r = solve(prop, thrust, velocity, altitude)
            except ThrustNotAchievable as e:
                print(f"{prop.name:<16} | {altitude:>7.0f} | {e}")
                continue
            print(
                f"{prop.name:<16} | {altitude:>7.0f} | {r.density:>6.3f} | {r.rpm:>7.0f} |"
                f" {r.torque:>7.3f}Nm | {r.power:>7.1f}W | {r.advance_ratio:>5.2f} | {r.ct:>6.4f} |"
                f" {r.cp:>6.4f} | {r.propulsive_efficiency:>5.2f} | {r.thrust_per_power:>5.2f} |"
                f" {r.tip_mach:>4.2f} | {'; '.join(r.warnings)}"
            )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m apc",
        description="APC propeller performance lookup: required RPM, torque and power for a "
        "given thrust and airspeed, density-scaled to altitude (Ct/Cp assumed constant).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("download", help="download and unpack APC's performance data")
    p.add_argument("--force", action="store_true", help="re-download even if already present")
    p.set_defaults(func=cmd_download)

    p = sub.add_parser("search", help="find propeller names, e.g. '10x7' or '12.5'")
    p.add_argument("query")
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("info", help="show diameter, pitch and RPM range of a propeller")
    p.add_argument("prop", help="e.g. 10x7E")
    p.set_defaults(func=cmd_info)

    p = sub.add_parser("solve", help="required RPM/torque/power for a thrust and airspeed")
    p.add_argument("props", nargs="+", help="propeller names, e.g. 10x7E 12x6E")
    p.add_argument("--thrust", type=float, required=True)
    p.add_argument("--thrust-unit", choices=THRUST_UNITS, default="g", help="default: g (gram-force)")
    p.add_argument("--velocity", type=float, required=True, help="true airspeed (0 for static)")
    p.add_argument("--velocity-unit", choices=SPEED_UNITS, default="m/s")
    p.add_argument("--altitude", type=float, nargs="+", default=[0.0], help="altitudes in m (ISA)")
    p.set_defaults(func=cmd_solve)
    return parser


def main(argv: List[str] = None) -> None:
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except (KeyError, AmbiguousPropellerError) as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
