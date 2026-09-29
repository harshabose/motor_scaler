from typing import List

import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator, AutoMinorLocator

from data import Motor
from parser import MotorParser


def main():
    n_motors = 4
    target_payload = 5000
    target_total_thrust = 6666 * n_motors          # total thrust (all motors) at target_payload
    empty_weight = target_total_thrust - target_payload  # total thrust needed at zero payload

    max_payload = 10000
    min_payload = 0
    dif_payload = 500
    altitude = 5000

    parser: MotorParser = MotorParser()
    all_motors = parser.load_all()
    voltage_range = [50.4, 40.32]  # max voltage, critical voltage
    payload_range = list(range(min_payload, max_payload, dif_payload))
    thrust_range = [(empty_weight + payload) / n_motors for payload in payload_range]

    motor_name = "VT 8015 - PRO IITB TEST"
    matching_motors = [motor for (name, kv, propeller), motor in all_motors.items() if name == motor_name]
    if not matching_motors:
        raise KeyError(f"No motor found with name '{motor_name}'")

    for motor in matching_motors:
        run_motor(motor, voltage_range, altitude, payload_range, thrust_range, empty_weight, n_motors)


def run_motor(
        motor: Motor,
        voltage_range: List[float],
        altitude: float,
        payload_range: List[float],
        thrust_range: List[float],
        empty_weight: float,
        n_motors: int,
):
    for voltage in voltage_range:
        throttles: List[float] = []
        currents: List[float] = []
        rpms: List[float] = []

        for req_thrust in thrust_range:
            try:
                res = motor.run(voltage, altitude, req_thrust)
                throttles.append(res.throttle)
                currents.append(res.current)
                rpms.append(res.rpm)
            except Exception:
                throttles.append(float("nan"))
                currents.append(float("nan"))
                rpms.append(float("nan"))

        fig, ax_throttle = plt.subplots(figsize=(9, 6))

        ax_throttle.set_xlabel("Thrust (g)")
        ax_throttle.set_ylabel("Throttle (%)", color="tab:blue")
        line_throttle, = ax_throttle.plot(
            thrust_range, throttles, color="tab:blue", label="Throttle"
        )
        ax_throttle.tick_params(axis="y", labelcolor="tab:blue")
        ax_throttle.grid(True, which="major", linewidth=0.8)
        ax_throttle.grid(True, which="minor", linewidth=0.4, alpha=0.4)

        ax_throttle.xaxis.set_major_locator(MultipleLocator(250))
        ax_throttle.xaxis.set_minor_locator(AutoMinorLocator(5))
        ax_throttle.yaxis.set_major_locator(MultipleLocator(1))
        ax_throttle.yaxis.set_minor_locator(AutoMinorLocator(2))

        # secondary x-axis on top showing payload, linked via
        # thrust = (empty_weight + payload) / n_motors  <=>  payload = thrust * n_motors - empty_weight
        def thrust_to_payload(t):
            return t * n_motors - empty_weight

        def payload_to_thrust(p):
            return (empty_weight + p) / n_motors

        ax_payload = ax_throttle.secondary_xaxis(
            "top", functions=(thrust_to_payload, payload_to_thrust)
        )
        ax_payload.set_xlabel("Payload (g)")
        ax_payload.xaxis.set_major_locator(MultipleLocator(1000))
        ax_payload.xaxis.set_minor_locator(AutoMinorLocator(2))
        # NOTE: thrust and payload now both increase together (more payload
        # needs more thrust), so the payload axis does NOT need inverting
        # anymore — remove/keep the line below only if you still want it
        # reversed for some other reason.
        # ax_payload.invert_xaxis()

        for payload_marker in (3500, 5000):
            thrust_marker = payload_to_thrust(payload_marker)
            ax_throttle.axvline(
                thrust_marker, color="gray", linestyle="--", linewidth=1
            )
            ax_throttle.annotate(
                f"{payload_marker}g payload\n({thrust_marker:.0f}g thrust)",
                xy=(thrust_marker, ax_throttle.get_ylim()[1]),
                xytext=(4, -4),
                textcoords="offset points",
                ha="left",
                va="top",
                fontsize=8,
                color="dimgray",
                rotation=90,
            )

        ax_current = ax_throttle.twinx()
        ax_current.set_ylabel("Current (A)", color="tab:red")
        line_current, = ax_current.plot(
            thrust_range, currents, color="tab:red", label="Current"
        )
        ax_current.tick_params(axis="y", labelcolor="tab:red")
        ax_current.yaxis.set_major_locator(MultipleLocator(1))
        ax_current.yaxis.set_minor_locator(AutoMinorLocator(2))

        ax_rpm = ax_throttle.twinx()
        ax_rpm.spines["right"].set_position(("axes", 1.15))
        ax_rpm.set_ylabel("RPM", color="tab:green")
        line_rpm, = ax_rpm.plot(
            thrust_range, rpms, color="tab:green", label="RPM"
        )
        ax_rpm.tick_params(axis="y", labelcolor="tab:green")
        ax_rpm.yaxis.set_major_locator(MultipleLocator(25))
        ax_rpm.yaxis.set_minor_locator(AutoMinorLocator(2))

        lines = [line_throttle, line_current, line_rpm]
        ax_throttle.legend(lines, [line.get_label() for line in lines], loc="upper left")

        fig.suptitle(f"{motor.name} (KV {motor.kv}, {motor.propeller}) @ {voltage:.2f}V")
        fig.tight_layout()

    plt.show()


if __name__ == "__main__":
    main()