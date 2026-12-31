import json
import re
from pathlib import Path
import pandas as pd
import geopandas as gpd
import folium
from branca.element import Element

# 1. Set up project paths
SCRIPTS_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPTS_DIR.parent
ASSETS_DIR = SCRIPTS_DIR / "web_assets"

CSV_FILE = PROJECT_DIR / "output_csv" / "ky_legislators.csv"
SHP_DIR = PROJECT_DIR / "shapefiles"
MAPS_DIR = PROJECT_DIR / "maps"
DOCS_DIR = PROJECT_DIR / "docs"

FILTER_COLS = [
    ("Standing_Committees", "Standing Committees"),
    ("Interim_Committees", "Interim Committees"),
    ("Statutory_Special_Committees", "Statutory / Special"),
    ("Caucuses", "Caucuses"),
]


def normalize_item_name(raw_item):
    """Strips role suffixes like '(Member)', '(Chair)', '(Co-Chair)' so filters group cleanly."""
    cleaned = re.sub(
        r"\s*\([^)]*(?:Member|Chair|Vice|Ex-Officio)[^)]*\)\s*$",
        "",
        raw_item,
        flags=re.IGNORECASE,
    )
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
    header_color = (
        "#b22222" if "Republican" in party
        else "#1e5aa8" if "Democrat" in party
        else "#444444"
    )
    photo_url = row.get("Photo_URL", "")
    profile_url = row.get("Profile_URL", "")

    img_html = (
        f'<img src="{photo_url}" style="width:72px; height:auto; border-radius:6px; border:1px solid #ccc; margin-right:12px;">'
        if pd.notna(photo_url) and str(photo_url).strip()
        else ""
    )

    email = row.get("Email", "")
    email_html = (
        f'<a href="mailto:{email}">{email}</a>'
        if pd.notna(email) and str(email).strip()
        else "N/A"
    )
    link_html = (
        f'<a href="{profile_url}" target="_blank">Official LRC Profile &rarr;</a>'
        if pd.notna(profile_url)
        else ""
    )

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
        merged["Chamber"]
        + " Dist. "
        + merged["District"].astype(str)
        + ": "
        + merged["Name"]
        + " ("
        + merged["Party"]
        + ")"
    )

    for col, _ in FILTER_COLS:
        merged[f"arr_{col}"] = merged[col].apply(extract_clean_items)

    def style_fn(feature):
        party = feature["properties"].get("Party", "")
        fill = (
            "#d9534f" if "Republican" in str(party)
            else "#337ab7" if "Democrat" in str(party)
            else "#888888"
        )
        return {
            "fillColor": fill,
            "color": "#222222",
            "weight": 1.2,
            "fillOpacity": 0.45,
        }

    layer = folium.FeatureGroup(name=layer_name, overlay=False, show=show_by_default)

    keep_cols = [
        "District_Num",
        "Chamber",
        "Name",
        "Party",
        "Counties",
        "Home_City",
        "Email",
        "Phone",
        "Profile_URL",
        "tooltip_text",
        "popup_html",
        "arr_Standing_Committees",
        "arr_Interim_Committees",
        "arr_Statutory_Special_Committees",
        "arr_Caucuses",
        "geometry",
    ]

    folium.GeoJson(
        merged[keep_cols],
        style_function=style_fn,
        tooltip=folium.GeoJsonTooltip(fields=["tooltip_text"], labels=False),
        popup=folium.GeoJsonPopup(fields=["popup_html"], labels=False, max_width=400),
    ).add_to(layer)

    return layer


def load_ui_bundle(df):
    """Reads external CSS, HTML, and JS files from python_scripts/web_assets/ and injects dynamic data."""
    css_text = (ASSETS_DIR / "map_styles.css").read_text(encoding="utf-8")
    html_text = (ASSETS_DIR / "map_ui.html").read_text(encoding="utf-8")
    js_text = (ASSETS_DIR / "map_logic.js").read_text(encoding="utf-8")

    options_by_col = {}
    blocks_html = ""
    for col, label in FILTER_COLS:
        unique_set = set()
        for val in df[col].dropna():
            unique_set.update(extract_clean_items(val))
        options_by_col[col] = sorted(unique_set)

        blocks_html += f"""
        <div class="ky-filter-group" data-col="{col}">
            <label class="ky-filter-label">{label}</label>
            <div class="ky-selected-pills" id="pills_{col}"></div>
            <input type="text" class="ky-search-input" id="search_{col}" placeholder="Type to search {label.lower()}..." autocomplete="off">
            <div class="ky-dropdown-list" id="list_{col}"></div>
        </div>
        """

    html_text = html_text.replace("__FILTER_BLOCKS__", blocks_html)
    js_text = js_text.replace("__OPTIONS_JSON__", json.dumps(options_by_col))

    return f"<style>\n{css_text}\n</style>\n{html_text}\n<script>\n{js_text}\n</script>"


def main():
    df = pd.read_csv(CSV_FILE)
    df["District"] = pd.to_numeric(df["District"], errors="coerce")

    house_df = df[df["Chamber"] == "House"].copy()
    senate_df = df[df["Chamber"] == "Senate"].copy()

    house_gdf = gpd.read_parquet(SHP_DIR / "ky_house_500k_3089.parquet")
    senate_gdf = gpd.read_parquet(SHP_DIR / "ky_senate_500k_3089.parquet")

    m = folium.Map(location=[37.65, -85.25], zoom_start=7, tiles=None)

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
    m.get_root().html.add_child(Element(load_ui_bundle(df)))

    lrc_home_url = "https://" + "legislature" + ".ky.gov/Pages/index.aspx"
    attr_fix_html = f"""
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

    MAPS_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    local_map = MAPS_DIR / "ky_legislature_map.html"
    docs_map = DOCS_DIR / "index.html"

    m.save(str(local_map))
    m.save(str(docs_map))
    print(f"Map saved successfully to:\n  - {local_map}\n  - {docs_map}")


if __name__ == "__main__":
    main()
