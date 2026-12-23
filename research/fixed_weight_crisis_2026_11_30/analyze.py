"""Frozen-weight retrospective crisis diagnostics. Does not edit source files."""
import research_paths as paths
pillow_version = 'not used: numerical-only package'
import hashlib
import importlib.util
import json
import platform
from pathlib import Path
import numpy as np
import pandas as pd
ROOT = paths.RUN_ROOT
WORK = Path(__file__).resolve().parent
OUT = ROOT / 'outputs/fixed_weight_crisis_2026_11_30'
INPUT = paths.INPUT
SPOT = paths.SPOT
LEGACY = paths.PACKAGE / 'reproduction/spot_crisis/reproduce.py'
LABELS = {'momentum_7d': '7-day momentum', 'volatility_30d': '30-day volatility', 'btc_dominance_proxy': 'Bitcoin dominance proxy', 'volume_usd_proxy': 'Unsigned trading volume', 'usdt_dominance': 'USDT dominance', 'google_trends_sentiment_ratio': 'Google Trends ratio', 'wikipedia_views_bitcoin': 'Wikipedia pageviews', 'reddit_sentiment_score': 'Reddit sentiment', 'github_commits': 'GitHub commits'}

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def ecdf(history, value):
    h = np.asarray(history, dtype=float)
    h = h[np.isfinite(h)]
    return float(100 * np.mean(h <= value)) if len(h) and np.isfinite(value) else np.nan

def counterfactuals(base, volume, replacement):
    eligible = base.notna() & volume.notna()
    exclusion = (base - volume).where(eligible)
    substituted = (exclusion + replacement).where(eligible & replacement.notna())
    return (exclusion, substituted)

def boundary_tests():
    assert np.isclose(ecdf([1, 1, 3, np.nan], 1), 200 / 3)
    assert ecdf([1, 2], 0) == 0 and ecdf([1, 2], 3) == 100
    assert np.isnan(ecdf([], 1)) and np.isnan(ecdf([1], np.nan))
    a, b = counterfactuals(pd.Series([2.0, 2.0, np.nan]), pd.Series([1.0, 1.0, 1.0]), pd.Series([3.0, np.nan, 3.0]))
    np.testing.assert_allclose(a, [1, 1, np.nan], equal_nan=True)
    np.testing.assert_allclose(b, [4, np.nan, np.nan], equal_nan=True)
    empty = pd.DataFrame({'a': [np.nan], 'b': [np.nan]})
    denominator = empty.notna().mul(pd.Series({'a': 0.3, 'b': 0.7})).sum(axis=1).replace(0, np.nan)
    assert denominator.isna().all()
    assert (empty.sum(axis=1, min_count=1) / denominator).isna().all()
    constant = pd.Series(np.ones(100))
    std = constant.rolling(90, min_periods=90).std(ddof=1).replace(0, np.nan)
    assert std.isna().all()

def main():
    if OUT.exists():
        raise FileExistsError(f'Will not overwrite results: {OUT}')
    input_hash, spot_hash = (digest(INPUT), digest(SPOT))
    assert input_hash == '0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc'
    assert spot_hash == '8e013cd7929bcca674f452bf690699c50f1068d18d9eeeaee2bca5ac78ac9278'
    protocol_hash = digest(WORK / 'PROTOCOL.md')
    spec = importlib.util.spec_from_file_location('legacy_crisis', LEGACY)
    legacy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(legacy)
    data, spot = (pd.read_csv(INPUT, parse_dates=['date']), pd.read_csv(SPOT, parse_dates=['date']))
    old, all_weights = legacy.calculate(data, spot)
    legacy_errors = legacy.verify(old, all_weights)
    boundary_tests()
    x = pd.DataFrame({c: data[c + '_rz_90'] for c in legacy.DIRECTIONS})
    assert not np.isinf(x.to_numpy()).any()
    fitted = legacy.fit_weights(x, data.log_return, data.date)
    w = fitted.set_index('component').weight.reindex(x.columns)
    signs = pd.Series(legacy.DIRECTIONS).reindex(x.columns)
    denominator = x.notna().mul(w).sum(axis=1).replace(0, np.nan)
    contributions = x.mul(signs).mul(w).div(denominator, axis=0)
    baseline = contributions.sum(axis=1, min_count=1)
    np.testing.assert_allclose(baseline, legacy.aggregate(x, legacy.DIRECTIONS, fitted), atol=1e-12, rtol=1e-12, equal_nan=True)
    share = data.date.map(spot.set_index('date').taker_buy_usdt / spot.set_index('date').volume_usdt.replace(0, np.nan))
    assert share.dropna().between(0, 1).all()
    rolling = share.rolling(90, min_periods=90)
    z = (share - rolling.mean()) / rolling.std(ddof=1).replace(0, np.nan)
    replacement_contribution = z * w['volume_usd_proxy'] / denominator
    removed, replaced = counterfactuals(baseline, contributions.volume_usd_proxy, replacement_contribution)
    other = x.drop(columns='volume_usd_proxy')
    conventional = legacy.aggregate(other, signs.drop('volume_usd_proxy').to_dict(), fitted)
    np.testing.assert_allclose(removed, contributions.drop(columns='volume_usd_proxy').sum(axis=1, min_count=1).where(x.volume_usd_proxy.notna()), atol=1e-12, equal_nan=True)
    temp = contributions.copy()
    temp['volume_usd_proxy'] = replacement_contribution
    np.testing.assert_allclose(replaced, temp.sum(axis=1, min_count=1).where(x.volume_usd_proxy.notna() & z.notna()), atol=1e-12, equal_nan=True)
    pd.testing.assert_frame_equal(temp.drop(columns='volume_usd_proxy'), contributions.drop(columns='volume_usd_proxy'))
    variants = {'Original': baseline, 'Volume removed, fixed denominator': removed, 'Spot share, fixed denominator': replaced, 'Volume removed, renormalized sensitivity': conventional}
    event_rows, component_rows = ([], [])
    for event, date in legacy.EVENTS.items():
        i = data.index[data.date.eq(date)].item()
        history = baseline.iloc[:i + 1]
        for name, values in variants.items():
            event_rows.append({'event': event, 'date': date, 'variant': name, 'raw_index': float(values.iloc[i]), 'common_baseline_percentile': ecdf(history, values.iloc[i]), 'own_history_percentile_secondary': float(values.expanding().rank(pct=True).iloc[i] * 100), 'baseline_reference_n': int(history.notna().sum()), 'available_components': int(x.iloc[i].notna().sum()), 'baseline_available_weight': float(denominator.iloc[i]), 'frozen_volume_weight': float(w['volume_usd_proxy'])})
        for c in x:
            observed = bool(pd.notna(x.loc[i, c]))
            component_rows.append({'event': event, 'date': date, 'component': c, 'label': LABELS[c], 'observed': observed, 'normalized_value': float(x.loc[i, c]), 'direction': int(signs[c]), 'frozen_weight': float(w[c]), 'availability_denominator': float(denominator.iloc[i]), 'baseline_contribution': float(contributions.loc[i, c]), 'spot_normalized_value': float(z.iloc[i]) if c == 'volume_usd_proxy' else np.nan, 'spot_replacement_contribution': float(replacement_contribution.iloc[i]) if c == 'volume_usd_proxy' else np.nan})
    events = pd.DataFrame(event_rows)
    components = pd.DataFrame(component_rows)
    rank_differences = []
    for event, date in legacy.EVENTS.items():
        i = data.index[data.date.eq(date)].item()
        archived = old.loc[(old.event == event) & (old.variant == 'original_volume')].iloc[0]
        assert abs(baseline.iloc[i] - archived.raw_index) < 1e-12
        rank_differences.append(float(ecdf(baseline.iloc[:i + 1], baseline.iloc[i]) - archived.score))
    assert digest(INPUT) == input_hash and digest(SPOT) == spot_hash
    assert digest(WORK / 'PROTOCOL.md') == protocol_hash
    OUT.mkdir(parents=True, exist_ok=False)
    events.to_csv(OUT / 'event_results.csv', index=False)
    components.to_csv(OUT / 'component_contributions.csv', index=False)
    fitted.assign(label=fitted.component.map(LABELS)).to_csv(OUT / 'frozen_baseline_weights.csv', index=False)
    old.to_csv(OUT / 'archived_refitted_results.csv', index=False)
    daily = pd.DataFrame({'date': data.date, 'baseline_denominator': denominator, 'available_components': x.notna().sum(axis=1), 'spot_share_z90': z})
    for name, values in variants.items():
        daily[name] = values
        daily[name + ' common percentile'] = [ecdf(baseline.iloc[:i + 1], v) for i, v in enumerate(values)]
    daily.to_csv(OUT / 'daily_series.csv', index=False)
    lim_values = []
    for event in legacy.EVENTS:
        vals = components.loc[components.event.eq(event), 'baseline_contribution'].fillna(0).to_numpy()
        lim_values.extend(np.cumsum(vals))
        er = events.loc[events.event.eq(event)].set_index('variant')
        lim_values.extend(er.raw_index)
    lower, upper = (min(-0.2, min(lim_values) - 0.45), max(0.2, max(lim_values) + 0.65))
    report = {'input_sha256': input_hash, 'spot_sha256': spot_hash, 'protocol_sha256': protocol_hash, 'script_sha256': digest(__file__), 'legacy_reproducer_sha256': digest(LEGACY), 'legacy_maximum_errors': legacy_errors, 'legacy_records_checked': {'events': 6, 'weights': 26}, 'input_rows': len(data), 'spot_rows': len(spot), 'calibration_dates': int(data.date.between(legacy.START, legacy.END).sum()), 'baseline_valid_days': int(baseline.notna().sum()), 'replacement_valid_days': int(replaced.notna().sum()), 'sample_a_replacement_valid_days': int((replaced.notna() & data.date.between(legacy.START, legacy.END)).sum()), 'common_cdf_minus_archived_average_rank': rank_differences, 'tests': ['archived replication', 'hash identity before/after', 'baseline independent summation', 'exclusion additivity', 'replacement additivity', 'non-volume contribution identity', 'ECDF ties/boundaries', 'missing replacement', 'all missing denominator', 'zero rolling SD'], 'versions': {'python': platform.python_version(), 'numpy': np.__version__, 'pandas': pd.__version__, 'Pillow': pillow_version}, 'interpretation': 'Retrospective diagnostic only. Deletion without renormalization is a zero-contribution counterfactual. Common percentiles use baseline history, not counterfactual histories.', 'output_sha256': {p.name: digest(p) for p in OUT.iterdir() if p.is_file()}}
    (OUT / 'verification.json').write_text(json.dumps(report, indent=2) + '\n')
    payload = {'events': events.replace({np.nan: None}).to_dict('records'), 'components': components.replace({np.nan: None}).to_dict('records'), 'weights': fitted.assign(label=fitted.component.map(LABELS)).to_dict('records'), 'verification': report, 'sources': {'prepared_input': str(INPUT), 'public_spot': str(SPOT), 'protocol': str(WORK / 'PROTOCOL.md')}}
    (OUT / 'workbook_inputs.json').write_text(json.dumps(payload, indent=2, allow_nan=False) + '\n')
    print(events[['event', 'variant', 'raw_index', 'common_baseline_percentile']].to_string(index=False))
    print(json.dumps({'available_weight': events.baseline_available_weight.unique().tolist(), 'volume_weight': w['volume_usd_proxy'], 'checks': report['tests']}))
if __name__ == '__main__':
    main()
