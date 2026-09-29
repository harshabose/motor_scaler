# APC propeller lookup

Independent of the manufacturer-data scaling in `motors/`, `parser/`, `data/` and `main.py`.
Only `misc/isa.py` is imported (read-only) for air density.

Data: APC's official performance archive (`PERFILES_WEB-202602.zipx`, `PER3_*.dat`, 443 air props,
ISA sea-level tables of Ct/Cp vs. advance ratio for 1000 RPM steps). Stored in `apc/data/` (git-ignored).

Run everything from the project root:

```
python -m apc download                       # one-off, ~8 MB
python -m apc search 10x7                    # names; '10.5x4.5' style also works
python -m apc info 10x7E
python -m apc solve 10x7E 12x6E --thrust 1000 --velocity 15 --altitude 0 1500 5000
python -m unittest apc.test_apc
```

`--thrust-unit` (g default, kg, n, lbf) and `--velocity-unit` (m/s default, km/h, kt, mph) are optional.
Velocity is true airspeed; use 0 for static thrust.

Python:

```python
from apc import PropLibrary, solve
prop = PropLibrary().get("10x7E")
r = solve(prop, thrust=9.81, velocity=15.0, altitude=1500.0)   # SI: N, m/s, m
r.rpm, r.torque, r.power, r.advance_ratio, r.propulsive_efficiency
```

## Method
Ct and Cp are interpolated in J (within each RPM table) and linearly in RPM (between tables).
With `T = Ct*rho*n^2*D^4`, `P = Cp*rho*n^3*D^5`, `Q = P/(2*pi*n)`, the required RPM is found by
solving for the lowest RPM whose thrust at density `rho` equals the request. Altitude only changes
`rho` (ISA), so a thrust T at altitude is the same RPM/J point as `T*rho0/rho` at sea level.

## Limitations
- Ct/Cp are assumed independent of Reynolds and Mach number (APC's tables vary slightly with RPM
  through both; this is only captured through the RPM interpolation at sea-level conditions).
  A warning is printed when tip Mach at altitude exceeds 0.75.
- No extrapolation above the tabulated RPM (per-prop, e.g. 28x20-4 stops at 6000);
  below 1000 RPM the 1000 RPM coefficients are reused (flagged).
- The tables are APC's computed predictions, not measurements, and "may exceed structural capability".
