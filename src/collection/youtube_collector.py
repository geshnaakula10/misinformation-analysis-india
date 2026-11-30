"""
YouTube collector: videos + top-level comments for the three events.

Setup:
    pip install requests python-dotenv
    Put YOUTUBE_API_KEY=your_key in a .env file at the repo root (never commit it).

Run (from the repo root; works from any directory):
    python src/collection/youtube_collector.py --event neet_cjp --max-videos 40 --max-comments 500
    python src/collection/youtube_collector.py --event all

Output (one JSONL per table, append-only, safe to re-run), always under the repo root:
    data/raw/youtube/videos.jsonl
    data/raw/youtube/comments.jsonl
    data/raw/youtube/collection_log.jsonl

Quota (default 10,000 units/day): search.list = 100, videos.list = 1,
commentThreads.list = 1 per page of up to 100 comments.
"""
import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv optional; real environment variables still work
    load_dotenv = None

# Repo root = two levels above src/collection/, so paths don't depend on the cwd.
ROOT = Path(__file__).resolve().parents[2]
if load_dotenv:
    load_dotenv(ROOT / ".env", override=True)

API = "https://www.googleapis.com/youtube/v3"
KEY = os.environ.get("GOOGLE_FACTCHECK_API_KEY")
RAW = ROOT / "data" / "raw" / "youtube"

# Videos that look like fact-checks/debunks. Used to make sure they get comments pulled
# even when they have few comments (needed for the before/after fact-check test, H4).
FACTCHECK_RE = re.compile(
    r"fact[\s-]?check|factcheck|debunk|rumou?rs?|fake news|misleading|viral claim|"
    r"pib fact|फैक्ट|फर्जी|झूठ|alt ?news|boom ?live|factly|newschecker|vishvas|fact chawpal",
    re.IGNORECASE,
)


def is_factcheck_candidate(v):
    return bool(FACTCHECK_RE.search(f"{v.get('title') or ''} {v.get('channel_title') or ''}"))

# Windows and keywords: confirm in the pilot and record in the collection log.
EVENTS = {
    "neet_cjp": {
        "after": "2026-05-03T00:00:00Z",
        "before": "2026-09-06T00:00:00Z",
        "queries": [
            "NEET UG 2026 paper leak",
            "Cockroach Janta Party protest",
            "CJP Jantar Mantar NEET",
            "CJP march to Parliament",
            "NEET paper leak fact check",
        ],
    },
    "sir_13crore": {
        # "13 crore" first appears in coverage in early Sept 2026 (draft-roll totals across
        # ~30 states/UTs); political peak ~24-28 Sept. Start 1 Sept to keep a short pre-spike baseline.
        "after": "2026-09-01T00:00:00Z",
        "before": "2026-11-29T00:00:00Z",   # collection date; adjust if you collect later
        "queries": [
            "SIR 13 crore voters deleted",
            "13 crore voters ASDD Election Commission",
            "SIR voter deletion Congress BJP",
            "Special Intensive Revision electoral roll",
            "SIR vote chori Rahul Gandhi",
        ],
    },
    "sindoor": {
        "after": "2025-05-06T00:00:00Z",
        "before": "2025-06-01T00:00:00Z",
        "queries": [
            "Operation Sindoor",
            "Operation Sindoor fact check",
            "Operation Sindoor fake video",
            "Operation Sindoor Pakistan claims",
            "Operation Sindoor Rafale",
        ],
    },
}


class QuotaExceeded(Exception):
    pass


def now():
    return datetime.now(timezone.utc).isoformat()


def call(endpoint, params, retries=4):
    params = {**params, "key": KEY}
    last_transient = None
    for attempt in range(retries):
        r = requests.get(f"{API}/{endpoint}", params=params, timeout=30)
        if r.status_code == 200:
            return r.json()
        reason = ""
        try:
            reason = r.json()["error"]["errors"][0]["reason"]
        except Exception:
            pass
        if reason in ("quotaExceeded", "dailyLimitExceeded"):
            raise QuotaExceeded(reason)
        if reason in ("commentsDisabled", "videoNotFound", "forbidden"):
            return {"_error": reason}
        if reason in ("processingFailure", "backendError") or r.status_code >= 500 or r.status_code == 429:
            last_transient = reason or str(r.status_code)
            time.sleep(2 ** attempt)
            continue
        raise RuntimeError(f"{endpoint} {r.status_code}: {r.text[:300]}")
    if last_transient:
        # Still failing after retries: report it instead of crashing, so callers keep what they have.
        return {"_error": last_transient}
    raise RuntimeError(f"{endpoint}: retries exhausted")


def read_ids(path, field):
    if not path.exists():
        return set()
    with path.open(encoding="utf-8") as f:
        return {json.loads(line)[field] for line in f if line.strip()}


def append(path, rows):
    with path.open("a", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def search_videos(event, cfg, pages_per_query=2):
    """Return {video_id: query} for one event."""
    found = {}
    for q in cfg["queries"]:
        token = None
        for _ in range(pages_per_query):
            params = {
                "part": "snippet", "type": "video", "q": q, "maxResults": 50,
                "publishedAfter": cfg["after"], "publishedBefore": cfg["before"],
                "regionCode": "IN", "relevanceLanguage": "en", "order": "relevance",
            }
            if token:
                params["pageToken"] = token
            data = call("search", params)
            for item in data.get("items", []):
                found.setdefault(item["id"]["videoId"], q)
            token = data.get("nextPageToken")
            if not token:
                break
    return found


def video_details(ids):
    rows = []
    ids = list(ids)
    for i in range(0, len(ids), 50):
        data = call("videos", {"part": "snippet,statistics,contentDetails",
                               "id": ",".join(ids[i:i + 50])})
        for v in data.get("items", []):
            s, st = v["snippet"], v.get("statistics", {})
            rows.append({
                "video_id": v["id"],
                "title": s.get("title"),
                "description": s.get("description"),
                "channel_id": s.get("channelId"),
                "channel_title": s.get("channelTitle"),
                "published_at": s.get("publishedAt"),
                "default_language": s.get("defaultLanguage"),
                "default_audio_language": s.get("defaultAudioLanguage"),
                "duration": v.get("contentDetails", {}).get("duration"),
                "view_count": int(st.get("viewCount", 0)),
                "like_count": int(st.get("likeCount", 0)),
                "comment_count": int(st.get("commentCount", 0)),
                "url": f"https://www.youtube.com/watch?v={v['id']}",
            })
    return rows


def video_comments(video_id, event, cap, order="time", info=None):
    """Top-level comments only, up to `cap`. order="time" is newest first; "relevance" is most-liked first."""
    out, token = [], None
    while len(out) < cap:
        params = {"part": "snippet", "videoId": video_id, "maxResults": 100,
                  "order": order, "textFormat": "plainText"}
        if token:
            params["pageToken"] = token
        data = call("commentThreads", params)
        if "_error" in data:
            if info is not None:
                info["error"] = data["_error"]
            break
        for item in data.get("items", []):
            c = item["snippet"]["topLevelComment"]["snippet"]
            out.append({
                "comment_id": item["id"],
                "video_id": video_id,
                "event_id": event,
                "text": c.get("textDisplay"),
                "published_at": c.get("publishedAt"),
                "like_count": c.get("likeCount", 0),
                "reply_count": item["snippet"].get("totalReplyCount", 0),
                "comment_order": order,
                "collected_at": now(),
            })
        token = data.get("nextPageToken")
        if not token:
            break
    return out[:cap]


def deep_pull(event, n_videos, cap, order, vpath, cpath, lpath):
    """Re-pull (almost) the full comment history of the event's most-discussed videos.
    Only comments not already stored are appended, and finished videos are recorded so
    re-runs skip them. Costs ~1 quota unit per 100 comments."""
    deep_path = RAW / "deep_done.jsonl"
    deep_done = read_ids(deep_path, "video_id")
    have_comments = read_ids(cpath, "video_id") if cpath.exists() else set()
    seen_comments = read_ids(cpath, "comment_id") if cpath.exists() else set()
    videos = [json.loads(l) for l in vpath.open(encoding="utf-8")]
    pool = [v for v in videos if v["event_id"] == event and v["video_id"] in have_comments]
    pool.sort(key=lambda v: v["comment_count"], reverse=True)
    added = 0
    for v in pool[:n_videos]:
        if v["video_id"] in deep_done:
            continue
        info = {}
        rows = [r for r in video_comments(v["video_id"], event, cap, order, info)
                if r["comment_id"] not in seen_comments]
        append(cpath, rows)
        seen_comments.update(r["comment_id"] for r in rows)
        added += len(rows)
        append(deep_path, [{"video_id": v["video_id"], "event_id": event, "new_comments": len(rows),
                            "cap": cap, "stopped_early": info.get("error"), "run_at": now()}])
        note = f" (stopped early: {info['error']})" if info.get("error") else ""
        print(f"  deep {v['video_id']}: +{len(rows)} comments{note}")
    append(lpath, [{"event_id": event, "run_at": now(), "deep_videos": n_videos,
                    "deep_cap": cap, "deep_comments_new": added}])
    return added


def run_event(event, max_videos, max_comments, min_comments, per_channel, max_factcheck, order,
              deep_videos=0, deep_cap=40000, deep_only=False):
    cfg = EVENTS[event]
    RAW.mkdir(parents=True, exist_ok=True)
    vpath, cpath, lpath = RAW / "videos.jsonl", RAW / "comments.jsonl", RAW / "collection_log.jsonl"
    if deep_only:
        # No search, no normal pass: spend quota only on the deep pull of already-collected videos.
        extra = deep_pull(event, deep_videos, deep_cap, order, vpath, cpath, lpath)
        print(f"[{event}] deep pull added {extra} comments")
        return
    seen_videos = read_ids(vpath, "video_id")
    done_comment_videos = {json.loads(l)["video_id"] for l in cpath.open(encoding="utf-8")} if cpath.exists() else set()

    found = search_videos(event, cfg)
    new_ids = [v for v in found if v not in seen_videos]
    details = video_details(new_ids)
    for d in details:
        d["event_id"] = event
        d["matched_query"] = found[d["video_id"]]
        d["collected_at"] = now()
    append(vpath, details)

    # Pull comments for the most-discussed videos of this event (existing + new).
    all_event_videos = []
    with vpath.open(encoding="utf-8") as f:
        for line in f:
            v = json.loads(line)
            if v["event_id"] == event:
                all_event_videos.append(v)
    ranked = sorted(all_event_videos, key=lambda v: v["comment_count"], reverse=True)

    # Main pass: most-discussed videos, with a per-channel cap so no channel dominates.
    targets, per_chan = [], {}
    for v in ranked:
        if len(targets) >= max_videos:
            break
        if v["comment_count"] < min_comments:
            continue
        ch = v["channel_id"]
        if per_chan.get(ch, 0) >= per_channel:
            continue
        per_chan[ch] = per_chan.get(ch, 0) + 1
        targets.append(v)

    # Fact-check pass: always include fact-check-like videos, even with few comments.
    chosen = {v["video_id"] for v in targets}
    fc = [v for v in ranked if is_factcheck_candidate(v) and v["comment_count"] >= 5
          and v["video_id"] not in chosen][:max_factcheck]
    targets += fc

    n_comments = 0
    for v in targets:
        if v["video_id"] in done_comment_videos:
            continue
        rows = video_comments(v["video_id"], event, max_comments, order)
        append(cpath, rows)
        n_comments += len(rows)

    append(lpath, [{
        "event_id": event, "run_at": now(), "window": [cfg["after"], cfg["before"]],
        "queries": cfg["queries"], "videos_found": len(found),
        "videos_new": len(details), "comments_new": n_comments,
        "max_videos": max_videos, "max_comments": max_comments,
        "min_comments": min_comments, "per_channel": per_channel,
        "max_factcheck": max_factcheck, "factcheck_videos_added": len(fc),
        "videos_targeted": len(targets), "comment_order": order,
    }])
    print(f"[{event}] videos found={len(found)} new={len(details)} comments new={n_comments}")
    if deep_videos:
        extra = deep_pull(event, deep_videos, deep_cap, order, vpath, cpath, lpath)
        print(f"[{event}] deep pull added {extra} comments")


def main():
    if not KEY:
        sys.exit("Set YOUTUBE_API_KEY in the environment or in a .env file at the repo root.")
    ap = argparse.ArgumentParser()
    ap.add_argument("--event", default="all", choices=["all", *EVENTS])
    ap.add_argument("--max-videos", type=int, default=50, help="videos to pull comments for, per event")
    ap.add_argument("--max-comments", type=int, default=300, help="top-level comments per video")
    ap.add_argument("--min-comments", type=int, default=20, help="skip videos with fewer comments")
    ap.add_argument("--per-channel", type=int, default=8, help="max videos per channel in the main pass")
    ap.add_argument("--max-factcheck", type=int, default=20, help="extra fact-check-like videos per event")
    ap.add_argument("--comment-order", default="time", choices=["time", "relevance"],
                    help="time = newest first (default); relevance = most-liked first")
    ap.add_argument("--deep-videos", type=int, default=0,
                    help="also pull the (near-)full comment history of the top N videos per event")
    ap.add_argument("--deep-cap", type=int, default=40000, help="max comments per deep-pulled video")
    ap.add_argument("--deep-only", action="store_true",
                    help="skip search and the normal pass; only deep-pull videos already collected (saves ~1,000 quota units)")
    args = ap.parse_args()
    events = list(EVENTS) if args.event == "all" else [args.event]
    for e in events:
        try:
            run_event(e, args.max_videos, args.max_comments, args.min_comments,
                      args.per_channel, args.max_factcheck, args.comment_order,
                      args.deep_videos, args.deep_cap, args.deep_only)
        except QuotaExceeded:
            print("Daily quota exhausted. Re-run tomorrow; the script resumes without duplicating.")
            break


if __name__ == "__main__":
    main()