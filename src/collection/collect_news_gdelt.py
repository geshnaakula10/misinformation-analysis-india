"""
Collect news metadata from the GDELT DOC 2.0 API (Indian publishers, English) for
every event in config/events.yaml.

Raw output : data/raw/news_gdelt/<event_id>/<YYYYMMDD>.json   (one file per event-day, resumable)
Log        : logs/collection_log_news.csv                      (one row per event-day request)

Usage (from the repo root):
  python src/collection/collect_news_gdelt.py --list
  python src/collection/collect_news_gdelt.py --event cjp_neet --start 2026-09-01 --end 2026-09-03   # pilot
  python src/collection/collect_news_gdelt.py                                                          # all events
  python src/collection/collect_news_gdelt.py --event sir_13crore

Optional per-event keys in events.yaml (all are looked up flexibly):
  news_query : exact GDELT query string, e.g.  ("Cockroach Janta Party" OR "NEET paper leak")
  keywords   : list of phrases (used to build the query if news_query is absent)
  start/end  : window dates (also accepted: window_start/window_end, start_date/end_date,
               or a nested `window: {start:, end:}`)
"""
import argparse
import csv
import json
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config" / "events.yaml"
RAW_DIR = ROOT / "data" / "raw" / "news_gdelt"
LOG_PATH = ROOT / "logs" / "collection_log_news.csv"

API = "https://api.gdeltproject.org/api/v2/doc/doc"
FILTERS = "sourcecountry:IN sourcelang:english"
MAX_RECORDS = 250      # API cap per request -> query one day at a time
SLEEP = 15
RETRIES = 5
LOOKBACK_DAYS = 88     # DOC API only covers roughly the last 3 months
LOG_FIELDS = ["run_at", "event_id", "day", "query", "n_articles", "capped", "status"]


# ---------- config handling ----------
def pick(d, keys, default=None):
    for k in keys:
        if k in d and d[k] not in (None, ""):
            return d[k]
    return default


def to_date(v):
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return date.fromisoformat(str(v)[:10])


def load_events():
    cfg = yaml.safe_load(CONFIG.read_text())
    items = cfg.get("events", cfg) if isinstance(cfg, dict) else cfg
    if isinstance(items, dict):
        items = [{"event_id": k, **(v or {})} for k, v in items.items()]

    events = []
    for ev in items:
        win = ev.get("window") if isinstance(ev.get("window"), dict) else {}
        flat = {**ev, **win}
        event_id = pick(flat, ["event_id", "id", "slug", "name"])
        kws = pick(flat, ["keywords", "search_terms", "queries"], [])
        if isinstance(kws, str):
            kws = [kws]
        kws = [k for k in kws if isinstance(k, str) and len(k) >= 3]
        query = pick(flat, ["news_query", "gdelt_query"]) or (
            "(" + " OR ".join(f'"{k}"' for k in kws) + ")" if kws else None
        )
        events.append({
            "event_id": str(event_id),
            "query": query,
            "start": to_date(pick(flat, ["start", "window_start", "start_date"])),
            "end": to_date(pick(flat, ["end", "window_end", "end_date"])) or date.today(),
        })
    return events


# ---------- collection ----------
def log_row(row):
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    new = not LOG_PATH.exists()
    with open(LOG_PATH, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)


def fetch_day(event, day):
    out_dir = RAW_DIR / event["event_id"]
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{day:%Y%m%d}.json"
    if out.exists():
        return json.loads(out.read_text()), "cached"

    params = {
        "query": f"{event['query']} {FILTERS}",
        "mode": "artlist",
        "format": "json",
        "maxrecords": MAX_RECORDS,
        "sort": "datedesc",
        "startdatetime": f"{day:%Y%m%d}000000",
        "enddatetime": f"{day:%Y%m%d}235959",
    }
    for attempt in range(1, RETRIES + 1):
        try:
            r = requests.get(API, params=params, timeout=60)
            time.sleep(SLEEP)
            body = r.text.strip()
            if r.status_code == 200 and body.startswith("{"):
                data = r.json()
                out.write_text(json.dumps(data))
                return data, "ok"
            if r.status_code == 200 and not body:
                data = {"articles": []}
                out.write_text(json.dumps(data))
                return data, "empty"
            print(f"  {day}: HTTP {r.status_code} {body[:100]!r} (attempt {attempt})")
        except requests.RequestException as e:
            print(f"  {day}: {e} (attempt {attempt})")
        time.sleep(20 * attempt)
    return None, "failed"


def collect(event, start=None, end=None, try_old=False):
    start, end = start or event["start"], end or event["end"]
    if not event["query"] or not start:
        print(f"[skip] {event['event_id']}: needs a query/keywords and a start date")
        return
    earliest = date.today() - timedelta(days=LOOKBACK_DAYS)
    print(f"\n== {event['event_id']}  {start} -> {end}\n   query: {event['query']}")

    day, capped, failed, skipped_old = start, 0, [], 0
    while day <= end:
        if day < earliest and not try_old:
            skipped_old += 1
            day += timedelta(days=1)
            continue
        data, status = fetch_day(event, day)
        n = len(data.get("articles", [])) if data else 0
        is_capped = n >= MAX_RECORDS
        capped += is_capped
        if status == "failed":
            failed.append(day)
        if status != "cached":
            print(f"   {day}: {n} articles{'  [CAPPED]' if is_capped else ''}")
        log_row({
            "run_at": datetime.now().isoformat(timespec="seconds"),
            "event_id": event["event_id"], "day": day.isoformat(),
            "query": event["query"], "n_articles": n,
            "capped": int(is_capped), "status": status,
        })
        day += timedelta(days=1)

    if skipped_old:
        print(f"[!] {skipped_old} days are older than the DOC API lookback (~3 months) and were "
              f"skipped. Use the BigQuery GKG route for those.")
    if capped:
        print(f"[!] {capped} days hit the {MAX_RECORDS}-record cap -> note in collection log / narrow query")
    if failed:
        print(f"[!] failed days (re-run to retry): {failed}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--event", action="append", help="event_id (repeatable); default = all")
    ap.add_argument("--start", type=date.fromisoformat, help="override window start (pilot)")
    ap.add_argument("--end", type=date.fromisoformat, help="override window end (pilot)")
    ap.add_argument("--list", action="store_true", help="show events parsed from events.yaml and exit")
    ap.add_argument("--try-old", action="store_true", help="don't skip days older than the lookback")
    args = ap.parse_args()

    events = load_events()
    if args.list:
        for e in events:
            print(e)
        return
    if args.event:
        events = [e for e in events if e["event_id"] in args.event]
        if not events:
            raise SystemExit("No matching event_id. Run with --list to see ids.")
    for e in events:
        collect(e, args.start, args.end, args.try_old)


if __name__ == "__main__":
    main()