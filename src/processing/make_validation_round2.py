"""
Builds the second-round hand-labelling sheets (blind: no model scores shown).

    python src/processing/make_validation_round2.py .

441 new English comments from the balanced sample (147 per event, spread across videos),
none already in validation_sheet.csv. Sheet A and sheet B each get 200 of their own plus the
same 40 shared comments, used to measure labeller agreement. Output (git-ignored):
data/processed/youtube/private/validation_round2_A.csv and _B.csv
"""
import pandas as pd, numpy as np, sys
root=sys.argv[1] if len(sys.argv) > 1 else '.'
P=f'{root}/data/processed/youtube/private'
c=pd.read_csv(f'{P}/comments_sentiment.csv')
done=set(pd.read_csv(f'{P}/validation_sheet.csv').comment_id)
pool=c[~c.comment_id.isin(done)]
rng=np.random.default_rng(2026)
picks=[]
for ev,g in pool.groupby('event_id'):
    # spread across videos: shuffle, then round-robin by video
    g=g.sample(frac=1,random_state=2026)
    g=g.assign(r=g.groupby('video_id').cumcount()).sort_values(['r','video_id'])
    picks.append(g.head(147))
s=pd.concat(picks).sample(frac=1,random_state=2026).reset_index(drop=True)
s=s[['comment_id','event_id','text']].assign(is_english='',manual_sentiment='',notes='')
overlap=s.iloc[:40]; rest=s.iloc[40:]
A=pd.concat([overlap,rest.iloc[:200]]).sample(frac=1,random_state=1)
B=pd.concat([overlap,rest.iloc[200:]]).sample(frac=1,random_state=2)
A.to_csv(f'{P}/validation_round2_A.csv',index=False); B.to_csv(f'{P}/validation_round2_B.csv',index=False)
print(len(s),len(A),len(B),s.event_id.value_counts().to_dict(), s.comment_id.isin(done).sum())
