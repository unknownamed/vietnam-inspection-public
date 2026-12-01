from fractions import Fraction
import math
import pytest
from mnc_harness.patchcore_posthoc_diagnostic import roc_diagnostic,quantiles


def test_auc_perfect_reverse_tied_and_exact_partial():
    for rows,want in (([(0.,False),(1.,True)],1.), ([(0.,True),(1.,False)],0.),
                      ([(1.,True),(1.,False)],.5), ([(0.,False),(1.,True),(1.,False),(2.,True)],.875)):
        value=roc_diagnostic(rows,fixed_threshold=1.,maximum_false_positives=0)
        assert value['auc']==want
        f=value['auc_exact_fraction'];assert Fraction(f['numerator'],f['denominator'])==Fraction(want)
        assert value['new_threshold_qualified'] is False and value['confidence'] is None


def test_best_point_preserves_ties_and_exact_inclusive_false_positive_cap():
    rows=[(1.,False),(2.,False),(2.,True),(3.,True),(4.,False),(5.,True)]
    value=roc_diagnostic(rows,fixed_threshold=3.,maximum_false_positives=1)
    best=value['best_observed_at_false_positive_cap']
    assert (best['threshold'],best['tp'],best['fp'])==(3.,2,1)
    assert value['fixed_policy']['counts']=={'tp':2,'fp':1,'fn':1,'tn':2}


def test_no_fractional_tie_interpolation_or_synthetic_zero_probability():
    rows=[(1.,True),(1.,False),(1.,False)]
    value=roc_diagnostic(rows,fixed_threshold=1.,maximum_false_positives=1)
    assert value['best_observed_at_false_positive_cap']['tp']==0
    assert value['best_observed_at_false_positive_cap']['threshold'] is None
    assert value['auc']==.5


@pytest.mark.parametrize('rows',[[(True,True),(0.,False)],[(float('nan'),True),(0.,False)],
    [(float('inf'),True),(0.,False)],[(-1.,True),(0.,False)],[(1.,1),(0.,False)],[(1.,True)]])
def test_invalid_score_label_or_single_class_rejects(rows):
    with pytest.raises(ValueError):roc_diagnostic(rows,fixed_threshold=1.,maximum_false_positives=0)


def test_small_nearest_rank_quantile_reference_and_no_mutation():
    rows=[4.,1.,2.,3.];assert quantiles(rows)['median']==2.
    assert quantiles(rows)['p90']==4. and rows==[4.,1.,2.,3.]
