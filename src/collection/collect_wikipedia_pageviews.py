"""
Collect daily Wikipedia pageviews as an attention signal for each event.
Replaces the GDELT news table. Use the output to define each event's peak (H5).

Usage (from repo root):
    python3 src/collection/collect_wikipedia_pageviews.py --search     # step 1: find exact article titles
    python3 src/collection/collect_wikipedia_pageviews.py              # step 2: collect + detect peaks

Step 1 prints candidate Wikipedia titles per event. Copy the right ones into
EVENTS below, then run step 2.

Output:
    data/raw/wikipedia_pageviews.csv   event_id, article, date, views
    data/processed/event_peaks.csv     event_id, article, peak_date, peak_views (7-day smoothed)
"""
import argparse
import csv
import sys
import time
from datetime import date
from pathlib import Path
from urllib.parse import quote

import requests

# Wikimedia asks for a descriptive User-Agent with contact info. EDIT THIS.
HEADERS = {"User-Agent": "EDS-misinformation-project/1.0 (student project; geshnaakula@gmail.com)"}

# TODO: confirm exact titles with --search. Titles are case-sensitive, underscores for spaces.
# Windows match the revised proposal; adjust to your final pilot windows.
EVENTS = {
    "E1_CJP": {
        "start": date(2026, 5, 3),
        "end": date(2026, 11, 28),
        "articles": [
            "NEET_2026_Paper_leak",
            "Cockroach_Janta_Party",
            "Cockroach_Janta_Party_Delhi_Jantar_Mantar_protests",
        ],
        "search_terms": ["NEET UG 2026 paper leak", "Cockroach Janta Party"],
    },
    "E2_SIR": {
        "start": date(2025, 6, 24),
        "end": date(2026, 11, 28),
        "peak_from": "2026-09-01",  # peak is computed only from this date on
        "articles": [
            "Special_Intensive_Revision",
            "2026_Indian_electoral_controversy",
        ],
        "search_terms": ["Special Intensive Revision"],
    },
    "E3_SINDOOR": {
        "start": date(2025, 4, 22),
        "end": date(2025, 6, 30),
        "articles": ["Operation_Sindoor"],
        "search_terms": ["Operation Sindoor"],
    },
}
API = "https://en.wikipedia.org/w/api.php"
PV = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user"

RAW_OUT = Path("data/raw/wikipedia_pageviews.csv")
PEAK_OUT = Path("data/processed/event_peaks.csv")


def search_titles():
    for ev, cfg in EVENTS.items():
        print(f"\n== {ev}")
        for term in cfg["search_terms"]:
            r = requests.get(
                API,
                params={"action": "opensearch", "search": term, "limit": 8, "format": "json"},
                headers=HEADERS,
                timeout=30,
            )
            r.raise_for_status()
            _, titles, _, urls = r.json()
            print(f"  search: {term!r}")
            for t, u in zip(titles, urls):
                print(f"    {t.replace(' ', '_')}   {u}")
            time.sleep(0.5)


def fetch_views(article, start, end, retries=4):
    url = f"{PV}/{quote(article, safe='')}/daily/{start:%Y%m%d}00/{end:%Y%m%d}00"
    for attempt in range(1, retries + 1):
        r = requests.get(url, headers=HEADERS, timeout=30)
        if r.status_code == 200:
            return [
                (item["timestamp"][:8], item["views"]) for item in r.json().get("items", [])
            ]
        if r.status_code == 404:
            print(f"  [!] {article}: no data (404). Check the title with --search.")
            return []
        print(f"  {article}: HTTP {r.status_code} (attempt {attempt})")
        time.sleep(2 * attempt)
    return []


def smooth7(values):
    out = []
    for i in range(len(values)):
        w = values[max(0, i - 6): i + 1]
        out.append(sum(w) / len(w))
    return out


def collect():
    RAW_OUT.parent.mkdir(parents=True, exist_ok=True)
    PEAK_OUT.parent.mkdir(parents=True, exist_ok=True)
    peaks = []
    with RAW_OUT.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["event_id", "article", "date", "views"])
        for ev, cfg in EVENTS.items():
            print(f"\n== {ev}  {cfg['start']} -> {cfg['end']}")
            for art in cfg["articles"]:
                rows = fetch_views(art, cfg["start"], cfg["end"])
                print(f"  {art}: {len(rows)} days")
                for d, v in rows:
                    w.writerow([ev, art, f"{d[:4]}-{d[4:6]}-{d[6:]}", v])
                if rows:
                    pf = cfg.get("peak_from")
                    sm = smooth7([v for _, v in rows])
                    cand = [k for k, (d, _) in enumerate(rows)
                            if not pf or f"{d[:4]}-{d[4:6]}-{d[6:]}" >= pf]
                    i = max(cand, key=sm.__getitem__)
                    d = rows[i][0]
                    peaks.append([ev, art, f"{d[:4]}-{d[4:6]}-{d[6:]}", round(sm[i], 1)])
                time.sleep(0.3)
    with PEAK_OUT.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["event_id", "article", "peak_date", "peak_views_7d_avg"])
        w.writerows(peaks)
    print(f"\nWrote {RAW_OUT} and {PEAK_OUT}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--search", action="store_true", help="list candidate article titles and exit")
    args = ap.parse_args()
    search_titles() if args.search else collect()