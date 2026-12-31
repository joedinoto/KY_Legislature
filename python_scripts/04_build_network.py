import json
import re
from itertools import combinations
from pathlib import Path
import pandas as pd

SCRIPTS_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPTS_DIR.parent
ASSETS_DIR = SCRIPTS_DIR / "web_assets"

CSV_FILE = PROJECT_DIR / "output_csv" / "ky_legislators.csv"
DOCS_DIR = PROJECT_DIR / "docs"
MAPS_DIR = PROJECT_DIR / "maps"

GROUP_COLS = [
    "Standing_Committees",
    "Caucuses",
    "Interim_Committees",
    "Statutory_Special_Committees",
]

def parse_group_and_role(raw_item):
    text = raw_item.strip()
    match = re.search(
        r"\(([^)]*(?:Member|Chair|Vice|Ex-Officio)[^)]*)\)\s*$",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        return text[: match.start()].strip(), match.group(1).strip()
    return text, "Member"

def build_group_network_payload(df):
    groups = {}
    member_to_groups = {}

    for _, row in df.iterrows():
        chamber = str(row["Chamber"]).strip()
        district = int(row["District"])
        name = str(row["Name"]).strip()
        party = str(row.get("Party", "")).strip()
        m_id = f"M_{chamber}_{district}"
        member_to_groups[m_id] = set()

        for col in GROUP_COLS:
            val = row.get(col)
            if pd.isna(val) or not str(val).strip():
                continue
            for part in str(val).split("|"):
                if not part.strip():
                    continue
                g_name, role = parse_group_and_role(part)
                g_id = f"G_{col}_{g_name}"
                member_to_groups[m_id].add(g_id)

                if g_id not in groups:
                    groups[g_id] = {
                        "id": g_id,
                        "name": g_name,
                        "group_type": col,
                        "members": [],
                    }
                groups[g_id]["members"].append({
                    "id": m_id,
                    "name": name,
                    "chamber": chamber,
                    "district": district,
                    "party": party,
                    "role": role,
                })

    # Count shared members between every pair of groups
    pair_shared = {}
    member_lookup = {}
    for g in groups.values():
        for m in g["members"]:
            member_lookup[m["id"]] = f"{m['name']} ({m['chamber'][0]}-{m['district']})"

    for m_id, g_set in member_to_groups.items():
        for g1, g2 in combinations(sorted(g_set), 2):
            key = (g1, g2)
            if key not in pair_shared:
                pair_shared[key] = []
            pair_shared[key].append(member_lookup[m_id])

    edges = []
    for (g1, g2), shared_list in pair_shared.items():
        edges.append({
            "from": g1,
            "to": g2,
            "weight": len(shared_list),
            "shared_members": sorted(shared_list),
        })

    # Finalize counts per group
    group_list = []
    for g in groups.values():
        h_count = sum(1 for m in g["members"] if m["chamber"] == "House")
        s_count = sum(1 for m in g["members"] if m["chamber"] == "Senate")
        g["house_count"] = h_count
        g["senate_count"] = s_count
        g["total_count"] = h_count + s_count
        group_list.append(g)

    return {"groups": group_list, "edges": edges}

def main():
    df = pd.read_csv(CSV_FILE)
    df["District"] = pd.to_numeric(df["District"], errors="coerce")
    payload = build_group_network_payload(df)

    css_text = (ASSETS_DIR / "network_styles.css").read_text(encoding="utf-8")
    ui_html = (ASSETS_DIR / "network_ui.html").read_text(encoding="utf-8")
    js_text = (ASSETS_DIR / "network_logic.js").read_text(encoding="utf-8")

    js_text = js_text.replace("__GRAPH_DATA_JSON__", json.dumps(payload))
    vis_cdn = "https://" + "unpkg" + ".com/vis-network/standalone/umd/vis-network.min.js"

    full_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>KY General Assembly — Committee &amp; Caucus Overlap Network</title>
    <script src="{vis_cdn}"></script>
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
    (DOCS_DIR / "network.html").write_text(full_html, encoding="utf-8")
    (MAPS_DIR / "ky_legislature_network.html").write_text(full_html, encoding="utf-8")
    print("Saved committee-only network explorer to docs/network.html!")

if __name__ == "__main__":
    main()
