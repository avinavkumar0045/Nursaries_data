"""
utils.py
--------
Pure-utility functions used by parser.py and scraper.py.
Every function here is stateless and has no side-effects.
"""

import re
from typing import Optional


# ── Text normalisation ───────────────────────────────────────────────────────

def normalize_whitespace(text: str) -> str:
    """Collapse all whitespace sequences (incl. newlines, tabs) to a single space
    and strip leading/trailing whitespace."""
    return re.sub(r"\s+", " ", text).strip()


def clean_text(raw: Optional[str]) -> str:
    """Decode HTML entities, collapse whitespace, and return a clean string.
    Returns an empty string when *raw* is None or blank."""
    if not raw:
        return ""
    return normalize_whitespace(raw)


def normalize_label(label: str) -> str:
    """Lower-case and strip a heading label so it can be matched against
    the keys defined in config.LABEL_MAP."""
    return label.lower().strip()


# ── Image filename extraction ────────────────────────────────────────────────

def extract_image_filename(url: Optional[str]) -> str:
    """Return only the filename component of an image URL.

    Example
    -------
    >>> extract_image_filename(
    ...     "https://example.com/NurseryFrontGatePhoto/743719WhatsApp Image.jpeg"
    ... )
    '743719WhatsApp Image.jpeg'
    """
    if not url:
        return ""
    # Split on '/' and take the last non-empty segment
    parts = [p for p in url.strip().split("/") if p]
    return parts[-1] if parts else ""


# ── Profile ID extraction ────────────────────────────────────────────────────

def extract_profile_id(href: Optional[str]) -> str:
    """Extract the ProfileID value from a URL fragment like '/ProfileID=UMNOQ'.

    Returns the ID string, or an empty string when not found.
    """
    if not href:
        return ""
    match = re.search(r"ProfileID=([A-Za-z0-9]+)", href, re.IGNORECASE)
    return match.group(1) if match else ""


# ── Nursery/Crop ID extraction ───────────────────────────────────────────────

def extract_stock_ids(onclick: Optional[str]) -> tuple[str, str]:
    """Extract (nursery_id, crop_id) from an onclick attribute value such as
    ``openSNurseryStock(80124,1)``.

    Returns a tuple of empty strings when the pattern is not found.
    """
    if not onclick:
        return "", ""
    match = re.search(r"openSNurseryStock\(\s*(\d+)\s*,\s*(\d+)\s*\)", onclick, re.IGNORECASE)
    if match:
        return match.group(1), match.group(2)
    return "", ""


# ── Address parsing ──────────────────────────────────────────────────────────

# Patterns used to extract structured sub-fields from a free-text address.
_VILLAGE_PATTERNS: list[re.Pattern] = [
    re.compile(r"\b(?:village|vill)\b\s*[:\-\.]?\s*([A-Za-z0-9]+(?:[\/\-\. ][A-Za-z0-9]+){0,2})", re.IGNORECASE),
]

_TALUKA_PATTERNS: list[re.Pattern] = [
    re.compile(r"\b(?:taluka|tal|tq|tehsil)\b\s*[:\-\.]?\s*([A-Za-z0-9]+(?:[\/\-\. ][A-Za-z0-9]+){0,2})", re.IGNORECASE),
]

_DISTRICT_PATTERNS: list[re.Pattern] = [
    re.compile(r"\b(?:district|dist|distt)\b\s*[:\-\.]?\s*([A-Za-z0-9]+(?:[\/\-\. ][A-Za-z0-9]+){0,2})", re.IGNORECASE),
]

_PINCODE_PATTERN: re.Pattern = re.compile(r"\b(\d{6})\b")


def _clean_component(value: str) -> str:
    """Normalise a parsed address component and remove obvious noise."""
    cleaned = clean_text(value)
    cleaned = re.sub(r"\s+", " ", cleaned)
    cleaned = cleaned.replace("(Maharashtra)", "")
    cleaned = re.sub(r"[^A-Za-z0-9./-]+", " ", cleaned).strip(" .-/")
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned or cleaned.lower() in {"na", "n/a", "none", "null"}:
        return ""
    if re.search(r"\b(nursery|garden|farm|research|center|transfer|technology)\b", cleaned, re.IGNORECASE):
        return ""
    return cleaned


def _first_match(patterns: list[re.Pattern], text: str) -> str:
    """Return the first non-empty capture from a list of regex patterns."""
    for pattern in patterns:
        match = pattern.search(text)
        if match:
            return _clean_component(match.group(1))
    return ""


def parse_address(raw_address: str) -> dict[str, str]:
    """Parse a free-text address string into structured components.

    Returns a dict with keys: Village, Taluka, District, Pincode.
    All values may be empty strings when the relevant part cannot be found.
    """
    text = clean_text(raw_address)
    pincode_match = _PINCODE_PATTERN.search(text)

    village = _first_match(_VILLAGE_PATTERNS, text)
    taluka = _first_match(_TALUKA_PATTERNS, text)
    district = _first_match(_DISTRICT_PATTERNS, text)

    if not village:
        village_match = re.search(r"\b(?:at|a/p|post)\b\s*[:\-\.]?\s*([A-Za-z0-9]+(?:[\/\-\. ][A-Za-z0-9]+){0,2})", text, re.IGNORECASE)
        if village_match:
            village = _clean_component(village_match.group(1))

    if not district:
        state_match = re.search(r"([A-Za-z0-9]+(?:[\/\-\. ][A-Za-z0-9]+){0,2})\s*,\s*Maharashtra", text, re.IGNORECASE)
        if state_match:
            district = _clean_component(state_match.group(1))

    return {
        "Village": village,
        "Taluka": taluka,
        "District": district,
        "Pincode": pincode_match.group(1) if pincode_match else "",
    }
