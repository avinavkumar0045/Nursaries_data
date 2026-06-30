"""
scraper.py
----------
Orchestrates the end-to-end scraping pipeline:

1. Discover HTML files in the input folder.
2. Parse each file with parser.parse_html().
3. Load the existing CSV (if present).
4. Deduplicate new records against existing ones.
5. Append only new rows, sort alphabetically, and save.
6. Print a summary to stdout and log all activity.

Run directly:
    python scraper.py
"""

import glob
import logging
import sys
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

import config
from config import (
    INPUT_FOLDER,
    OUTPUT_FOLDER,
    LOG_FOLDER,
    CSV_PATH,
    LOG_PATH,
    CSV_COLUMNS,
    DEDUP_KEYS,
)
from parser import parse_html


# ── Logging setup ────────────────────────────────────────────────────────────

def _setup_logging() -> logging.Logger:
    """Configure a logger that writes to both the log file and stdout."""
    LOG_FOLDER.mkdir(parents=True, exist_ok=True)

    fmt = logging.Formatter(
        "%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(LOG_PATH, encoding="utf-8")
    file_handler.setFormatter(fmt)

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(fmt)

    root = logging.getLogger()
    root.setLevel(logging.DEBUG)
    root.addHandler(file_handler)
    root.addHandler(stream_handler)

    return logging.getLogger(__name__)


# ── HTML discovery ────────────────────────────────────────────────────────────

def _discover_html_files() -> list[Path]:
    """Return a sorted list of all .html / .htm files in INPUT_FOLDER."""
    patterns = [
        str(INPUT_FOLDER / "*.html"),
        str(INPUT_FOLDER / "*.htm"),
        str(INPUT_FOLDER / "*.HTML"),
        str(INPUT_FOLDER / "*.HTM"),
    ]
    paths: list[Path] = []
    for pattern in patterns:
        paths.extend(Path(p) for p in glob.glob(pattern))
    return sorted(set(paths))


# ── HTML parsing ──────────────────────────────────────────────────────────────

def _parse_file(html_path: Path, logger: logging.Logger) -> list[dict]:
    """Read and parse a single HTML file.  Returns a list of record dicts."""
    logger.info("Processing file: %s", html_path.name)
    try:
        raw_html = html_path.read_text(encoding="utf-8", errors="replace")
        soup = BeautifulSoup(raw_html, "lxml")
        records = parse_html(soup)
        logger.info("  → Nursery cards found: %d", len(records))
        return records
    except Exception as exc:  # noqa: BLE001
        logger.error("Failed to parse %s: %s", html_path.name, exc, exc_info=True)
        return []


# ── CSV I/O ──────────────────────────────────────────────────────────────────

def _load_existing_csv() -> pd.DataFrame:
    """Load the existing CSV database.

    Returns an empty DataFrame with the correct columns when the CSV does not
    exist yet.
    """
    if CSV_PATH.exists():
        df = pd.read_csv(CSV_PATH, dtype=str, keep_default_na=False)
        # Ensure all expected columns are present (forward-compat)
        for col in CSV_COLUMNS:
            if col not in df.columns:
                df[col] = ""
        return df[CSV_COLUMNS]
    return pd.DataFrame(columns=CSV_COLUMNS)


def _save_csv(df: pd.DataFrame) -> None:
    """Persist *df* to the CSV path, creating parent directories if needed."""
    OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)
    df.to_csv(CSV_PATH, index=False, encoding="utf-8")


# ── Deduplication ─────────────────────────────────────────────────────────────

def _make_dedup_key(row: dict) -> tuple:
    """Return a tuple that uniquely identifies a nursery for dedup purposes."""
    return tuple(str(row.get(k, "")).strip().lower() for k in DEDUP_KEYS)


def _deduplicate(
    existing_df: pd.DataFrame,
    new_records: list[dict],
    logger: logging.Logger,
) -> tuple[list[dict], int]:
    """Filter *new_records*, removing any that already exist in *existing_df*.

    Returns (unique_records, duplicate_count).
    """
    existing_keys: set[tuple] = set()
    for _, row in existing_df.iterrows():
        existing_keys.add(_make_dedup_key(row.to_dict()))

    unique: list[dict] = []
    duplicates = 0

    for record in new_records:
        key = _make_dedup_key(record)
        if key in existing_keys:
            duplicates += 1
            logger.debug(
                "Duplicate skipped: '%s' / '%s'",
                record.get("Nursery Name", ""),
                record.get("Full Address", ""),
            )
        else:
            existing_keys.add(key)  # prevent duplicates within same batch
            unique.append(record)

    return unique, duplicates


# ── Main pipeline ─────────────────────────────────────────────────────────────

def run() -> None:
    """Execute the full scraping pipeline and print a summary."""
    logger = _setup_logging()
    logger.info("=" * 60)
    logger.info("Nursery Scraper — processing started")
    logger.info("=" * 60)

    # ── 1. Discover HTML files ────────────────────────────────────────────────
    html_files = _discover_html_files()
    if not html_files:
        logger.warning("No HTML files found in '%s'.  Exiting.", INPUT_FOLDER)
        print(f"\nNo HTML files found in: {INPUT_FOLDER}")
        return

    logger.info("HTML files discovered: %d", len(html_files))

    # ── 2. Parse all HTML files ───────────────────────────────────────────────
    all_new_records: list[dict] = []
    files_processed = 0

    for html_path in html_files:
        records = _parse_file(html_path, logger)
        all_new_records.extend(records)
        files_processed += 1

    total_parsed = len(all_new_records)
    logger.info("Total nursery cards parsed across all files: %d", total_parsed)

    # ── 3. Load existing CSV ──────────────────────────────────────────────────
    existing_df = _load_existing_csv()
    logger.info("Existing CSV rows loaded: %d", len(existing_df))

    # ── 4. Deduplicate ────────────────────────────────────────────────────────
    unique_records, duplicate_count = _deduplicate(existing_df, all_new_records, logger)
    logger.info("New unique records to add: %d", len(unique_records))
    logger.info("Duplicate records skipped: %d", duplicate_count)

    # ── 5. Merge and save ─────────────────────────────────────────────────────
    if unique_records:
        new_df = pd.DataFrame(unique_records, columns=CSV_COLUMNS).fillna("")
        combined_df = pd.concat([existing_df, new_df], ignore_index=True)
    else:
        combined_df = existing_df

    # Sort alphabetically by Nursery Name
    combined_df = combined_df.sort_values(
        by="Nursery Name", ascending=True, key=lambda s: s.str.lower()
    ).reset_index(drop=True)

    _save_csv(combined_df)
    logger.info("CSV saved successfully → %s", CSV_PATH)

    # ── 6. Summary ────────────────────────────────────────────────────────────
    final_rows = len(combined_df)

    summary = (
        "\n"
        "╔══════════════════════════════════════════════╗\n"
        "║             SCRAPING SUMMARY                 ║\n"
        "╠══════════════════════════════════════════════╣\n"
        f"║  HTML files processed   : {files_processed:<18d}║\n"
        f"║  Nursery cards parsed   : {total_parsed:<18d}║\n"
        f"║  New records added      : {len(unique_records):<18d}║\n"
        f"║  Duplicate records skip : {duplicate_count:<18d}║\n"
        f"║  Final rows in CSV      : {final_rows:<18d}║\n"
        "╠══════════════════════════════════════════════╣\n"
        f"║  CSV saved → {CSV_NAME:<31s}║\n"
        "╚══════════════════════════════════════════════╝\n"
    )

    print(summary)
    logger.info("Processing complete. Final CSV rows: %d", final_rows)
    logger.info("=" * 60)


if __name__ == "__main__":
    # Convenience: make CSV_NAME available in the f-string above
    CSV_NAME = config.CSV_NAME
    run()
