# Nursery Scraper

A production-quality Python tool for extracting nursery information from offline HTML pages
downloaded from the **National Nursery Portal (Government of India)**.

---

## Features

- Parses multiple HTML pages, each containing multiple nursery cards
- Incrementally maintains a single master CSV — **never overwrites** existing data
- Robust duplicate detection based on Nursery Name + Full Address
- Intelligent address parsing to extract Village, Taluka, District, and Pincode
- Full structured logging to file and stdout
- Handles malformed HTML, missing fields, and UTF-8 gracefully

---

## Folder Structure

```
nursery_scraper/
│
├── html_files/          ← Place your downloaded HTML pages here
│
├── output/
│   └── nashik_nurseries.csv   ← Master CSV (auto-created/updated)
│
├── logs/
│   └── scraper.log            ← Detailed run log
│
├── config.py            ← All configurable paths and constants
├── parser.py            ← HTML parsing logic (BeautifulSoup)
├── scraper.py           ← Main orchestration script
├── utils.py             ← Reusable helper functions
├── requirements.txt
├── README.md
└── .gitignore
```

---

## Installation

### 1. Clone or download this project

```bash
git clone <repo-url>
cd nursery_scraper
```

### 2. Create a virtual environment (recommended)

```bash
python3.11 -m venv venv
source venv/bin/activate        # Linux / macOS
venv\Scripts\activate.bat       # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

Dependencies:
- `beautifulsoup4` — HTML parsing
- `lxml` — Fast HTML/XML parser backend for BeautifulSoup
- `pandas` — CSV reading, merging, and writing

---

## How to Add HTML Files

1. Download the nursery listing pages from the National Nursery Portal.
2. Save them with any `.html` extension inside the `html_files/` folder.
3. You can add one file at a time or several files together — the scraper handles both.

```
html_files/
├── page_1.html
├── page_2.html
└── page_3.html
```

---

## How to Run

```bash
python scraper.py
```

That's it. The scraper will:

1. Find all `.html` files in `html_files/`
2. Parse every nursery card from each file
3. Load the existing CSV (if present)
4. Append only **new** records
5. Sort the full list alphabetically by Nursery Name
6. Save the updated CSV to `output/nashik_nurseries.csv`
7. Print a summary table and write detailed logs to `logs/scraper.log`

---

## How Duplicate Detection Works

Two nursery records are considered duplicates if **both** of the following match
(case-insensitive, whitespace-normalised):

| Field | Rule |
|---|---|
| **Nursery Name** | Must match exactly |
| **Full Address** | Must match exactly |

If a record from a new HTML file already exists in the CSV under those criteria,
it is silently skipped and counted in the "Duplicate records skipped" summary.
Duplicates within the same batch (same run) are also detected and skipped.

---

## CSV Columns

| Column | Description |
|---|---|
| Nursery Name | Name of the nursery |
| Crop Category | e.g. Fruits, Vegetables, Flowers |
| Area of Nursery (ha) | Numeric value in hectares |
| Contact Person Name | Name of the contact |
| Contact Person Email | Email address |
| Contact Person Mobile | Mobile number |
| Full Address | Complete address as on the portal |
| Village | Parsed from Full Address |
| Taluka | Parsed from Full Address |
| District | Parsed from Full Address |
| Pincode | 6-digit PIN code |
| Image Filename | Filename only (not the full URL) |
| Accreditation Agency | Name of accrediting body (if any) |
| Accreditation Rating | Rating/grade (if any) |
| Profile ID | Alphanumeric ID from the View Profile link |
| Nursery ID | First parameter of `openSNurseryStock()` |
| Crop ID | Second parameter of `openSNurseryStock()` |

---

## Incremental Processing Workflow

```
Run 1  →  Add page_1.html  →  CSV has  N1 rows
Run 2  →  Add page_2.html  →  CSV has  N1 + N2 rows  (no duplicates)
Run 3  →  Add page_3.html  →  CSV has  N1 + N2 + N3 rows
...
Run 11 →  Add page_11.html →  CSV has  all unique nurseries
```

If you accidentally run the scraper twice with the same HTML file, no duplicates
will be inserted.

---

## Configuration

All paths are in `config.py`:

```python
INPUT_FOLDER  = BASE_DIR / "html_files"
OUTPUT_FOLDER = BASE_DIR / "output"
LOG_FOLDER    = BASE_DIR / "logs"
CSV_NAME      = "nashik_nurseries.csv"
```

Change these if you want to use different directories or a different output filename.

---

## Logging

Every run appends to `logs/scraper.log`.  The log includes:

- Timestamp of each run
- Each HTML file being processed
- Number of cards found per file
- Number of new records added
- Number of duplicates skipped
- Any errors or exceptions (with full tracebacks)
- Final confirmation that the CSV was saved

---

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| "No HTML files found" | Files not in `html_files/` | Check the folder path and file extension |
| Zero cards parsed | Different HTML structure | Open the HTML and check class names; update selectors in `parser.py` |
| CSV not updating | All records are duplicates | Expected behaviour — check the log for "Duplicate skipped" messages |
| Encoding errors | Non-UTF-8 file | The scraper uses `errors="replace"` so it will still process the file |
