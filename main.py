from parser import MotorParser, AllMotors
from typing import List


def main():
    parser: MotorParser = MotorParser()
    all_motors = parser.load_all()
    voltages = [50.4, 40.32]  # max voltage, critical voltage
    altitudes = [0, 1500, 5000]
    run_motors(all_motors, voltages, altitudes, 6666.0)


# Width of one metric group: Throttle(10) | Current(9) | Power(9) | RPM(7) | Eff(9)
METRIC_GROUP_WIDTH = 10 + 3 + 9 + 3 + 9 + 3 + 7 + 3 + 9  # = 56


def format_metric_header() -> str:
    return (
        f"{'Throttle':<10} | {'Current':<9} | {'Power':<9} | {'RPM':<7} | {'Eff (g/W)':<9}"
    )


def run_motors(
    all_motors: AllMotors,
    voltages: List[float],
    altitudes: List[float],
    req_thrust: float,
):
    for altitude in altitudes:
        n_header = print_altitude_banner(altitude, req_thrust, voltages)
        for (name, kv, propeller), motor in all_motors.items():
            row = f"{name:<25} | {kv:<5} | {motor.weight:<8} | {propeller:<30}"
            for voltage in voltages:
                try:
                    res = motor.run(voltage, altitude, req_thrust)
                    eff = res.thrust / res.power if res.power > 0 else 0.0
                    throttle_str = (
                        f"{res.throttle:.1f}%"
                        if res.throttle <= 100.0
                        else f"{res.throttle:.1f}% (!)"
                    )
                    row += (
                        f" | {throttle_str:<10} | {res.current:<8.2f}A |"
                        f" {res.power:<8.1f}W | {res.rpm:<7.0f} | {eff:<9.2f}"
                    )
                except Exception as e:
                    err_msg = str(e)[:30]
                    row += f" | [Error: {err_msg}...]"
            print(row)
        print(f"{'-' * n_header}")
        print(f"{'=' * n_header}")
        print("\n\n\n")


def print_altitude_banner(altitude: float, req_thrust: float, voltages: List[float]) -> int:
    base_header = (
        f"{'Motor Name':<25} | {'KV':<5} | {'Weight':<8} | {'Propeller':<30}"
    )
    metric_header = format_metric_header()
    full_header = base_header + (f" | {metric_header}" * len(voltages))
    n = len(full_header)

    print(f"\n{'=' * n}")
    print(f" HOVER SWEEP RESULTS | Altitude: {altitude:.0f}m | Target Thrust: {req_thrust:.0f}g")
    print(f"{'=' * n}")

    group_labels = f"{'':<25} | {'':<5} | {'':<8} | {'':<30}"
    for voltage in voltages:
        group_labels += f" | {f'{voltage:.2f}V':^{METRIC_GROUP_WIDTH}}"
    print(group_labels)

    print(full_header)
    print(f"{'-' * n}")
    return n


if __name__ == "__main__":
    main()


"""
1. Vector 8020 PRO with VT 3010 CFRP_FP can be a direct replacement to MN1010. This propeller seems to produce equivalent thrust compared to a 32 inch with higher power.
2. 32 inch opens up a lot of options (easy option)
3. If 32 inch can be accommodated, Xoar Titan T8120 with PJP-T-L 32X12 has the highest effeciency (7.29 g/W) - much higher than MN1010 (6.08)
4. If weight is a major concern, Vertiq 81-17 with 30x10R can be used but, performance at high altitude is questionable. Need Performance Kit.
"""