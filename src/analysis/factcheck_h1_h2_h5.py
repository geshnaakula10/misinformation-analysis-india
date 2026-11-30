"""
Fact-check analysis: H1 (verdicts by event), H2 (claim types by event), H5 (lag to fact-check).

Run from anywhere:
    pip install pandas numpy scipy
    python src/analysis/factcheck_h1_h2_h5.py

Reads   data/clean/factcheck_dataset.csv
        data/processed/youtube/public/comments_public.csv   (optional, for the YouTube-peak lag in H5)
        data/clean/claim_type_audit.csv                      (optional, once you have filled manual_type)
Writes  data/clean/factcheck_with_claim_types.csv
        data/clean/claim_type_audit.csv                      (created once; never overwritten)
        reports/factcheck_h1_h2_h5.md

Main design choices (all printed in the report)
  * Near-duplicate groups (mostly the same claim in several languages) count once: earliest review date kept.
  * Verdict labels are NOT comparable across publishers (only Vishvas News uses "Half true"; "Misleading" is
    almost only Alt News), so every verdict test is repeated with event labels permuted WITHIN publisher.
  * Counts are small, so p-values come from permutation tests, not chi-square tables.
  * Claim types come from keyword rules on the URL slug and claim text. Audit 40 of them by hand.
  * SIR fact-checks mostly pre-date the Sept 2026 "13 crore" window, so H5 uses only in-window SIR records.
"""
import itertools
from pathlib import Path

import numpy as np
import pandas as pd
import re
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
FC = ROOT / "data" / "clean" / "factcheck_dataset.csv"
OUT_CSV = ROOT / "data" / "clean" / "factcheck_with_claim_types.csv"
AUDIT = ROOT / "data" / "clean" / "claim_type_audit.csv"
COMMENTS = ROOT / "data" / "processed" / "youtube" / "public" / "comments_public.csv"
REPORT = ROOT / "reports" / "factcheck_h1_h2_h5.md"

EVENTS = ["E1_CJP", "E2_SIR", "E3_SINDOOR"]
ONSET = {"E1_CJP": "2026-05-03", "E2_SIR": "2026-09-01", "E3_SINDOOR": "2025-05-07"}  # edit if you disagree
REPS = 20000
RNG = np.random.default_rng(42)

AI = re.compile(r"\bai\b|ai[- ]generated|deepfake|morph|edited|photoshop|digitally|gaming|game footage|simulation|animation|\bcgi\b|एआई|डीपफेक|एडिट|मॉर्फ", re.I)
DOC = re.compile(r"letter|notice|circular|screenshot|infographic|graphic|poster|pamphlet|document|clipping|newspaper|e-?paper|forged|fake (tweet|post|news|order|message)|पत्र|नोटिस|सर्कुलर|स्क्रीनशॉट|इन्फोग्राफिक|पोस्टर", re.I)
SCAM = re.compile(r"recharge|free |offer|scheme|scam|lottery|giveaway|cashback|reward|subsidy|रिचार्ज|ऑफर|योजना|इनाम", re.I)
MEDIA = re.compile(r"video|photo|image|footage|clip|picture|\bpic\b|वीडियो|तस्वीर|फोटो|फुटेज|क्लिप|दृश्य", re.I)
STMT = re.compile(r"statement|\bsaid\b|\bsays\b|remark|quote|speech|interview|वक्तव्य|बयान|कहा|कहने|कथन", re.I)
STAT = re.compile(r"crore|lakh|\d+ ?%|per ?cent|statistic|data|figure|numbers?\b|count|tally|करोड़|लाख|आंकड़|प्रतिशत|डेटा", re.I)


def classify(slug, text):
    c = f"{slug.replace('-', ' ')} {text}"
    if AI.search(c):
        return "ai_or_edited_media"
    if DOC.search(c):
        return "fabricated_document_or_graphic"
    if SCAM.search(c):
        return "scam_or_offer"
    if MEDIA.search(c):
        return "media_out_of_context"
    if STMT.search(c):
        return "false_statement_or_quote"
    if STAT.search(c):
        return "statistic_or_official_claim"
    return "event_rumour_or_other"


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


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    ph = k / n
    den = 1 + z * z / n
    centre = (ph + z * z / (2 * n)) / den
    half = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return (max(0, centre - half), min(1, centre + half))


def chi2_stat(ev, lab, ne, nl):
    t = np.zeros((ne, nl))
    np.add.at(t, (ev, lab), 1)
    e = t.sum(1, keepdims=True) * t.sum(0, keepdims=True) / t.sum()
    with np.errstate(divide="ignore", invalid="ignore"):
        return float(np.nansum(np.where(e > 0, (t - e) ** 2 / e, 0)))


def perm_test(events, labels, strata=None, reps=REPS):
    """Permutation test of event x label association. If strata is given, event labels are
    shuffled only within each stratum (e.g. publisher), so differences in publisher mix cannot create an effect."""
    ev_levels, ev = np.unique(events, return_inverse=True)
    lab_levels, lab = np.unique(labels, return_inverse=True)
    obs = chi2_stat(ev, lab, len(ev_levels), len(lab_levels))
    groups = [np.arange(len(ev))] if strata is None else [np.where(np.asarray(strata) == s)[0] for s in np.unique(strata)]
    hits = 0
    for _ in range(reps):
        pe = ev.copy()
        for idx in groups:
            pe[idx] = RNG.permutation(ev[idx])
        hits += chi2_stat(pe, lab, len(ev_levels), len(lab_levels)) >= obs - 1e-9
    n = len(ev)
    v = np.sqrt(obs / (n * (min(len(ev_levels), len(lab_levels)) - 1))) if min(len(ev_levels), len(lab_levels)) > 1 else np.nan
    return obs, (hits + 1) / (reps + 1), v


def main():
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    d = pd.read_csv(FC)
    d["review_date"] = pd.to_datetime(d["review_date"])
    d["slug"] = d["url"].str.rstrip("/").str.split("/").str[-1]
    d["claim_type"] = [classify(s, t) for s, t in zip(d["slug"], d["claim_text"])]
    d.to_csv(OUT_CSV, index=False)

    out = ["# Fact-check analysis: H1 (verdicts), H2 (claim types), H5 (lag)", ""]

    # ---------- de-duplication ----------
    d["dup_key"] = d["near_dup_group"].fillna(d["claim_id"])
    dd = d.sort_values("review_date").drop_duplicates("dup_key", keep="first").copy()
    n_before = d.groupby("event_id").size()
    n_after = dd.groupby("event_id").size()
    out += ["## Data used",
            md_table(pd.DataFrame({"records": n_before, "after de-duplication": n_after}).reindex(EVENTS).reset_index()),
            "", "Near-duplicate groups count once (earliest review date kept). All 26 records with kw_match = 0 are kept: "
            "their URL slugs mention the event (the matcher missed Devanagari spellings such as सीजेपी).", ""]
    dd["not_false"] = np.where(dd["normalised_verdict"] == "False", "False", "Not false")

    # ---------- H1 ----------
    out += ["## H1: do verdicts differ across events?", ""]
    tab4 = pd.crosstab(dd.event_id, dd.normalised_verdict).reindex(EVENTS)
    out += ["Normalised verdicts (de-duplicated):", md_table(tab4.reset_index()), ""]
    sh = []
    for e in EVENTS:
        k, n = int((dd[dd.event_id == e].not_false == "False").sum()), int((dd.event_id == e).sum())
        lo, hi = wilson(k, n)
        sh.append({"event": e, "n": n, "% False": round(100 * k / n, 1), "95% CI": f"[{100 * lo:.0f}, {100 * hi:.0f}]"})
    out += ["Share rated False (Wilson 95% CI):", md_table(pd.DataFrame(sh)), ""]

    pubtab = pd.crosstab([dd.publisher, dd.event_id], dd.normalised_verdict)
    big = dd.publisher.value_counts()
    big = big[big >= 10].index.tolist()
    out += ["Verdict by publisher (publishers with >= 10 records). Note which labels each publisher uses:",
            md_table(pubtab.loc[big].reset_index()), "",
            "Only Vishvas News uses a 'Half true' label (mapped to 'Partly true'), while 'Misleading' comes almost "
            "entirely from Alt News. A raw 4-category comparison therefore partly compares publishers' label "
            "vocabularies, which is why the publisher-adjusted tests below matter.", ""]

    rows = []
    for name, col in (("4 categories", "normalised_verdict"), ("False vs not false", "not_false")):
        chi, p, v = perm_test(dd.event_id, dd[col])
        sub = dd[dd.publisher.isin(["vishvasnews.com", "altnews.in"])]
        chi_s, p_s, v_s = perm_test(sub.event_id, sub[col], strata=sub.publisher)
        rows.append({"outcome": name, "unadjusted p": fmt_p(p), "Cramer's V": round(v, 3),
                     "within-publisher p (Alt News + Vishvas)": fmt_p(p_s), "n in adjusted": len(sub)})
    out += ["Permutation tests (20,000 shuffles). 'Within-publisher' shuffles event labels only inside each publisher:",
            md_table(pd.DataFrame(rows)), ""]

    pw = []
    for a, b in itertools.combinations(EVENTS, 2):
        s = dd[dd.event_id.isin([a, b])]
        t = pd.crosstab(s.event_id, s.not_false).reindex(index=[a, b], columns=["False", "Not false"], fill_value=0)
        odds, p = stats.fisher_exact(t.values)
        pw.append({"pair": f"{a} vs {b}", "p_raw": p})
    pw = pd.DataFrame(pw)
    pw["p_holm"] = holm(pw.p_raw)
    pw["p_raw"], pw["p_holm"] = pw.p_raw.map(fmt_p), pw.p_holm.map(fmt_p)
    out += ["Pairwise Fisher's exact (False vs not false), Holm-corrected:", md_table(pw), ""]

    v_only = dd[dd.publisher == "vishvasnews.com"]
    vt = pd.crosstab(v_only.event_id, v_only.normalised_verdict).reindex(EVENTS, fill_value=0)
    chi_v, p_v, _ = perm_test(v_only.event_id, v_only.normalised_verdict)
    out += [f"Vishvas News only (single publisher, no mixing of label sets): permutation p = {fmt_p(p_v)}",
            md_table(vt.reset_index()), "",
            "**How to read H1:** report the primary test you chose in advance (the 4-category test), then the "
            "within-publisher and collapsed versions. If the unadjusted test is significant but the within-publisher one is "
            "not, the difference reflects publisher labelling, not the events.", ""]

    # ---------- H2 ----------
    out += ["## H2: do claim types differ across events?", ""]
    ct = pd.crosstab(dd.event_id, dd.claim_type).reindex(EVENTS)
    keep = ["ai_or_edited_media", "media_out_of_context", "statistic_or_official_claim", "event_rumour_or_other"]
    rare = [c for c in ct.columns if c not in keep]
    dd["claim_type_c"] = dd.claim_type.where(dd.claim_type.isin(keep), "other_claim_types")
    ctc = pd.crosstab(dd.event_id, dd.claim_type_c).reindex(EVENTS)
    pct = (ctc.div(ctc.sum(axis=1), axis=0) * 100).round(0).astype(int)
    out += ["Claim types before merging rare ones (counts), rule-based:", md_table(ct.reset_index()), "",
            "Claim types by event after merging (counts):", md_table(ctc.reset_index()), "",
            "Row percentages:", md_table(pct.reset_index()), "",
            f"Merged into 'other_claim_types' (too few records each): {rare or 'none'}. 'statistic_or_official_claim' is kept "
            "separate because the proposal names disputed statistics as a pre-specified type. It is defined by numeric/data "
            "cues (crore, lakh, %, data, figures), not by topic words, so it is not built into the SIR topic.", ""]
    chi, p, v = perm_test(dd.event_id, dd.claim_type_c)
    sub = dd[dd.publisher.isin(["vishvasnews.com", "altnews.in"])]
    chi_s, p_s, v_s = perm_test(sub.event_id, sub.claim_type_c, strata=sub.publisher)
    out += [f"Permutation test: p = {fmt_p(p)}, Cramer's V = {v:.3f}. Within-publisher (Alt News + Vishvas, n = {len(sub)}): p = {fmt_p(p_s)}.", ""]
    exp = ctc.sum(axis=1).values[:, None] * ctc.sum(axis=0).values[None, :] / ctc.values.sum()
    resid = (ctc.values - exp) / np.sqrt(exp * (1 - ctc.sum(axis=1).values[:, None] / ctc.values.sum())
                                         * (1 - ctc.sum(axis=0).values[None, :] / ctc.values.sum()))
    rdf = pd.DataFrame(resid.round(2), index=ctc.index, columns=ctc.columns).reset_index()
    out += ["Adjusted standardised residuals (beyond about +/-2 marks a cell that drives the result):", md_table(rdf), ""]

    # audit sheet for the rule-based labels (created once, never overwritten)
    if not AUDIT.exists():
        a = dd.sample(n=min(40, len(dd)), random_state=7)[["claim_id", "event_id", "slug", "claim_text", "claim_type"]]
        a = a.rename(columns={"claim_type": "rule_type"})
        a["manual_type"] = ""
        a.to_csv(AUDIT, index=False)
        out += [f"Created {AUDIT.name} with {len(a)} claims. Fill `manual_type` using the same type names as "
                "`rule_type` and re-run to get the agreement rate.", ""]
    else:
        a = pd.read_csv(AUDIT, dtype=str).fillna("")
        done = a[a.manual_type.str.strip() != ""]
        if len(done):
            agree = (done.manual_type.str.strip() == done.rule_type).mean()
            labels = sorted(set(done.manual_type.str.strip()) | set(done.rule_type))
            cm = pd.crosstab(done.manual_type.str.strip(), done.rule_type).reindex(index=labels, columns=labels, fill_value=0)
            n = len(done)
            pe = (cm.sum(axis=1) * cm.sum(axis=0)).sum() / n ** 2
            kappa = (agree - pe) / (1 - pe) if pe < 1 else np.nan
            out += [f"Rule-based labels vs your labels on {n} audited claims: agreement {agree:.2f}, kappa {kappa:.2f}.",
                    md_table(cm.reset_index().rename(columns={"manual_type": "your label \\ rule"})), ""]
        else:
            out += [f"{AUDIT.name} exists but `manual_type` is empty. Fill it and re-run for the agreement rate.", ""]

    # ---------- H5 ----------
    out += ["## H5: lag between the event and fact-check publication", ""]
    d5 = dd.copy()
    d5["onset"] = pd.to_datetime(d5.event_id.map(ONSET))
    d5["lag_onset_days"] = (d5.review_date - d5.onset).dt.days
    n_sir_total = int((d5.event_id == "E2_SIR").sum())
    d5 = d5[(d5.event_id != "E2_SIR") | (d5.lag_onset_days >= 0)]
    n_sir_used = int((d5.event_id == "E2_SIR").sum())
    out += [f"SIR: only {n_sir_used} of {n_sir_total} de-duplicated fact-checks are dated on or after the "
            f"{ONSET['E2_SIR']} onset used for the 13-crore window; the rest cover the earlier SIR phase "
            "(from mid-2025) and are excluded from H5 (they are kept in H1 and H2). "
            f"With only {n_sir_used} records, treat SIR in H5 as descriptive.", ""]

    # YouTube-activity peak per event (comment volume, in-window comments)
    peaks = {}
    if COMMENTS.exists():
        cm_ = pd.read_csv(COMMENTS, usecols=["event_id", "published_at", "in_window"])
        cm_ = cm_[cm_.in_window == True]  # noqa: E712
        cm_["day"] = pd.to_datetime(cm_.published_at, utc=True, errors="coerce").dt.tz_localize(None).dt.normalize()
        key = {"neet_cjp": "E1_CJP", "sir_13crore": "E2_SIR", "sindoor": "E3_SINDOOR"}
        for ev_name, ev_id in key.items():
            daily = cm_[cm_.event_id == ev_name].groupby("day").size().sort_index()
            daily = daily.asfreq("D", fill_value=0)
            roll = daily.rolling(3, center=True, min_periods=1).sum()
            peaks[ev_id] = roll.idxmax()
        d5["peak"] = d5.event_id.map(peaks)
        d5["lag_peak_days"] = (d5.review_date - d5.peak).dt.days
        out += ["YouTube comment-volume peak per event (3-day window, comments within 14 days of their video): "
                + ", ".join(f"{k}: {v.date()}" for k, v in peaks.items()),
                "NEET has two bursts (June and the 20 July march); one peak is a simplification, so also look at lag from onset.", ""]
    else:
        out += ["comments_public.csv not found, so the YouTube-peak lag is skipped (onset lag only).", ""]

    def lag_summary(col):
        rows = []
        for e in EVENTS:
            x = d5[d5.event_id == e][col].dropna()
            if len(x):
                rows.append({"event": e, "n": len(x), "median": x.median(), "IQR": f"{x.quantile(.25):.0f} to {x.quantile(.75):.0f}",
                             "share within 7 days": f"{100 * (x.between(0, 7)).mean():.0f}%"})
        return pd.DataFrame(rows)

    for col, name in (("lag_onset_days", "days from event onset"), ("lag_peak_days", "days from YouTube peak")):
        if col not in d5.columns:
            continue
        out += [f"Lag as {name} (negative = published before the reference date):", md_table(lag_summary(col)), ""]
        gs = [d5[d5.event_id == e][col].dropna().to_numpy() for e in EVENTS]
        if all(len(g) >= 3 for g in gs):
            H, p = stats.kruskal(*gs)
            n = sum(len(g) for g in gs)
            out += [f"Kruskal-Wallis across events: H = {H:.2f}, p = {fmt_p(p)}, epsilon-squared = {H / (n - 1):.3f}"]
            prow = []
            for (a, ga), (b, gb) in itertools.combinations(list(zip(EVENTS, gs)), 2):
                u, pu = stats.mannwhitneyu(ga, gb, alternative="two-sided")
                prow.append({"pair": f"{a} vs {b}", "rank-biserial r": round(2 * u / (len(ga) * len(gb)) - 1, 2), "p_raw": pu})
            prow = pd.DataFrame(prow)
            prow["p_holm"] = holm(prow.p_raw)
            prow["p_raw"], prow["p_holm"] = prow.p_raw.map(fmt_p), prow.p_holm.map(fmt_p)
            out += ["", md_table(prow), ""]
        else:
            out += ["Not enough records in every event for a three-way test (SIR is the limiting event).", ""]

    out += ["**Caveats for H5:** fact-check dates depend on which claims fact-checkers chose to examine and on when "
            "they published, so a lag measures fact-checker behaviour, not how fast misinformation spread. "
            "The events also have different time structures (a single military operation of days against a protest "
            "movement over months), so compare lags cautiously.", ""]

    REPORT.write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))
    print(f"\nSaved report to {REPORT}")


if __name__ == "__main__":
    main()