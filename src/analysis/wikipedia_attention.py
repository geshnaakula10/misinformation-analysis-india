"""
Wikipedia attention curves, burst detection, and fact-check timing against several reference dates (H5).

Run from anywhere:
    pip install pandas numpy scipy matplotlib
    python src/analysis/wikipedia_attention.py

Reads   data/raw/wikipedia_pageviews.csv                       (from collect_wikipedia_pageviews.py)
        data/clean/factcheck_dataset.csv
        data/processed/youtube/public/comments_public.csv      (optional: adds YouTube volume to the plot)
Writes  data/processed/event_peaks_v2.csv
        reports/wikipedia_attention_h5.md
        reports/figures/wikipedia_attention.png

What it fixes compared with the collector's peak step
  * days with no views are filled with 0 (the API omits them)
  * peaks and bursts use the RAW daily views. Moving averages shift a sharp spike by days (a trailing average
    peaks late, and a centred one is distorted at the start of a page's history, when the article was just created)
  * the peak is searched only inside each event's window
  * several bursts per event are reported, because CJP has more than one
Reference dates are listed in REFS below. Edit them, then say in the paper how and why you chose them.
"""
import itertools
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
WIKI = ROOT / "data" / "raw" / "wikipedia_pageviews.csv"
FC = ROOT / "data" / "clean" / "factcheck_dataset.csv"
COMMENTS = ROOT / "data" / "processed" / "youtube" / "public" / "comments_public.csv"
PEAKS_OUT = ROOT / "data" / "processed" / "event_peaks_v2.csv"
REPORT = ROOT / "reports" / "wikipedia_attention_h5.md"
FIG = ROOT / "reports" / "figures" / "wikipedia_attention.png"

EVENTS = ["E1_CJP", "E2_SIR", "E3_SINDOOR"]
YT_KEY = {"neet_cjp": "E1_CJP", "sir_13crore": "E2_SIR", "sindoor": "E3_SINDOOR"}
PRIMARY = {"E1_CJP": "Cockroach_Janta_Party", "E2_SIR": "Special_Intensive_Revision", "E3_SINDOOR": "Operation_Sindoor"}
WINDOW = {"E1_CJP": ("2026-05-03", "2026-11-28"), "E2_SIR": ("2026-09-01", "2026-11-28"),
          "E3_SINDOOR": ("2025-05-06", "2025-06-30")}
# Fixed reference dates (edit if you disagree). "wiki_peak" is added automatically from the data.
REFS = {"E1_CJP": {"onset (3 May leak)": "2026-05-03", "20 Jul march": "2026-07-20"},
        "E2_SIR": {"onset (1 Sep window)": "2026-09-01"},
        "E3_SINDOOR": {"onset (7 May)": "2025-05-07"}}
MIN_PEAK_VIEWS = 50  # articles whose busiest day is below this are flagged as unusable


def md_table(df):
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(lines)


def fmt_p(p):
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def holm(p):
    p = np.asarray(p, float)
    order = np.argsort(p)
    adj, run = np.empty_like(p), 0.0
    for rank, i in enumerate(order):
        run = max(run, (len(p) - rank) * p[i])
        adj[i] = min(1.0, run)
    return adj


def find_bursts(s, start, end, k=4, min_share=0.15, sep=10):
    """Highest raw daily values, at least `sep` days apart, each >= min_share of the window's maximum."""
    w = s[start:end]
    if w.empty:
        return []
    top = w.max()
    work, out = w.astype(float).copy(), []
    for _ in range(k):
        if not work.notna().any() or work.max() < min_share * top:
            break
        d = work.idxmax()
        out.append((d, int(w[d])))
        work[d - pd.Timedelta(days=sep): d + pd.Timedelta(days=sep)] = np.nan
    return sorted(out)


def main():
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    FIG.parent.mkdir(parents=True, exist_ok=True)
    PEAKS_OUT.parent.mkdir(parents=True, exist_ok=True)
    out = ["# Wikipedia attention and fact-check timing", ""]

    # ---------- load and fill ----------
    raw = pd.read_csv(WIKI, parse_dates=["date"])
    series, info = {}, []
    for (ev, art), g in raw.groupby(["event_id", "article"]):
        s = g.set_index("date").views.sort_index()
        full = pd.date_range(s.index.min(), s.index.max())
        gaps = len(full) - len(s)
        s = s.reindex(full, fill_value=0)
        series[(ev, art)] = s
        info.append({"event": ev, "article": art, "first day": s.index.min().date(), "last day": s.index.max().date(),
                     "days": len(s), "filled zero days": gaps, "max views/day": int(s.max()),
                     "usable": "yes" if s.max() >= MIN_PEAK_VIEWS else "NO (too few views)"})
    out += ["## Articles collected", md_table(pd.DataFrame(info)), "",
            "An article only has data from about the day it was created, so the first day shows when the page appeared, "
            "not when the event began. Wikipedia pages usually lag the event.", ""]

    # ---------- peaks and bursts ----------
    prow, brow, wiki_peak, bursts_by_ev = [], [], {}, {}
    for ev in EVENTS:
        s = series[(ev, PRIMARY[ev])]
        a, b = WINDOW[ev]
        w = s[a:b]
        d_raw, v_raw = w.idxmax(), int(w.max())
        wiki_peak[ev] = d_raw
        base = float(w.median())
        prow.append({"event": ev, "article": PRIMARY[ev], "window": f"{a} to {b}", "peak day": d_raw.date(),
                     "peak views": v_raw, "median day in window": round(base),
                     "peak / median": round(v_raw / base, 1) if base else "n/a"})
        bl = find_bursts(s, a, b)
        bursts_by_ev[ev] = [d for d, _ in bl]
        for d, v in bl:
            brow.append({"event": ev, "burst day": d.date(), "views": v,
                         "% of event peak": f"{100 * v / v_raw:.0f}%", "x median": round(v / base, 1) if base else "n/a"})
    pk = pd.DataFrame(prow)
    pk.to_csv(PEAKS_OUT, index=False)
    out += ["## Peaks (primary article per event)", md_table(pk), "",
            "## Attention bursts (raw daily views >= 15% of the event's peak day, at least 10 days apart)",
            md_table(pd.DataFrame(brow)), "",
            "CJP has several bursts, so 'the peak' depends on which one you call the event. SIR's page is also busy "
            "outside the 13-crore episode (it covers the whole revision), so compare its burst dates with the "
            "news before using one as the claim's peak.", ""]

    # ---------- fact-check timing ----------
    fc = pd.read_csv(FC, parse_dates=["review_date"])
    fc["dup_key"] = fc["near_dup_group"].fillna(fc["claim_id"])
    fc = fc.sort_values("review_date").drop_duplicates("dup_key", keep="first")
    fc = fc[fc.event_id.isin(EVENTS)]
    fc["keep"] = [pd.Timestamp(WINDOW[e][0]) <= d <= pd.Timestamp(WINDOW[e][1]) for e, d in zip(fc.event_id, fc.review_date)]
    n_out = fc.groupby("event_id").keep.apply(lambda x: int((~x).sum())).to_dict()
    fc = fc[fc.keep]
    out += ["## Fact-check timing", "",
            f"De-duplicated fact-checks inside each event window: {fc.groupby('event_id').size().to_dict()}. "
            f"Excluded for falling outside the window (mostly SIR's earlier phase): {n_out}.", ""]

    rows, lag_cols = [], {}
    for ev in EVENTS:
        refs = dict(REFS[ev])
        refs["Wikipedia peak day"] = wiki_peak[ev].strftime("%Y-%m-%d")
        for name, dstr in refs.items():
            x = fc[fc.event_id == ev]
            lag = (x.review_date - pd.Timestamp(dstr)).dt.days
            lag_cols[(ev, name)] = lag.to_numpy()
            rows.append({"event": ev, "reference": name, "date": dstr, "n": len(lag), "median lag (days)": lag.median(),
                         "IQR": f"{lag.quantile(.25):.0f} to {lag.quantile(.75):.0f}",
                         "% within +/-7 days": f"{100 * (lag.abs() <= 7).mean():.0f}%",
                         "% before reference": f"{100 * (lag < 0).mean():.0f}%"})
    out += ["Lag = fact-check date minus reference date (negative = published before it).",
            md_table(pd.DataFrame(rows)), ""]

    for name_key in ("onset", "Wikipedia peak day"):
        gs = [v for (e, n), v in lag_cols.items() if n.startswith(name_key)]
        ok = [e for (e, n) in lag_cols if n.startswith(name_key)]
        if len(gs) == 3 and all(len(g) >= 3 for g in gs):
            H, p = stats.kruskal(*gs)
            n = sum(len(g) for g in gs)
            pw = []
            for (a, ga), (b, gb) in itertools.combinations(list(zip(ok, gs)), 2):
                u, pu = stats.mannwhitneyu(ga, gb, alternative="two-sided")
                pw.append({"pair": f"{a} vs {b}", "rank-biserial r": round(2 * u / (len(ga) * len(gb)) - 1, 2), "p_raw": pu})
            pw = pd.DataFrame(pw)
            pw["p_holm"] = holm(pw.p_raw)
            pw["p_raw"], pw["p_holm"] = pw.p_raw.map(fmt_p), pw.p_holm.map(fmt_p)
            out += [f"**Reference = {name_key}:** Kruskal-Wallis H = {H:.1f}, p = {fmt_p(p)}, epsilon-squared = {H / (n - 1):.2f}",
                    md_table(pw), ""]

    # ---------- burst-based lag: days since the most recent attention burst ----------
    out += ["## Lag since the most recent attention burst",
            "For each fact-check: days since the latest Wikipedia burst on or before its publication date. This needs no "
            "single 'peak', so it suits events with several bursts. Fact-checks published before the first burst have no "
            "preceding burst and are counted separately. A burst is a raw daily maximum at least 10 days from another one "
            "and at least X% of the event's peak day. The cut-off matters, so it is shown at 15% and at 5%.", ""]
    for share in (0.15, 0.05):
        brows, bl_lags = [], {}
        for ev in EVENTS:
            a, b = WINDOW[ev]
            bd = sorted(d for d, _ in find_bursts(series[(ev, PRIMARY[ev])], a, b, k=8, min_share=share))
            lags, n_before = [], 0
            for d in fc[fc.event_id == ev].review_date:
                prev = [x for x in bd if x <= d]
                if prev:
                    lags.append((d - prev[-1]).days)
                else:
                    n_before += 1
            lags = pd.Series(lags, dtype=float)
            bl_lags[ev] = lags.to_numpy()
            brows.append({"event": ev, "bursts used": ", ".join(str(x.date()) for x in bd),
                          "n with a preceding burst": len(lags), "published before first burst": n_before,
                          "median days since burst": lags.median() if len(lags) else "n/a",
                          "IQR": f"{lags.quantile(.25):.0f} to {lags.quantile(.75):.0f}" if len(lags) else "n/a",
                          "% within 7 days": f"{100 * (lags <= 7).mean():.0f}%" if len(lags) else "n/a",
                          "% within 14 days": f"{100 * (lags <= 14).mean():.0f}%" if len(lags) else "n/a"})
        out += [f"**Burst cut-off: {int(share * 100)}% of the event's peak day**", md_table(pd.DataFrame(brows)), ""]
        gs = [bl_lags[e] for e in EVENTS]
        if all(len(g) >= 3 for g in gs):
            H, p = stats.kruskal(*gs)
            n = sum(len(g) for g in gs)
            pw = []
            for (a_, ga), (b_, gb) in itertools.combinations(list(zip(EVENTS, gs)), 2):
                u, pu = stats.mannwhitneyu(ga, gb, alternative="two-sided")
                pw.append({"pair": f"{a_} vs {b_}", "rank-biserial r": round(2 * u / (len(ga) * len(gb)) - 1, 2), "p_raw": pu})
            pw = pd.DataFrame(pw)
            pw["p_holm"] = holm(pw.p_raw)
            pw["p_raw"], pw["p_holm"] = pw.p_raw.map(fmt_p), pw.p_holm.map(fmt_p)
            out += [f"Kruskal-Wallis: H = {H:.1f}, p = {fmt_p(p)}, epsilon-squared = {H / (n - 1):.2f}", md_table(pw), ""]
    out += ["SIR has very few in-window records, so any comparison involving SIR is fragile. If the result changes between "
            "the two cut-offs, the burst definition (not the events) is driving it.", ""]

    # attention on the day a fact-check was published
    arow = []
    for ev in EVENTS:
        s = series[(ev, PRIMARY[ev])]
        a, b = WINDOW[ev]
        w = s[a:b]
        x = fc[fc.event_id == ev]
        views = s.reindex(x.review_date).to_numpy()
        share = views / w.max()
        have = ~np.isnan(share)
        arow.append({"event": ev, "n with page data": int(have.sum()), "of": len(x),
                     "median attention on publication day (% of peak day)": f"{100 * np.nanmedian(share):.0f}%" if have.any() else "n/a",
                     "% published on days above the window median": f"{100 * (views[have] > w.median()).mean():.0f}%" if have.any() else "n/a"})
    out += ["## Was attention high when fact-checks appeared?", md_table(pd.DataFrame(arow)), "",
            "A low percentage means fact-checks mostly appeared after attention had faded. That describes fact-checker "
            "timing, not how far a claim had spread.", ""]

    out += ["## How to read this",
            "- The lag depends on the reference date you pick. Report the onset-based and peak-based versions together, and for "
            "CJP also the 20 July march, instead of choosing the one that looks best.",
            "- Wikipedia views measure public attention (English edition, all readers worldwide), not news coverage or "
            "misinformation.",
            "- Sindoor's attention and fact-checks both fall within days; CJP and SIR are drawn out over months, so the "
            "lag differences largely reflect event structure.",
            "- SIR has few fact-checks inside the window, so treat its numbers as descriptive."]
    REPORT.write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))

    # ---------- figure ----------
    yt = None
    if COMMENTS.exists():
        c = pd.read_csv(COMMENTS, usecols=["event_id", "published_at", "in_window"])
        c = c[c.in_window == True]  # noqa: E712
        c["day"] = pd.to_datetime(c.published_at, utc=True, errors="coerce").dt.tz_localize(None).dt.normalize()
        yt = c
    fig, axes = plt.subplots(3, 1, figsize=(10, 11))
    for ax, ev in zip(axes, EVENTS):
        s = series[(ev, PRIMARY[ev])]
        a, b = WINDOW[ev]
        w = s[a:b]
        ax.plot(w.index, w.clip(lower=1), color="#1f4e79", lw=1.4, label=f"Wikipedia views: {PRIMARY[ev]} (log scale)")
        ax.set_yscale("log")
        ax.set_ylabel("views per day")
        for i, (name, dstr) in enumerate(REFS[ev].items()):
            ax.axvline(pd.Timestamp(dstr), color="grey", ls="--", lw=0.9)
            ax.text(pd.Timestamp(dstr), 0.08 + 0.07 * i, " " + name, transform=ax.get_xaxis_transform(), fontsize=7,
                    va="bottom", color="dimgrey", bbox=dict(fc="white", ec="none", alpha=0.7, pad=1))
        ax.axvline(wiki_peak[ev], color="#e08a00", lw=1.2, label="Wikipedia peak day")
        x = fc[fc.event_id == ev].review_date
        ax.vlines(x, 0, 0.05, transform=ax.get_xaxis_transform(), color="#c0504d", lw=1.2, label="fact-check published")
        if yt is not None:
            key = [k for k, v in YT_KEY.items() if v == ev][0]
            daily = yt[yt.event_id == key].groupby("day").size()
            daily = daily[(daily.index >= pd.Timestamp(a)) & (daily.index <= pd.Timestamp(b))]
            ax2 = ax.twinx()
            ax2.fill_between(daily.index, daily.values, color="#9bbb59", alpha=0.35, step="mid", label="YouTube comments/day")
            ax2.set_ylabel("YouTube comments (sample window)")
        ax.set_title(ev)
        ax.set_xlim(pd.Timestamp(a), pd.Timestamp(b))
        h1, l1 = ax.get_legend_handles_labels()
        h2, l2 = ax2.get_legend_handles_labels() if yt is not None else ([], [])
        ax.legend(h1 + h2, l1 + l2, loc="upper right", fontsize=7)
    fig.tight_layout()
    fig.savefig(FIG, dpi=200)
    print(f"\nSaved {REPORT}, {PEAKS_OUT} and {FIG}")


if __name__ == "__main__":
    main()