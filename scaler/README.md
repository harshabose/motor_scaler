# Motor scaler

Scales manufacturer motor test data (`motors/*.yaml`, format in `standardised_motor_data_format.yaml`)
to another voltage and altitude. Independent of `apc/`; only `misc/isa.py` is shared.
`../all_motors.py` and `variable_thrust.py` are plain scripts built on this package.

Run everything from the project root:

```
python -m scaler list
python -m scaler search xoar
python -m scaler info vector_8015pro_kv100_iitb_tmotor_30
python -m scaler run vector_8015pro_kv100_iitb_tmotor_30 --voltage 50.4 --altitude 5000 --thrust 6666
python -m unittest scaler.test_scaler
```

`run` takes exactly one of `--thrust` (`--thrust-unit g|kg|n`), `--rpm`, `--current` (A) or `--throttle` (%)
and solves for the rest. `--only thrust|throttle|rpm|current|power` prints one bare number, so commands compose:

```
M=vector_8015pro_kv100_iitb_tmotor_30; V=50.4
# 0 m AMSL: RPM and throttle for 6666 g
python -m scaler run $M --voltage $V --altitude 0 --thrust 6666
# 0 m AMSL: thrust and throttle at the RPM that gave 6666 g at 5000 m
python -m scaler run $M --voltage $V --altitude 0 --rpm $(python -m scaler run $M --voltage $V --altitude 5000 --thrust 6666 --only rpm)
# 0 m AMSL: thrust and throttle at the current that gave 6666 g at 5000 m
python -m scaler run $M --voltage $V --altitude 0 --current $(python -m scaler run $M --voltage $V --altitude 5000 --thrust 6666 --only current)
```

Python:

```python
from scaler import MotorLibrary
motor = MotorLibrary().get("vector_8015pro_kv100_iitb_tmotor_30")   # file stem; unique substring also works
r = motor.run(50.4, 5000, 6666)         # voltage V, altitude m, thrust g
r = motor.run(50.4, 0, rpm=3735)        # or current=, throttle=
r.thrust, r.throttle, r.rpm, r.current, r.power, r.warnings
MotorLibrary().as_dict()                # every motor keyed by (name, kv, propeller)
```

## Method
Per motor, throttle vs. thrust, power vs. thrust^1.5 and rpm^2 vs. thrust are least-squares lines
(points are pruned from the high-thrust end until R^2 >= `min_r_square`).

- Voltage: at equal thrust, throttle and current scale with `V_test/V`; power is unchanged.
- Altitude: at equal thrust, throttle, rpm, power and current scale with `sqrt(rho_test/rho)` (ISA density),
  from `T ~ rho n^2` and `P ~ rho n^3`.
- Inverse: rpm, current (`P = V*I`) and throttle are monotonic in thrust under those lines, so a given rpm,
  current or throttle is inverted to a thrust with the same lines and everything else follows from it.

## Limitations
- Throttle is scaled like rpm and the motor efficiency is assumed unchanged (current = power / voltage).
- Linear fits extrapolate past the tested thrust range; this is flagged in `warnings`, as is throttle > 100 %.
- Motors without an rpm column cannot be queried by `--rpm` (`NotAchievable`).
- The intercept of the rpm^2 fit makes "same rpm" results differ a few percent from the pure `T ~ rho` law.
