import json
import re
from pathlib import Path
import pandas as pd

SCRIPTS_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPTS_DIR.parent
ASSETS_DIR = SCRIPTS_DIR / "web_assets"

CSV_FILE = PROJECT_DIR / "output_csv" / "ky_legislators.csv"
DOCS_DIR = PROJECT_DIR / "docs"
MAPS_DIR = PROJECT_DIR / "maps"

CURRENT_YEAR = 2026

GROUP_COLS = [
    ("Standing_Committees", "Standing Committees"),
    ("Caucuses", "Caucuses"),
    ("Interim_Committees", "Interim Committees"),
    ("Statutory_Special_Committees", "Statutory / Special"),
]

CHAMBER_LEADERS_BY_DISTRICT = {
    ("Senate", 25): "Senate President",
    ("Senate", 9): "President Pro Tempore",
    ("Senate", 16): "Majority Floor Leader",
    ("Senate", 4): "Majority Caucus Chair",
    ("Senate", 32): "Majority Whip",
    ("Senate", 33): "Minority Floor Leader",
    ("Senate", 13): "Minority Caucus Chair",
    ("Senate", 19): "Minority Whip",
    ("House", 59): "Speaker of the House",
    ("House", 80): "Speaker Pro Tempore",
    ("House", 1): "Majority Floor Leader",
    ("House", 7): "Majority Caucus Chair",
    ("House", 33): "Majority Whip",
    ("House", 43): "Minority Floor Leader",
    ("House", 75): "Minority Caucus Chair",
    ("House", 42): "Minority Whip",
}

def get_chamber_leadership(row, chamber, name):
    """Returns official House/Senate leadership title by (chamber, district)."""
    dist = int(row["District"])
    return CHAMBER_LEADERS_BY_DISTRICT.get((chamber, dist), "")

def expand_end_year(end_str, start_year):
    """Converts 'Present' -> 2026 and 2-digit years ('92', '09', '22') -> full 4-digit years."""
    token = end_str.strip()
    if token.lower() == "present":
        return CURRENT_YEAR, True
    num = int(token)
    if num < 100:
        century = 1900 if num >= 80 else 2000
        return century + num, False
    return num, False

def extract_clean_items(val):
    """Strips '(Chair)' / '(Member)' role suffixes so committee filters match cleanly."""
    if pd.isna(val) or not str(val).strip():
        return list()
    items = list()
    for part in str(val).split("|"):
        cleaned = re.sub(
            r"\s*\([^)]*(?:Member|Chair|Vice|Ex-Officio)[^)]*\)\s*$",
            "",
            part.strip(),
            flags=re.IGNORECASE,
        ).strip()
        if cleaned and cleaned not in items:
            items.append(cleaned)
    return items

def parse_service_segments(service_str, fallback_chamber):
    """Parses strings like 'House 1991 - 92, Senate 1993 - 98, Senate 2023 - Present'."""
    if pd.isna(service_str) or not str(service_str).strip():
        return list()

    segments = list()
    pattern = re.compile(
        r"(House|Senate)\s+(\d{4})\s*-\s*(\d{2,4}|Present)",
        flags=re.IGNORECASE,
    )
    for match in pattern.finditer(str(service_str)):
        seg_chamber = match.group(1).capitalize()
        start_yr = int(match.group(2))
        end_yr, is_present = expand_end_year(match.group(3), start_yr)
        if end_yr < start_yr:
            end_yr = start_yr
        segments.append({
            "chamber": seg_chamber,
            "start": start_yr,
            "end": end_yr,
            "is_present": is_present,
        })

    if not segments:
        segments.append({
            "chamber": fallback_chamber,
            "start": CURRENT_YEAR,
            "end": CURRENT_YEAR,
            "is_present": True,
        })

    return segments

def extract_chair_groups(row):
    """Returns {col: [group_name, ...]} where member is Chair or Co-Chair (excluding Vice Chair)."""
    chair_map = dict()
    for col, _ in GROUP_COLS:
        chaired = list()
        val = row.get(col)
        if pd.notna(val) and str(val).strip():
            for part in str(val).split("|"):
                text = part.strip()
                match = re.search(r"\(([^)]*)\)\s*$", text)
                if match:
                    role_str = match.group(1).strip()
                    if re.search(r"\b(?:Co-)?Chair\b", role_str, flags=re.IGNORECASE) and not re.search(r"Vice", role_str, flags=re.IGNORECASE):
                        group_name = text[: match.start()].strip()
                        if group_name and group_name not in chaired:
                            chaired.append(group_name)
        chair_map[col] = chaired
    return chair_map

def build_tenure_payload(df):
    members = list()
    global_min_year = CURRENT_YEAR

    for _, row in df.iterrows():
        chamber = str(row["Chamber"]).strip()
        district = int(row["District"])
        name = str(row["Name"]).strip()
        party = str(row.get("Party", "")).strip()
        service_raw = str(row.get("Service", "")).strip() if pd.notna(row.get("Service")) else ""

        segments = parse_service_segments(service_raw, chamber)
        all_years = set()
        current_chamber_years = set()
        chambers_served = set()

        for seg in segments:
            chambers_served.add(seg["chamber"])
            yr_range = range(seg["start"], seg["end"] + 1)
            all_years.update(yr_range)
            if seg["chamber"] == chamber:
                current_chamber_years.update(yr_range)
            if seg["start"] < global_min_year:
                global_min_year = seg["start"]

        earliest_year = min(seg["start"] for seg in segments)
        last_name = name.split()[-1] if name else ""

        member_groups = dict()
        for col, _ in GROUP_COLS:
            member_groups[col] = extract_clean_items(row.get(col))

        chamber_leadership = get_chamber_leadership(row, chamber, name)
        chair_groups = extract_chair_groups(row)

        members.append({
            "name": name,
            "last_name": last_name,
            "chamber": chamber,
            "district": district,
            "party": party,
            "counties": str(row.get("Counties", "")) if pd.notna(row.get("Counties")) else "",
            "profile_url": str(row.get("Profile_URL", "")) if pd.notna(row.get("Profile_URL")) else "",
            "service_raw": service_raw,
            "segments": segments,
            "earliest_year": earliest_year,
            "total_years": len(all_years),
            "current_chamber_years": len(current_chamber_years),
            "switched_chamber": len(chambers_served) > 1,
            "groups": member_groups,
            "chamber_leadership": chamber_leadership,
            "chair_groups": chair_groups,
            "has_leadership": bool(chamber_leadership),
        })

    group_options = dict()
    for col, _ in GROUP_COLS:
        uniq = set()
        for m in members:
            uniq.update(m["groups"][col])
        group_options[col] = sorted(uniq)

    return {
        "min_year": global_min_year,
        "max_year": CURRENT_YEAR,
        "members": members,
        "group_options": group_options,
    }

def main():
    df = pd.read_csv(CSV_FILE)
    df["District"] = pd.to_numeric(df["District"], errors="coerce")
    payload = build_tenure_payload(df)

    css_text = (ASSETS_DIR / "tenure_styles.css").read_text(encoding="utf-8")
    ui_html = (ASSETS_DIR / "tenure_ui.html").read_text(encoding="utf-8")
    js_text = (ASSETS_DIR / "tenure_logic.js").read_text(encoding="utf-8")

    js_text = js_text.replace("__TENURE_DATA_JSON__", json.dumps(payload))

    full_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>KY General Assembly — Legislative Service &amp; Tenure Gantt Chart</title>
    <style>{css_text}</style>
</head>
<body>
{ui_html}
<script>{js_text}</script>
</body>
</html>
"""

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    MAPS_DIR.mkdir(parents=True, exist_ok=True)

    docs_out = DOCS_DIR / "tenure.html"
    maps_out = MAPS_DIR / "ky_legislature_tenure.html"

    docs_out.write_text(full_html, encoding="utf-8")
    maps_out.write_text(full_html, encoding="utf-8")
    print(f"Tenure Gantt chart built successfully:\n  - {docs_out}\n  - {maps_out}")

if __name__ == "__main__":
    main()
