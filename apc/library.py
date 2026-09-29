"""Name-based lookup over the locally stored APC PER3 files."""

import re
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional

from .download import ensure_data
from .parser import Propeller, parse_per3


def normalise(name: str) -> str:
    """'APC 10.5x4.5' / 'PER3_105x45.dat' -> '105x45' (lowercase, no dots, spaces or prefixes)."""
    name = name.strip().lower()
    name = re.sub(r"\.dat$", "", name)
    name = re.sub(r"^(apc|per3_)\s*", "", name)
    return re.sub(r"[\s.]", "", name)


class AmbiguousPropellerError(LookupError):
    pass


class PropLibrary:
    def __init__(self, directory: Optional[Path] = None):
        self.directory = Path(directory) if directory else ensure_data()
        self._files: Dict[str, Path] = {}
        for path in sorted(self.directory.glob("PER3_*.dat")):
            self._files[normalise(path.stem)] = path

    def names(self) -> List[str]:
        return [p.stem[len("PER3_"):] for p in self._files.values()]

    def search(self, query: str) -> List[str]:
        """Names matching the query: exact match first, then prefix, then substring."""
        q = normalise(query)
        exact = [q] if q in self._files else []
        prefix = [k for k in self._files if k.startswith(q) and k != q]
        contains = [k for k in self._files if q in k and k not in prefix and k != q]
        return [self._display(k) for k in exact + prefix + contains]

    def get(self, name: str) -> Propeller:
        q = normalise(name)
        if q not in self._files:
            matches = self.search(name)
            if not matches:
                raise KeyError(f"No APC propeller matching '{name}'")
            if len(matches) > 1:
                shown = ", ".join(matches[:12]) + (" ..." if len(matches) > 12 else "")
                raise AmbiguousPropellerError(f"'{name}' matches several propellers: {shown}")
            q = normalise(matches[0])
        return _load(self._files[q])

    def _display(self, key: str) -> str:
        return self._files[key].stem[len("PER3_"):]


@lru_cache(maxsize=None)
def _load(path: Path) -> Propeller:
    return parse_per3(path)
