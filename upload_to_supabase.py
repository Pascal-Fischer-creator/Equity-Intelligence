#!/usr/bin/env python3
"""
upload_to_supabase.py — Push CSV snapshots to Supabase.

Usage:
    python3 upload_to_supabase.py                          # uploads newest CSV
    python3 upload_to_supabase.py path/to/specific.csv     # uploads a specific file
    python3 upload_to_supabase.py --all                    # uploads ALL CSVs in archive

Requires a .env file in the same folder with:
    SUPABASE_URL=https://qraxraoyxhxalhebtyna.supabase.co
    SUPABASE_SECRET_KEY=sb_secret_...
"""

import csv
import os
import re
import sys
from datetime import datetime
from statistics import median as calc_median

from dotenv import load_dotenv
from supabase import create_client

# ============================================================
# CONFIG — keys are read from the .env file (never hardcoded)
# ============================================================
load_dotenv()

SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_SECRET_KEY")
ARCHIVE_DIR  = "/Users/pascalfischer/Documents/Pascal Daten/Asset Management/PyCharm_Projects/Archive_Data"

if not SUPABASE_URL or not SUPABASE_KEY:
    print("ERROR: SUPABASE_URL and SUPABASE_SECRET_KEY must be set in a .env file.")
    sys.exit(1)


def parse_date(filename):
    """Parse DDMMYY from filename like 'analyse_ergebnisse_280326.csv'."""
    m = re.search(r"analyse_ergebnisse_(\d{2})(\d{2})(\d{2})", filename)
    if not m:
        return datetime.now().strftime("%Y-%m-%d")
    dd, mm, yy = m.groups()
    try:
        return f"20{yy}-{mm}-{dd}"
    except Exception:
        return datetime.now().strftime("%Y-%m-%d")


def read_csv(path):
    """Read CSV, handle BOM and encoding."""
    with open(path, "rb") as f:
        raw = f.read()
    for enc in ["utf-8-sig", "windows-1252", "latin-1"]:
        try:
            text = raw.decode(enc)
            break
        except (UnicodeDecodeError, ValueError):
            continue
    else:
        text = raw.decode("utf-8", errors="replace")

    lines = [line.replace("\r", "") for line in text.splitlines() if line.strip()]
    reader = csv.DictReader(lines)
    return list(reader), reader.fieldnames


def safe_float(val):
    if val is None or str(val).strip() == "":
        return None
    try:
        f = float(val)
        if f != f or f == float('inf') or f == float('-inf'):
            return None
        return f
    except (ValueError, OverflowError):
        return None


def pick(row, *keys):
    """Fuzzy column lookup — strips non-ASCII so Ø / garbled chars still match."""
    for k in keys:
        if k in row:
            return row[k]
    # normalize: strip non-ASCII
    norm = lambda s: re.sub(r"[^\x20-\x7e]", "", s).strip().lower()
    targets = [norm(k) for k in keys]
    for col in row:
        cn = norm(col)
        for t in targets:
            if cn == t:
                return row[col]
    return None


CURRENCY_MAP = {
    "United States": "USD", "Canada": "CAD", "United Kingdom": "GBP",
    "Germany": "EUR", "France": "EUR", "Netherlands": "EUR", "Spain": "EUR",
    "Italy": "EUR", "Belgium": "EUR", "Finland": "EUR", "Ireland": "EUR",
    "Austria": "EUR", "Portugal": "EUR", "Greece": "EUR", "Luxembourg": "EUR",
    "Switzerland": "CHF", "Denmark": "DKK", "Sweden": "SEK", "Norway": "NOK",
    "Japan": "JPY", "China": "CNY", "Hong Kong": "HKD", "Singapore": "SGD",
    "Taiwan": "TWD", "South Korea": "KRW",
    "Australia": "AUD", "New Zealand": "NZD",
    "India": "INR", "Indonesia": "IDR", "Thailand": "THB", "Malaysia": "MYR",
    "Philippines": "PHP", "Vietnam": "VND",
    "Israel": "ILS", "Saudi Arabia": "SAR", "United Arab Emirates": "AED",
    "Turkey": "TRY",
    "Brazil": "BRL", "Mexico": "MXN", "Argentina": "ARS", "Chile": "CLP",
    "Colombia": "COP", "Peru": "PEN",
    "South Africa": "ZAR", "Egypt": "EGP",
    "Poland": "PLN", "Czech Republic": "CZK", "Hungary": "HUF",
    "Russia": "RUB",
}


def upload_file(path, supabase):
    """Upload a single CSV file to Supabase."""
    filename = os.path.basename(path)
    date = parse_date(filename)
    snapshot_id = f"snap_{date.replace('-', '')}_{filename}"

    # Check if already uploaded
    existing = supabase.table("snapshots").select("id").eq("id", snapshot_id).execute()
    if existing.data:
        print(f"  ⏭  Already uploaded: {filename} ({date})")
        return False

    rows, headers = read_csv(path)
    if not rows:
        print(f"  ⚠  Empty CSV: {filename}")
        return False

    # Build stock data
    stocks = []
    pes, rets, ops, roics, ums = [], [], [], [], []
    for r in rows:
        country = pick(r, "Country") or "Unknown"
        pe = safe_float(pick(r, "Frwd PE"))
        ret = safe_float(pick(r, "Ø Rendite (3J) %", "Rendite (3J) %"))
        op = safe_float(pick(r, "Operating Margin vs. Pretax Income %"))
        roic = safe_float(pick(r, "Return Invested Capital vs. Pretax Income"))
        um = safe_float(pick(r, "Ø Umsatzwachstum (3J) %", "Umsatzwachstum (3J) %"))

        if pe is not None:   pes.append(pe)
        if ret is not None:  rets.append(ret)
        if op is not None:   ops.append(op)
        if roic is not None: roics.append(roic)
        if um is not None:   ums.append(um)

        stocks.append({
            "snapshot_id": snapshot_id,
            "ticker": pick(r, "Ticker") or "?",
            "name": pick(r, "Name"),
            "country": country,
            "currency": CURRENCY_MAP.get(country, "OTHER"),
            "sector": pick(r, "Industry-Sector", "Industry_Sector") or "Unknown",
            "frwd_pe": pe,
            "peg_ratio": safe_float(pick(r, "PEG Ratio")),
            "high_52": safe_float(pick(r, "52 week high")),
            "low_52": safe_float(pick(r, "52 week low")),
            "ma_200": safe_float(pick(r, "200 Day Moving avg")),
            "price": safe_float(pick(r, "Current Price")),
            "rendite_3j": ret,
            "umsatz_3j": um,
            "pretax_3j": safe_float(pick(r, "Ø Pretax Income Wachstum (3J) %", "Pretax Income Wachstum (3J) %")),
            "op_margin": op,
            "net_debt_fcf": safe_float(pick(r, "NetDebt/FCF (FY last reported / (in yrs)", "NetDebt/FCF")),
            "roic": roic,
            "ev_pretax": safe_float(pick(r, "Enterprise Value vs. Pretax Income")),
            "eps": safe_float(pick(r, "EPS (TTM)")),
            "div_yield": safe_float(pick(r, "Forward trailing Dividend Yield [%]")),
        })

    # Insert snapshot metadata
    med = lambda xs: round(calc_median(xs), 2) if xs else None
    supabase.table("snapshots").insert({
        "id": snapshot_id,
        "name": filename,
        "date": date,
        "stock_count": len(stocks),
        "median_pe": med(pes),
        "median_ret": med(rets),
        "median_op": med(ops),
        "median_roic": med(roics),
        "median_umsatz": med(ums),
    }).execute()

    # Insert stocks in batches of 500
    for i in range(0, len(stocks), 500):
        batch = stocks[i:i+500]
        supabase.table("stock_data").insert(batch).execute()

    print(f"  ✓  Uploaded: {filename} ({date}) — {len(stocks)} stocks")
    return True


def main():
    supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

    if len(sys.argv) > 1 and sys.argv[1] == "--all":
        # Upload all CSVs in archive
        files = sorted(
            [f for f in os.listdir(ARCHIVE_DIR) if f.lower().endswith(".csv")],
            key=lambda f: parse_date(f)
        )
        print(f"Found {len(files)} CSV files in archive")
        imported, skipped = 0, 0
        for f in files:
            if upload_file(os.path.join(ARCHIVE_DIR, f), supabase):
                imported += 1
            else:
                skipped += 1
        print(f"\nDone: {imported} imported, {skipped} skipped")

    elif len(sys.argv) > 1:
        # Upload specific file
        upload_file(sys.argv[1], supabase)

    else:
        # Upload newest CSV
        files = [f for f in os.listdir(ARCHIVE_DIR) if f.lower().endswith(".csv")]
        if not files:
            print("No CSV files found in archive")
            return
        newest = max(files, key=lambda f: parse_date(f))
        print(f"Uploading newest: {newest}")
        upload_file(os.path.join(ARCHIVE_DIR, newest), supabase)


if __name__ == "__main__":
    main()