"""
Build the cleaned fact-check dataset from three inputs:
  1. data/interim/publisher_claimreviews.csv   (publisher collector, rows with ClaimReview)
  2. data/interim/manual_coding.csv            (optional: your two coders' columns A and B)
  3. data/raw/factchecks/**/page_*.json        (Google Fact Check API raw pulls)

Output: data/clean/factcheck_dataset.csv  (+ data/interim/manual_disagreements.csv)
Original verdicts are always preserved next to the normalised label.

Run:  python src/processing/build_factcheck_dataset.py
"""
import glob, json, re, sys, difflib, html
from pathlib import Path
from urllib.parse import urlparse
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "collection"))
from collect_publisher_feeds import load_events, to_date, match_events, PUBLISHERS   # reuse window + keyword logic

INTERIM, CLEAN = ROOT / "data" / "interim", ROOT / "data" / "clean"
PRIORITY = {"claimreview": 0, "manual": 1, "google_api": 2}
NEAR_DUP = 0.80          # claim-text similarity
SLUG_DUP, SLUG_DAYS = 0.70, 14   # URL-slug similarity within N days (catches cross-language versions)
LANG_DIRS = {"hindi","english","assamese","bangla","bengali","telugu","gujarati","marathi","urdu","punjabi","tamil","malayalam","kannada","odia","nepali"}

# ---------- verdict normalisation (documented scheme) ----------
# Order matters: caveated-false labels are tested before plain "false".
RULES = [
    ("Misleading",  ["mostly false", "misleading", "missing context", "out of context", "भ्रामक"]),
    ("Partly true", ["half true", "half-true", "partly", "partially", "आंशिक", "आधा सच"]),
    ("False",       ["false", "fake", "incorrect", "fabricated", "satire", "फर्जी", "झूठ", "गलत"]),
    ("True",        ["true", "correct", "accurate", "सच"]),
]
def norm_verdict(v):
    k = re.sub(r"\s+", " ", str(v or "").strip().lower())
    if not k or k == "nan": return "Unverified/Other"
    for label, keys in RULES:
        if any(x in k for x in keys): return label
    return "Unverified/Other"

def _segs(u):
    return [x for x in urlparse(str(u).strip()).path.split("/") if x]

def has_lang_dir(u):
    sg = _segs(u); return bool(sg) and sg[0].lower() in LANG_DIRS

def canon_url(u):
    p = urlparse(str(u).strip()); sg = _segs(u)
    if sg and sg[0].lower() in LANG_DIRS: sg = sg[1:]          # /hindi/<slug>, /telugu/<section>/<slug> -> same article family
    return p.netloc.lower().removeprefix("www.") + "/" + "/".join(sg).lower()

def slug_of(u):
    sg = _segs(u); return (sg[-1] if sg else "").replace("-", " ").lower()

PUB_DOMAIN = {k: urlparse(v).netloc.removeprefix("www.") for k, v in PUBLISHERS.items()}
def canon_pub(x):
    x = str(x).strip().lower().removeprefix("www.")
    return PUB_DOMAIN.get(x, x)           # "altnews" and "altnews.in" -> altnews.in

def lang_of(text, default=""):
    return default or ("hi" if re.search(r"[\u0900-\u097F]", str(text)) else "en")

def in_window(ev, eid, d):
    dd = to_date(str(d)) if d and str(d) != "nan" else None
    return None if not dd else int(ev[eid]["_start"] <= dd <= ev[eid]["_end"])

# ---------- loaders ----------
def load_publisher(ev):
    p = INTERIM / "publisher_claimreviews.csv"
    if not p.exists(): return pd.DataFrame()
    d = pd.read_csv(p); d = d[d.label_source == "claimreview"].copy()
    d["date"] = d.review_date.fillna(d.page_date)
    d["source"], d["label_src"], d["language"] = "publisher_site", "claimreview", ""
    return d[["event_id", "publisher", "claim_text", "original_verdict", "date", "url", "source", "label_src", "language"]]

def load_manual(ev):
    p = INTERIM / "manual_coding.csv"
    if not p.exists(): return pd.DataFrame()
    m = pd.read_csv(p, dtype=str).fillna("")
    need = {"page_type_A", "verdict_A", "page_type_B", "verdict_B"}
    if not need <= set(m.columns): return pd.DataFrame()
    for c in ("page_type_A", "page_type_B"): m[c] = m[c].str.strip().str.lower()   # "Claim_Factcheck" == "claim_factcheck"
    nv = lambda x: norm_verdict(x) if str(x).strip() else ""
    m["vA"], m["vB"] = m.verdict_A.map(nv), m.verdict_B.map(nv)                      # "FALSE" == "False" == "false"
    m = m[(m.page_type_A != "") & (m.page_type_B != "")]
    if m.empty: print("manual_coding.csv has no rows coded by both coders yet - skipped"); return pd.DataFrame()
    from sklearn.metrics import cohen_kappa_score
    def kappa(a, b):
        keep = (a != "") & (b != ""); a, b = a[keep], b[keep]
        if len(a) < 2 or len(set(a) | set(b)) < 2:
            return "undefined (need 2+ rows and 2+ different labels; code more rows)"
        return f"{cohen_kappa_score(a, b):.2f} (n={len(a)})"
    print(f"Manual coding: {len(m)} rows coded by both | page_type kappa = {kappa(m.page_type_A, m.page_type_B)} "
          f"| exact agreement = {(m.page_type_A == m.page_type_B).mean():.0%}")
    both = m[(m.page_type_A == "claim_factcheck") & (m.page_type_B == "claim_factcheck")]
    print(f"                verdict kappa = {kappa(both.vA, both.vB)}")
    agreed = both[both.vA == both.vB]
    bad = m[~m.index.isin(agreed.index) & ((m.page_type_A != m.page_type_B) | (m.page_type_A == "claim_factcheck"))]
    bad.drop(columns=["vA", "vB"]).to_csv(INTERIM / "manual_disagreements.csv", index=False)
    print(f"                {len(agreed)} agreed fact-checks used; {len(bad)} disagreements -> manual_disagreements.csv (adjudicate, then re-run)")
    out = agreed.rename(columns={"page_title": "claim_text", "page_date": "date"}).copy()
    out["original_verdict"] = out.verdict_A
    out["source"], out["label_src"], out["language"] = "publisher_site", "manual", ""
    return out[["event_id", "publisher", "claim_text", "original_verdict", "date", "url", "source", "label_src", "language"]]

def load_api(ev):
    rows = []; dropped = 0
    for f in glob.glob(str(ROOT / "data/raw/factchecks/*/*/*/*/page_*.json")):
        parts = Path(f).parts; eid, lang = parts[-5], parts[-4]
        if eid not in ev: continue
        for c in json.load(open(f, encoding="utf-8")).get("claims", []):
            for r in c.get("claimReview", []):
                d = r.get("reviewDate") or c.get("claimDate")
                if in_window(ev, eid, d) != 1: dropped += 1; continue      # undated or outside the event window
                rows.append({"event_id": eid, "publisher": r.get("publisher", {}).get("site", ""),
                             "claim_text": c.get("text", ""), "original_verdict": r.get("textualRating", ""),
                             "date": d, "url": r.get("url", ""), "source": "google_api", "label_src": "google_api", "language": lang})
    print(f"Google API: {len(rows)} in-window review rows ({dropped} outside window / undated dropped)")
    return pd.DataFrame(rows)

# ---------- near-duplicate flagging (flag, never delete) ----------
def flag_near_dups(df):
    df["near_dup_group"] = ""; df["dup_group_size"] = 1
    for eid, g in df.groupby("event_id"):
        idx = list(g.index)
        txt = {i: re.sub(r"\W+", " ", str(df.at[i, "claim_text"]).lower()).strip() for i in idx}
        slug = {i: slug_of(df.at[i, "url"]) for i in idx}
        dt = {i: pd.to_datetime(df.at[i, "date"], errors="coerce", utc=True) for i in idx}
        parent = {i: i for i in idx}
        def find(x):
            while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
            return x
        def similar(a_, b_, thr):
            sm = difflib.SequenceMatcher(None, a_, b_)
            return sm.real_quick_ratio() >= thr and sm.quick_ratio() >= thr and sm.ratio() >= thr
        for a in range(len(idx)):
            for b in range(a + 1, len(idx)):
                i, j = idx[a], idx[b]; hit = False
                if txt[i] and txt[j] and similar(txt[i], txt[j], NEAR_DUP): hit = True
                if not hit and slug[i] and slug[j] and pd.notna(dt[i]) and pd.notna(dt[j]) \
                        and abs((dt[i] - dt[j]).days) <= SLUG_DAYS and similar(slug[i], slug[j], SLUG_DUP): hit = True
                if hit: parent[find(i)] = find(j)
        roots = {i: find(i) for i in idx}; sizes = pd.Series(roots).value_counts()
        for i, r in roots.items():
            if sizes[r] > 1: df.at[i, "near_dup_group"] = f"{eid}_G{r}"; df.at[i, "dup_group_size"] = int(sizes[r])
    return df

def main():
    ev = load_events()
    parts = [x for x in (load_publisher(ev), load_manual(ev), load_api(ev)) if not x.empty]
    df = pd.concat(parts, ignore_index=True)
    df["claim_text"] = df.claim_text.fillna("").map(html.unescape)       # "&#039;" -> "'" (otherwise duplicates look different)
    df["publisher"] = df.publisher.map(canon_pub)
    df["canon_url"] = df.url.map(canon_url)
    df["prio"] = df.label_src.map(PRIORITY)
    df = df.sort_values("prio", kind="stable")
    # An API row and a publisher row for the same article are the same record: keep the publisher's.
    df["claim_key"] = df.claim_text.fillna("").str.lower().str.replace(r"\W+", " ", regex=True).str.strip()
    non_api = set(zip(df[df.source != "google_api"].event_id, df[df.source != "google_api"].canon_url))
    seen_by = df.groupby(["event_id", "canon_url"]).source.agg(lambda s: "+".join(sorted(set(s))))
    api_dup = df.source.eq("google_api") & pd.Series([(e, u) in non_api for e, u in zip(df.event_id, df.canon_url)], index=df.index)
    df = df[~api_dup]
    # Language versions of one article (/hindi/<slug>, /telugu/..., /english/...) are one claim, not several.
    # Keep the best-sourced record (publisher ClaimReview > manual coding > API), then the non-prefixed URL,
    # so a publisher's own verdict is never overwritten by a coder's label on a translated twin.
    df["lang_dir"] = df.url.map(has_lang_dir)
    df["_nodate"] = df.date.isna()
    df = df.sort_values(["prio", "lang_dir", "_nodate"], kind="stable")
    multi = df.groupby(["event_id", "canon_url"]).url.transform("nunique") > 1
    tr_dup = multi & df.duplicated(["event_id", "canon_url"], keep="first")
    print(f"Dropped {int(tr_dup.sum())} language-version duplicates (same article, different language path)")
    df = df[~tr_dup]
    df = df.drop_duplicates(["event_id", "canon_url", "claim_key"]).copy()
    df["sources_seen"] = [seen_by[(e, u)] for e, u in zip(df.event_id, df.canon_url)]
    df["normalised_verdict"] = df.original_verdict.map(norm_verdict)
    df["verdict_binary"] = df.normalised_verdict.map(lambda v: "False" if v == "False" else "Not fully false" if v in ("Misleading", "Partly true", "True") else "Other")
    df["language"] = [lang_of(t, l) for t, l in zip(df.claim_text, df.language)]
    df["kw_match"] = [int(any(e == x for x, _ in match_events(str(t), u, to_date(str(d)), ev))) for e, t, u, d in zip(df.event_id, df.claim_text, df.url, df.date)]
    df["review_date"] = pd.to_datetime(df.date, errors="coerce", utc=True).dt.tz_localize(None).dt.date
    df = df.sort_values(["event_id", "review_date"]).reset_index(drop=True)
    df = flag_near_dups(df)
    df["claim_id"] = [f"{e}_{i:04d}" for i, e in zip(df.groupby("event_id").cumcount() + 1, df.event_id)]
    cols = ["claim_id", "event_id", "claim_text", "publisher", "original_verdict", "normalised_verdict", "verdict_binary",
            "label_src", "sources_seen", "review_date", "language", "url", "kw_match", "near_dup_group", "dup_group_size"]
    CLEAN.mkdir(parents=True, exist_ok=True); df[cols].to_csv(CLEAN / "factcheck_dataset.csv", index=False, encoding="utf-8")

    print(f"\nWrote {len(df)} records -> data/clean/factcheck_dataset.csv\n")
    print("Records per event x source:\n", df.groupby(["event_id", "sources_seen"]).size().to_string())
    print("\nNormalised verdict per event:\n", pd.crosstab(df.event_id, df.normalised_verdict).to_string())
    print("\nPublisher x event (check this before comparing verdicts across events):\n", pd.crosstab(df.publisher, df.event_id).to_string())
    print("\nkw_match=0 rows (review relevance):", int((df.kw_match == 0).sum()), "| rows in near-duplicate groups:", int((df.dup_group_size > 1).sum()))
    unmapped = df[df.normalised_verdict == "Unverified/Other"].original_verdict.value_counts()
    if len(unmapped): print("\nVerdict labels mapped to Unverified/Other (check the rules):\n", unmapped.to_string())

if __name__ == "__main__":
    main()