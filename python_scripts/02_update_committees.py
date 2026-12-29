#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Dec 29 15:14:24 2026

@author: linuxlaptop
"""

import random
import time
import urllib.parse
from pathlib import Path
import requests
from bs4 import BeautifulSoup
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
CSV_FILE = PROJECT_DIR / "output_csv" / "ky_legislators.csv"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

TARGET_COLS = [
    "Standing_Committees",
    "Interim_Committees",
    "Statutory_Special_Committees",
    "Caucuses",
]

def clean_text(val):
    """Removes tabs, newlines, non-breaking spaces, and multiple spaces."""
    if pd.isna(val):
        return ""
    return " ".join(str(val).split())

def fetch_committees_and_caucuses(url):
    groups = {col: [] for col in TARGET_COLS}
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
    except Exception as e:
        print(f"  Error fetching {url}: {e}")
        return {col: "" for col in TARGET_COLS}

    for a in soup.select('a[href*="Committee-Details.aspx"]'):
        clean_name = clean_text(a.get_text())
        parsed = urllib.parse.urlparse(a["href"])
        ctype = urllib.parse.parse_qs(parsed.query).get("CommitteeType", [""])[0]

        if "Standing Committee" in ctype:
            groups["Standing_Committees"].append(clean_name)
        elif "Interim" in ctype:
            groups["Interim_Committees"].append(clean_name)
        elif "Statutory" in ctype or "Special" in ctype:
            groups["Statutory_Special_Committees"].append(clean_name)
        elif "Caucus" in ctype:
            groups["Caucuses"].append(clean_name)

    return {col: " | ".join(items) for col, items in groups.items()}

def main():
    df = pd.read_csv(CSV_FILE)

    # Clean whitespace across all existing text columns so LibreOffice displays cleanly
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].apply(clean_text)

    # Ensure target columns exist as string dtype
    for col in TARGET_COLS:
        if col not in df.columns:
            df[col] = ""
        df[col] = df[col].fillna("").astype(str)

    total = len(df)
    for idx, row in df.iterrows():
        # Resume check: skip if Interim_Committees or Caucuses is already populated
        # (Remove this if-block if you want to force-refresh all 138 rows)
        if row["Interim_Committees"] or row["Caucuses"]:
            print(f"[{idx + 1}/{total}] Skipping {row['Name']} (already updated)")
            continue

        print(f"[{idx + 1}/{total}] Updating {row['Chamber']} District {row['District']} - {row['Name']}...")
        updated = fetch_committees_and_caucuses(row["Profile_URL"])

        for col, val in updated.items():
            df.at[idx, col] = val

        # Save after every row so progress is never lost
        df.to_csv(CSV_FILE, index=False)

        # Polite jitter: 2.5s ± 1.5s
        time.sleep(random.uniform(1.0, 4.0))

    print(f"\nAll done! Updated {CSV_FILE}")

if __name__ == "__main__":
    main()
