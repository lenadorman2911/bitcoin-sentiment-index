"""Exploratory weight stability with controlled family allocations."""
import research_paths as paths
import hashlib
import json
import platform
from pathlib import Path
import numpy as np
import pandas as pd
WORK = Path(__file__).resolve().parent
ROOT = paths.RUN_ROOT
OUT = ROOT / 'outputs/weight_stability_2026_11_30'
INPUT = paths.INPUT
REFERENCE = paths.PACKAGE / 'reference/parameters.csv'
GROUPS = {'Market': {'momentum_7d': 1, 'volatility_30d': -1, 'btc_dominance_proxy': -1, 'volume_usd_proxy': 1, 'usdt_dominance': -1}, 'Derivatives': {'funding_zscore': 1, 'liquidation_proxy': -1, 'dvol': -1}, 'Behavioral': {'google_trends_sentiment_ratio': 1, 'wikipedia_views_bitcoin': 1, 'reddit_sentiment_score': 1, 'github_commits': 1}}
LABELS = {'momentum_7d': '7-day momentum', 'volatility_30d': '30-day volatility', 'btc_dominance_proxy': 'Bitcoin-to-Ether price ratio', 'volume_usd_proxy': 'Unsigned trading volume', 'usdt_dominance': 'USDT stablecoin share', 'funding_zscore': 'Funding-rate z-score', 'liquidation_proxy': 'Liquidation-intensity proxy', 'dvol': 'Bitcoin implied volatility', 'google_trends_sentiment_ratio': 'Google Trends ratio', 'wikipedia_views_bitcoin': 'Wikipedia pageviews', 'reddit_sentiment_score': 'Reddit sentiment', 'github_commits': 'Bitcoin Core commits'}
PERIODS = [('Expanded', '2021-11-01', '2024-12-31'), ('Early', '2021-11-01', '2023-12-31'), ('Recent two years', '2023-01-01', '2024-12-31'), ('Recent one year', '2024-01-01', '2024-12-31')]
METHODS = ['EW equal families', 'CW global', 'CW equal families', 'EW matched CW families', 'Shrunk CW equal families']
WINDOWS = [7, 30, 60, 90]
CONTRASTS = [(1, 0, 'Original mixed change'), (2, 0, 'Equal-family control'), (1, 3, 'Matched-CW-family control'), (4, 0, '50% shrinkage control'), (2, 1, 'Change in family allocation')]

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def correlation(a, b):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    use = np.isfinite(a) & np.isfinite(b)
    if use.sum() < 3 or np.std(a[use]) < 1e-14 or np.std(b[use]) < 1e-14:
        return np.nan
    return float(np.corrcoef(a[use], b[use])[0, 1])

def fit(x, log_returns, dates, start, end, q):
    mask = dates.between(start, end)
    xx = x.loc[mask].reset_index(drop=True)
    y = log_returns.loc[mask].reset_index(drop=True).abs().shift(-1)
    cutoff = float(y.quantile(q))
    stress = y.ge(cutoff)
    rows = []
    failures = []
    for component in x:
        valid = stress & xx[component].notna() & y.notna()
        count = int(valid.sum())
        rho = correlation(xx.loc[valid, component].rank(), y[valid].rank())
        reason = ''
        if count < 30:
            reason = f'{LABELS.get(component, component)}: {count} stress pairs (<30)'
        elif not np.isfinite(rho):
            reason = f'{LABELS.get(component, component)}: undefined correlation'
        if reason:
            failures.append(reason)
        rows.append(dict(component=component, label=LABELS.get(component, component), pairs=count, rho=rho, raw_weight=abs(rho) if np.isfinite(rho) else np.nan))
    tab = pd.DataFrame(rows)
    eligible = not failures and tab.raw_weight.sum() > 0
    if not failures and tab.raw_weight.sum() <= 0:
        failures = ['No positive absolute stress correlations']
    tab['weight'] = tab.raw_weight / tab.raw_weight.sum() if eligible else np.nan
    return (tab, dict(fit_valid=eligible, training_dates=int(mask.sum()), stress_days=int(stress.sum()), stress_return_cutoff=cutoff, minimum_component_pairs=int(tab.pairs.min()), failure_reason=' / '.join(failures), last_predictor=(pd.Timestamp(end) - pd.Timedelta(days=1)).strftime('%Y-%m-%d')))

def aggregate(x, families, weights, shrink=0.5):
    cols = list(x)
    signs = pd.Series({c: s for g in families.values() for c, s in g.items()}).reindex(cols)
    values = x.to_numpy(float)
    observed = np.isfinite(values)
    signed = np.nan_to_num(values, nan=0) * signs.to_numpy()
    w = weights.reindex(cols).to_numpy(float)
    n = len(x)
    k = len(cols)
    den = (observed * w).sum(axis=1)
    coeff = {m: np.zeros((n, k), float) for m in METHODS}
    np.divide(observed * w, den[:, None], out=coeff['CW global'], where=den[:, None] > 0)
    family_n = np.zeros(n)
    family_cw_n = np.zeros(n)
    parts = []
    for family, items in families.items():
        pos = [cols.index(c) for c in items]
        obs = observed[:, pos]
        count = obs.sum(axis=1)
        weighted = (obs * w[pos]).sum(axis=1)
        family_n += count > 0
        family_cw_n += weighted > 0
        parts.append((family, pos, obs, count, weighted))
    for family, pos, obs, count, weighted in parts:
        equal = np.divide(obs, count[:, None], out=np.zeros_like(obs, dtype=float), where=count[:, None] > 0)
        within = np.divide(obs * w[pos], weighted[:, None], out=np.zeros_like(obs, dtype=float), where=weighted[:, None] > 0)
        coeff['EW equal families'][:, pos] = np.divide(equal, family_n[:, None], out=np.zeros_like(equal), where=family_n[:, None] > 0)
        coeff['CW equal families'][:, pos] = np.divide(within, family_cw_n[:, None], out=np.zeros_like(within), where=family_cw_n[:, None] > 0)
        alpha = np.divide(weighted, den, out=np.zeros(n), where=den > 0)
        coeff['EW matched CW families'][:, pos] = equal * alpha[:, None]
        family_weight = w[pos].sum()
        if family_weight > 0:
            nominal = (1 - shrink) * w[pos] / family_weight + shrink / len(pos)
            sd = (obs * nominal).sum(axis=1)
            sc = np.divide(obs * nominal, sd[:, None], out=np.zeros_like(equal), where=sd[:, None] > 0)
            coeff['Shrunk CW equal families'][:, pos] = np.divide(sc, family_n[:, None], out=np.zeros_like(equal), where=family_n[:, None] > 0)
    raw = pd.DataFrame(index=x.index)
    for method, c in coeff.items():
        v = (signed * c).sum(axis=1)
        v[c.sum(axis=1) <= 0] = np.nan
        if method in ['CW equal families', 'Shrunk CW equal families']:
            v[family_cw_n != family_n] = np.nan
        raw[method] = v
        valid = np.isfinite(v)
        np.testing.assert_allclose(c[valid].sum(axis=1), 1, atol=1e-12)
        assert (c >= 0).all() and (not (c[~observed] != 0).any())
    independent_ew = pd.concat([x[list(group)].mul(signs.reindex(group)).mean(axis=1) for group in families.values()], axis=1).mean(axis=1)
    np.testing.assert_allclose(raw['EW equal families'], independent_ew, atol=1e-12, equal_nan=True)
    check = x.mul(signs).mul(weights).sum(axis=1, min_count=1) / pd.Series(den, index=x.index).replace(0, np.nan)
    np.testing.assert_allclose(raw['CW global'], check, atol=1e-12, equal_nan=True)
    complete = observed.all(axis=1)
    if complete.any() and all((weights.loc[list(g)].sum() > 0 for g in families.values())):
        for family, items in families.items():
            pos = [cols.index(c) for c in items]
            for method in ['EW equal families', 'CW equal families', 'Shrunk CW equal families']:
                np.testing.assert_allclose(coeff[method][complete][:, pos].sum(axis=1), 1 / len(families), atol=1e-12)
            np.testing.assert_allclose(coeff['CW global'][complete][:, pos].sum(axis=1), coeff['EW matched CW families'][complete][:, pos].sum(axis=1), atol=1e-12)
    return (raw, coeff)

def map_scores(raw, training_mask):
    result = pd.DataFrame(index=raw.index)
    for method in METHODS:
        reference = np.sort(raw.loc[training_mask, method].dropna().to_numpy())
        if len(reference) < 30:
            result[method] = np.nan
            continue
        values = raw[method].to_numpy()
        result[method] = np.where(np.isfinite(values), 100 * np.searchsorted(reference, values, side='right') / len(reference), np.nan)
    return result

def bootstrap(cases):
    n = len(cases[0]['reference'])
    rng = np.random.default_rng(20261130)
    b = 4999
    length = 60
    plans = []
    for start in range(0, b, 100):
        size = min(100, b - start)
        begins = rng.integers(0, n, size=(size, int(np.ceil(n / length))))
        plans.append(((begins[:, :, None] + np.arange(length)) % n).reshape(size, -1)[:, :n])
    rows = []
    for case in cases:
        x = case['scores']
        y = case['reference']
        observed = np.array([correlation(x[:, j], y) for j in range(5)])
        draws = []
        for indices in plans:
            xx = x[indices]
            yy = y[indices]
            xx = xx - xx.mean(axis=1, keepdims=True)
            yy = yy - yy.mean(axis=1, keepdims=True)
            numerator = (xx * yy[:, :, None]).sum(axis=1)
            denominator = np.sqrt((xx * xx).sum(axis=1) * (yy * yy).sum(axis=1)[:, None])
            draws.append(np.divide(numerator, denominator, out=np.full_like(numerator, np.nan), where=denominator > 1e-20))
        draws = np.vstack(draws)
        for a, z, label in CONTRASTS:
            delta = draws[:, a] - draws[:, z]
            valid = np.isfinite(delta)
            effect = observed[a] - observed[z]
            enough = valid.sum() >= 0.95 * b
            ci = np.quantile(delta[valid], [0.025, 0.975]) if enough else [np.nan, np.nan]
            p = (1 + int((np.abs(delta[valid] - effect) >= abs(effect) - 1e-14).sum())) / (int(valid.sum()) + 1) if enough else np.nan
            rows.append(dict(config_id=case['config_id'], specification=case['specification'], window=case['window'], comparison=label, index_a=METHODS[a], index_b=METHODS[z], difference=effect, ci_lower=ci[0], ci_upper=ci[1], p_two_sided=p, valid_draws=int(valid.sum()), bootstrap_draws=b, block_days=length))
    frame = pd.DataFrame(rows)
    ordered = frame.loc[frame.p_two_sided.notna()].sort_values('p_two_sided').index
    frame['holm_p_40'] = np.nan
    frame.loc[ordered, 'holm_p_40'] = np.minimum(1, np.maximum.accumulate([(len(ordered) - i) * frame.loc[j, 'p_two_sided'] for i, j in enumerate(ordered)]))
    return frame

def unit_tests():
    x = pd.DataFrame({'a': [1.0, 1.0, np.nan], 'b': [3.0, np.nan, np.nan], 'c': [10.0, 10.0, np.nan]})
    families = {'One': {'a': 1, 'b': 1}, 'Two': {'c': 1}}
    w = pd.Series({'a': 0.1, 'b': 0.3, 'c': 0.6})
    raw, coef = aggregate(x, families, w)
    np.testing.assert_allclose(raw['EW equal families'], [6, 5.5, np.nan], equal_nan=True)
    np.testing.assert_allclose(raw['CW global'], [7, 0.1 / 0.7 + 6 / 0.7, np.nan], equal_nan=True)
    r0, _ = aggregate(x, families, w, 0)
    r1, _ = aggregate(x, families, w, 1)
    np.testing.assert_allclose(r0['Shrunk CW equal families'], r0['CW equal families'], equal_nan=True)
    np.testing.assert_allclose(r1['Shrunk CW equal families'], r1['EW equal families'], equal_nan=True)
    rz, _ = aggregate(x, families, pd.Series({'a': 0.25, 'b': 0.75, 'c': 0.0}))
    assert rz['CW equal families'].isna().all()
    dates = pd.Series(pd.date_range('2020-01-01', periods=400))
    xx = pd.DataFrame({'a': np.sin(np.arange(400))})
    ret = pd.Series(np.cos(np.arange(400)) * 0.1)
    w1, m1 = fit(xx, ret, dates, '2020-01-01', '2020-12-31', 0.8)
    ret.iloc[366:] = 999
    w2, m2 = fit(xx, ret, dates, '2020-01-01', '2020-12-31', 0.8)
    pd.testing.assert_frame_equal(w1, w2)
    assert m1 == m2
    reference = np.array([1.0, 1.0, 3.0])
    np.testing.assert_allclose(100 * np.searchsorted(reference, [0, 1, 2, 3, 4], side='right') / 3, [0, 200 / 3, 200 / 3, 100, 100])

def main():
    if OUT.exists():
        raise FileExistsError(OUT)
    input_hash = sha(INPUT)
    assert input_hash == '0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc'
    data = pd.read_csv(INPUT, parse_dates=['date'])
    reference = pd.read_csv(REFERENCE)
    assert len(data) == 3297 and data.date.equals(pd.Series(pd.date_range('2017-08-17', '2026-08-26'), name='date'))
    assert (data.price.pct_change() - data['return']).abs().max() < 1e-12
    unit_tests()
    full = [c for g in GROUPS.values() for c in g]
    nonfinite = []
    for w in WINDOWS:
        for c in full:
            for i in data.index[np.isinf(data[f'{c}_rz_{w}'])]:
                nonfinite.append(dict(date=data.date.iloc[i].strftime('%Y-%m-%d'), window=w, component=c, source_value=str(data.loc[i, f'{c}_rz_{w}']), treatment='Unavailable in working arrays', in_training_or_evaluation=bool(data.date.iloc[i] >= pd.Timestamp('2021-11-01'))))
    xall = {w: pd.DataFrame({c: data[f'{c}_rz_{w}'] for c in full}).replace([np.inf, -np.inf], np.nan) for w in WINDOWS}
    complete_all = pd.concat([xall[w].notna().all(axis=1) for w in WINDOWS], axis=1).all(axis=1)
    evaluation = data.date.between('2025-01-01', '2026-08-26')
    common_eval = evaluation & complete_all & data.cfgi.notna() & data['return'].notna()
    panel_audit = []
    for w in WINDOWS:
        local = evaluation & xall[w].notna().all(axis=1) & data.cfgi.notna() & data['return'].notna()
        panel_audit.append(dict(window=w, requested_dates=int(evaluation.sum()), window_complete_dates=int(local.sum()), all_window_common_dates=int(common_eval.sum()), shared_start=data.loc[common_eval, 'date'].min().strftime('%Y-%m-%d'), shared_end=data.loc[common_eval, 'date'].max().strftime('%Y-%m-%d')))
    assert common_eval.sum() >= 30
    configs = []
    weights = []
    metrics = []
    daily = []
    mappings = []
    primary_cases = []
    decompositions = []
    reference_errors = []
    for spec in ['Full', 'Reduced']:
        families = GROUPS if spec == 'Full' else {k: GROUPS[k] for k in ['Market', 'Behavioral']}
        cols = [c for g in families.values() for c in g]
        for w in WINDOWS:
            x = xall[w][cols]
            for period, start, end in PERIODS:
                for quantile in [0.8, 0.9, 0.95]:
                    config = f"{spec.lower()}_w{w}_{period.lower().replace(' ', '_')}_q{int(quantile * 100)}"
                    primary = period == 'Expanded' and quantile == 0.9
                    tab, meta = fit(x, data.log_return, data.date, start, end, quantile)
                    cdf_mask = data.date.between(pd.Timestamp(start) + pd.Timedelta(days=90), end) & complete_all
                    mapping_valid = int(cdf_mask.sum()) >= 30
                    record = dict(config_id=config, specification=spec, window=w, period=period, training_start=start, training_end=end, stress_quantile=quantile, primary=primary, **meta, mapping_dates=int(cdf_mask.sum()), mapping_start=data.loc[cdf_mask, 'date'].min().strftime('%Y-%m-%d') if cdf_mask.any() else None, mapping_end=data.loc[cdf_mask, 'date'].max().strftime('%Y-%m-%d') if cdf_mask.any() else None, mapping_valid=mapping_valid)
                    if primary:
                        expected = reference.loc[(reference['sample'] == 'sample_a_2021_plus') & reference['mask'].eq(0) & reference['window'].eq(w) & reference.version.eq('baseline_all_families' if spec == 'Full' else 'market_behavioral') & reference.scope.eq('fixed_training_holdout')]
                        check = tab.merge(expected, on='component', validate='one_to_one')
                        assert len(check) == len(cols)
                        for actual, old in [('weight', 'cw_weight'), ('rho', 'cw_stress_rho'), ('pairs', 'cw_n')]:
                            np.testing.assert_allclose(check[actual], check[old], atol=1e-11, rtol=1e-11)
                            reference_errors.append(float((check[actual] - check[old]).abs().max()))
                    ws = tab.set_index('component').weight
                    if meta['fit_valid']:
                        record['effective_components'] = float(1 / (ws ** 2).sum())
                        record['top_component'] = LABELS[ws.idxmax()]
                        record['top_weight'] = float(ws.max())
                    for row in tab.to_dict('records'):
                        family = next((g for g, items in families.items() if row['component'] in items))
                        fw = float(ws.loc[list(families[family])].sum()) if meta['fit_valid'] else np.nan
                        within = row['weight'] / fw if fw > 0 else np.nan
                        weights.append(dict(config_id=config, specification=spec, window=w, period=period, stress_quantile=quantile, primary=primary, fit_valid=meta['fit_valid'], family=family, families=len(families), family_components=len(families[family]), **row, family_weight=fw, within_family_weight=within, equal_family_nominal=within / len(families), ew_nominal=1 / len(families[family]) / len(families), shrunk_nominal=(0.5 * within + 0.5 / len(families[family])) / len(families)))
                    configs.append(record)
                    if not meta['fit_valid'] or not mapping_valid:
                        continue
                    raw, coefs = aggregate(x, families, ws)
                    scores = map_scores(raw, cdf_mask)
                    for i in data.index[cdf_mask]:
                        mappings.append(dict(config_id=config, date=data.date.iloc[i].strftime('%Y-%m-%d'), **{m: float(raw.loc[i, m]) for m in METHODS}))
                    panels = [('All-window common', common_eval)]
                    local = evaluation & xall[w].notna().all(axis=1) & data.cfgi.notna() & data['return'].notna()
                    if not local.equals(common_eval):
                        panels.append(('Window complete', local))
                    for panel, mask in panels:
                        target = data.loc[mask, 'cfgi']
                        r = data.loc[mask, 'return']
                        ew = scores.loc[mask, METHODS[0]]
                        for method in METHODS:
                            v = scores.loc[mask, method]
                            rr = raw.loc[mask, method]
                            finite = v.notna() & rr.notna()
                            loss = r.le(-0.05) & finite
                            gain = r.ge(0.05) & finite
                            metrics.append(dict(config_id=config, specification=spec, window=w, period=period, stress_quantile=quantile, primary=primary, panel=panel, method=method, observations=int(finite.sum()), pearson_cfgi=correlation(v, target), raw_pearson_cfgi=correlation(rr, target), pearson_ew=correlation(v, ew), mean_absolute_score_difference=float((v - ew).abs().mean()), loss_days=int(loss.sum()), high_on_loss=int((v.loc[loss] >= 75).sum()), gain_days=int(gain.sum()), high_on_gain=int((v.loc[gain] >= 75).sum()), score_zero_days=int(v.eq(0).sum()), score_hundred_days=int(v.eq(100).sum()), below_training_min=int((rr < raw.loc[cdf_mask, method].min()).sum()), above_training_max=int((rr > raw.loc[cdf_mask, method].max()).sum())))
                    for i in data.index[common_eval]:
                        daily.append(dict(config_id=config, specification=spec, window=w, primary=primary, date=data.date.iloc[i].strftime('%Y-%m-%d'), reference=float(data.cfgi.iloc[i]), bitcoin_return=float(data['return'].iloc[i]), **{m: float(scores.loc[i, m]) for m in METHODS}, **{m + ' raw': float(raw.loc[i, m]) for m in METHODS}))
                    if primary:
                        primary_cases.append(dict(config_id=config, specification=spec, window=w, reference=data.loc[common_eval, 'cfgi'].to_numpy(), scores=scores.loc[common_eval, METHODS].to_numpy()))
                        for i in data.index[common_eval]:
                            values = raw.loc[i]
                            within_equal = values[METHODS[2]] - values[METHODS[0]]
                            family_after_within = values[METHODS[1]] - values[METHODS[2]]
                            family_first = values[METHODS[3]] - values[METHODS[0]]
                            within_matched = values[METHODS[1]] - values[METHODS[3]]
                            total = values[METHODS[1]] - values[METHODS[0]]
                            np.testing.assert_allclose([within_equal + family_after_within, family_first + within_matched], [total, total], atol=1e-12)
                            decompositions.append(dict(config_id=config, date=data.date.iloc[i].strftime('%Y-%m-%d'), total_cw_minus_ew=total, within_equal_families=within_equal, family_after_within=family_after_within, family_first=family_first, within_matched_cw_families=within_matched))
    cfg = pd.DataFrame(configs)
    wt = pd.DataFrame(weights)
    for i, row in cfg.loc[cfg.fit_valid].iterrows():
        current = wt.loc[wt.config_id.eq(row.config_id)].set_index('component')
        primary = wt.loc[wt.specification.eq(row.specification) & wt.window.eq(row.window) & wt.primary].set_index('component').reindex(current.index)
        diff = current.weight - primary.weight
        cfg.loc[i, 'distance_half_l1'] = float(diff.abs().sum() / 2)
        cfg.loc[i, 'maximum_weight_change'] = float(diff.abs().max())
        cfg.loc[i, 'weight_rank_correlation'] = correlation(current.weight.rank(), primary.weight.rank())
        cfg.loc[i, 'top_three_overlap'] = len(set(current.weight.nlargest(3).index) & set(primary.weight.nlargest(3).index))
        cfg.loc[i, 'rho_sign_changes'] = int((np.sign(current.rho) != np.sign(primary.rho)).sum())
    ranges = []
    for (spec, w, component), block in wt.groupby(['specification', 'window', 'component'], sort=False):
        valid = block.loc[block.fit_valid]
        ranges.append(dict(specification=spec, window=int(w), component=component, label=LABELS[component], family=block.family.iloc[0], eligible_fits=len(valid), attempted_fits=len(block), minimum_weight=float(valid.weight.min()), maximum_weight=float(valid.weight.max()), median_weight=float(valid.weight.median()), weight_range=float(valid.weight.max() - valid.weight.min()), primary_weight=float(valid.loc[valid.primary, 'weight'].item())))
    metricframe = pd.DataFrame(metrics)
    ew = metricframe.loc[metricframe.method.eq(METHODS[0]), ['config_id', 'panel', 'pearson_cfgi']].rename(columns={'pearson_cfgi': 'ew_pearson_cfgi'})
    metricframe = metricframe.merge(ew, on=['config_id', 'panel'], validate='many_to_one')
    metricframe['difference_from_ew'] = metricframe.pearson_cfgi - metricframe.ew_pearson_cfgi
    inference = bootstrap(primary_cases)
    tables = dict(calibration_grid=cfg, component_weights=wt, weight_ranges=pd.DataFrame(ranges), holdout_results=metricframe, primary_inference=inference, all_daily_scores=pd.DataFrame(daily), training_mapping_values=pd.DataFrame(mappings), raw_decomposition=pd.DataFrame(decompositions), panel_audit=pd.DataFrame(panel_audit), nonfinite_input_audit=pd.DataFrame(nonfinite))
    assert len(cfg) == 96 and len(primary_cases) == 8 and (len(wt) == 1008)
    assert sha(INPUT) == input_hash
    OUT.mkdir(parents=True, exist_ok=False)
    for name, table in tables.items():
        table.to_csv(OUT / f'{name}.csv', index=False)
    payload = {name: json.loads(table.to_json(orient='records')) for name, table in tables.items() if name not in ['all_daily_scores', 'training_mapping_values', 'raw_decomposition']}
    payload['primary_daily_scores'] = json.loads(tables['all_daily_scores'].loc[tables['all_daily_scores'].primary].to_json(orient='records'))
    report = dict(input_sha256=input_hash, reference_sha256=sha(REFERENCE), protocol_sha256=sha(WORK / 'PROTOCOL.md'), analysis_sha256=sha(__file__), archived_component_records_checked=84, archived_parameter_maximum_error=max(reference_errors), attempted_fits=96, eligible_fits=int(cfg.fit_valid.sum()), common_evaluation_dates=int(common_eval.sum()), primary_contrasts=len(inference), holm_rejections=int(inference.holm_p_40.lt(0.05).sum()), nonfinite_observations_outside_calibration_and_evaluation=len(nonfinite), tests=['training outcome boundary', 'frozen input identity', '84 archived weight/rho/count records', 'independent EW and CW raw sums', 'coefficient sums and availability', 'equal and matched family budgets', 'two exact raw-difference decomposition paths', 'shrinkage endpoints', 'CDF ties and outside support', 'unavailable family handling'], versions=dict(python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__), limitations='Exploratory, previously examined evaluation period. Correlation is not sentiment validity or economic usefulness. Bootstrap holds fitted weights and mappings fixed.')
    (OUT / 'workbook_inputs.json').write_text(json.dumps(payload, allow_nan=False) + '\n')
    (OUT / 'verification.json').write_text(json.dumps(report, indent=2) + '\n')
    print(cfg.groupby(['period', 'stress_quantile']).fit_valid.agg(['sum', 'count']).to_string())
    print(tables['panel_audit'].to_string(index=False))
    print(metricframe.loc[metricframe.primary & metricframe.panel.eq('All-window common') & metricframe.window.eq(90), ['specification', 'method', 'pearson_cfgi', 'difference_from_ew']].to_string(index=False))
    print('Holm rejections:', report['holm_rejections'])
if __name__ == '__main__':
    main()
