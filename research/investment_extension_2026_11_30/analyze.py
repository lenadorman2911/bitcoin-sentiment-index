"""Chronologically calibrated, exploratory investment extensions.

All source files and prior results remain unchanged. See PROTOCOL.md.
"""
import research_paths as paths
from pathlib import Path
import hashlib
import json
import platform
import subprocess
from datetime import datetime, timezone
import numpy as np
import pandas as pd
WORK = Path(__file__).resolve().parent
ROOT = paths.RUN_ROOT
OUT = ROOT / 'outputs/investment_extension_2026_11_30'
INPUT = paths.INPUT
REPO = paths.PACKAGE
API = 'https://markets.newyorkfed.org/api/rates/secured/sofr/search.json?startDate=2024-12-01&endDate=2026-08-26'
START, CUT, END = (pd.Timestamp('2021-11-01'), pd.Timestamp('2024-12-31'), pd.Timestamp('2026-08-26'))
DATES = pd.date_range('2025-01-04', END)
FAMILIES = {'market': {'momentum_7d': 1, 'volatility_30d': -1, 'btc_dominance_proxy': -1, 'volume_usd_proxy': 1, 'usdt_dominance': -1}, 'derivatives': {'funding_zscore': 1, 'liquidation_proxy': -1, 'dvol': -1}, 'behavioral': {'google_trends_sentiment_ratio': 1, 'wikipedia_views_bitcoin': 1, 'reddit_sentiment_score': 1, 'github_commits': 1}}
DIRECTIONS = {c: s for group in FAMILIES.values() for c, s in group.items()}
METHODS = ['Alternative.me', 'EW', 'CW', 'PCA', 'Momentum-volatility']
RULES = ['20/80', '25/75', '35/65', 'Gradual 25/75']
FREQUENCIES = ['Daily', 'Weekly', 'Monthly']
COSTS = [0, 10, 15, 25, 50]
CASH_CASES = ['SOFR proxy', 'Zero yield', 'SOFR minus 100bp']
PASSIVES = {'Bitcoin buy-and-hold': 1.0, '25% Bitcoin / 75% cash': 0.25, '50% Bitcoin / 50% cash': 0.5, '75% Bitcoin / 25% cash': 0.75, 'Cash': 0.0}

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def json_write(path, value):

    def clean(item):
        if isinstance(item, dict):
            return {key: clean(entry) for key, entry in item.items()}
        if isinstance(item, (list, tuple)):
            return [clean(entry) for entry in item]
        if isinstance(item, (float, np.floating)) and (not np.isfinite(item)):
            return None
        return item
    Path(path).write_text(json.dumps(clean(value), indent=2, allow_nan=False, default=str) + '\n')

def ew_from(x):
    return pd.concat([x[list(group)].mul(pd.Series(group)).mean(axis=1) for group in FAMILIES.values()], axis=1).mean(axis=1)

def fit(data):
    cols = [c + '_rz_90' for c in DIRECTIONS]
    x = data[cols].copy()
    x.columns = list(DIRECTIONS)
    train = data.date.between(START, CUT)
    future = data.loc[train, 'log_return'].reset_index(drop=True).abs().shift(-1)
    q = float(future.quantile(0.9))
    stress = future.ge(q)
    rows = []
    for c in x:
        feature = x.loc[train, c].reset_index(drop=True)
        valid = stress & feature.notna() & future.notna()
        assert valid.sum() >= 30
        rho = float(np.corrcoef(feature[valid].rank(), future[valid].rank())[0, 1])
        rows.append({'component': c, 'direction': DIRECTIONS[c], 'cw_stress_rho': rho, 'cw_n': int(valid.sum()), 'raw_weight': abs(rho)})
    parameters = pd.DataFrame(rows)
    parameters['cw_weight'] = parameters.raw_weight / parameters.raw_weight.sum()
    w = parameters.set_index('component').cw_weight
    cw = pd.Series(0.0, index=data.index)
    denom = pd.Series(0.0, index=data.index)
    for c, direction in DIRECTIONS.items():
        valid = x[c].notna()
        cw.loc[valid] += w[c] * direction * x.loc[valid, c]
        denom.loc[valid] += w[c]
    cw /= denom.replace(0, np.nan)
    formal = data.date.between(START + pd.Timedelta(days=90), CUT)
    complete = formal & x.notna().all(axis=1)
    signed = x.loc[complete].mul(pd.Series(DIRECTIONS)).to_numpy()
    mean, sd = (signed.mean(axis=0), signed.std(axis=0, ddof=1))
    standardized = (signed - mean) / sd
    _, singular, vt = np.linalg.svd(standardized, full_matrices=False)
    loading = vt[0].copy()
    orientation = float(np.corrcoef(standardized @ loading, ew_from(x.loc[complete]))[0, 1])
    if orientation < 0:
        loading *= -1
    elif abs(orientation) < 1e-12 and loading[np.argmax(abs(loading))] < 0:
        loading *= -1
    eigen = singular ** 2 / (len(signed) - 1)
    np.testing.assert_allclose(standardized.T @ standardized / (len(signed) - 1) @ loading, eigen[0] * loading, atol=1e-09, rtol=1e-09)
    parameters['pca_mean'], parameters['pca_sd'], parameters['pca_loading'] = (mean, sd, loading)
    pca = pd.Series(np.nan, index=data.index)
    valid = x.notna().all(axis=1)
    pca.loc[valid] = (x.loc[valid].mul(pd.Series(DIRECTIONS)).to_numpy() - mean) / sd @ loading
    raw = pd.DataFrame({'Alternative.me': data.cfgi, 'EW': ew_from(x), 'CW': cw, 'PCA': pca, 'Momentum-volatility': 0.5 * (x.momentum_7d - x.volatility_30d)})
    common = formal & raw.notna().all(axis=1)
    scores = raw.copy()
    mappings = {}
    for method in METHODS[1:]:
        history = np.sort(raw.loc[common, method].to_numpy())
        mappings[method] = history
        scores[method] = np.where(raw[method].notna(), 100 * np.searchsorted(history, raw[method], side='right') / len(history), np.nan)
    metadata = {'calibration_dates': int(train.sum()), 'stress_days': int(stress.sum()), 'stress_q90': q, 'latest_training_outcome': str(CUT.date()), 'latest_training_predictor': '2024-12-30', 'pca_complete_training_dates': int(complete.sum()), 'pca_explained_variance_ratio': float(eigen[0] / eigen.sum()), 'common_cdf_n': int(common.sum()), 'common_cdf_start': str(data.loc[common, 'date'].min().date()), 'common_cdf_end': str(data.loc[common, 'date'].max().date())}
    return (raw, scores, parameters, metadata, formal, mappings)

def schedule(freq):
    execution_dates = DATES - pd.Timedelta(days=1)
    flag = np.ones(len(DATES), dtype=bool) if freq == 'Daily' else execution_dates.weekday == 0 if freq == 'Weekly' else execution_dates.day == 1
    flag = np.array(flag, copy=True)
    flag[0] = True
    return flag

def targets(signal, rule, freq, initial_state=0):
    signal = np.asarray(signal, float)
    if len(signal) != len(DATES) or not np.isfinite(signal).all():
        raise ValueError('Missing or misaligned signal')
    scheduled = schedule(freq)
    out = np.full(len(signal), np.nan)
    state = float(initial_state)
    for i, score in enumerate(signal):
        if not scheduled[i]:
            continue
        if rule.startswith('Gradual'):
            target = np.clip((75 - score) / 50, 0, 1)
        else:
            lower, upper = map(int, rule.split('/'))
            if score <= lower:
                state = 1.0
            elif score >= upper:
                state = 0.0
            target = state
        out[i] = target
    return out

def simulate(target, btc, cash, cost_bps):
    """Exact two-asset post-cost targets, allowing NaN = no execution."""
    c = cost_bps / 10000
    fee_rate = min(cost_bps, 10) / 10000
    fee_share = fee_rate / c if c else 0.0
    n = len(btc)
    result = {name: np.empty(n) for name in ['net_return', 'weight_before', 'btc_exposure', 'trade_fraction', 'fee_payment', 'slippage_payment', 'wealth']}
    before, wealth, trades = (0.0, 1.0, 0)
    for i in range(n):
        w = before if np.isnan(target[i]) else float(target[i])
        if not 0 <= w <= 1 or not np.isfinite(btc[i] + cash[i]) or btc[i] <= -1 or (cash[i] <= -1):
            raise ValueError('Invalid weight or return')
        delta = w - before
        q = c * delta / (1 + c * w) if delta >= 0 else c * -delta / (1 - c * w)
        traded = abs(w * (1 - q) - before)
        if abs(q - c * traded) > 1e-12:
            raise AssertionError('Cost/notional conservation failed')
        payment = wealth * q
        growth = 1 + w * btc[i] + (1 - w) * cash[i]
        result['weight_before'][i], result['btc_exposure'][i] = (before, w)
        result['net_return'][i] = (1 - q) * growth - 1
        result['trade_fraction'][i] = traded
        result['fee_payment'][i], result['slippage_payment'][i] = (payment * fee_share, payment * (1 - fee_share))
        wealth *= (1 - q) * growth
        before = w * (1 + btc[i]) / growth
        result['wealth'][i] = wealth
        trades += int(traded > 1e-12)
    terminal = c * before
    payment = wealth * terminal
    result['net_return'][-1] = (1 + result['net_return'][-1]) * (1 - terminal) - 1
    result['trade_fraction'][-1] += before
    result['fee_payment'][-1] += payment * fee_share
    result['slippage_payment'][-1] += payment * (1 - fee_share)
    result['wealth'][-1] *= 1 - terminal
    result['drawdown'] = result['wealth'] / np.maximum.accumulate(np.r_[1.0, result['wealth']])[1:] - 1
    result['trades'] = trades + int(before > 1e-12)
    return result

def independent_units(target, btc, cash, cost_bps):
    """Independent accounting in Bitcoin units and cash, with bisection costs."""
    price, units, money = (1.0, 0.0, 1.0)
    c = cost_bps / 10000
    wealths = []
    for i in range(len(btc)):
        wealth = units * price + money
        if not np.isnan(target[i]):
            weight = target[i]
            lower, upper = (0.0, wealth * min(c * 2, 0.5) + 1e-15)
            for _ in range(55):
                fee = (lower + upper) / 2
                desired = weight * (wealth - fee)
                residual = fee - c * abs(desired - units * price)
                if residual > 0:
                    upper = fee
                else:
                    lower = fee
            fee = (lower + upper) / 2
            money = (1 - weight) * (wealth - fee)
            units = weight * (wealth - fee) / price
        price *= 1 + btc[i]
        money *= 1 + cash[i]
        wealths.append(units * price + money)
    wealths[-1] -= c * units * price
    return np.asarray(wealths)

def metrics(path, cash):
    r = path['net_return']
    growth = path['wealth']
    sd = float(np.std(r, ddof=1))
    excess = r - cash
    ex_sd = float(np.std(excess, ddof=1))
    downside = float(np.sqrt(np.mean(np.minimum(excess, 0) ** 2)))
    cagr = float(growth[-1] ** (365 / len(r)) - 1)
    mdd = float(path['drawdown'].min())
    return {'total_return': float(growth[-1] - 1), 'cagr': cagr, 'annual_volatility': sd * np.sqrt(365), 'sharpe_excess_cash': float(excess.mean() / ex_sd * np.sqrt(365)) if ex_sd > 1e-15 else np.nan, 'sortino_excess_cash': float(excess.mean() / downside * np.sqrt(365)) if downside > 1e-15 else np.nan, 'maximum_drawdown': mdd, 'calmar': cagr / abs(mdd) if abs(mdd) > 1e-15 else np.nan, 'turnover_one_way': float(path['trade_fraction'].sum()), 'average_btc_exposure': float(path['btc_exposure'].mean()), 'trades_including_liquidation': int(path['trades']), 'fees_per_initial_capital': float(path['fee_payment'].sum()), 'slippage_per_initial_capital': float(path['slippage_payment'].sum()), 'costs_per_initial_capital': float(path['fee_payment'].sum() + path['slippage_payment'].sum())}

def cash_inputs(response):
    records = json.loads(response)['refRates']
    source = pd.DataFrame(records).sort_values('effectiveDate').reset_index(drop=True)
    assert source.type.eq('SOFR').all() and source.effectiveDate.is_unique
    source['effective_date'] = pd.to_datetime(source.effectiveDate)
    source['publication_date_assumed'] = source.effective_date.shift(-1)
    assert np.isfinite(source.percentRate).all() and source.percentRate.between(0, 25).all()
    dated = pd.DataFrame({'date': DATES, 'previous_close': DATES - pd.Timedelta(days=1)})
    aligned = pd.merge_asof(dated, source.dropna(subset=['publication_date_assumed']), left_on='previous_close', right_on='publication_date_assumed', direction='backward')
    if aligned.percentRate.isna().any():
        raise ValueError('Missing SOFR coverage')
    assert (aligned.publication_date_assumed <= aligned.previous_close).all()
    assert (aligned.effective_date < aligned.publication_date_assumed).all()
    assert (aligned.previous_close - aligned.publication_date_assumed).dt.days.max() <= 5
    aligned['sofr_proxy_daily_return'] = aligned.percentRate / 100 / 360
    aligned['sofr_minus_100bp_daily_return'] = np.maximum(aligned.percentRate - 1, 0) / 100 / 360
    return (source, aligned)

def self_tests():
    r = np.array([0.1, -0.05, 0.02, 0.01])
    cash = np.zeros(4)
    bh = simulate(np.ones(4), r, cash, 10)
    assert np.isclose(bh['wealth'][-1], np.prod(1 + r) * (0.999 / 1.001))
    flat = simulate(np.array([1.0, 0.0, 1.0, 0.0]), np.zeros(4), cash, 10)
    assert np.isclose(flat['wealth'][-1], (0.999 / 1.001) ** 2)
    pure = simulate(np.zeros(4), r, np.full(4, 0.001), 15)
    np.testing.assert_allclose(pure['wealth'], np.cumprod(np.full(4, 1.001)))
    assert pure['trades'] == 0 and pure['trade_fraction'].sum() == 0
    drift = simulate(np.array([0.5, np.nan, np.nan, np.nan]), r, cash, 0)
    np.testing.assert_allclose(drift['wealth'], 0.5 * np.cumprod(1 + r) + 0.5, atol=1e-12)
    assert np.all(drift['trade_fraction'][1:-1] == 0)
    nofee = simulate(np.array([1.0, 0.0, 1.0, 0.0]), r, cash, 0)
    np.testing.assert_allclose(nofee['net_return'], [0.1, 0, 0.02, 0])
    for cost in [0, 15, 50]:
        target = np.array([0.5, np.nan, 1.0, 0.0])
        primary = simulate(target, r, np.full(4, 0.0001), cost)
        np.testing.assert_allclose(primary['wealth'], independent_units(target, r, np.full(4, 0.0001), cost), atol=1e-12, rtol=1e-12)
    neutral = np.full(len(DATES), 50.0)
    signal = neutral.copy()
    signal[:5] = [25, 50, 75, 50, 25]
    t = targets(signal, '25/75', 'Daily')
    np.testing.assert_array_equal(t[:5], [1, 1, 0, 0, 1])
    assert np.all(targets(neutral, '25/75', 'Daily') == 0)
    assert np.all(targets(neutral, '25/75', 'Daily', 1) == 1)
    bad = signal.copy()
    bad[1] = np.nan
    try:
        targets(bad, '25/75', 'Daily')
    except ValueError:
        pass
    else:
        raise AssertionError('Missing signal was accepted')
    for freq in FREQUENCIES:
        s = schedule(freq)
        assert s[0]
        exec_dates = DATES[1:] - pd.Timedelta(days=1)
        if freq == 'Weekly':
            assert np.all(exec_dates[s[1:]].weekday == 0)
        if freq == 'Monthly':
            assert np.all(exec_dates[s[1:]].day == 1)

def bootstrap(paths, matched):
    ids = list(paths)
    difference = np.column_stack([paths[k]['net_return'] - matched[k]['net_return'] for k in ids])
    rng = np.random.default_rng(20261130)
    n, count, block = (len(DATES), 4999, 60)
    starts = rng.integers(0, n, size=(count, int(np.ceil(n / block))))
    indices = ((starts[:, :, None] + np.arange(block)) % n).reshape(count, -1)[:, :n]
    frequencies = np.zeros((count, n), dtype=float)
    for i in range(count):
        frequencies[i] = np.bincount(indices[i], minlength=n) / n
    observed = difference.mean(axis=0) * 365
    estimates = frequencies @ difference * 365
    lower, upper = np.quantile(estimates, [0.025, 0.975], axis=0)
    p = (1 + np.sum(np.abs(estimates - observed) >= np.abs(observed), axis=0)) / (count + 1)
    order = np.argsort(p)
    adjusted = np.empty_like(p)
    adjusted[order] = np.minimum(1, np.maximum.accumulate((len(p) - np.arange(len(p))) * p[order]))
    return pd.DataFrame({'strategy_id': ids, 'annualized_mean_excess_vs_matched': observed, 'bootstrap_ci_lower': lower, 'bootstrap_ci_upper': upper, 'bootstrap_p_two_sided': p, 'holm_p_60': adjusted, 'bootstrap_draws': count, 'block_days': block})

def main():
    if OUT.exists():
        raise FileExistsError(f'Preserving previous results: {OUT}')
    input_hash = sha(INPUT)
    protocol_hash = sha(WORK / 'PROTOCOL.md')
    assert input_hash == '0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc'
    data = pd.read_csv(INPUT, parse_dates=['date'])
    assert len(data) == 3297 and data.date.is_unique and data.date.is_monotonic_increasing
    assert data.date.diff().dropna().eq(pd.Timedelta(days=1)).all()
    np.testing.assert_allclose(data.price.pct_change().iloc[1:], data['return'].iloc[1:], atol=1e-14, rtol=1e-14)
    self_tests()
    normalization_errors = {}
    for c in DIRECTIONS:
        rolled = data[c].rolling(90, min_periods=90)
        rebuilt = (data[c] - rolled.mean()) / rolled.std(ddof=1).replace(0, np.nan)
        np.testing.assert_allclose(rebuilt, data[c + '_rz_90'], atol=1e-09, rtol=1e-09, equal_nan=True)
        normalization_errors[c] = float((rebuilt - data[c + '_rz_90']).abs().max())
    raw, scores, params, calibration, formal, mappings = fit(data)
    ref = pd.read_csv(REPO / 'reference/parameters.csv')
    ref = ref.loc[ref['sample'].eq('sample_a_2021_plus') & ref.version.eq('baseline_all_families') & ref['mask'].eq(0) & ref.window.eq(90) & ref.scope.eq('fixed_training_holdout')].set_index('component').loc[params.component]
    calibration_errors = {}
    for field in ['cw_weight', 'cw_stress_rho', 'cw_n', 'pca_mean', 'pca_sd', 'pca_loading']:
        np.testing.assert_allclose(params[field], ref[field], atol=1e-10, rtol=1e-10)
        calibration_errors[field] = float(np.max(np.abs(params[field].to_numpy() - ref[field].to_numpy())))
    changed = data.copy()
    future = changed.date > CUT
    for c in [c + '_rz_90' for c in DIRECTIONS] + ['log_return', 'cfgi']:
        changed.loc[future, c] = changed.loc[future, c] * -777 + 123
    _, _, changed_params, changed_cal, _, changed_mapping = fit(changed)
    pd.testing.assert_frame_equal(params, changed_params)
    assert calibration == changed_cal
    for method in mappings:
        np.testing.assert_array_equal(mappings[method], changed_mapping[method])
    bydate = data.set_index('date')
    btc = bydate.loc[DATES, 'return'].to_numpy()
    assert len(btc) == 600 and np.isfinite(btc).all()
    raw.index = data.date
    scores.index = data.date
    legacy = []
    old = pd.read_csv(REPO / 'reference/primary_metrics.csv')
    for method in ['EW', 'CW', 'PCA']:
        threshold = float(raw.loc[data.loc[formal, 'date'], method].median())
        signal = raw.loc[DATES - pd.Timedelta(days=2), method].to_numpy()
        path = simulate((signal < threshold).astype(float), btc, np.zeros(600), 10)
        m = metrics(path, np.zeros(600))
        expected = old.loc[old['sample'].eq('sample_a_2021_plus') & old.version.eq('baseline_all_families') & old['mask'].eq(0) & old.window.eq(90) & old.method.eq(method.lower())].iloc[0]
        for field in ['total_return', 'cagr', 'annual_volatility', 'maximum_drawdown']:
            np.testing.assert_allclose(m[field], expected[field], atol=1e-10, rtol=1e-10)
        legacy.append({'method': method, 'threshold': threshold, 'reproduced_total_return': m['total_return'], 'archived_total_return': float(expected.total_return)})
    print('Verified archived W=90 median results and all training parameters.', flush=True)
    cached_source = paths.SOFR
    response = paths.SOFR.read_bytes()
    source, cash_alignment = cash_inputs(response)
    cash_arrays = {'SOFR proxy': cash_alignment.sofr_proxy_daily_return.to_numpy(), 'Zero yield': np.zeros(600), 'SOFR minus 100bp': cash_alignment.sofr_minus_100bp_daily_return.to_numpy()}
    signal_arrays = {lag: {method: scores.loc[DATES - pd.Timedelta(days=lag), method].to_numpy() for method in METHODS} for lag in [2, 3]}
    assert all((np.isfinite(a).all() and np.all((a >= 0) & (a <= 100)) for group in signal_arrays.values() for a in group.values()))
    definitions = [(method, rule, freq) for method in METHODS for rule in RULES for freq in FREQUENCIES]
    target_arrays = {(lag, method, rule, freq): targets(signal_arrays[lag][method], rule, freq) for lag in [2, 3] for method, rule, freq in definitions}
    rows, passive_rows, main_paths, main_matched, main_metadata = ([], [], {}, {}, [])
    passive_cache = {}
    for case, cash in cash_arrays.items():
        for cost in COSTS:
            controls = {label: simulate(np.full(600, weight), btc, cash, cost) for label, weight in PASSIVES.items()}
            passive_cache[case, cost] = controls
            for label, path in controls.items():
                passive_rows.append({'portfolio': label, 'cash_case': case, 'cost_bps': cost, **metrics(path, cash)})
            for lag in [2, 3]:
                for method, rule, freq in definitions:
                    key = f'{method}|{rule}|{freq}'
                    target = target_arrays[lag, method, rule, freq]
                    path = simulate(target, btc, cash, cost)
                    summary = metrics(path, cash)
                    matched = simulate(np.full(600, summary['average_btc_exposure']), btc, cash, cost)
                    matched_metrics = metrics(matched, cash)
                    record = {'strategy_id': key, 'method': method, 'rule': rule, 'frequency': freq, 'cash_case': case, 'cost_bps': cost, 'signal_return_lag_days': lag, 'n_returns': 600, **summary, 'matched_total_return': matched_metrics['total_return'], 'matched_maximum_drawdown': matched_metrics['maximum_drawdown'], 'matched_sharpe': matched_metrics['sharpe_excess_cash'], 'excess_total_vs_matched': summary['total_return'] - matched_metrics['total_return'], 'excess_total_vs_buy_hold': summary['total_return'] - (controls['Bitcoin buy-and-hold']['wealth'][-1] - 1), 'excess_total_vs_50_50': summary['total_return'] - (controls['50% Bitcoin / 50% cash']['wealth'][-1] - 1)}
                    rows.append(record)
                    if case == 'SOFR proxy' and cost == 15 and (lag == 2):
                        main_paths[key], main_matched[key] = (path, matched)
                        main_metadata.append(record)
            print(f'Completed {case}, {cost} bp.', flush=True)
    grid = pd.DataFrame(rows)
    assert len(grid) == 1800 and len(main_paths) == 60
    primary = pd.DataFrame(main_metadata)
    checks = []
    for method, rule, freq in [('Alternative.me', '25/75', 'Daily'), ('CW', 'Gradual 25/75', 'Weekly'), ('PCA', 'Gradual 25/75', 'Monthly')]:
        target = target_arrays[2, method, rule, freq]
        checked = independent_units(target, btc, cash_arrays['SOFR proxy'], 15)
        np.testing.assert_allclose(checked, main_paths[f'{method}|{rule}|{freq}']['wealth'], atol=1e-10, rtol=1e-10)
        checks.append(f'{method}, {rule}, {freq}')
    initial_state = []
    for method, rule, freq in definitions:
        if rule.startswith('Gradual'):
            continue
        path = simulate(targets(signal_arrays[2][method], rule, freq, 1), btc, cash_arrays['SOFR proxy'], 15)
        initial_state.append({'strategy_id': f'{method}|{rule}|{freq}', 'initial_binary_state': 1, **metrics(path, cash_arrays['SOFR proxy'])})
    inference = bootstrap(main_paths, main_matched)
    primary = primary.merge(inference, on='strategy_id', validate='one_to_one')
    assert sha(INPUT) == input_hash and sha(WORK / 'PROTOCOL.md') == protocol_hash
    OUT.mkdir(parents=True, exist_ok=False)
    (OUT / 'sofr_official_response.json').write_bytes(response)
    source.to_csv(OUT / 'sofr_source_records.csv', index=False)
    cash_alignment.to_csv(OUT / 'cash_proxy_alignment.csv', index=False)
    params.to_csv(OUT / 'frozen_calibration_parameters.csv', index=False)
    pd.DataFrame(legacy).to_csv(OUT / 'archived_investment_replication.csv', index=False)
    pd.DataFrame({method: pd.Series(value) for method, value in mappings.items()}).to_csv(OUT / 'frozen_training_cdf_references.csv', index=False)
    signals = scores.reset_index().rename(columns={'index': 'date'})
    signals.to_csv(OUT / 'daily_index_scores.csv', index=False)
    primary.to_csv(OUT / 'primary_60_strategies.csv', index=False)
    grid.to_csv(OUT / 'all_1800_sensitivities.csv', index=False)
    pd.DataFrame(passive_rows).to_csv(OUT / 'passive_controls.csv', index=False)
    pd.DataFrame(initial_state).to_csv(OUT / 'initial_state_sensitivity.csv', index=False)
    inference.to_csv(OUT / 'paired_block_bootstrap.csv', index=False)
    long_paths = []
    for key, path in main_paths.items():
        method, rule, freq = key.split('|')
        block = pd.DataFrame({name: value for name, value in path.items() if name != 'trades'})
        block.insert(0, 'date', DATES)
        block.insert(0, 'strategy_id', key)
        block['signal_date'] = DATES - pd.Timedelta(days=2)
        block['execution_date'] = DATES - pd.Timedelta(days=1)
        block['scheduled_execution'] = schedule(freq)
        block['signal'] = signal_arrays[2][method]
        block['target_if_scheduled'] = target_arrays[2, method, rule, freq]
        block['matched_net_return'] = main_matched[key]['net_return']
        long_paths.append(block)
    pd.concat(long_paths, ignore_index=True).to_csv(OUT / 'primary_daily_ledger.csv', index=False)
    central = {method: main_paths[f'{method}|25/75|Daily'] for method in METHODS}
    controls = passive_cache['SOFR proxy', 15]
    central.update({name: controls[name] for name in ['Bitcoin buy-and-hold', '50% Bitcoin / 50% cash', 'Cash']})
    daily = pd.DataFrame({'date': DATES, 'cash_return': cash_arrays['SOFR proxy']})
    wealth = pd.DataFrame({'date': [pd.Timestamp('2025-01-03')] + list(DATES)})
    drawdown = wealth[['date']].copy()
    for label, path in central.items():
        daily[label] = path['net_return']
        wealth[label] = np.r_[1.0, path['wealth']]
        drawdown[label] = np.r_[0.0, path['drawdown']]
    daily.to_csv(OUT / 'central_daily_returns.csv', index=False)
    wealth.to_csv(OUT / 'central_wealth.csv', index=False)
    drawdown.to_csv(OUT / 'central_drawdowns.csv', index=False)
    central_records = []
    for label, path in central.items():
        central_records.append({'portfolio': label, **metrics(path, cash_arrays['SOFR proxy'])})
    json_write(OUT / 'workbook_inputs.json', {'central_metrics': central_records, 'primary_metrics': primary.replace({np.nan: None}).to_dict('records'), 'daily_returns': daily.assign(date=daily.date.dt.strftime('%Y-%m-%d')).to_dict('records'), 'all_sensitivities': grid.replace({np.nan: None}).to_dict('records'), 'passive_controls': pd.DataFrame(passive_rows).replace({np.nan: None}).to_dict('records'), 'initial_state': pd.DataFrame(initial_state).replace({np.nan: None}).to_dict('records'), 'calibration': calibration, 'sofr_source': API})
    json_write(OUT / 'verification.json', {'prepared_input_sha256': input_hash, 'protocol_sha256': protocol_hash, 'analysis_sha256': sha(__file__), 'sofr_response_sha256': hashlib.sha256(response).hexdigest(), 'sofr_source': API, 'sofr_retrieved_utc': datetime.now(timezone.utc).isoformat(), 'sofr_rows': len(source), 'sofr_rate_min': float(cash_alignment.percentRate.min()), 'sofr_rate_max': float(cash_alignment.percentRate.max()), 'sofr_is_lagged_proxy_not_official_index': True, 'input_unchanged': True, 'future_perturbation_invariant': True, 'normalization_max_abs_errors': normalization_errors, 'calibration_max_abs_errors': calibration_errors, 'legacy_replication': legacy, 'calibration': calibration, 'full_grid_runs': len(grid), 'main_strategy_definitions': 60, 'independent_units_full_paths_checked': checks, 'n_returns': 600, 'return_start': '2025-01-04', 'return_end': '2026-08-26', 'limitations': ['previously examined holdout', 'retrospective source vintages', 'assumed execution frictions', 'cash proxy not tradable product', 'ex-post exposure matching', 'conditional exploratory bootstrap'], 'versions': {'python': platform.python_version(), 'numpy': np.__version__, 'pandas': pd.__version__}, 'output_sha256': {p.name: sha(p) for p in OUT.iterdir() if p.is_file()}})
    print(primary.loc[primary.rule.eq('25/75') & primary.frequency.eq('Daily'), ['method', 'total_return', 'maximum_drawdown', 'average_btc_exposure', 'costs_per_initial_capital', 'excess_total_vs_matched', 'holm_p_60']].to_string(index=False))
    print('All primary definitions:', len(primary), 'Profitable:', int(primary.total_return.gt(0).sum()), 'Beat buy-and-hold:', int(primary.excess_total_vs_buy_hold.gt(0).sum()), 'Beat matched:', int(primary.excess_total_vs_matched.gt(0).sum()), flush=True)
if __name__ == '__main__':
    main()
