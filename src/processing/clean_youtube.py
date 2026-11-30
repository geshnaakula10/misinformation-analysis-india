"""
Clean and prepare the raw YouTube data.

Run from anywhere:
    pip install pandas langdetect
    python src/processing/clean_youtube.py

Reads   data/raw/youtube/{videos,comments}.jsonl
Writes  data/processed/youtube/private/   (contains comment TEXT: keep out of git)
            comments_clean.csv   all cleaned comments with flags
            comments_sample.csv  balanced English sample for sentiment
        data/processed/youtube/public/    (no comment text: safe to commit)
            comments_public.csv  ids, timestamps, likes, flags, language label
            videos_clean.csv     video metadata, channel type, duration, is_short
            data_quality_report.md
        data/reference/channel_types_suggested.csv   (edit, save as channel_types.csv, re-run)

What it does
  1. drops duplicate comment/video ids and empty comments
  2. joins comments to video metadata, computes lag_days (comment time - video time)
  3. flags Shorts (duration <= --shorts-max-seconds) and the analysis window (--window-days)
  4. labels language (English / Hindi script / Hinglish / other / too short), only for
     in-window, non-Shorts comments (the ones that can enter the analysis)
  5. tags channel type (your manual file wins over the rule-based guess)
  6. draws a sample balanced across videos within each event, and equal-sized across events
"""
import argparse
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from langdetect import DetectorFactory, LangDetectException, detect_langs
    DetectorFactory.seed = 0
except ImportError:
    sys.exit("Missing dependency. Run: pip install langdetect")

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "youtube"
REF_DIR = ROOT / "data" / "reference"
REF_FILE = REF_DIR / "channel_types.csv"
OUT = ROOT / "data" / "processed" / "youtube"
PRIVATE, PUBLIC = OUT / "private", OUT / "public"

URL_RE = re.compile(r"https?://\S+|www\.\S+")
MENTION_RE = re.compile(r"@\S+")
WORD_RE = re.compile(r"[a-z']+")
DURATION_RE = re.compile(r"^P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$")

# Common romanised-Hindi words that are not ordinary English words.
HINGLISH = {
    # verbs / auxiliaries
    "hai", "hain", "h", "ho", "hu", "hoon", "hun", "hoga", "hogi", "honge", "hogya", "hogye", "hogaya",
    "hogaye", "tha", "thi", "gaya", "gayi", "raha", "rahi", "rahe", "rha", "rhi", "kar", "karo", "karna",
    "kiya", "karte", "karta", "karenge", "chahiye", "chahiy", "bol", "bola", "bolta", "bolte", "bolna",
    "dekho", "dekh", "suno", "sun", "samajh", "samjha", "milega", "aao", "aaya", "aya",
    # pronouns / particles
    "hum", "humne", "aap", "aapne", "tum", "tumne", "tumhe", "tumhare", "yeh", "ye", "woh", "wo", "mera",
    "meri", "tera", "apna", "apni", "isko", "usko", "inko", "unko", "iska", "uska", "unka", "mujhe",
    "ka", "ki", "ke", "ko", "ji", "bhi", "toh", "hi",
    # common words
    "nahi", "nahin", "nhi", "nahe", "nai", "kya", "kyun", "kyu", "kyunki", "kaise", "kese", "kitne",
    "kitna", "kaha", "kahan", "yaha", "yahan", "yha", "bhai", "wala", "wale", "wali", "vale", "bahut",
    "bohot", "buhat", "sab", "kuch", "aur", "lekin", "magar", "abhi", "sirf", "desh", "sahi", "shi",
    "galat", "achi", "achha", "accha", "dono", "logo", "liye", "isliye", "jab", "tab", "agar", "phir",
    "jhoot", "sach", "kam", "pura", "bilkul",
}
# "hi" is also an English greeting; it only counts as one marker among several, never alone.

CHANNEL_RULES = [  # first match wins; this is only a suggestion for manual review
    ("fact_check", r"fact[\s-]?check|factly|newschecker|vishvas|alt ?news|boom ?live|fact crescendo|webqoof|pib fact"),
    ("party_official", r"bharatiya janata|\bbjp\b|congress|\binc\b|rahul gandhi|narendra modi|\bpib\b|election commission|lok sabha|rajya sabha|\baap\b|aam aadmi"),
    ("news", r"news|ndtv|india today|times now|wion|firstpost|the hindu|republic|cnn|\babp\b|aaj ?tak|zee|\bpti\b|\bani\b|\bdd\b|cnbc|hindustan times|indian express|mirror now|tv9|\btak\b|the wire|scroll|print|quint|express|network"),
]


def parse_duration(s):
    m = DURATION_RE.match(str(s)) if s is not None else None
    if not m:
        return np.nan
    d, h, mi, sec = (int(x) if x else 0 for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + sec


def classify_language(text):
    """Heuristic label. Validate it on your hand-labelled sample before trusting it."""
    t = MENTION_RE.sub(" ", URL_RE.sub(" ", text))
    letters = [ch for ch in t if ch.isalpha()]
    if not letters:
        return "no_text"
    if sum("\u0900" <= ch <= "\u097f" for ch in letters) / len(letters) >= 0.3:
        return "hindi_script"
    if sum(ch.isascii() for ch in letters) / len(letters) < 0.7:
        return "other_script"
    words = WORD_RE.findall(t.lower())
    if len(words) < 3:
        return "too_short"
    markers = sum(w in HINGLISH for w in words)
    if markers >= 2 or markers / len(words) >= 0.15:
        return "hinglish"
    try:
        top = detect_langs(t[:300])[0]
    except LangDetectException:
        return "other_latin"
    return "en" if top.lang == "en" and top.prob >= 0.8 else "other_latin"


def suggest_channel_type(name):
    for label, pattern in CHANNEL_RULES:
        if re.search(pattern, str(name), re.IGNORECASE):
            return label
    return "other"


def allocate(available, budget):
    """Spread `budget` as evenly as possible over videos, capped by what each has."""
    alloc, remaining = {}, budget
    items = sorted(available.items(), key=lambda kv: kv[1])
    for i, (vid, avail) in enumerate(items):
        take = min(avail, remaining // (len(items) - i))
        alloc[vid] = take
        remaining -= take
    return alloc


def md_table(df):
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for _, row in df.iterrows():
        lines.append("| " + " | ".join(str(x) for x in row) + " |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--window-days", type=float, default=14, help="keep comments within N days of the video")
    ap.add_argument("--per-event", type=int, default=2000, help="sample size per event for sentiment")
    ap.add_argument("--shorts-max-seconds", type=int, default=60)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    for p in (PRIVATE, PUBLIC, REF_DIR):
        p.mkdir(parents=True, exist_ok=True)

    # ---------- load ----------
    v = pd.read_json(RAW / "videos.jsonl", lines=True, convert_dates=False, dtype=False)
    c = pd.read_json(RAW / "comments.jsonl", lines=True, convert_dates=False, dtype=False)
    n_raw = c.groupby("event_id").size().rename("raw_comments")

    # ---------- de-duplicate and drop empties ----------
    v = v.drop_duplicates("video_id").copy()
    c = c.drop_duplicates("comment_id").copy()
    n_dedup = c.groupby("event_id").size().rename("after_dedup")
    c["text"] = c["text"].fillna("").astype(str).str.strip()
    c = c[c["text"].str.len() > 0].copy()
    n_nonempty = c.groupby("event_id").size().rename("after_empty_drop")

    # ---------- videos ----------
    v["duration_s"] = v["duration"].map(parse_duration)
    v["is_short"] = v["duration_s"].le(args.shorts_max_seconds).fillna(False)
    v["video_published_at"] = pd.to_datetime(v["published_at"], utc=True, errors="coerce")

    # ---------- channel types ----------
    ch = (c.merge(v[["video_id", "channel_id", "channel_title"]], on="video_id", how="left")
            .groupby(["channel_id", "channel_title"])
            .agg(videos_with_comments=("video_id", "nunique"), comments=("comment_id", "size"))
            .reset_index().sort_values("comments", ascending=False))
    ch["suggested_type"] = ch["channel_title"].map(suggest_channel_type)
    ch["channel_type"] = ""
    ch[["channel_id", "channel_title", "videos_with_comments", "comments", "suggested_type", "channel_type"]].to_csv(
        REF_DIR / "channel_types_suggested.csv", index=False)
    manual = {}
    if REF_FILE.exists():
        ref = pd.read_csv(REF_FILE, dtype=str).fillna("")
        manual = dict(zip(ref["channel_id"], ref["channel_type"]))
    v["channel_type"] = [manual.get(cid) or suggest_channel_type(t) for cid, t in zip(v["channel_id"], v["channel_title"])]
    v["channel_type_source"] = np.where(v["channel_id"].isin([k for k, t in manual.items() if t]), "manual", "rule")

    # ---------- join comments to videos ----------
    vcols = ["video_id", "title", "channel_id", "channel_title", "channel_type", "video_published_at",
             "duration_s", "is_short", "view_count", "comment_count"]
    c = c.merge(v[vcols].rename(columns={"title": "video_title", "view_count": "video_views",
                                          "comment_count": "video_comment_count"}),
                on="video_id", how="left", validate="m:1")
    n_unmatched = int(c["video_title"].isna().sum())
    c = c[c["video_title"].notna()].copy()

    c["comment_ts"] = pd.to_datetime(c["published_at"], utc=True, errors="coerce")
    c["lag_days"] = (c["comment_ts"] - c["video_published_at"]).dt.total_seconds() / 86400
    c["in_window"] = c["lag_days"].between(0, args.window_days)

    # ---------- language (only comments that can enter the analysis) ----------
    c["lang_label"] = "not_evaluated"
    todo = c.index[c["in_window"] & ~c["is_short"]]
    print(f"Detecting language for {len(todo):,} in-window, non-Shorts comments ...")
    labels = []
    for i, text in enumerate(c.loc[todo, "text"], 1):
        labels.append(classify_language(text))
        if i % 50000 == 0:
            print(f"  {i:,} done")
    c.loc[todo, "lang_label"] = labels

    # ---------- balanced sample ----------
    rng = np.random.default_rng(args.seed)
    eligible = c[c["in_window"] & ~c["is_short"] & (c["lang_label"] == "en")]
    parts = []
    for event, g in eligible.groupby("event_id"):
        avail = g.groupby("video_id").size().to_dict()
        alloc = allocate(avail, args.per_event)
        for vid, k in alloc.items():
            if k > 0:
                parts.append(g[g["video_id"] == vid].sample(n=k, random_state=int(rng.integers(1e9))))
    sample = pd.concat(parts) if parts else eligible.head(0)

    # ---------- write ----------
    text_cols = ["comment_id", "video_id", "event_id", "text", "published_at", "like_count", "reply_count",
                 "lag_days", "in_window", "is_short", "lang_label", "channel_id", "channel_title",
                 "channel_type", "video_title", "video_published_at", "comment_order", "collected_at"]
    c[[x for x in text_cols if x in c.columns]].to_csv(PRIVATE / "comments_clean.csv", index=False)
    sample[[x for x in text_cols if x in sample.columns]].to_csv(PRIVATE / "comments_sample.csv", index=False)

    public_cols = [x for x in text_cols if x not in ("text", "video_title", "channel_title")]
    pub = c[[x for x in public_cols if x in c.columns]].copy()
    pub["in_sample"] = pub["comment_id"].isin(set(sample["comment_id"]))
    pub.to_csv(PUBLIC / "comments_public.csv", index=False)
    v_out = v.drop(columns=["description", "published_at"], errors="ignore")
    v_out.to_csv(PUBLIC / "videos_clean.csv", index=False)

    # ---------- data-quality report ----------
    ev = pd.concat([n_raw, n_dedup, n_nonempty], axis=1).fillna(0).astype(int)
    ev["in_window"] = c[c["in_window"]].groupby("event_id").size()
    ev["shorts_in_window"] = c[c["in_window"] & c["is_short"]].groupby("event_id").size()
    ev["en_eligible"] = eligible.groupby("event_id").size()
    ev["sample"] = sample.groupby("event_id").size()
    ev = ev.fillna(0).astype(int).reset_index()

    lang = (c[c["lang_label"] != "not_evaluated"].groupby(["event_id", "lang_label"]).size()
            .unstack(fill_value=0))
    lang_share = (lang.div(lang.sum(axis=1), axis=0) * 100).round(1).reset_index()

    conc = []
    for event, g in c.groupby("event_id"):
        sizes = g.groupby("video_id").size().sort_values(ascending=False)
        conc.append({"event_id": event, "videos_with_comments": len(sizes),
                     "top1_share_%": round(100 * sizes.iloc[0] / sizes.sum(), 1),
                     "top10_share_%": round(100 * sizes.head(10).sum() / sizes.sum(), 1)})
    conc = pd.DataFrame(conc)

    types = (v[v["video_id"].isin(c["video_id"])].groupby(["channel_type", "channel_type_source"])
             .size().rename("videos").reset_index())

    report = [
        "# YouTube data-quality report", "",
        f"Window: comments within {args.window_days:g} days of their video. "
        f"Shorts: duration <= {args.shorts_max_seconds}s. Sample: {args.per_event} per event, spread evenly over videos "
        f"(seed {args.seed}).", "",
        f"Comments with no matching video: {n_unmatched}", "",
        "## Row counts per event", md_table(ev), "",
        "## Language label (% of in-window, non-Shorts comments)", md_table(lang_share), "",
        "Labels are heuristic (script share, Hinglish word list, langdetect). Validate on the hand-labelled sample.", "",
        "## Concentration of comments in videos", md_table(conc), "",
        "## Channel types of videos with comments", md_table(types), "",
        "Types come from a rule-based guess unless you supplied data/reference/channel_types.csv. "
        "Review data/reference/channel_types_suggested.csv.", "",
    ]
    (PUBLIC / "data_quality_report.md").write_text("\n".join(report), encoding="utf-8")

    print("\n" + "\n".join(report))
    print(f"\nWrote private files to {PRIVATE} and public files to {PUBLIC}")


if __name__ == "__main__":
    main()

