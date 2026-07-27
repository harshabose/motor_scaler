from parser import MotorParser, AllMotors
from typing import List


def main():
    parser: MotorParser = MotorParser()
    all_motors = parser.load_all()
    voltages = [50.4, 40.32]  # max voltage, critical voltage
    altitudes = [0, 1500, 5000]
    run_motors(all_motors, voltages, altitudes, 6666.0)


def run_motors(
    all_motors: AllMotors,
    voltages: List[float],
    altitudes: List[float],
    req_thrust: float,
):
    for altitude in altitudes:
        n_header = print_altitude_banner(altitude, req_thrust)

        for voltage in voltages:
            print_voltage_header(voltage, n_header)

            for (name, kv, propeller), motor in all_motors.items():
                try:
                    res = motor.run(voltage, altitude, req_thrust)
                    eff = res.thrust / res.power if res.power > 0 else 0.0
                    throttle_str = (
                        f"{res.throttle:.1f}%"
                        if res.throttle <= 100.0
                        else f"{res.throttle:.1f}% (!)"
                    )
                    print(
                        f"{name:<22} | {kv:<5} | {motor.weight:<8} | {propeller:<30} |"
                        f" {throttle_str:<10} | {res.current:<8.2f}A |"
                        f" {res.power:<8.1f}W | {res.rpm:<7.0f} | {eff:<9.2f}"
                    )
                except Exception as e:
                    err_msg = str(e)[:30]
                    print(
                        f"{name:<22} | {kv:<5} | {propeller:<12} | [Error:"
                        f" {err_msg}...]"
                    )

            print(f"{'-' * n_header}")

        print(f"{'=' * n_header}")
        print("\n\n\n")


def print_altitude_banner(altitude: float, req_thrust: float) -> int:
    header = (
        f"{'Motor Name':<22} | {'KV':<5} | {'Weight':<8} | {'Propeller':<30} | {'Throttle':<10}"
        f" | {'Current':<9} | {'Power':<9} | {'RPM':<7} | {'Eff (g/W)':<9}"
    )
    n = len(header)

    print(f"\n{'=' * n}")
    print(f" HOVER SWEEP RESULTS | Altitude: {altitude:.0f}m | Target Thrust: {req_thrust:.0f}g")
    print(f"{'=' * n}")

    return n


def print_voltage_header(voltage: float, n_header: int) -> None:
    group_labels = (
        f"{'':<22} | {'':<5} | {'':<8} | {'':<30} |"
        f" {'--------- Throttle/Current/Power/RPM/Eff ---------':^54}"
    )
    header = (
        f"{'Motor Name':<22} | {'KV':<5} | {'Weight':<8} | {'Propeller':<30} | {'Throttle':<10}"
        f" | {'Current':<9} | {'Power':<9} | {'RPM':<7} | {'Eff (g/W)':<9}"
    )

    print(f"\n --- Voltage: {voltage:.2f}V ---")
    print(group_labels)
    print(header)
    print(f"{'-' * n_header}")


if __name__ == "__main__":
    main()