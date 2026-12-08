"""Local supervised test ranking. Models remain in memory; no untrusted pickle loading."""
import csv
from collections import defaultdict
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score
from sklearn.model_selection import GroupShuffleSplit
import numpy as np
FEATURES=['distance','dependents','complexity','churn','breaking']

def train(rows):
    X=np.array([[float(r[k]) for k in FEATURES] for r in rows]); y=np.array([int(r['failed']) for r in rows]); groups=np.array([r['change_id'] for r in rows]);
    if len(set(groups))<5 or set(y)!={0,1} or not np.isfinite(X).all(): raise ValueError('Need at least five independent changes, finite features and both outcome classes.')
    tr,te=next(GroupShuffleSplit(n_splits=1,test_size=.3,random_state=42).split(X,y,groups))
    if len(set(y[tr]))<2 or len(set(y[te]))<2: raise ValueError('Both train and held-out changes must contain positive and negative outcomes.')
    model=HistGradientBoostingClassifier(max_iter=80,max_leaf_nodes=12,min_samples_leaf=5,random_state=42).fit(X[tr],y[tr]); scores=model.predict_proba(X[te])[:,1]
    baseline=np.where(X[te,0]>=99,0,1/(1+X[te,0]));
    def recall_at_half(s):
        found=total=selected=0
        for g in sorted(set(groups[te])):
            ix=np.flatnonzero(groups[te]==g); order=ix[np.argsort(-s[ix],kind='stable')]; k=max(1,(len(ix)+1)//2); found+=int(y[te][order[:k]].sum()); total+=int(y[te][ix].sum()); selected+=k
        return {'failure_recall':round(found/total,4),'tests_selected':selected,'tests_total':len(te)}
    metrics={'rows':len(rows),'train_changes':len(set(groups[tr])),'held_out_changes':len(set(groups[te])),'average_precision':round(float(average_precision_score(y[te],scores)),4),'baseline_average_precision':round(float(average_precision_score(y[te],baseline)),4),'model_half_budget':recall_at_half(scores),'baseline_half_budget':recall_at_half(baseline)}
    return model,metrics

def load_csv(text):
    rows=list(csv.DictReader(text.splitlines())); required=set(FEATURES+['change_id','failed'])
    if not rows or not required.issubset(rows[0]): raise ValueError('CSV requires: '+', '.join(sorted(required)))
    if len(rows)>100000: raise ValueError('Maximum 100000 rows')
    return rows
