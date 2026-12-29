# motor_scaler

Propulsion sizing helpers for multirotor and VTOL design, built on manufacturer and bench test data.

Two independent packages:

- **`scaler/`**: takes a motor's test data (throttle, thrust, power, RPM, current at one voltage, at sea level) and scales it to another battery voltage and altitude. Ask for a thrust, RPM, current or throttle and it solves for the rest.
- **`apc/`**: looks up APC propeller performance from APC's published Ct/Cp tables and finds the RPM, torque and power needed for a thrust at a given airspeed and altitude. `apc/drag_polar_sweep.py` takes the required thrust from a drag polar and sweeps every APC electric prop pitch of one diameter.

Typical use: check whether a motor and prop hold a hover thrust at a high-altitude site and at a nearly empty battery, and how much throttle margin is left.

## Install

```
pip install -r requirements.txt
```

Python 3, PyYAML and matplotlib. Run everything from the project root.

## Quick start

```
# Motors: list the library, then solve for a thrust at 50.4 V and 5000 m
python -m scaler list
python -m scaler run vector_8015pro_kv100_iitb_tmotor_30 --voltage 50.4 --altitude 5000 --thrust 6666

# Propellers: download APC's data once, then size a prop for 1 kg at 15 m/s
python -m apc download
python -m apc solve 10x7E 12x6E --thrust 1000 --velocity 15 --altitude 0 1500 5000

# Tests
python -m unittest scaler.test_scaler apc.test_apc
```

Scripts built on the packages:

| Script | What it does |
|---|---|
| `all_motors.py` | Table of throttle, current, power, RPM and g/W for every motor in the library at a required thrust, two voltages (full and critical) and three altitudes. |
| `variable_thrust.py` | Plots throttle, current and RPM against thrust for one motor, with a second axis showing the matching payload. |

## Inputs and outputs

- Motor data: one YAML file per motor and propeller in `motors/`, in the format of `standardised_motor_data_format.yaml`.
- Propeller data: APC's official performance archive (443 props), downloaded to `apc/data/`.
- Air density: ISA model in `misc/isa.py`.
- Output: thrust, throttle, RPM, current, power and warnings (Python objects, or printed by the CLI). `--only <quantity>` prints one number so commands can be chained.

## Method

**Motors.** For each motor, throttle vs. thrust, power vs. thrust^1.5 and RPM² vs. thrust are fitted as least-squares lines, dropping high-thrust points until R² meets a threshold. At equal thrust:

- voltage: throttle and current scale with V_test / V; power is unchanged;
- altitude: throttle, RPM, power and current scale with √(ρ_test / ρ), from T ∝ ρn² and P ∝ ρn³.

An RPM, current or throttle input is inverted to a thrust through the same lines.

**Propellers.** Ct and Cp are interpolated in advance ratio J and linearly between RPM tables. With T = Ct ρ n² D⁴ and P = Cp ρ n³ D⁵, the solver finds the lowest RPM that gives the requested thrust at the local density.

## Limits

- Motor efficiency is assumed unchanged with voltage and altitude, and throttle is scaled like RPM.
- Fits extrapolate beyond the tested thrust range; this is flagged in the warnings, as is throttle above 100 %.
- APC tables are APC's computed predictions, not measurements. Reynolds and Mach effects are only captured through the RPM tables at sea level; a warning appears above tip Mach 0.75. No extrapolation above the highest tabulated RPM.
- The airframe numbers in `drag_polar_sweep.py` are placeholders.

More detail: `scaler/README.md` and `apc/README.md`.

<!-- FILL IN (Harsha): which aircraft this was used for and what it decided, if you want to say it. -->
