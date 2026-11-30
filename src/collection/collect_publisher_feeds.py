"""
Collect fact-check candidates from publisher RSS feeds / sitemaps (metadata only).

Stage 1 (default): discover feeds + sitemaps (robots.txt respected), keep entries that
         match an event's keywords inside its date window -> data/interim/publisher_candidates.csv
Stage 2 (--enrich): fetch each candidate page (robots-checked) and read the schema.org
         ClaimReview JSON-LD (claim text, verdict, date) -> data/interim/publisher_claimreviews.csv

Usage:
  python src/collection/collect_publisher_feeds.py                 # stage 1
  python src/collection/collect_publisher_feeds.py --enrich        # stage 2 on stage-1 output
  python src/collection/collect_publisher_feeds.py --publishers altnews boomlive --max-sitemaps 40
Check each site's terms yourself; this script only honours robots.txt and rate-limits.
"""
import argparse, csv, json, re, time, hashlib
from datetime import datetime, date, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser
import xml.etree.ElementTree as ET

import requests, yaml
from bs4 import BeautifulSoup
from dateutil import parser as dtparse

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config" / "events.yaml"
RAW = ROOT / "data" / "raw" / "publisher_feeds"
INTERIM = ROOT / "data" / "interim"
LOG = ROOT / "logs" / "collection_log_publishers.csv"   # new file: fixed schema
UA = "EDS-student-project/1.0 (academic research; metadata only)"
DELAY = 1.0

PUBLISHERS = {
    "altnews": "https://www.altnews.in",
    "boomlive": "https://www.boomlive.in",
    "quint": "https://www.thequint.com",
    "newschecker": "https://newschecker.in",
    "vishvas": "https://www.vishvasnews.com",
    "factly": "https://factly.in",
    "newsmeter": "https://newsmeter.in",
    "indiatoday": "https://www.indiatoday.in",
}
COMMON_SITEMAPS = ["/sitemap.xml", "/sitemap_index.xml", "/wp-sitemap.xml", "/post-sitemap.xml"]
LOG_FIELDS = ["timestamp_utc", "publisher", "stage", "url", "status", "n_items", "raw_file", "note"]

S = requests.Session(); S.headers["User-Agent"] = UA
_robots = {}

def log(**kw):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    new = not LOG.exists() or LOG.stat().st_size == 0
    kw.setdefault("timestamp_utc", datetime.now(timezone.utc).isoformat())
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS, restval="")
        if new: w.writeheader()
        w.writerow(kw)

def robots(base):
    """Fetch robots.txt with our own UA (urllib's default UA gets 403 from many sites, and
    RobotFileParser treats 403 as 'disallow everything'). Returns (parser, state)."""
    if base in _robots: return _robots[base]
    rp = RobotFileParser(); state = "ok"
    try:
        r = S.get(urljoin(base, "/robots.txt"), timeout=30)
        if r.status_code == 200:
            rp.parse(r.text.splitlines())
        elif r.status_code in (404, 410):
            rp.parse([])                      # no robots.txt = no restrictions
            state = "no_robots_txt"
        else:
            rp.disallow_all = True; state = f"robots_http_{r.status_code}"
    except requests.RequestException as e:
        rp.disallow_all = True; state = f"robots_error: {type(e).__name__}: {e}"
    _robots[base] = (rp, state)
    return _robots[base]

def allowed(url):
    p = urlparse(url); base = f"{p.scheme}://{p.netloc}"
    rp, state = robots(base)
    if rp.disallow_all or not (rp.last_checked or state == "no_robots_txt"):
        log(publisher=urlparse(url).netloc, stage="robots", url=url, status=state); return False
    try: return rp.can_fetch(UA, url)
    except Exception: return False

def get(url, publisher, stage, save_dir=None):
    if not allowed(url):
        log(publisher=publisher, stage=stage, url=url, status="blocked_by_robots"); return None
    time.sleep(DELAY)
    try:
        r = S.get(url, timeout=45); r.raise_for_status()
    except requests.RequestException as e:
        log(publisher=publisher, stage=stage, url=url, status=f"error: {e}"); return None
    raw_file = ""
    if save_dir:
        save_dir.mkdir(parents=True, exist_ok=True)
        raw_file = str((save_dir / (hashlib.md5(url.encode()).hexdigest()[:10] + ".xml")).relative_to(ROOT))
        (ROOT / raw_file).write_bytes(r.content)      # keep the original response
    log(publisher=publisher, stage=stage, url=url, status="ok", raw_file=raw_file)
    return r

# ---------- events / matching ----------
def load_events():
    ev = yaml.safe_load(open(CONFIG, encoding="utf-8"))["events"]
    today = date.today()
    for e in ev.values():
        e["_start"] = dtparse.parse(str(e["start_date"])).date() if e.get("start_date") else date(2000, 1, 1)
        e["_end"] = dtparse.parse(str(e["end_date"])).date() if e.get("end_date") else today
        e["_kw"] = [k for k in e.get("keywords", [])]
        e["_core"] = e.get("core_keywords") or e["_kw"]
        e["_neg"] = [k.lower() for k in e.get("negative_keywords", [])]
    return ev

def term_hits(text, terms, title=""):
    t = text.lower(); hits = []
    for k in terms:
        kl = k.lower()
        # all-caps acronyms (SIR, CJP, NEET): when a title exists, require the capitalised form
        # in it, so "Sir Ravindra Jadeja" doesn't match. Slug-only (sitemap) rows can't tell, so
        # check n_terms / matched_terms manually there.
        if title and k.isupper() and k.isascii() and len(k) <= 5:
            if re.search(r"(?<![A-Za-z0-9])" + re.escape(k) + r"(?![A-Za-z0-9])", title): hits.append(k)
            continue
        pat = r"(?<![a-z0-9])" + re.escape(kl) + r"(?![a-z0-9])" if kl.isascii() else re.escape(kl)
        if re.search(pat, t): hits.append(k)
    return hits

def slug_text(url):
    return re.sub(r"[-_/.]+", " ", urlparse(url).path)

def match_events(title, url, d, events, need_fc_hint=False):
    text = f"{title} {slug_text(url)}"
    out = []
    for eid, e in events.items():
        if d and not (e["_start"] <= d <= e["_end"]): continue
        if any(n in text.lower() for n in e["_neg"]): continue
        core = term_hits(text, e["_core"], title)
        if not core: continue                      # generic terms alone ("fact check", "viral video") never qualify
        hits = core + [h for h in term_hits(text, e["_kw"], title) if h not in core]
        out.append((eid, hits))
    return out

def to_date(s):
    try: return dtparse.parse(s).date()
    except Exception: return None

# ---------- discovery ----------
def find_feeds(base, pub, run_dir):
    feeds = set()
    r = get(base, pub, "homepage")
    if r is not None:
        soup = BeautifulSoup(r.text, "lxml")
        for l in soup.find_all("link", rel="alternate"):
            if l.get("type", "") in ("application/rss+xml", "application/atom+xml") and l.get("href"):
                feeds.add(urljoin(base, l["href"]))
    return sorted(feeds)

def parse_feed(xml_bytes):
    items = []
    try: root = ET.fromstring(xml_bytes)
    except ET.ParseError: return items
    strip = lambda t: t.split("}")[-1]
    for it in root.iter():
        if strip(it.tag) not in ("item", "entry"): continue
        d = {strip(c.tag): (c.text or "").strip() for c in it}
        link = d.get("link") or next((c.attrib.get("href") for c in it if strip(c.tag) == "link" and c.attrib.get("href")), "")
        items.append({"title": d.get("title", ""), "url": link,
                      "date": d.get("pubDate") or d.get("published") or d.get("updated", "")})
    return items

def walk_sitemaps(urls, pub, run_dir, max_sitemaps, since):
    seen, queue, entries, n = set(), list(urls), [], 0
    while queue and n < max_sitemaps:
        u = queue.pop(0)
        if u in seen: continue
        seen.add(u)
        r = get(u, pub, "sitemap", run_dir); n += 1
        if r is None: continue
        try: root = ET.fromstring(r.content)
        except ET.ParseError: continue
        strip = lambda t: t.split("}")[-1]
        if strip(root.tag) == "sitemapindex":
            for sm in root:
                loc = next((c.text.strip() for c in sm if strip(c.tag) == "loc"), None)
                lm = next((c.text.strip() for c in sm if strip(c.tag) == "lastmod"), None)
                lmd = to_date(lm) if lm else None
                if loc and (not lmd or lmd >= since): queue.append(loc)   # skip sitemaps untouched since window start
        else:
            for url in root:
                loc = next((c.text.strip() for c in url if strip(c.tag) == "loc"), None)
                lm = next((c.text.strip() for c in url if strip(c.tag) == "lastmod"), "")
                if loc: entries.append({"title": "", "url": loc, "date": lm})
    return entries

def stage1(args):
    events = load_events()
    since = min(e["_start"] for e in events.values())
    run_id = datetime.now().strftime("%Y%m%dT%H%M%S")
    INTERIM.mkdir(parents=True, exist_ok=True)
    out_csv = INTERIM / "publisher_candidates.csv"
    known = set()
    if out_csv.exists():
        known = {r["url"] for r in csv.DictReader(open(out_csv, encoding="utf-8"))}
    rows = []
    for pub in args.publishers:
        base = PUBLISHERS[pub]; run_dir = RAW / pub / run_id
        rp, rstate = robots(base)
        print(f"[{pub}] robots.txt: {rstate}")
        sm_urls = list(rp.site_maps() or []) if hasattr(rp, "site_maps") else []
        if args.probe_sitemaps:   # guessed common paths; each is robots-checked and 404s are just logged
            sm_urls += [urljoin(base, x) for x in COMMON_SITEMAPS if urljoin(base, x) not in sm_urls]
        items = []
        for f in find_feeds(base, pub, run_dir):
            r = get(f, pub, "feed", run_dir)
            if r is not None: items += parse_feed(r.content)
        items += walk_sitemaps(sm_urls, pub, run_dir, args.max_sitemaps, since)
        kept = 0
        for it in items:
            if not it["url"] or it["url"] in known: continue
            d = to_date(it["date"]) if it["date"] else None
            for eid, hits in match_events(it["title"], it["url"], d, events):
                rows.append({"publisher": pub, "event_id": eid, "url": it["url"], "title": it["title"],
                             "date": d.isoformat() if d else "", "date_source": "feed_or_lastmod",
                             "matched_terms": "|".join(hits), "n_terms": len(hits), "run_id": run_id})
                kept += 1
            known.add(it["url"])
        print(f"{pub}: {len(items)} items scanned, {kept} event matches  (see {LOG.name} for per-URL status)")
        log(publisher=pub, stage="summary", url=base, status="done", n_items=kept)
    new = not out_csv.exists()
    with open(out_csv, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["publisher","event_id","url","title","date","date_source","matched_terms","n_terms","run_id"])
        if new: w.writeheader()
        w.writerows(rows)
    print(f"Wrote {len(rows)} candidates -> {out_csv}. Review low n_terms rows manually.")

# ---------- stage 2: ClaimReview JSON-LD + page metadata ----------
def extract_claimreviews(html):
    soup = BeautifulSoup(html, "lxml"); found = []
    def walk(o):
        if isinstance(o, list): [walk(x) for x in o]
        elif isinstance(o, dict):
            t = o.get("@type"); t = t if isinstance(t, list) else [t]
            if "ClaimReview" in t:
                rating = o.get("reviewRating") or {}
                found.append({"claim_text": (o.get("claimReviewed") or "").strip(),
                              "original_verdict": (rating.get("alternateName") or "").strip(),
                              "review_date": o.get("datePublished", ""),
                              "review_url": o.get("url", "")})
            for v in o.values():
                if isinstance(v, (dict, list)): walk(v)
    for s_ in soup.find_all("script", type="application/ld+json"):
        try: walk(json.loads(s_.string or ""))
        except Exception: continue
    # the same page often repeats one ClaimReview (e.g. date with and without time): dedupe
    seen, out = set(), []
    for c in found:
        key = (c["claim_text"], c["original_verdict"], c["review_date"][:10])
        if key not in seen: seen.add(key); out.append(c)
    return out

def page_meta(html):
    """Title + publish date for pages WITHOUT ClaimReview (analysis / untagged fact-checks)."""
    soup = BeautifulSoup(html, "lxml")
    og = soup.find("meta", property="og:title")
    title = (og.get("content") if og and og.get("content") else (soup.title.string if soup.title else "")) or ""
    m = soup.find("meta", property="article:published_time")
    date_ = m.get("content", "") if m else ""
    if not date_:
        for s_ in soup.find_all("script", type="application/ld+json"):
            try:
                j = json.loads(s_.string or "")
                for o in (j if isinstance(j, list) else j.get("@graph", [j]) if isinstance(j, dict) else []):
                    if isinstance(o, dict) and o.get("datePublished"): date_ = o["datePublished"]; break
            except Exception: continue
            if date_: break
    return title.strip(), date_

FIELDS2 = ["publisher","event_id","url","page_title","page_date","claim_text","original_verdict",
           "review_date","review_url","has_claimreview","in_window","label_source","page_type","manual_verdict"]

def stage2(args):
    cand = INTERIM / "publisher_candidates.csv"
    out = INTERIM / "publisher_claimreviews.csv"
    done = set()
    if out.exists(): done = {r["url"] for r in csv.DictReader(open(out, encoding="utf-8"))}
    rows, seen_urls = [], set()
    for r in csv.DictReader(open(cand, encoding="utf-8")):
        if r["url"] in done or r["url"] in seen_urls: continue   # one fetch per URL
        seen_urls.add(r["url"]); rows.append(r)
    if args.limit: rows = rows[:args.limit]
    events = load_events()
    def in_window(eid, d):
        dd = to_date(d) if d else None; e = events.get(eid)
        return "" if not dd or not e else int(e["_start"] <= dd <= e["_end"])
    res = []
    for r in rows:
        resp = get(r["url"], r["publisher"], "enrich")
        if resp is None: continue
        title, pdate = page_meta(resp.text)
        crs = extract_claimreviews(resp.text)
        base = {"publisher": r["publisher"], "event_id": r["event_id"], "url": r["url"],
                "page_title": title, "page_date": pdate}
        if crs:
            for c in crs:
                res.append({**base, **c, "has_claimreview": 1, "label_source": "claimreview",
                            "in_window": in_window(r["event_id"], c["review_date"] or pdate)})
        else:   # may still be a fact-check the publisher didn't mark up -> code manually
            res.append({**base, "has_claimreview": 0, "label_source": "needs_manual",
                        "in_window": in_window(r["event_id"], pdate)})
    new = not out.exists()
    with open(out, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS2, restval="")
        if new: w.writeheader()
        w.writerows(res)
    n1 = sum(x["has_claimreview"] for x in res)
    print(f"Enriched {len(rows)} pages -> {out}\n  {n1} with ClaimReview, {len(res)-n1} need manual coding (page_type / manual_verdict)")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--publishers", nargs="+", default=list(PUBLISHERS), choices=list(PUBLISHERS))
    ap.add_argument("--max-sitemaps", type=int, default=60)
    ap.add_argument("--probe-sitemaps", action="store_true", help="also try common sitemap paths not listed in robots.txt")
    ap.add_argument("--enrich", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    stage2(a) if a.enrich else stage1(a)

if __name__ == "__main__":
    main()