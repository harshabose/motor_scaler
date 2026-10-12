"""Command line interface:  python -m scaler {list,search,info,run} ...  (run from the project root)"""

import argparse
import sys
from typing import List

from .library import AmbiguousMotorError, MotorLibrary
from .motor import NotAchievable
from .units import G_ACCEL

THRUST_UNITS = {"g": 1.0, "kg": 1000.0, "n": 1000.0 / G_ACCEL}  # unit -> grams
ONLY_FIELDS = ("thrust", "throttle", "rpm", "current", "power")


def cmd_list(args) -> None:
    print("\n".join(MotorLibrary().names()))


def cmd_search(args) -> None:
    matches = MotorLibrary().search(args.query)
    print("\n".join(matches) if matches else f"No motor matching '{args.query}'")


def cmd_info(args) -> None:
    m = MotorLibrary().get(args.motor)
    print(f"{m.id}")
    print(f"  motor      : {m.name} (KV {m.kv}, {m.weight:g} g)")
    print(f"  propeller  : {m.propeller}")
    print(f"  test data  : {m.altitude:g} m, {min(m.voltage):g}-{max(m.voltage):g} V, {len(m.thrust)} points after pruning")
    print(f"  thrust     : {min(m.thrust):.0f} - {max(m.thrust):.0f} g (tested)")
    print(f"  rpm data   : {'yes' if any(m.rpm) else 'no'}")


def cmd_run(args) -> None:
    motor = MotorLibrary().get(args.motor)
    unit = THRUST_UNITS[args.thrust_unit]
    thrust = args.thrust * unit if args.thrust is not None else None
    res = motor.run(args.voltage, args.altitude, thrust, rpm=args.rpm, current=args.current, throttle=args.throttle)

    values = {
        "thrust": res.thrust / unit,
        "throttle": res.throttle,
        "rpm": res.rpm,
        "current": res.current,
        "power": res.power,
    }
    if args.only:
        print(repr(values[args.only]))
        return

    print(f"\n{motor.id}: {motor.name} KV{motor.kv} + {motor.propeller}")
    print(f"{args.voltage:g} V at {args.altitude:g} m\n")
    header = (
        f"{'Thrust':>10} | {'Throttle':>8} | {'RPM':>6} | {'Current':>8} | {'Power':>8} | {'g/W':>5} | Notes"
    )
    print(header)
    print("-" * len(header))
    print(
        f"{values['thrust']:>8.1f}{args.thrust_unit:>2} | {res.throttle:>7.1f}% | {res.rpm:>6.0f} |"
        f" {res.current:>7.2f}A | {res.power:>7.1f}W | {res.efficiency:>5.2f} | {'; '.join(res.warnings)}"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m scaler",
        description="Scale manufacturer motor test data to another voltage and altitude (ISA density). "
        "Give one of --thrust/--rpm/--current/--throttle; the others are solved from it.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("list", help="list all motor ids (YAML file names)")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("search", help="find motor ids, e.g. 'xoar' or '8015'")
    p.add_argument("query")
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("info", help="show propeller and tested range of a motor")
    p.add_argument("motor", help="e.g. vector_8015pro_kv100_iitb_tmotor_30")
    p.set_defaults(func=cmd_info)

    p = sub.add_parser("run", help="operating point at a voltage and altitude")
    p.add_argument("motor")
    p.add_argument("--voltage", type=float, required=True, help="V")
    p.add_argument("--altitude", type=float, default=0.0, help="m AMSL (ISA), default 0")
    what = p.add_mutually_exclusive_group(required=True)
    what.add_argument("--thrust", type=float)
    what.add_argument("--rpm", type=float)
    what.add_argument("--current", type=float, help="A")
    what.add_argument("--throttle", type=float, help="%%")
    p.add_argument("--thrust-unit", choices=THRUST_UNITS, default="g", help="for --thrust and the output (default g)")
    p.add_argument("--only", choices=ONLY_FIELDS, help="print just this number, for use inside $(...)")
    p.set_defaults(func=cmd_run)
    return parser


def main(argv: List[str] = None) -> None:
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except (KeyError, AmbiguousMotorError, NotAchievable) as e:
        sys.exit(e.args[0])


if __name__ == "__main__":
    main()
