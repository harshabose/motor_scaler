"""Fetch APC's published propeller performance archive and unpack the PER3 files."""

import shutil
import urllib.request
import zipfile
from pathlib import Path

ARCHIVE_URL = "https://www.apcprop.com/wp-content/uploads/2026/02/PERFILES_WEB-202602.zipx"
DATA_DIR = Path(__file__).resolve().parent / "data"
ARCHIVE_PATH = DATA_DIR / "PERFILES_WEB-202602.zipx"
PROP_DIR = DATA_DIR / "perfiles"

# Air (non-marine) propellers live in this folder inside the archive.
_ARCHIVE_PROP_FOLDER = "PERFILES_WEB/PERFILES2/"


def download_archive(force: bool = False) -> Path:
    if ARCHIVE_PATH.exists() and not force:
        return ARCHIVE_PATH
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(ARCHIVE_URL, headers={"User-Agent": "Mozilla/5.0"})
    tmp_path = ARCHIVE_PATH.with_suffix(".part")
    with urllib.request.urlopen(request, timeout=60) as response, open(tmp_path, "wb") as out:
        shutil.copyfileobj(response, out)
    tmp_path.replace(ARCHIVE_PATH)
    return ARCHIVE_PATH


def extract_props(force: bool = False) -> Path:
    if PROP_DIR.exists() and any(PROP_DIR.glob("PER3_*.dat")) and not force:
        return PROP_DIR
    PROP_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(download_archive()) as archive:
        for member in archive.infolist():
            if not member.filename.startswith(_ARCHIVE_PROP_FOLDER) or member.is_dir():
                continue
            target = PROP_DIR / Path(member.filename).name
            with archive.open(member) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)
    return PROP_DIR


def ensure_data(force: bool = False) -> Path:
    """Return the directory of PER3 files, downloading/extracting them if missing."""
    return extract_props(force=force)
