"""
parser.py
---------
Parses nursery cards from a BeautifulSoup document tree.

Public API
----------
parse_html(soup: BeautifulSoup) -> List[dict]
    Returns one dictionary per nursery card found in *soup*.
"""

import logging
from typing import Optional

from bs4 import BeautifulSoup, Tag

from config import LABEL_MAP
from utils import (
    clean_text,
    normalize_label,
    extract_image_filename,
    extract_profile_id,
    extract_stock_ids,
    parse_address,
)

logger = logging.getLogger(__name__)


# ── Card-level helpers ───────────────────────────────────────────────────────

def _extract_heading_description_pairs(card: Tag) -> dict[str, str]:
    """Build a mapping of {normalised_label: description_text} by pairing
    every ``.heading`` element with the immediately following ``.description``
    sibling or cousin.

    The pairing strategy is intentionally dynamic — it does not rely on fixed
    positions so it survives minor template variations across HTML pages.
    """
    pairs: dict[str, str] = {}

    headings = card.find_all(class_="heading")
    for heading_tag in headings:
        label = clean_text(heading_tag.get_text())
        if not label:
            continue

        # Look for the next sibling with class="description"
        sibling = heading_tag.find_next_sibling()
        while sibling:
            if "description" in (sibling.get("class") or []):
                pairs[normalize_label(label)] = clean_text(sibling.get_text())
                break
            # Stop if we hit another heading (means no description)
            if "heading" in (sibling.get("class") or []):
                break
            sibling = sibling.find_next_sibling()
        else:
            # Fallback: search inside a common parent container
            parent = heading_tag.parent
            if parent:
                desc_tag = parent.find(class_="description")
                if desc_tag:
                    pairs[normalize_label(label)] = clean_text(desc_tag.get_text())

    return pairs


def _extract_nursery_name(card: Tag) -> str:
    """Extract the nursery name from the card.

    In the portal markup, the nursery name is the first label found inside the
    main content column of each card.
    """
    container = card.find("div", class_="col-md-8")
    if not container:
        container = card.find("div", class_="col-sm-8")

    if container:
        ignored_labels = {
            "contact person name",
            "contact person email",
            "contact person mobile",
            "address of nursery",
            "crop category",
            "area of nursery",
        }
        for label_tag in container.find_all("label"):
            name = clean_text(label_tag.get_text())
            if not name:
                continue
            if normalize_label(name) in ignored_labels:
                continue
            return name

    return ""


def _extract_image_filename(card: Tag) -> str:
    """Find the nursery image inside the card and return only its filename."""
    img_tag = card.find("img")
    if img_tag:
        src = img_tag.get("src") or img_tag.get("data-src") or ""
        src = src.replace("\\", "/")
        return extract_image_filename(src)
    return ""


def _extract_profile_id(card: Tag) -> str:
    """Find the profile identifier from the card markup."""
    import re

    for anchor in card.find_all("a", href=True):
        href: str = anchor["href"]
        if "ProfileID" in href:
            return extract_profile_id(href)

    for tag in card.find_all(True):
        onclick = tag.get("onclick") or ""
        if "ProfileID" in onclick:
            match = re.search(r"ProfileID=([A-Za-z0-9]+)", onclick)
            if match:
                return match.group(1)

    return ""


def _extract_stock_ids(card: Tag) -> tuple[str, str]:
    """Find the stock button/link and extract (nursery_id, crop_id)."""
    # Search onclick attributes on any element
    for tag in card.find_all(True, onclick=True):
        onclick: str = tag["onclick"]
        if "openSNurseryStock" in onclick:
            return extract_stock_ids(onclick)

    # Fallback: search raw text for the function call pattern
    import re
    text = card.decode_contents()
    match = re.search(r"openSNurseryStock\(\s*(\d+)\s*,\s*(\d+)\s*\)", text)
    if match:
        return match.group(1), match.group(2)

    return "", ""


# ── Accreditation extraction ─────────────────────────────────────────────────

def _extract_accreditation(card: Tag, pairs: dict[str, str]) -> tuple[str, str]:
    """Return (agency, rating) from the card's accreditation markup."""
    import re

    agency = ""
    rating = ""

    for container in card.find_all("div"):
        if not container.find("span", class_="rating-star"):
            continue

        full_stars = container.find_all("span", class_="full-star")
        rating = str(len(full_stars)) if full_stars else ""

        for span in container.find_all("span"):
            text = clean_text(span.get_text())
            if not text:
                continue
            match = re.search(r"\(([^)]+)\)", text)
            if match:
                agency = match.group(1)
                break

        if agency or rating:
            return agency, rating

    return agency, rating


# ── Area normalisation ───────────────────────────────────────────────────────

def _normalise_area(raw: str) -> str:
    """Strip the '(ha.)' suffix and return only the numeric value, e.g. '0.60'."""
    import re
    if not raw:
        return ""
    # Remove parenthetical unit annotations like "(ha.)" or "(Ha)"
    cleaned = re.sub(r"\(ha\.?\)", "", raw, flags=re.IGNORECASE).strip()
    return cleaned


# ── Main public function ─────────────────────────────────────────────────────

def parse_html(soup: BeautifulSoup) -> list[dict]:
    """Parse all nursery cards from *soup* and return a list of record dicts.

    Parameters
    ----------
    soup : BeautifulSoup
        Parsed HTML document.

    Returns
    -------
    list[dict]
        One dictionary per nursery card, keyed by CSV column names.
        Fields that cannot be extracted are set to empty strings.
    """
    records: list[dict] = []

    # ── Discover card containers ─────────────────────────────────────────────
    cards = [
        candidate for candidate in soup.find_all("div", class_="card")
        if candidate.find("div", class_="card-horizontal")
        and candidate.find("div", class_="card-body")
        and candidate.find(class_="heading")
    ]
    logger.debug("Cards found using div.card criteria: %d", len(cards))

    # Ultimate fallback: any element that contains at least 3 .heading children
    if not cards:
        all_headings_parents: set[Tag] = set()
        for h in soup.find_all(class_="heading"):
            parent = h.parent
            if parent and len(parent.find_all(class_="heading")) >= 3:
                all_headings_parents.add(parent)
        cards = list(all_headings_parents)
        logger.debug("Fallback card discovery found %d containers", len(cards))

    if not cards:
        logger.warning("No nursery cards detected in the provided HTML.")
        return records

    # ── Parse each card ──────────────────────────────────────────────────────
    for idx, card in enumerate(cards, start=1):
        try:
            record = _parse_single_card(card)
            if record:
                records.append(record)
        except Exception as exc:  # noqa: BLE001
            logger.error("Error parsing card #%d: %s", idx, exc, exc_info=True)

    return records


def _parse_single_card(card: Tag) -> Optional[dict]:
    """Extract all fields from a single nursery card Tag.

    Returns None if the card does not look like a valid nursery card
    (e.g., it has no headings at all).
    """
    pairs = _extract_heading_description_pairs(card)
    if not pairs:
        return None

    # Map heading-description pairs to CSV column names via LABEL_MAP
    mapped: dict[str, str] = {col: "" for col in [
        "Crop Category", "Area of Nursery (ha)", "Contact Person Name",
        "Contact Person Email", "Contact Person Mobile", "Full Address",
        "Accreditation Agency", "Accreditation Rating",
    ]}

    for normalised_label, description in pairs.items():
        for label_key, column_name in LABEL_MAP.items():
            if label_key in normalised_label:
                mapped[column_name] = description
                break

    # Parse structured address components
    full_address = mapped.get("Full Address", "")
    address_parts = parse_address(full_address)

    # Normalise area field
    mapped["Area of Nursery (ha)"] = _normalise_area(mapped.get("Area of Nursery (ha)", ""))

    # Accreditation (may already be mapped; check again via dedicated extractor)
    if not mapped["Accreditation Agency"] or not mapped["Accreditation Rating"]:
        agency, rating = _extract_accreditation(card, pairs)
        if not mapped["Accreditation Agency"]:
            mapped["Accreditation Agency"] = agency
        if not mapped["Accreditation Rating"]:
            mapped["Accreditation Rating"] = rating

    # Dedicated extractors
    nursery_id, crop_id = _extract_stock_ids(card)

    return {
        "Nursery Name":           _extract_nursery_name(card),
        "Crop Category":          mapped["Crop Category"],
        "Area of Nursery (ha)":   mapped["Area of Nursery (ha)"],
        "Contact Person Name":    mapped["Contact Person Name"],
        "Contact Person Email":   mapped["Contact Person Email"],
        "Contact Person Mobile":  mapped["Contact Person Mobile"],
        "Full Address":           full_address,
        "Village":                address_parts["Village"],
        "Taluka":                 address_parts["Taluka"],
        "District":               address_parts["District"],
        "Pincode":                address_parts["Pincode"],
        "Image Filename":         _extract_image_filename(card),
        "Accreditation Agency":   mapped["Accreditation Agency"],
        "Accreditation Rating":   mapped["Accreditation Rating"],
        "Profile ID":             _extract_profile_id(card),
        "Nursery ID":             nursery_id,
        "Crop ID":                crop_id,
    }
