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
SIF_OUT = PROJECT_DIR / "output_csv" / "ky_committees.sif"

GROUP_COLS = [
    ("Standing_Committees", "Standing Committee"),
    ("Caucuses", "Caucus"),
    ("Interim_Committees", "Interim Committee"),
    ("Statutory_Special_Committees", "Statutory / Special"),
]

CURRENT_YEAR = 2026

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

def calc_total_years(service_str):
    if pd.isna(service_str) or not str(service_str).strip():
        return 1
    years = set()
    for m in re.finditer(r"(\d{4})\s*-\s*(\d{2,4}|Present)", str(service_str), flags=re.IGNORECASE):
        start = int(m.group(1))
        end_tok = m.group(2).strip()
        if end_tok.lower() == "present":
            end = CURRENT_YEAR
        else:
            num = int(end_tok)
            end = (1900 + num if num >= 80 else 2000 + num) if num < 100 else num
        years.update(range(start, max(start, end) + 1))
    return max(1, len(years))



def normalize_group_name(raw_item):
    cleaned = re.sub(
        r"\s*\([^)]*(?:Member|Chair|Vice|Ex-Officio)[^)]*\)\s*$",
        "",
        raw_item,
        flags=re.IGNORECASE,
    )
    return cleaned.strip()

def count_chaired_groups(row):
    """Counts how many committees/caucuses this legislator chairs or co-chairs."""
    count = 0
    for col, _ in GROUP_COLS:
        val = row.get(col)
        if pd.isna(val) or not str(val).strip():
            continue
        for part in str(val).split("|"):
            match = re.search(r"\(([^)]*)\)\s*$", part.strip())
            if match:
                role_str = match.group(1).strip()
                if re.search(r"\b(?:Co-)?Chair\b", role_str, flags=re.IGNORECASE) and not re.search(r"Vice", role_str, flags=re.IGNORECASE):
                    count += 1
    return count

def build_biofabric_data(df):
    groups = dict()

    for _, row in df.iterrows():
        chamber = str(row["Chamber"]).strip()
        district = int(row["District"])
        leader_title = CHAMBER_LEADERS_BY_DISTRICT.get((chamber, district), "")
        total_years = calc_total_years(row.get("Service"))
        chaired_count = count_chaired_groups(row)

        leg_info = {
            "name": str(row["Name"]).strip(),
            "chamber": chamber,
            "district": district,
            "party": str(row.get("Party", "")).strip(),
            "leader_title": leader_title,
            "total_years": total_years,
            "chaired_count": chaired_count,
        }
        leg_id = f"{chamber}-{district}"

        for col, gtype in GROUP_COLS:
            val = row.get(col)
            if pd.isna(val) or not str(val).strip():
                continue
            for part in str(val).split("|"):
                gname = normalize_group_name(part.strip())
                if not gname:
                    continue
                key = f"{gtype}::{gname}"
                if key not in groups:
                    groups[key] = {
                        "id": key,
                        "name": gname,
                        "type": gtype,
                        "members": dict(),
                    }
                groups[key]["members"][leg_id] = leg_info

    edges = list()
    keys = list(groups.keys())
    for k1, k2 in combinations(keys, 2):
        shared_ids = set(groups[k1]["members"].keys()) & set(groups[k2]["members"].keys())
        if shared_ids:
            shared_people = sorted(
                [groups[k1]["members"][lid] for lid in shared_ids],
                key=lambda x: (x["chamber"], x["district"]),
            )
            edges.append({
                "source": k1,
                "target": k2,
                "weight": len(shared_ids),
                "shared": shared_people,
            })

    degree = {k: 0 for k in keys}
    adj = {k: list() for k in keys}
    for e in edges:
        degree[e["source"]] += 1
        degree[e["target"]] += 1
        adj[e["source"]].append((e["target"], e["weight"]))
        adj[e["target"]].append((e["source"], e["weight"]))

    ordered_keys = list()
    visited = set()
    for start_k in sorted(keys, key=lambda k: (-degree[k], groups[k]["name"])):
        if start_k in visited:
            continue
        queue = [start_k]
        visited.add(start_k)
        while queue:
            curr = queue.pop(0)
            ordered_keys.append(curr)
            neighbors = sorted(
                adj[curr],
                key=lambda x: (-x[1], -degree[x[0]], groups[x[0]]["name"]),
            )
            for nxt, _ in neighbors:
                if nxt not in visited:
                    visited.add(nxt)
                    queue.append(nxt)

    nodes_out = list()
    for idx, k in enumerate(ordered_keys):
        g = groups[k]
        mem_list = sorted(
            g["members"].values(),
            key=lambda x: (x["chamber"], x["district"]),
        )
        m_count = len(mem_list)
        leaders = [m for m in mem_list if m["leader_title"]]
        chairs = [m for m in mem_list if m["chaired_count"] > 0]
        avg_yrs = round(sum(m["total_years"] for m in mem_list) / m_count, 1) if m_count else 0.0

        nodes_out.append({
            "id": k,
            "row": idx,
            "name": g["name"],
            "type": g["type"],
            "member_count": m_count,
            "degree": degree[k],
            "leader_count": len(leaders),
            "leader_pct": round((len(leaders) / m_count) * 100, 1) if m_count else 0.0,
            "chair_members_count": len(chairs),
            "avg_years": avg_yrs,
            "members": mem_list,
        })

    return {"nodes": nodes_out, "edges": edges}


def main():
    df = pd.read_csv(CSV_FILE)
    data = build_biofabric_data(df)

    # Export .sif file for the desktop BioFabric viewer
    sif_lines = list()
    node_lookup = {n["id"]: f"{n['name']} ({n['type']})" for n in data["nodes"]}
    for e in data["edges"]:
        if e["weight"] >= 3:
            sif_lines.append(
                f"{node_lookup[e['source']]}\tshared_{e['weight']}\t{node_lookup[e['target']]}"
            )
    SIF_OUT.write_text("\n".join(sif_lines), encoding="utf-8")

    css_text = (ASSETS_DIR / "network_styles.css").read_text(encoding="utf-8")
    ui_html = (ASSETS_DIR / "network_ui.html").read_text(encoding="utf-8")
    js_text = (ASSETS_DIR / "network_logic.js").read_text(encoding="utf-8")
    js_text = js_text.replace("__BF_DATA_JSON__", json.dumps(data))

    full_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>KY General Assembly — BioFabric Committee &amp; Caucus Network</title>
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
    print(f"BioFabric network built:\n  - {DOCS_DIR / 'network.html'}\n  - {SIF_OUT}")

if __name__ == "__main__":
    main()
