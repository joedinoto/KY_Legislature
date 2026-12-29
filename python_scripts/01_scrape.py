import random
import time
import urllib.parse
from pathlib import Path
import requests
from bs4 import BeautifulSoup
import pandas as pd

# 1. Set up project paths relative to this script
PROJECT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_CSV_DIR = PROJECT_DIR / "output_csv"
OUTPUT_CSV_DIR.mkdir(parents=True, exist_ok=True)

# Construct URLs cleanly so copy/paste never drops them
BASE_APP_URL = "https://" + "apps.legislature.ky.gov" + "/Legislators/"
INDEX_URLS = {
    "Senate": BASE_APP_URL + "smembers_alpha.html",
    "House": BASE_APP_URL + "hmembers_alpha.html",
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

def get_soup(url):
    response = requests.get(url, headers=HEADERS, timeout=15)
    response.raise_for_status()
    return BeautifulSoup(response.text, "html.parser")

def parse_index_page(chamber, url):
    """Scrapes the alphabetical directory table for basic info and profile links."""
    soup = get_soup(url)
    legislators = []

    table = soup.find("table")
    if not table:
        print(f"Warning: No table found on {url}")
        return legislators

    for row in table.find_all("tr")[1:]:  # Skip header row
        cols = row.find_all("td")
        if len(cols) < 4:
            continue

        link_tag = cols[0].find("a")
        name = link_tag.get_text(strip=True) if link_tag else cols[0].get_text(strip=True)
        raw_href = link_tag["href"] if link_tag and link_tag.has_attr("href") else ""
        profile_url = urllib.parse.urljoin(url, raw_href)

        img_tag = cols[0].find("img")
        photo_url = urllib.parse.urljoin(url, img_tag["src"]) if img_tag and img_tag.has_attr("src") else ""

        district = cols[1].get_text(strip=True)
        party = cols[2].get_text(strip=True)
        counties = cols[3].get_text(strip=True)

        legislators.append({
            "Chamber": chamber,
            "District": district,
            "Name": name,
            "Party": party,
            "Counties": counties,
            "Photo_URL": photo_url,
            "Profile_URL": profile_url,
        })

    return legislators

def parse_profile_page(url):
    """Scrapes detailed bio, committees, caucuses, and contact info from a legislator's profile."""
    details = {
        "Bio": "",
        "Service": "",
        "Standing_Committees": "",
        "Interim_Committees": "",
        "Statutory_Special_Committees": "",
        "Caucuses": "",
        "Home_City": "",
        "Email": "",
        "Phone": "",
        "Mailing_Address": "",
    }

    if not url:
        return details

    try:
        soup = get_soup(url)
    except Exception as e:
        print(f"  Error fetching {url}: {e}")
        return details

    def extract_text_after_label(label_text):
        target = soup.find(string=lambda t: t and t.strip() == label_text)
        if not target:
            return ""
        parent = target.find_parent()
        nxt = parent.find_next_sibling()
        while nxt and not nxt.get_text(strip=True):
            nxt = nxt.find_next_sibling()
        return nxt.get_text(" ", strip=True) if nxt else ""

    def extract_list_after_label(label_text):
        target = soup.find(string=lambda t: t and label_text in t.strip())
        if not target:
            return ""
        parent = target.find_parent()
        ul = parent.find_next_sibling("ul")
        next_heading = parent.find_next_sibling(["h2", "h3", "h4", "strong", "b", "p"])
        if ul and (not next_heading or ul.sourceline < next_heading.sourceline):
            items = [li.get_text(" ", strip=True) for li in ul.find_all("li")]
            return " | ".join(items)
        return ""

    details["Bio"] = extract_text_after_label("Bio")
    details["Service"] = extract_text_after_label("Service")
    details["Home_City"] = extract_text_after_label("Home City")
    details["Phone"] = extract_text_after_label("Phone Number(s)")
    details["Mailing_Address"] = extract_text_after_label("Mailing Address")

    mailto = soup.select_one('a[href^="mailto:"]')
    if mailto:
        details["Email"] = mailto.get_text(strip=True)
    else:
        details["Email"] = extract_text_after_label("Email")

    standing = (
        extract_list_after_label("House Session Standing Committee")
        or extract_list_after_label("Senate Session Standing Committee")
    )
    interim = extract_list_after_label("Interim Joint Committee")
    statutory = extract_list_after_label("Statutory Committee")
    special = extract_list_after_label("Special Committee")

    details["Standing_Committees"] = standing
    details["Interim_Committees"] = interim
    details["Statutory_Special_Committees"] = " | ".join(filter(None, [statutory, special]))
    details["Caucuses"] = extract_list_after_label("Caucus")

    return details

def main():
    output_file = OUTPUT_CSV_DIR / "ky_legislators.csv"

    # Load existing records if CSV already exists so we never re-scrape
    if output_file.exists():
        existing_df = pd.read_csv(output_file)
        all_records = existing_df.to_dict("records")
        already_scraped = {
            (row["Chamber"], int(row["District"])) for row in all_records
        }
        print(f"Loaded {len(all_records)} existing records. Resuming...")
    else:
        all_records = []
        already_scraped = set()

    for chamber, index_url in INDEX_URLS.items():
        print(f"Fetching {chamber} directory...")
        members = parse_index_page(chamber, index_url)
        print(f"Found {len(members)} {chamber} members.")

        for i, member in enumerate(members, start=1):
            key = (chamber, int(member["District"]))
            if key in already_scraped:
                print(f"  [{i}/{len(members)}] Skipping {member['Name']} (already saved)")
                continue

            print(f"  [{i}/{len(members)}] Scraping {member['Name']} (District {member['District']})...")
            profile_details = parse_profile_page(member["Profile_URL"])
            member.update(profile_details)
            all_records.append(member)
            already_scraped.add(key)

            # Save progress immediately after each profile
            df = pd.DataFrame(all_records)
            df["District"] = pd.to_numeric(df["District"], errors="coerce")
            df = df.sort_values(by=["Chamber", "District"]).reset_index(drop=True)
            df.to_csv(output_file, index=False)

            # Polite jitter: 2.5s ± 1.5s (1.0 to 4.0 seconds)
            time.sleep(random.uniform(1.0, 4.0))

    print(f"\nDone! Total saved: {len(all_records)} legislators in {output_file}")

if __name__ == "__main__":
    main()
