import json
import re
from pathlib import Path
import pandas as pd
import geopandas as gpd
import folium
from branca.element import Element

# 1. Set up project paths
PROJECT_DIR = Path(__file__).resolve().parent.parent
CSV_FILE = PROJECT_DIR / "output_csv" / "ky_legislators.csv"
SHP_DIR = PROJECT_DIR / "shapefiles"
MAPS_DIR = PROJECT_DIR / "maps"
MAPS_DIR.mkdir(parents=True, exist_ok=True)

FILTER_COLS = [
    ("Standing_Committees", "Standing Committees"),
    ("Interim_Committees", "Interim Committees"),
    ("Statutory_Special_Committees", "Statutory / Special"),
    ("Caucuses", "Caucuses"),
]

def normalize_item_name(raw_item):
    """Strips role suffixes like '(Member)', '(Chair)', '(Co-Chair)' so filters group cleanly."""
    cleaned = re.sub(r"\s*\([^)]*(?:Member|Chair|Vice|Ex-Officio)[^)]*\)\s*$", "", raw_item, flags=re.IGNORECASE)
    return cleaned.strip()

def extract_clean_items(val):
    """Returns a list of normalized committee/caucus names from a pipe-delimited cell."""
    if pd.isna(val) or not str(val).strip():
        return []
    items = []
    for part in str(val).split("|"):
        norm = normalize_item_name(part.strip())
        if norm and norm not in items:
            items.append(norm)
    return items

def format_pipe_list(val):
    """Converts pipe-delimited CSV strings into clean HTML bullet lists for popups."""
    if pd.isna(val) or not str(val).strip():
        return "<em>None listed</em>"
    items = [item.strip() for item in str(val).split("|") if item.strip()]
    bullets = "".join(f"<li style='margin-bottom:2px;'>{item}</li>" for item in items)
    return f"<ul style='margin:4px 0 4px 16px; padding:0;'>{bullets}</ul>"

def build_popup_html(row):
    """Creates a clean, scrollable HTML info card for a legislator."""
    party = str(row.get("Party", ""))
    header_color = "#b22222" if "Republican" in party else "#1e5aa8" if "Democrat" in party else "#444444"
    photo_url = row.get("Photo_URL", "")
    profile_url = row.get("Profile_URL", "")

    img_html = (
        f'<img src="{photo_url}" style="width:72px; height:auto; border-radius:6px; border:1px solid #ccc; margin-right:12px;">'
        if pd.notna(photo_url) and str(photo_url).strip()
        else ""
    )

    email = row.get("Email", "")
    email_html = f'<a href="mailto:{email}">{email}</a>' if pd.notna(email) and str(email).strip() else "N/A"
    link_html = f'<a href="{profile_url}" target="_blank">Official LRC Profile &rarr;</a>' if pd.notna(profile_url) else ""

    return f"""
    <div style="font-family: Arial, sans-serif; width: 360px; max-height: 420px; overflow-y: auto; font-size: 12.5px; line-height: 1.4;">
        <div style="background:{header_color}; color:white; padding:8px 10px; border-radius:5px 5px 0 0; font-weight:bold; font-size:14px;">
            {row['Chamber']} District {int(row['District'])} &mdash; {party}
        </div>
        <div style="display:flex; align-items:center; padding:10px; background:#f8f9fa; border-bottom:1px solid #ddd;">
            {img_html}
            <div>
                <div style="font-size:15px; font-weight:bold; color:#222;">{row['Name']}</div>
                <div style="color:#555; margin-top:2px;"><strong>Counties:</strong> {row.get('Counties', 'N/A')}</div>
                <div style="color:#555;"><strong>Home City:</strong> {row.get('Home_City', 'N/A')}</div>
                <div style="margin-top:4px;">{link_html}</div>
            </div>
        </div>
        <table style="width:100%; border-collapse:collapse; margin-top:6px;">
            <tr>
                <td style="padding:5px; font-weight:bold; vertical-align:top; width:95px; border-bottom:1px solid #eee;">Contact</td>
                <td style="padding:5px; border-bottom:1px solid #eee;">
                    Email: {email_html}<br>
                    Phone: {row.get('Phone', 'N/A')}<br>
                    Address: {row.get('Mailing_Address', 'N/A')}
                </td>
            </tr>
            <tr>
                <td style="padding:5px; font-weight:bold; vertical-align:top; border-bottom:1px solid #eee;">Service</td>
                <td style="padding:5px; border-bottom:1px solid #eee;">{row.get('Service', 'N/A')}</td>
            </tr>
            <tr>
                <td style="padding:5px; font-weight:bold; vertical-align:top; border-bottom:1px solid #eee;">Standing Committees</td>
                <td style="padding:5px; border-bottom:1px solid #eee;">{format_pipe_list(row.get('Standing_Committees'))}</td>
            </tr>
            <tr>
                <td style="padding:5px; font-weight:bold; vertical-align:top; border-bottom:1px solid #eee;">Interim Committees</td>
                <td style="padding:5px; border-bottom:1px solid #eee;">{format_pipe_list(row.get('Interim_Committees'))}</td>
            </tr>
            <tr>
                <td style="padding:5px; font-weight:bold; vertical-align:top; border-bottom:1px solid #eee;">Statutory / Special</td>
                <td style="padding:5px; border-bottom:1px solid #eee;">{format_pipe_list(row.get('Statutory_Special_Committees'))}</td>
            </tr>
            <tr>
                <td style="padding:5px; font-weight:bold; vertical-align:top;">Caucuses</td>
                <td style="padding:5px;">{format_pipe_list(row.get('Caucuses'))}</td>
            </tr>
        </table>
    </div>
    """

def create_chamber_layer(gdf, chamber_df, layer_name, show_by_default=True):
    """Reprojects GeoDataFrame to WGS84, attaches filter arrays, and builds a Folium layer."""
    gdf = gdf.to_crs(epsg=4326).copy()
    gdf["District_Num"] = pd.to_numeric(gdf["District_Num"], errors="coerce")

    merged = gdf.merge(chamber_df, left_on="District_Num", right_on="District", how="left")
    merged["popup_html"] = merged.apply(build_popup_html, axis=1)
    merged["tooltip_text"] = (
        merged["Chamber"] + " Dist. " + merged["District"].astype(str) + ": " + merged["Name"] + " (" + merged["Party"] + ")"
    )

    # Store clean arrays on each GeoJSON feature so browser JS can filter instantly
    for col, _ in FILTER_COLS:
        merged[f"arr_{col}"] = merged[col].apply(extract_clean_items)

    def style_fn(feature):
        party = feature["properties"].get("Party", "")
        fill = "#d9534f" if "Republican" in str(party) else "#337ab7" if "Democrat" in str(party) else "#888888"
        return {
            "fillColor": fill,
            "color": "#222222",
            "weight": 1.2,
            "fillOpacity": 0.45,
        }

    def highlight_fn(feature):
        return {
            "weight": 3,
            "color": "#000000",
            "fillOpacity": 0.72,
        }

    layer = folium.FeatureGroup(name=layer_name, overlay=False, show=show_by_default)

    keep_cols = [
        "District_Num", "Chamber", "Name", "Party", "Counties", "Home_City",
        "Email", "Phone", "Profile_URL", "tooltip_text", "popup_html",
        "arr_Standing_Committees", "arr_Interim_Committees",
        "arr_Statutory_Special_Committees", "arr_Caucuses", "geometry"
    ]

    folium.GeoJson(
        merged[keep_cols],
        style_function=style_fn,
        tooltip=folium.GeoJsonTooltip(fields=["tooltip_text"], labels=False),
        popup=folium.GeoJsonPopup(fields=["popup_html"], labels=False, max_width=400),
    ).add_to(layer)


    return layer

def build_filter_widget_html(df):
    """Builds a self-contained HTML/CSS/JS multi-select filter panel for the Folium map."""
    options_by_col = {}
    for col, _ in FILTER_COLS:
        unique_set = set()
        for val in df[col].dropna():
            unique_set.update(extract_clean_items(val))
        options_by_col[col] = sorted(unique_set)

    options_json = json.dumps(options_by_col)

    blocks_html = ""
    for col, label in FILTER_COLS:
        blocks_html += f"""
        <div class="ky-filter-group" data-col="{col}">
            <label class="ky-filter-label">{label}</label>
            <div class="ky-selected-pills" id="pills_{col}"></div>
            <input type="text" class="ky-search-input" id="search_{col}" placeholder="Type to search {label.lower()}..." autocomplete="off">
            <div class="ky-dropdown-list" id="list_{col}"></div>
        </div>
        """

    return f"""
    <style>
        #ky-filter-panel {{
            position: fixed;
            top: 12px;
            left: 52px;
            z-index: 1000;
            background: rgba(255, 255, 255, 0.96);
            border: 1px solid #bbb;
            border-radius: 8px;
            box-shadow: 0 3px 12px rgba(0,0,0,0.2);
            width: 315px;
            max-height: 88vh;
            overflow-y: auto;
            font-family: Arial, sans-serif;
            font-size: 12.5px;
            padding: 10px 12px;
        }}
        #ky-filter-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid #ddd;
            padding-bottom: 6px;
            margin-bottom: 8px;
        }}
        #ky-filter-title {{
            font-weight: bold;
            font-size: 14px;
            color: #1f2937;
        }}
        #ky-toggle-btn {{
            background: #e5e7eb;
            border: none;
            border-radius: 4px;
            padding: 3px 8px;
            cursor: pointer;
            font-size: 11px;
            font-weight: bold;
        }}
        .ky-filter-group {{
            margin-bottom: 10px;
            position: relative;
        }}
        .ky-filter-label {{
            display: block;
            font-weight: bold;
            color: #374151;
            margin-bottom: 3px;
        }}
        .ky-search-input {{
            width: 100%;
            box-sizing: border-box;
            padding: 5px 8px;
            border: 1px solid #ccc;
            border-radius: 4px;
            font-size: 12px;
        }}
        .ky-dropdown-list {{
            display: none;
            max-height: 155px;
            overflow-y: auto;
            border: 1px solid #ccc;
            border-top: none;
            background: #fff;
            border-radius: 0 0 4px 4px;
            box-shadow: 0 4px 8px rgba(0,0,0,0.12);
        }}
        .ky-dropdown-item {{
            display: flex;
            align-items: flex-start;
            gap: 6px;
            padding: 5px 8px;
            cursor: pointer;
            border-bottom: 1px solid #f3f4f6;
            font-size: 11.5px;
            line-height: 1.3;
        }}
        .ky-dropdown-item:hover {{
            background: #f0f7ff;
        }}
        .ky-selected-pills {{
            display: flex;
            flex-wrap: wrap;
            gap: 4px;
            margin-bottom: 4px;
        }}
        .ky-pill {{
            background: #dbeafe;
            color: #1e40af;
            border: 1px solid #93c5fd;
            border-radius: 12px;
            padding: 2px 7px;
            font-size: 11px;
            display: inline-flex;
            align-items: center;
            gap: 4px;
        }}
        .ky-pill span {{
            cursor: pointer;
            font-weight: bold;
            color: #1e3a8a;
        }}
        #ky-filter-footer {{
            margin-top: 8px;
            padding-top: 8px;
            border-top: 1px solid #ddd;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 6px;
        }}
        #ky-match-count {{
            font-size: 11.5px;
            color: #374151;
            font-weight: bold;
        }}
        #ky-clear-btn {{
            background: #dc2626;
            color: white;
            border: none;
            border-radius: 4px;
            padding: 5px 9px;
            cursor: pointer;
            font-size: 11.5px;
            font-weight: bold;
        }}
        #ky-clear-btn:hover {{
            background: #b91c1c;
        }}
        .ky-match-mode {{
            font-size: 11px;
            color: #4b5563;
            margin-bottom: 6px;
        }}
        
        /* Make room for the bottom results table under Kentucky */
         .folium-map {{
             height: 68vh !important;
         }}
         #ky-filter-panel {{
             max-height: 64vh !important;
         }}
         #ky-results-drawer {{
             position: fixed;
             bottom: 0;
             left: 0;
             right: 0;
             height: 32vh;
             background: #ffffff;
             border-top: 2px solid #cbd5e1;
             box-shadow: 0 -3px 10px rgba(0,0,0,0.12);
             z-index: 999;
             display: flex;
             flex-direction: column;
             font-family: Arial, sans-serif;
             font-size: 12.5px;
         }}
         #ky-results-header {{
             background: #f1f5f9;
             padding: 6px 14px;
             border-bottom: 1px solid #cbd5e1;
             display: flex;
             justify-content: space-between;
             align-items: center;
             font-weight: bold;
             color: #1e293b;
         }}
         #ky-results-scroll {{
             overflow-y: auto;
             flex: 1;
         }}
         #ky-results-table {{
             width: 100%;
             border-collapse: collapse;
             text-align: left;
         }}
         #ky-results-table th {{
             position: sticky;
             top: 0;
             background: #e2e8f0;
             color: #1e293b;
             padding: 6px 10px;
             font-size: 12px;
             border-bottom: 1px solid #cbd5e1;
             z-index: 2;
         }}
         #ky-results-table td {{
             padding: 6px 10px;
             border-bottom: 1px solid #e5e7eb;
             vertical-align: top;
         }}
         #ky-results-table tbody tr {{
             cursor: pointer;
         }}
         #ky-results-table tbody tr:hover {{
             background: #fef3c7;
         }}
         .ky-party-badge {{
             display: inline-block;
             padding: 1px 6px;
             border-radius: 4px;
             color: #fff;
             font-size: 11px;
             font-weight: bold;
         }}


        
    </style>

    <div id="ky-filter-panel">
        <div id="ky-filter-header">
            <span id="ky-filter-title">Filter Committees &amp; Caucuses</span>
            <button id="ky-toggle-btn" type="button">Hide</button>
        </div>
        <div id="ky-filter-body">
            <div class="ky-match-mode">
                Match mode:
                <label style="margin-left:4px; cursor:pointer;">
                    <input type="radio" name="kyMatchMode" value="ANY" checked> Any selected (OR)
                </label>
                <label style="margin-left:6px; cursor:pointer;">
                    <input type="radio" name="kyMatchMode" value="ALL"> All selected (AND)
                </label>
            </div>
            {blocks_html}
            <div id="ky-filter-footer">
                <span id="ky-match-count">No active filters</span>
                <button id="ky-clear-btn" type="button">Clear All</button>
            </div>
        </div>
    </div>
    
    <div id="ky-results-drawer">
    <div id="ky-results-header">
        <span id="ky-table-title">Filtered Legislators (Select a committee or caucus above to populate table)</span>
        <span style="font-size:11px; font-weight:normal; color:#475569;">Tip: Click any row to zoom to district</span>
    </div>
    <div id="ky-results-scroll">
        <table id="ky-results-table">
            <thead>
                <tr>
                    <th style="width:70px;">District</th>
                    <th style="width:185px;">Legislator</th>
                    <th style="width:210px;">Counties &amp; Home City</th>
                    <th style="width:220px;">Contact</th>
                    <th>Standing Committees</th>
                    <th>Caucuses</th>
                </tr>
            </thead>
            <tbody id="ky-results-tbody">
                <tr>
                    <td colspan="6" style="text-align:center; color:#64748b; padding:18px;">
                        Use the filter box in the top-left to select one or more committees or caucuses.
                    </td>
                </tr>
            </tbody>
        </table>
    </div>
</div>


    <script>
    (function() {{
        const FILTER_OPTIONS = {options_json};
        const selectedState = {{
            Standing_Committees: new Set(),
            Interim_Committees: new Set(),
            Statutory_Special_Committees: new Set(),
            Caucuses: new Set()
        }};

        const panel = document.getElementById("ky-filter-panel");
        L.DomEvent.disableClickPropagation(panel);
        L.DomEvent.disableScrollPropagation(panel);

        const toggleBtn = document.getElementById("ky-toggle-btn");
        const filterBody = document.getElementById("ky-filter-body");
        toggleBtn.addEventListener("click", () => {{
            const isHidden = filterBody.style.display === "none";
            filterBody.style.display = isHidden ? "block" : "none";
            toggleBtn.textContent = isHidden ? "Hide" : "Show";
        }});

        function getActiveSelections() {{
            const active = [];
            for (const [col, setObj] of Object.entries(selectedState)) {{
                for (const val of setObj) {{
                    active.push({{ col, val }});
                }}
            }}
            return active;
        }}

        function getDefaultStyle(party) {{
            const p = String(party || "");
            const fill = p.includes("Republican") ? "#d9534f" : p.includes("Democrat") ? "#337ab7" : "#888888";
            return {{
                fillColor: fill,
                color: "#222222",
                weight: 1.2,
                fillOpacity: 0.45
            }};
        }}

        function applyMapFilters() {{
            const active = getActiveSelections();
            const mode = document.querySelector('input[name="kyMatchMode"]:checked').value;
            let visibleMatches = 0;
            const matchedLayers = [];

            let leafletMap = null;
            for (const key in window) {{
                if (window[key] && window[key] instanceof L.Map) {{
                    leafletMap = window[key];
                    break;
                }}
            }}
            if (!leafletMap) return;

            leafletMap.eachLayer(function(layer) {{
                if (layer.feature && layer.feature.properties && layer.feature.properties.District_Num !== undefined) {{
                    const props = layer.feature.properties;
                    let baseStyle;

                    if (active.length === 0) {{
                        baseStyle = getDefaultStyle(props.Party);
                    }} else {{
                        const checkFn = ({{ col, val }}) => {{
                            const arr = props["arr_" + col] || [];
                            return arr.includes(val);
                        }};
                        const isMatch = (mode === "ALL") ? active.every(checkFn) : active.some(checkFn);

                        if (isMatch) {{
                            visibleMatches++;
                            matchedLayers.push(layer);
                            baseStyle = {{
                                fillColor: "#f59e0b",
                                color: "#78350f",
                                weight: 2.5,
                                fillOpacity: 0.78
                            }};
                            if (layer.bringToFront) layer.bringToFront();
                        }} else {{
                            baseStyle = {{
                                fillColor: "#cbd5e1",
                                color: "#94a3b8",
                                weight: 0.8,
                                fillOpacity: 0.18
                            }};
                        }}
                    }}

                    // Save the active style on the layer and apply it
                    layer._kyCurrentStyle = baseStyle;
                    layer.setStyle(baseStyle);

                    // Bind clean hover highlight & click-to-table once
                    if (!layer._kyHoverBound) {{
                        layer._kyHoverBound = true;
                        layer.on("mouseover", function() {{
                            this.setStyle({{ weight: 3, color: "#000000" }});
                            if (this.bringToFront) this.bringToFront();
                        }});
                        layer.on("mouseout", function() {{
                            if (this._kyCurrentStyle) {{
                                this.setStyle(this._kyCurrentStyle);
                            }}
                        }});
                        layer.on("click", function() {{
                            if (getActiveSelections().length === 0 && typeof window.renderKyResultsTable === "function") {{
                                window.renderKyResultsTable([this], true, true);
                            }}
                        }});
                    }}
                }}
            }});

            const countEl = document.getElementById("ky-match-count");
            if (active.length === 0) {{
                countEl.textContent = "No active filters";
            }} else {{
                countEl.textContent = visibleMatches + " matching district" + (visibleMatches === 1 ? "" : "s") + " in view";
            }}

            if (typeof window.renderKyResultsTable === "function") {{
                window.renderKyResultsTable(matchedLayers, active.length > 0);
            }}

        }}



        function renderPills(col) {{
            const container = document.getElementById("pills_" + col);
            container.innerHTML = "";
            selectedState[col].forEach(val => {{
                const pill = document.createElement("div");
                pill.className = "ky-pill";
                pill.innerHTML = `${{val}} <span title="Remove">&times;</span>`;
                pill.querySelector("span").addEventListener("click", () => {{
                    selectedState[col].delete(val);
                    renderPills(col);
                    renderDropdown(col, document.getElementById("search_" + col).value);
                    applyMapFilters();
                }});
                container.appendChild(pill);
            }});
        }}

        function renderDropdown(col, queryText) {{
            const listEl = document.getElementById("list_" + col);
            const q = (queryText || "").toLowerCase().trim();
            const matches = FILTER_OPTIONS[col].filter(item => item.toLowerCase().includes(q));

            listEl.innerHTML = "";
            if (matches.length === 0) {{
                listEl.innerHTML = "<div style='padding:6px 8px; color:#888;'>No matches</div>";
                return;
            }}

            matches.forEach(item => {{
                const row = document.createElement("label");
                row.className = "ky-dropdown-item";
                const checked = selectedState[col].has(item) ? "checked" : "";
                row.innerHTML = `<input type="checkbox" ${{checked}}> <span>${{item}}</span>`;
                row.querySelector("input").addEventListener("change", (e) => {{
                    if (e.target.checked) {{
                        selectedState[col].add(item);
                    }} else {{
                        selectedState[col].delete(item);
                    }}
                    renderPills(col);
                    applyMapFilters();
                }});
                listEl.appendChild(row);
            }});
        }}

        Object.keys(FILTER_OPTIONS).forEach(col => {{
            const input = document.getElementById("search_" + col);
            const listEl = document.getElementById("list_" + col);

            input.addEventListener("focus", () => {{
                document.querySelectorAll(".ky-dropdown-list").forEach(el => el.style.display = "none");
                renderDropdown(col, input.value);
                listEl.style.display = "block";
            }});

            input.addEventListener("input", () => {{
                renderDropdown(col, input.value);
                listEl.style.display = "block";
            }});
        }});

        document.addEventListener("click", (e) => {{
            if (!e.target.closest(".ky-filter-group")) {{
                document.querySelectorAll(".ky-dropdown-list").forEach(el => el.style.display = "none");
            }}
        }});

        document.querySelectorAll('input[name="kyMatchMode"]').forEach(r => {{
            r.addEventListener("change", applyMapFilters);
        }});

        document.getElementById("ky-clear-btn").addEventListener("click", () => {{
            Object.keys(selectedState).forEach(col => {{
                selectedState[col].clear();
                renderPills(col);
                document.getElementById("search_" + col).value = "";
            }});
            applyMapFilters();
        }});

        setTimeout(() => {{
            for (const key in window) {{
                if (window[key] && window[key] instanceof L.Map) {{
                    window[key].on("baselayerchange", applyMapFilters);
                    applyMapFilters();
                    break;
                }}
            }}
        }}, 300);
    }})();
    </script>
    """ + """
    <script>
    window._kyCurrentTableRows = [];

    window.renderKyResultsTable = function(matchedLayers, hasActiveFilters, isSingleClick) {
        const tbody = document.getElementById("ky-results-tbody");
        const titleEl = document.getElementById("ky-table-title");
        if (!tbody || !titleEl) return;

        if (!hasActiveFilters) {
            window._kyCurrentTableRows = [];
            titleEl.textContent = "Filtered Legislators (Click a district or select a filter above)";
            tbody.innerHTML = `
                <tr>
                    <td colspan="6" style="text-align:center; color:#64748b; padding:18px;">
                        Click any district on the map or use the filter box in the top-left to list legislators here.
                    </td>
                </tr>`;
            return;
        }

        matchedLayers.sort((a, b) => a.feature.properties.District_Num - b.feature.properties.District_Num);
        window._kyCurrentTableRows = matchedLayers;

        const chamberName = matchedLayers.length > 0 ? matchedLayers[0].feature.properties.Chamber : "Active Chamber";

        if (isSingleClick && matchedLayers.length === 1) {
            const p = matchedLayers[0].feature.properties;
            titleEl.textContent = `Selected District: ${p.Chamber} District ${p.District_Num} — ${p.Name}`;
        } else {
            titleEl.textContent = `${chamberName} Matching Legislators (${matchedLayers.length})`;
        }

        if (matchedLayers.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="6" style="text-align:center; color:#64748b; padding:18px;">
                        No legislators in the active chamber match the selected filter combination.
                    </td>
                </tr>`;
            return;
        }

        tbody.innerHTML = "";
        matchedLayers.forEach(layer => {
            const p = layer.feature.properties;
            const isRep = String(p.Party || "").includes("Republican");
            const badgeColor = isRep ? "#b22222" : "#1e5aa8";
            const partyShort = isRep ? "R" : "D";

            const standingList = (p.arr_Standing_Committees || []).join(", ") || "—";
            const caucusList = (p.arr_Caucuses || []).join(", ") || "—";
            const emailHtml = p.Email
                ? `<a href="mailto:${p.Email}" onclick="event.stopPropagation();">${p.Email}</a>`
                : "N/A";
            const profileLink = p.Profile_URL
                ? `<br><a href="${p.Profile_URL}" target="_blank" onclick="event.stopPropagation();" style="font-size:11px;">LRC Profile &rarr;</a>`
                : "";

            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td><strong>${p.Chamber} ${p.District_Num}</strong></td>
                <td>
                    <span class="ky-party-badge" style="background:${badgeColor};">${partyShort}</span>
                    <strong>${p.Name}</strong>${profileLink}
                </td>
                <td>${p.Counties || "N/A"}<br><span style="color:#64748b; font-size:11px;">Home: ${p.Home_City || "N/A"}</span></td>
                <td>${emailHtml}<br><span style="color:#475569; font-size:11px;">${p.Phone || ""}</span></td>
                <td style="font-size:11.5px;">${standingList}</td>
                <td style="font-size:11.5px;">${caucusList}</td>
            `;

            tr.addEventListener("click", () => {
                let leafletMap = null;
                for (const key in window) {
                    if (window[key] && window[key] instanceof L.Map) {
                        leafletMap = window[key];
                        break;
                    }
                }
                if (leafletMap && layer.getBounds) {
                    leafletMap.fitBounds(layer.getBounds(), { maxZoom: 10, padding: [30, 30] });
                    layer.openPopup();
                }
            });

            tbody.appendChild(tr);
        });
    };

    // Automatically inject the Download CSV button into the bottom table header
    (function() {
        const header = document.getElementById("ky-results-header");
        if (!header || document.getElementById("ky-download-csv-btn")) return;

        const btn = document.createElement("button");
        btn.id = "ky-download-csv-btn";
        btn.type = "button";
        btn.textContent = "Download CSV";
        btn.style.cssText = "background:#16a34a; color:white; border:none; border-radius:4px; padding:4px 10px; cursor:pointer; font-size:11.5px; font-weight:bold; margin-left:10px;";
        header.appendChild(btn);

        btn.addEventListener("click", () => {
            const rows = window._kyCurrentTableRows || [];
            if (rows.length === 0) {
                alert("No legislators are currently listed in the table. Select a filter or click a district first.");
                return;
            }

            const headers = [
                "Chamber", "District", "Name", "Party", "Counties", "Home_City",
                "Email", "Phone", "Standing_Committees", "Interim_Committees",
                "Statutory_Special_Committees", "Caucuses", "Profile_URL"
            ];

            const escapeCsv = (val) => {
                const s = (val === null || val === undefined) ? "" : String(val);
                return '"' + s.replace(/"/g, '""') + '"';
            };

            const csvLines = [headers.join(",")];
            rows.forEach(layer => {
                const p = layer.feature.properties;
                const line = [
                    p.Chamber, p.District_Num, p.Name, p.Party, p.Counties, p.Home_City,
                    p.Email, p.Phone,
                    (p.arr_Standing_Committees || []).join(" | "),
                    (p.arr_Interim_Committees || []).join(" | "),
                    (p.arr_Statutory_Special_Committees || []).join(" | "),
                    (p.arr_Caucuses || []).join(" | "),
                    p.Profile_URL
                ].map(escapeCsv).join(",");
                csvLines.push(line);
            });

            const blob = new Blob([csvLines.join("\\n")], { type: "text/csv;charset=utf-8;" });
            const url = URL.createObjectURL(blob);
            const a = document.createElement("a");
            const chamberSlug = (rows[0].feature.properties.Chamber || "ky").toLowerCase();
            a.href = url;
            a.download = `ky_${chamberSlug}_filtered_legislators.csv`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            URL.revokeObjectURL(url);
        });
    })();
    </script>

    """


def main():
    df = pd.read_csv(CSV_FILE)
    df["District"] = pd.to_numeric(df["District"], errors="coerce")

    house_df = df[df["Chamber"] == "House"].copy()
    senate_df = df[df["Chamber"] == "Senate"].copy()

    house_gdf = gpd.read_parquet(SHP_DIR / "ky_house_500k_3089.parquet")
    senate_gdf = gpd.read_parquet(SHP_DIR / "ky_senate_500k_3089.parquet")

    m = folium.Map(
        location=[37.65, -85.25],
        zoom_start=7,
        tiles=None,
    )

    # Split domain pieces so copy/paste keeps the exact Esri tile path intact
    tile_url = (
        "https://"
        + "server."
        + "arcgisonline"
        + ".com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"
    )
    folium.TileLayer(
        tiles=tile_url,
        attr="Esri, HERE, Garmin, © OpenStreetMap contributors",
        name="Base Map",
        control=False,
    ).add_to(m)

    house_layer = create_chamber_layer(
        house_gdf, house_df, "KY House Districts (100)", show_by_default=True
    )
    senate_layer = create_chamber_layer(
        senate_gdf, senate_df, "KY Senate Districts (38)", show_by_default=False
    )

    house_layer.add_to(m)
    senate_layer.add_to(m)

    folium.LayerControl(collapsed=False).add_to(m)
    m.get_root().html.add_child(Element(build_filter_widget_html(df)))

    # Hide Leaflet flag and set LRC homepage link using your 300ms delay
    lrc_home_url = "https://" + "legislature" + ".ky.gov/Pages/index.aspx"
    attr_fix_html = f"""
    <style>
        .leaflet-attribution-flag {{ display: none !important; }}
    </style>
    <script>
        setTimeout(() => {{
            for (const key in window) {{
                if (window[key] && window[key] instanceof L.Map && window[key].attributionControl) {{
                    window[key].attributionControl.setPrefix(
                        '<a href="{lrc_home_url}" target="_blank" style="font-weight:bold; color:#1e3a8a;">Kentucky General Assembly (LRC)</a>'
                    );
                    break;
                }}
            }}
        }}, 300);
    </script>
    """
    m.get_root().html.add_child(Element(attr_fix_html))

    output_map = MAPS_DIR / "ky_legislature_map.html"
    m.save(str(output_map))
    print(f"Map saved successfully to: {output_map}")

if __name__ == "__main__":
    main()
