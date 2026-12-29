# Kentucky General Assembly Interactive District & Committee Map

### [Launch the Live Interactive Map](https://joedinoto.github.io/KY_Legislature/)

An interactive geospatial explorer for all **100 Kentucky House Districts** and **38 Kentucky Senate Districts**, combining official Legislative Research Commission (LRC) legislator rosters, committee assignments, and caucus memberships with EPSG:3089 district boundaries.

## Features
* **Chamber Toggle:** Switch seamlessly between **KY House (100)** and **KY Senate (38)** districts.
* **Multi-Select Committee & Caucus Filters:** Search and filter legislators across Standing Committees, Interim Joint Committees, Statutory/Special Committees, and Caucuses using **Any (OR)** or **All (AND)** matching.
* **Interactive District Cards:** Click any district on the map to view the legislator's headshot, counties represented, contact info, service history, and full committee/caucus rosters.
* **Live Results Table & CSV Export:** View filtered legislators in a sortable bottom table, click any row to zoom directly to their district, or export the filtered subset via **Download CSV**.

## Project Structure
* `python_scripts/01_scrape.py` — Scrapes House and Senate directories and legislator profile pages from the Kentucky LRC.
* `python_scripts/02_update_committees.py` — Parses committee and caucus memberships cleanly into pipe-delimited fields.
* `python_scripts/03_build_map.py` — Reprojects GeoParquet district boundaries to WGS84 and builds the self-contained Folium/Leaflet map.
* `output_csv/ky_legislators.csv` — Complete dataset of all 138 Kentucky legislators.
* `shapefiles/` — Kentucky House, Senate, and Congressional District GeoParquet files (EPSG:3089).
* `docs/index.html` — Production map served via GitHub Pages.
