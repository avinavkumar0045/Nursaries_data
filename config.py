"""
config.py
---------
Central configuration for the Nursery Scraper project.
All paths and constants are defined here to keep the rest of the codebase
free of hard-coded strings.
"""

from pathlib import Path

# ── Root of the project (same directory as this file) ──────────────────────
BASE_DIR: Path = Path(__file__).parent.resolve()

# ── Folder paths ────────────────────────────────────────────────────────────
INPUT_FOLDER: Path = BASE_DIR / "html_files"
OUTPUT_FOLDER: Path = BASE_DIR / "output"
LOG_FOLDER: Path = BASE_DIR / "logs"

# ── File names ───────────────────────────────────────────────────────────────
CSV_NAME: str = "maharastra_nurseries.csv"

# ── Derived full paths ───────────────────────────────────────────────────────
CSV_PATH: Path = OUTPUT_FOLDER / CSV_NAME
LOG_PATH: Path = LOG_FOLDER / "scraper.log"

# ── CSV column order (exactly as specified) ──────────────────────────────────
CSV_COLUMNS: list[str] = [
    "Nursery Name",
    "Crop Category",
    "Area of Nursery (ha)",
    "Contact Person Name",
    "Contact Person Email",
    "Contact Person Mobile",
    "Full Address",
    "Village",
    "Taluka",
    "District",
    "Pincode",
    "Image Filename",
    "Accreditation Agency",
    "Accreditation Rating",
    "Profile ID",
    "Nursery ID",
    "Crop ID",
]

# ── Duplicate-detection keys ─────────────────────────────────────────────────
DEDUP_KEYS: list[str] = ["Nursery Name", "Full Address"]

# ── Heading labels as they appear in the HTML (case-insensitive matching
#    is applied in parser.py so these can be in any case) ────────────────────
LABEL_MAP: dict[str, str] = {
    "crop category": "Crop Category",
    "area of nursery": "Area of Nursery (ha)",
    "contact person name": "Contact Person Name",
    "contact person email": "Contact Person Email",
    "contact person mobile": "Contact Person Mobile",
    "address": "Full Address",
    "accreditation agency": "Accreditation Agency",
    "accreditation rating": "Accreditation Rating",
}
