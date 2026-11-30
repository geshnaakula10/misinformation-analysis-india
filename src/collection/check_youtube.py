import pandas as pd

c = pd.read_json("data/raw/youtube/comments.jsonl", lines=True)
v = pd.read_json("data/raw/youtube/videos.jsonl", lines=True)

print(len(c), c.comment_id.nunique(), c.video_id.nunique(), "videos")
print(c.groupby("video_id").size().describe())
print(c.published_at.astype(str).str[:7].value_counts().sort_index())
print(c.comment_order.value_counts())
print(v[v.video_id.isin(c.video_id)].channel_title.value_counts().head(10))

v["published_at"] = pd.to_datetime(v["published_at"], utc=True)
c["published_at"] = pd.to_datetime(c["published_at"], utc=True)
m = c.merge(v[["video_id", "published_at", "comment_count", "title"]],
            on="video_id", suffixes=("", "_video"))
m["lag_days"] = (m.published_at - m.published_at_video).dt.days

per_video = m.groupby("video_id").agg(
    collected=("comment_id", "size"),
    total=("comment_count", "first"),
    median_lag=("lag_days", "median"),
    max_lag=("lag_days", "max"),
)
per_video["truncated"] = per_video.collected < per_video.total
print(per_video.truncated.value_counts())
print(per_video.sort_values("median_lag", ascending=False).head(10))
print("share of comments within 7 days of video:", (m.lag_days <= 7).mean())

share = c.groupby("video_id").size().sort_values(ascending=False)
print((share / len(c)).head(10).round(3))
print(c.published_at.astype(str).str[:7].value_counts().sort_index())
print("within 7 days of video:", (m.lag_days <= 7).mean())