"""Parse APC PER3 performance files into per-RPM coefficient tables."""

import re
import statistics
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

INCH = 0.0254
MPH = 0.44704

_RPM_RE = re.compile(r"PROP RPM\s*=\s*(\d+)")
_NAME_RE = re.compile(r"^(\d+)x(\d+)(.*)$", re.IGNORECASE)
_N_COLUMNS = 15  # V J Pe Ct Cp PWR(Hp) Torque(in-lbf) Thrust(lbf) PWR(W) Torque(N-m) Thrust(N) g/W Mach Reyn FOM


@dataclass(frozen=True)
class RpmTable:
    """Ct/Cp versus advance ratio at one tabulated RPM (J ascending, starting at J=0)."""

    rpm: float
    j: Tuple[float, ...]
    ct: Tuple[float, ...]
    cp: Tuple[float, ...]

    @property
    def j_max(self) -> float:
        return self.j[-1]

    def at(self, j: float) -> Optional[Tuple[float, float]]:
        """Linearly interpolated (Ct, Cp) at advance ratio j, or None beyond the tabulated range."""
        if j < self.j[0] or j > self.j[-1]:
            return None
        i = min(bisect_right(self.j, j) - 1, len(self.j) - 2)
        span = self.j[i + 1] - self.j[i]
        w = (j - self.j[i]) / span if span > 0 else 0.0
        return (
            self.ct[i] + w * (self.ct[i + 1] - self.ct[i]),
            self.cp[i] + w * (self.cp[i + 1] - self.cp[i]),
        )


@dataclass(frozen=True)
class Propeller:
    name: str  # e.g. "10x7E"
    diameter: float  # m
    pitch_in: Optional[float]
    version: str
    sim_date: str
    tables: Tuple[RpmTable, ...]  # ascending RPM

    @property
    def diameter_in(self) -> float:
        return self.diameter / INCH

    @property
    def rpm_range(self) -> Tuple[float, float]:
        return self.tables[0].rpm, self.tables[-1].rpm


def _candidates(token: str) -> List[float]:
    """APC drops the decimal point in file names: '105' -> 10.5, '475' -> 4.75, '45' -> 4.5."""
    values = [float(token)]
    for pos in (2, 1):
        if len(token) > pos:
            values.append(float(f"{token[:pos]}.{token[pos:]}"))
    return values


def _resolve_dimensions(stem: str, d_data_in: float) -> Tuple[float, Optional[float]]:
    """Recover (diameter_in, pitch_in) from the file name, using the diameter implied by the data."""
    match = _NAME_RE.match(stem)
    if not match:
        return d_data_in, None
    d_token, p_token, _ = match.groups()
    diameter = min(_candidates(d_token), key=lambda c: abs(c - d_data_in))
    if abs(diameter - d_data_in) > 0.03 * d_data_in:
        diameter = d_data_in
    pitch = None
    for candidate in _candidates(p_token):
        if 0.15 * diameter <= candidate <= 1.6 * diameter:
            pitch = candidate
            break
    return diameter, pitch


def parse_per3(path: Path) -> Propeller:
    path = Path(path)
    stem = path.stem[len("PER3_"):] if path.stem.upper().startswith("PER3_") else path.stem

    header: List[str] = []
    raw_tables: List[Tuple[float, List[List[float]]]] = []
    current: Optional[List[List[float]]] = None

    with open(path, "r", errors="replace") as f:
        for line in f:
            m = _RPM_RE.search(line)
            if m:
                current = []
                raw_tables.append((float(m.group(1)), current))
                continue
            parts = line.split()
            if current is not None and len(parts) == _N_COLUMNS:
                try:
                    current.append([float(p) for p in parts])
                except ValueError:
                    pass  # column header / units rows
            elif current is None and len(header) < 4 and parts:
                header.append(line.strip())

    if not any(rows for _, rows in raw_tables):
        raise ValueError(f"{path.name}: no performance data found")

    d_estimates = [
        row[0] * MPH / (rpm / 60.0 * row[1])
        for rpm, rows in raw_tables
        for row in rows
        if row[1] > 0.05 and row[0] > 0
    ]
    d_data_in = statistics.median(d_estimates) / INCH
    diameter_in, pitch_in = _resolve_dimensions(stem, d_data_in)

    tables = []
    for rpm, rows in sorted(raw_tables):
        if len(rows) < 2:
            continue
        rows.sort(key=lambda r: r[1])
        tables.append(
            RpmTable(
                rpm=rpm,
                j=tuple(r[1] for r in rows),
                ct=tuple(r[3] for r in rows),
                cp=tuple(r[4] for r in rows),
            )
        )

    return Propeller(
        name=stem,
        diameter=diameter_in * INCH,
        pitch_in=pitch_in,
        version=header[1] if len(header) > 1 else "",
        sim_date=header[2].replace("Simulation Date:", "").strip() if len(header) > 2 else "",
        tables=tuple(tables),
    )
