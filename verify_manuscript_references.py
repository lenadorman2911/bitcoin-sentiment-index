"""Check the public manuscript selections against their numerical summaries."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
REF = ROOT / 'reference/manuscript'

def main():
    folder = REF / 'forward_returns_2026_12_01'
    h = pd.read_csv(folder / 'hypothesis_tests.csv')
    c = pd.read_csv(folder / 'association_coefficients.csv')
    primary = h[(h.family == 'Primary 45') & (h.lag_plan == 'Primary')]
    levels = c[(c.term == 'Score level') & (c.form == 'Level + controls')]
    merged = primary.merge(levels, on=['model_id', 'sample'], suffixes=('_test', '_coef'), validate='one_to_one')
    shown = pd.read_csv(REF / 'exhibits/D7_primary_associations.csv')
    assert len(merged) == len(shown) == 45
    labels = {'Directional four': 'Four-component alternative', 'Without momentum': 'Three-component alternative'}
    expected = pd.DataFrame({'index': merged.method_test.map(lambda x: labels.get(x,x)),
        'horizon_days': merged.horizon_test, 'n': merged.n_test,
        'coefficient_per_25_score_points': merged.estimate_coef,
        'newey_west_se': merged.standard_error, 'ci_lower': merged.ci_lower_coef,
        'ci_upper': merged.ci_upper_coef, 'p_value': merged.p_value_test,
        'holm_p_45': merged.holm_p, 'calendar_hac_lags': merged.calendar_hac_lags_test})
    pd.testing.assert_frame_equal(expected.reset_index(drop=True), shown, check_exact=False, rtol=1e-12, atol=1e-14)
    forecasts = pd.read_csv(folder / 'forecast_performance.csv')
    forecasts = forecasts[(forecasts.window == 90) & (forecasts.form == 'Level + controls')].copy()
    forecasts['index_label'] = forecasts.method.map(lambda x: labels.get(x,x))
    shown_forecasts = pd.read_csv(REF / 'exhibits/E2_primary_forecasts.csv')
    pd.testing.assert_frame_equal(forecasts.reset_index(drop=True), shown_forecasts, check_exact=False, rtol=1e-12, atol=1e-14)
    assert len(shown_forecasts) == 45
    assert shown_forecasts[['ci_lower','ci_upper']].notna().all().all()
    crisis = pd.read_csv(REF / 'fixed_weight_crisis_2026_11_30/event_results.csv')
    for event, expected_score in [('LUNA',0.8536585365853658),('FTX',6.1504667764964305)]:
        row = crisis[(crisis.event == event) & (crisis.variant == 'Spot share, fixed denominator')]
        assert len(row) == 1
        assert np.isclose(float(row.common_baseline_percentile.iloc[0]), expected_score, atol=1e-10, rtol=0)
    summary = {'status':'passed','D7_rows':len(shown),'E2_rows':len(shown_forecasts),
               'primary_forecast_intervals_complete':True,'fixed_weight_event_scores_checked':2,
               'meaning':'Public reference consistency, not a private-input rerun or sentiment validation'}
    print(json.dumps(summary,indent=2))

if __name__ == '__main__':
    main()
