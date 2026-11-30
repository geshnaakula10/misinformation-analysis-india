# YouTube data-quality report

Window: comments within 14 days of their video. Shorts: duration <= 60s. Sample: 2000 per event, spread evenly over videos (seed 42).

Comments with no matching video: 0

## Row counts per event
| event_id | raw_comments | after_dedup | after_empty_drop | in_window | shorts_in_window | en_eligible | sample |
|---|---|---|---|---|---|---|---|
| neet_cjp | 158772 | 158772 | 158756 | 149014 | 1866 | 37166 | 2000 |
| sindoor | 221203 | 221203 | 221184 | 185978 | 3507 | 55836 | 2000 |
| sir_13crore | 29043 | 29041 | 29036 | 26216 | 3102 | 6046 | 2000 |

## Language label (% of in-window, non-Shorts comments)
| event_id | en | hindi_script | hinglish | no_text | other_latin | other_script | too_short |
|---|---|---|---|---|---|---|---|
| neet_cjp | 25.3 | 9.3 | 35.7 | 6.8 | 13.0 | 0.5 | 9.4 |
| sindoor | 30.6 | 7.0 | 29.3 | 5.1 | 15.8 | 1.9 | 10.2 |
| sir_13crore | 26.2 | 15.2 | 29.0 | 6.0 | 11.8 | 2.5 | 9.5 |

Labels are heuristic (script share, Hinglish word list, langdetect). Validate on the hand-labelled sample.

## Concentration of comments in videos
| event_id | videos_with_comments | top1_share_% | top10_share_% |
|---|---|---|---|
| neet_cjp | 61 | 21.6 | 92.0 |
| sindoor | 66 | 19.6 | 94.1 |
| sir_13crore | 58 | 23.6 | 68.4 |

## Channel types of videos with comments
| channel_type | channel_type_source | videos |
|---|---|---|
| commentary_creator | manual | 30 |
| education | manual | 13 |
| entertainment | manual | 4 |
| fact_check | manual | 2 |
| news | manual | 87 |
| other | manual | 33 |
| party_official | manual | 16 |

Types come from a rule-based guess unless you supplied data/reference/channel_types.csv. Review data/reference/channel_types_suggested.csv.
