from data import RunResult
from parser import MotorParser, AllMotors


def main():
    parser: MotorParser = MotorParser()

    all_motors = parser.load_all()
    run_motors(all_motors, 50.4, 5000.0, 6666.0)

def run_motors(all_motors: AllMotors, voltage: float, altitude: float, req_thrust: float):
    """Prints a comparison table of motor performance at a given altitude, voltage, and target thrust."""
    header = (
        f"{'Motor Name':<22} | {'KV':<5} | {'Weight':<8} | {'Propeller':<20} | {'Throttle':<10}"
        f" | {'Current':<9} | {'Power':<9} | {'RPM':<7} | {'Eff (g/W)':<9}"
    )
    print(f"\n{'=' * len(header)}")
    print(
        f" HOVER SWEEP RESULTS | Altitude: {altitude:.0f}m | Voltage:"
        f" {voltage:.1f}V | Target Thrust: {req_thrust:.0f}g\n\n"
    )
    print(f"{'#' * len(header)}")
    print(header)
    print("#" * len(header))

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
                f"{name:<22} | {kv:<5} | {motor.weight:<8} | {propeller:<20} | {throttle_str:<10} |"
                f" {res.current:<8.2f}A | {res.power:<8.1f}W | {res.rpm:<7.0f} |"
                f" {eff:<9.2f}"
            )
        except Exception as e:
            err_msg = str(e)[:30]
            print(
                f"{name:<22} | {kv:<5} | {propeller:<12} | [Error:"
                f" {err_msg}...]"
            )

        print(f"{'=' * len(header)}")


if __name__ == "__main__":
    main()