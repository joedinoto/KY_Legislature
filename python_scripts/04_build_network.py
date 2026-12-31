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

def normalize_group_name(raw_item):
    cleaned = re.sub(
        r"\s*\([^)]*(?:Member|Chair|Vice|Ex-Officio)[^)]*\)\s*$",
        "",
        raw_item,
        flags=re.IGNORECASE,
    )
    return cleaned.strip()

def build_biofabric_data(df):
    groups = dict()

    for _, row in df.iterrows():
        leg_info = {
            "name": str(row["Name"]).strip(),
            "chamber": str(row["Chamber"]).strip(),
            "district": int(row["District"]),
            "party": str(row.get("Party", "")).strip(),
        }
        leg_id = f"{leg_info['chamber']}-{leg_info['district']}"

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
        nodes_out.append({
            "id": k,
            "row": idx,
            "name": g["name"],
            "type": g["type"],
            "member_count": len(g["members"]),
            "degree": degree[k],
            "members": sorted(
                g["members"].values(),
                key=lambda x: (x["chamber"], x["district"]),
            ),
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
