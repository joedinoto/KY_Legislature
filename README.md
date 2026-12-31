# Kentucky General Assembly Interactive District, Committee & Tenure Explorer

### [Launch the Live Interactive Map](https://joedinoto.github.io/KY_Legislature/) | [Committee & Caucus Network](https://joedinoto.github.io/KY_Legislature/network.html) | [Member Tenure Gantt Chart](https://joedinoto.github.io/KY_Legislature/tenure.html)

An interactive geospatial and institutional explorer for all **100 Kentucky House Districts** and **38 Kentucky Senate Districts**, combining official Legislative Research Commission (LRC) legislator rosters, committee assignments, caucus memberships, and service histories with EPSG:3089 district boundaries.

## Interactive Tools

### 1. Geographic District & Committee Map (`docs/index.html`)
* **Chamber Toggle:** Switch seamlessly between **KY House (100)** and **KY Senate (38)** districts.
* **County, Member & District Quick Search:** Type any county, legislator name, or district number (e.g., `Jefferson`, `Senate 12`, `House 79`) and press **Enter** to zoom directly to the district with bold party-colored highlighting and full roster results.
* **Multi-Select Committee & Caucus Filters:** Search and filter legislators across Standing Committees, Interim Joint Committees, Statutory/Special Committees, and Caucuses using **Any (OR)** or **All (AND)** matching.
* **Interactive District Cards & CSV Export:** Click any district polygon to view the legislator's headshot, counties represented, contact info, service history, and full committee/caucus rosters, or export filtered results via **Download CSV**.

### 2. Committee & Caucus Overlap Network (`docs/network.html`)
* **Institutional Overlap Graph:** Visualizes Standing Committees, Caucuses, Interim Committees, and Statutory/Special Committees as nodes sized by total House + Senate membership and linked by shared legislators.
* **Shared-Member Threshold Slider:** Filter connections dynamically by minimum shared members to isolate tight leadership and caucus clusters.
* **Selection Inspector:** Click any committee or caucus node to view its full House and Senate roster, leadership roles (Chairs/Vice Chairs), and most closely connected groups.

### 3. Member Tenure & Chamber-Switch Gantt Timeline (`docs/tenure.html`)
* **Service History Timeline:** Plots every current legislator's tenure from 1989 to present, using **solid party-colored bars** for their current chamber and **dotted segments** for prior service in the opposite chamber.
* **Chamber & Committee Leadership Flags:** Marks official House and Senate chamber leaders with a **Gold Star (`★`)** and title pill, and dynamically highlights **Chairs / Co-Chairs** of any selected committee or caucus with a **Silver Star (`★`)**.
* **Filter & Sort Controls:** Filter by committee/caucus, chamber, party, **Leadership Only**, or **Switched Chambers Only**, and sort by total service, earliest start year, current chamber tenure, district number, or last name.

## Project Structure
* `python_scripts/01_scrape.py` — Scrapes House and Senate directories and legislator profile pages from the Kentucky LRC.
* `python_scripts/02_update_committees.py` — Parses committee and caucus memberships cleanly into pipe-delimited fields.
* `python_scripts/build_map.py` — Reprojects GeoParquet district boundaries to WGS84 and builds `docs/index.html`.
* `python_scripts/build_network.py` — Computes committee-to-committee shared-member networks and builds `docs/network.html`.
* `python_scripts/05_build_tenure.py` — Parses legislator service histories, chamber leadership, and committee chair roles to build `docs/tenure.html`.
* `python_scripts/web_assets/` — Modular CSS, HTML, and JavaScript files (`map_*`, `network_*`, `tenure_*`) injected into the production builds.
* `output_csv/ky_legislators.csv` — Complete dataset of all 138 Kentucky legislators.
* `shapefiles/` — Kentucky House, Senate, and Congressional District GeoParquet files (EPSG:3089).
* `docs/` — Production HTML files (`index.html`, `network.html`, `tenure.html`) served via GitHub Pages.
