"""Bounded exposed-DEV posthoc arithmetic. No policy selection authority / ML.

Raw distances remain distances. A ROC-optimal threshold here is a diagnostic
upper bound on already exposed DEV, never CAL or a qualified replacement policy.
"""
from __future__ import annotations
from fractions import Fraction
import math


def finite(value):
    if type(value) not in (int,float) or not math.isfinite(value) or value<0:
        raise ValueError('patchcore_diagnostic_finite_nonnegative_score_required')
    return value


def quantiles(values):
    values=sorted(finite(v) for v in values)
    if not values:raise ValueError('patchcore_diagnostic_nonempty_values_required')
    return {name:values[max(0,(len(values)*a+b-1)//b-1)] for name,a,b in
            (('minimum',0,1),('p10',1,10),('p25',1,4),('median',1,2),('p75',3,4),('p90',9,10),('maximum',1,1))}


def roc_diagnostic(rows,*,fixed_threshold,maximum_false_positives=2):
    """Exact tie-aware AUC and attainable >= thresholds, without IDs in output."""
    if (type(rows) not in (list,tuple) or type(maximum_false_positives) is not int or maximum_false_positives<0
            or any(type(row) not in (list,tuple) or len(row)!=2 or type(row[1]) is not bool for row in rows)):
        raise ValueError('patchcore_diagnostic_explicit_score_boolean_pairs_required')
    fixed_threshold=finite(fixed_threshold)
    values=[(finite(score),positive) for score,positive in rows]
    positive=sum(p for _,p in values);negative=len(values)-positive
    if not positive or not negative or maximum_false_positives>negative:
        raise ValueError('patchcore_diagnostic_both_classes_required')
    by_score={}
    for score,label in values:
        group=by_score.setdefault(score,[0,0]);group[0 if label else 1]+=1
    # Ascending Mann-Whitney: one point for strict win, half for a tie.
    below=0;twice_wins=0
    for score,(p,n) in sorted(by_score.items()):
        twice_wins+=p*(2*below+n);below+=n
    auc=Fraction(twice_wins,2*positive*negative)
    # A threshold above the observed maximum gives the attainable zero point.
    candidates=[{'threshold':None,'threshold_relation':'above_observed_maximum','tp':0,'fp':0}]
    tp=fp=0
    for score,(p,n) in sorted(by_score.items(),reverse=True):
        tp+=p;fp+=n
        if fp<=maximum_false_positives:
            candidates.append({'threshold':score,'threshold_relation':'score_greater_than_or_equal','tp':tp,'fp':fp})
    best=min(candidates,key=lambda v:(-v['tp'],v['fp'],v['threshold'] is None,-v['threshold'] if v['threshold'] is not None else 0))
    counts=lambda threshold:{'tp':sum(label and score>=threshold for score,label in values),
                              'fp':sum(not label and score>=threshold for score,label in values)}
    fixed=counts(fixed_threshold);fixed|={'fn':positive-fixed['tp'],'tn':negative-fixed['fp']}
    best|={'fn':positive-best['tp'],'tn':negative-best['fp'],'image_recall':best['tp']/positive,
           'normal_image_fpr':best['fp']/negative}
    return {'positive_images':positive,'negative_images':negative,'score_direction':'higher_is_more_anomalous',
        'auc':float(auc),'auc_exact_fraction':{'numerator':auc.numerator,'denominator':auc.denominator},
        'fixed_policy':{'threshold':fixed_threshold,'counts':fixed},
        'best_observed_at_false_positive_cap':best,'maximum_false_positives':maximum_false_positives,
        'maximum_normal_image_fpr':maximum_false_positives/negative,
        'normal_raw_score_quantiles':quantiles([s for s,p in values if not p]),
        'positive_raw_score_quantiles':quantiles([s for s,p in values if p]),
        'purpose':'exposed_DEV_posthoc_diagnostic_only','new_threshold_qualified':False,
        'calibration_qualified':False,'confidence':None}
