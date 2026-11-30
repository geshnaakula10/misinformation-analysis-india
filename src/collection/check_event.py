"""Quick per-event sanity check of the YouTube raw data.

Usage (from the repo root):
    python3 src/collection/check_event.py sir_13crore
"""
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
event = sys.argv[1] if len(sys.argv) > 1 else "sir_13crore"

v = pd.read_json(ROOT / "data/raw/youtube/videos.jsonl", lines=True)
c = pd.read_json(ROOT / "data/raw/youtube/comments.jsonl", lines=True)
v = v[v.event_id == event].copy()
c = c[c.event_id == event].copy()
v["published_at"] = pd.to_datetime(v["published_at"], utc=True)
c["published_at"] = pd.to_datetime(c["published_at"], utc=True)

print(f"== {event} ==")
print("videos:", len(v), "| with >=20 comments:", (v.comment_count >= 20).sum(),
      "| with 0 comments:", (v.comment_count == 0).sum())
print("comments:", len(c), "| videos with comments:", c.video_id.nunique(),
      "| duplicates:", len(c) - c.comment_id.nunique())
print("\nvideo comment_count quantiles:")
print(v.comment_count.quantile([.5, .75, .9, .99]).round(0).to_string())

print("\nvideos per month:")
print(v.published_at.dt.strftime("%Y-%m").value_counts().sort_index().to_string())
print("\ncomments per month:")
print(c.published_at.dt.strftime("%Y-%m").value_counts().sort_index().to_string())

# Relevance: does the title mention the topic? (regex differs per event)
TOPICS = {
    "sir_13crore": r"13 ?crore|13 ?करोड़|\bSIR\b|special intensive|voter|vote|electoral|मतदाता|वोट|ECI|election commission",
    "sindoor": r"sindoor|सिंदूर|pahalgam|पहलगाम|pakistan|पाक|india.?pak|\boperation\b",
    "neet_cjp": r"neet|नीट|cjp|cockroach|janta|paper ?leak|jantar|\bNTA\b",
}
topic = re.compile(TOPICS.get(event, event), re.I)
v["on_topic"] = v.title.fillna("").str.contains(topic)
print("\ntitle matches this event's topic words:", v.on_topic.sum(), "of", len(v))
if event == "sir_13crore":
    print("title mentions 13 crore:", v.title.fillna("").str.contains(r"13 ?crore|13 ?करोड़", case=False).sum())
print("\nlikely off-topic titles (sample):")
for title in v[~v.on_topic].title.head(8):
    print("  -", title[:90])

print("\ntop 15 videos by comment_count:")
for _, r in v.sort_values("comment_count", ascending=False).head(15).iterrows():
    print(f"{r.comment_count:>7} {r.published_at:%Y-%m-%d} {r.channel_title[:22]:<22} | {r.title[:70]}")

print("\ntop channels:")
print(v.channel_title.value_counts().head(8).to_string())

dev = c.text.fillna("").str.contains(r"[\u0900-\u097F]").mean()
print(f"\nshare of comments containing Devanagari: {dev:.1%}")

# Which videos' comments were collected, and how big are they?
print("\ncomments per collected video (top 10):")
print(c.groupby("video_id").size().sort_values(ascending=False).head(10).to_string())