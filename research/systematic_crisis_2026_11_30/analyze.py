"""Systematic price-event diagnostics. Private input stays local and unchanged."""
import research_paths as paths
import bisect
import hashlib
import json
import platform
from pathlib import Path
import numpy as np
import pandas as pd
ROOT = paths.RUN_ROOT
WORK = Path(__file__).resolve().parent
OUT = ROOT / 'outputs/systematic_crisis_2026_11_30'
INPUT = paths.INPUT
SPOT = paths.SPOT
REF = paths.PACKAGE / 'reference/parameters.csv'
FAMILIES = {'Market': ['momentum_7d', 'volatility_30d', 'btc_dominance_proxy', 'volume_usd_proxy', 'usdt_dominance'], 'Derivatives': ['funding_zscore', 'liquidation_proxy', 'dvol'], 'Behavioral': ['google_trends_sentiment_ratio', 'wikipedia_views_bitcoin', 'reddit_sentiment_score', 'github_commits']}
LABELS = ['Alternative.me', 'Full EW', 'Full CW', 'Reduced EW', 'Reduced CW', 'Reduced EW zero volume', 'Reduced CW zero volume', 'Reduced EW spot share', 'Reduced CW spot share']
SCOPES = [('Retrospective', '2021-11-01', '2026-08-26', 'retrospective_full_sample'), ('Later period', '2025-01-01', '2024-12-31', 'fixed_training_holdout')]
CONTRASTS = [(2, 1), (4, 3), (5, 3), (6, 4), (7, 3), (8, 4), (1, 0), (2, 0), (3, 0), (4, 0)]

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def fit(x, returns, dates, end):
    mask = dates.between('2021-11-01', end)
    xx = x.loc[mask].reset_index(drop=True)
    y = returns.loc[mask].reset_index(drop=True).abs().shift(-1)
    q = y.quantile(0.9)
    rows = []
    for col in x:
        valid = y.ge(q) & y.notna() & xx[col].notna()
        assert valid.sum() >= 30
        rho = float(np.corrcoef(xx.loc[valid, col].rank(), y.loc[valid].rank())[0, 1])
        assert np.isfinite(rho)
        rows.append(dict(component=col, rho=rho, pairs=int(valid.sum()), stress_cutoff=float(q), raw_weight=abs(rho)))
    tab = pd.DataFrame(rows)
    tab['weight'] = tab.raw_weight / tab.raw_weight.sum()
    return tab

def contributions(x, direction, method, families, weights=None):
    if method == 'CW':
        w = weights.set_index('component').weight.reindex(x.columns)
        denom = x.notna().mul(w).sum(axis=1).replace(0, np.nan)
        coef = pd.DataFrame(np.broadcast_to(w.to_numpy(), x.shape), index=x.index, columns=x.columns).div(denom, axis=0)
    else:
        observed = {name: x[cols].notna().sum(axis=1) for name, cols in families.items()}
        nf = pd.DataFrame(observed).gt(0).sum(axis=1).replace(0, np.nan)
        coef = pd.DataFrame(index=x.index, columns=x.columns, dtype=float)
        for name, cols in families.items():
            coef.loc[:, cols] = np.repeat((1 / nf / observed[name].replace(0, np.nan)).to_numpy()[:, None], len(cols), axis=1)
    c = x.mul(direction.reindex(x.columns)).mul(coef)
    raw = c.sum(axis=1, min_count=1)
    if method == 'EW':
        check = pd.concat([x[cols].mul(direction).mean(axis=1) for cols in families.values()], axis=1).mean(axis=1)
    else:
        check = x.mul(direction).mul(w).sum(axis=1, min_count=1) / denom
    np.testing.assert_allclose(raw, check, atol=1e-12, equal_nan=True)
    return (raw, c, coef)

def cdf(reference, values):
    """Causal weak ECDF: current reference observation is included."""
    history, result = ([], [])
    for r, v in zip(reference, values):
        if np.isfinite(r):
            bisect.insort(history, r)
        result.append(100 * bisect.bisect_right(history, v) / len(history) if history and np.isfinite(v) else np.nan)
    return np.asarray(result)

def frequencies(panel, scope):
    rows = []
    r = panel['return'].to_numpy()
    cutoffs = [('3%', -0.03, 0.03), ('5%', -0.05, 0.05), ('7.5%', -0.075, 0.075), ('Return tail 5%', float(np.quantile(r, 0.05)), float(np.quantile(r, 0.95)))]
    for scale in ['Common reference', 'Own CDF']:
        columns = [f'{m}|{scale}' for m in LABELS]
        values = panel[columns].to_numpy()
        for cutoff, lower, upper in cutoffs:
            loss, gain = (r <= lower, r >= upper)
            assert not (loss & gain).any()
            for group, mask in [('Loss', loss), ('Gain', gain), ('Other', ~(loss | gain))]:
                for cutoff_score, high, low in [('75/25', values >= 75, values <= 25), ('90/10', values >= 90, values <= 10), ('50 midpoint', values > 50, values < 50)]:
                    for j, method in enumerate(LABELS):
                        n = int(mask.sum())
                        nh = int(high[mask, j].sum())
                        nl = int(low[mask, j].sum())
                        rows.append(dict(scope=scope, scale=scale, return_cutoff=cutoff, lower_return_cutoff=lower, upper_return_cutoff=upper, group=group, score_cutoff=cutoff_score, method=method, days=n, high_days=nh, low_days=nl, high_rate=nh / n if n else np.nan, low_rate=nl / n if n else np.nan))
    return rows

def bootstrap(panel, scope, seed):
    n = len(panel)
    b = 4999
    block = 60
    rng = np.random.default_rng(seed)
    high = (panel[[f'{m}|Common reference' for m in LABELS]].to_numpy() >= 75).astype(float)
    loss = (panel['return'].to_numpy() <= -0.05).astype(float)
    observed = (high * loss[:, None]).sum(axis=0) / loss.sum()
    draws = np.full((b, len(LABELS)), np.nan)
    for start in range(0, b, 100):
        k = min(100, b - start)
        begins = rng.integers(0, n, size=(k, int(np.ceil(n / block))))
        indices = ((begins[:, :, None] + np.arange(block)) % n).reshape(k, -1)[:, :n]
        counts = loss[indices].sum(axis=1)
        for j in range(len(LABELS)):
            numer = (high[:, j] * loss)[indices].sum(axis=1)
            np.divide(numer, counts, out=draws[start:start + k, j], where=counts > 0)
    valid = np.isfinite(draws[:, 0])
    enough = int(valid.sum()) >= 0.95 * b
    rate_rows = []
    for j, method in enumerate(LABELS):
        ci = np.quantile(draws[valid, j], [0.025, 0.975]) if enough else [np.nan, np.nan]
        rate_rows.append(dict(scope=scope, method=method, high_on_loss=observed[j], ci_lower=ci[0], ci_upper=ci[1], valid_draws=int(valid.sum()), draws=b, block_days=block))
    contrasts = []
    for a, z in CONTRASTS:
        effect = observed[a] - observed[z]
        delta = draws[valid, a] - draws[valid, z]
        ci = np.quantile(delta, [0.025, 0.975]) if enough else [np.nan, np.nan]
        p = (1 + int((np.abs(delta - effect) >= abs(effect) - 1e-14).sum())) / (len(delta) + 1) if enough else np.nan
        contrasts.append(dict(scope=scope, index_a=LABELS[a], index_b=LABELS[z], difference=effect, ci_lower=ci[0], ci_upper=ci[1], p_two_sided=p, valid_draws=int(valid.sum())))
    return (rate_rows, contrasts)

def timing(panel, centers, scope):
    rows = []
    paths = []
    for date in centers:
        center = panel.loc[panel.date.eq(date)].iloc[0]
        group = 'Loss' if center['return'] < 0 else 'Gain'
        for window in [3, 7, 14]:
            sub = panel.loc[panel.date.between(date - pd.Timedelta(days=window), date + pd.Timedelta(days=window))]
            assert len(sub) == 2 * window + 1
            for scale in ['Common reference', 'Own CDF']:
                for method in LABELS:
                    values = sub[f'{method}|{scale}']
                    extreme = values.min() if group == 'Loss' else values.max()
                    tied = sub.loc[values.eq(extreme), 'date']
                    offsets = [int((d - date).days) for d in tied]
                    chosen = sorted(offsets, key=lambda d: (abs(d), d))[0]
                    rows.append(dict(scope=scope, scale=scale, event_date=date.strftime('%Y-%m-%d'), event_return=float(center['return']), group=group, window_days=window, method=method, extreme_score=float(extreme), offset_days=chosen, absolute_offset=abs(chosen), extreme_date=(date + pd.Timedelta(days=chosen)).strftime('%Y-%m-%d'), tie_count=len(offsets), earliest_tied_offset=min(offsets), latest_tied_offset=max(offsets), all_tied_offsets='|'.join(map(str, offsets))))
        for row in panel.loc[panel.date.between(date - pd.Timedelta(days=14), date + pd.Timedelta(days=14))].itertuples(index=False, name=None):
            item = dict(zip(panel.columns, row))
            paths.append(dict(scope=scope, event_date=date.strftime('%Y-%m-%d'), group=group, offset_days=int((item['date'] - date).days), date=item['date'].strftime('%Y-%m-%d'), **{m: item[f'{m}|Common reference'] for m in LABELS}))
    return (rows, paths)

def clean(frame):
    return json.loads(frame.to_json(orient='records', date_format='iso'))

def main():
    if OUT.exists():
        raise FileExistsError(OUT)
    hashes = {str(INPUT): sha(INPUT), str(SPOT): sha(SPOT), str(REF): sha(REF)}
    assert hashes[str(INPUT)] == '0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc'
    assert hashes[str(SPOT)] == '8e013cd7929bcca674f452bf690699c50f1068d18d9eeeaee2bca5ac78ac9278'
    data = pd.read_csv(INPUT, parse_dates=['date'])
    spot = pd.read_csv(SPOT, parse_dates=['date'])
    reference = pd.read_csv(REF)
    assert len(data) == len(spot) == 3297
    assert data.date.equals(pd.Series(pd.date_range('2017-08-17', '2026-08-26'), name='date'))
    pd.testing.assert_series_equal(data.date, spot.date)
    return_error = float((data.price.pct_change() - data['return']).abs().max())
    assert return_error < 1e-12
    full = [c for cols in FAMILIES.values() for c in cols]
    reduced = FAMILIES['Market'] + FAMILIES['Behavioral']
    refs = reference.loc[(reference['sample'] == 'sample_a_2021_plus') & reference['mask'].eq(0) & reference['window'].eq(90)]
    direction = refs.loc[(refs.version == 'baseline_all_families') & (refs.scope == 'retrospective_full_sample')].set_index('component').direction.reindex(full)
    assert direction.notna().all()
    x = pd.DataFrame({c: data[c + '_rz_90'] for c in full})
    assert not np.isinf(x.to_numpy()).any()
    share = spot.taker_buy_usdt / spot.volume_usdt.replace(0, np.nan)
    assert share.dropna().between(0, 1).all()
    roll = share.rolling(90, min_periods=90)
    z = (share - roll.mean()) / roll.std(ddof=1).replace(0, np.nan)
    np.testing.assert_allclose(cdf([1, 1, 3], [1, 1, 2]), [100, 100, 200 / 3])
    assert np.isnan(cdf([np.nan], [1])[0])
    all_daily = []
    all_weights = []
    scope_rows = []
    event_rows = []
    candidate_rows = []
    frequency_rows = []
    timing_rows = []
    path_rows = []
    bootstrap_rows = []
    contrast_rows = []
    legacy_check = []
    weight_errors = []
    legacy = pd.read_csv(ROOT / 'outputs/fixed_weight_crisis_2026_11_30/event_results.csv')
    for si, (scope, start, cal_end, ref_scope) in enumerate(SCOPES):
        raw = {}
        own = {}
        common = {}
        for spec, cols, families, version in [('Full', full, FAMILIES, 'baseline_all_families'), ('Reduced', reduced, {k: FAMILIES[k] for k in ['Market', 'Behavioral']}, 'market_behavioral')]:
            xx = x[cols]
            weights = fit(xx, data.log_return, data.date, cal_end)
            expected = refs.loc[(refs.version == version) & (refs.scope == ref_scope), ['component', 'cw_weight', 'cw_stress_rho', 'cw_n']]
            check = weights.merge(expected, on='component', validate='one_to_one')
            assert len(check) == len(cols)
            for col, refcol in [('weight', 'cw_weight'), ('rho', 'cw_stress_rho'), ('pairs', 'cw_n')]:
                np.testing.assert_allclose(check[col], check[refcol], atol=1e-11, rtol=1e-11)
                weight_errors.append(float((check[col] - check[refcol]).abs().max()))
            all_weights.extend(weights.assign(scope=scope, specification=spec, calibration_start='2021-11-01', calibration_end=cal_end).to_dict('records'))
            for method in ['EW', 'CW']:
                name = f'{spec} {method}'
                base, c, coef = contributions(xx, direction, method, families, weights)
                raw[name] = base
                common[name] = own[name] = cdf(base, base)
                if spec == 'Reduced':
                    eligible = xx.volume_usd_proxy.notna()
                    zero = (base - c.volume_usd_proxy).where(eligible)
                    replacement = (zero + z * coef.volume_usd_proxy).where(eligible & z.notna())
                    other = c.drop(columns='volume_usd_proxy').sum(axis=1, min_count=1).where(eligible)
                    np.testing.assert_allclose(zero, other, atol=1e-12, equal_nan=True)
                    np.testing.assert_allclose(replacement, other + z * coef.volume_usd_proxy, atol=1e-12, equal_nan=True)
                    for suffix, series in [('zero volume', zero), ('spot share', replacement)]:
                        variant = f'{name} {suffix}'
                        raw[variant] = series
                        common[variant] = cdf(base, series)
                        own[variant] = cdf(series, series)
                    if scope == 'Retrospective' and method == 'CW':
                        for event, date in [('LUNA', '2022-05-11'), ('FTX', '2022-11-08')]:
                            i = data.index[data.date.eq(date)].item()
                            for label, variant in [('Original', name), ('Volume removed, fixed denominator', f'{name} zero volume'), ('Spot share, fixed denominator', f'{name} spot share')]:
                                expectedrow = legacy.loc[(legacy.event == event) & (legacy.variant == label)].iloc[0]
                                error = max(abs(raw[variant].iloc[i] - expectedrow.raw_index), abs(common[variant][i] - expectedrow.common_baseline_percentile))
                                assert error < 1e-10
                                legacy_check.append(dict(event=event, method=variant, maximum_error=error))
        panel = pd.DataFrame({'date': data.date, 'return': data['return'], 'full_observed_components': x.notna().sum(axis=1), 'reduced_observed_components': x[reduced].notna().sum(axis=1)})
        for method in LABELS:
            for scale, scores in [('Common reference', common), ('Own CDF', own)]:
                panel[f'{method}|{scale}'] = data.cfgi.to_numpy() if method == 'Alternative.me' else scores[method]
            if method != 'Alternative.me':
                panel[f'{method}|raw'] = raw[method]
        requested = panel.loc[panel.date.between(start, '2026-08-26')].copy()
        scorecols = [f'{m}|{s}' for m in LABELS for s in ['Common reference', 'Own CDF']]
        keep = np.isfinite(requested[scorecols + ['return']].to_numpy()).all(axis=1)
        panel = requested.loc[keep].reset_index(drop=True)
        assert panel.date.diff().dropna().eq(pd.Timedelta(days=1)).all(), 'Timing requires uninterrupted common panel'
        scope_rows.append(dict(scope=scope, start=start, end='2026-08-26', calibration_end=cal_end, requested_days=len(requested), common_days=len(panel), jointly_excluded_days=int((~keep).sum()), loss_days=int(panel['return'].le(-0.05).sum()), gain_days=int(panel['return'].ge(0.05).sum()), min_full_components=int(panel.full_observed_components.min()), min_reduced_components=int(panel.reduced_observed_components.min())))
        for row in panel.to_dict('records'):
            row['scope'] = scope
            row['date'] = row['date'].strftime('%Y-%m-%d')
            all_daily.append(row)
        frequency_rows.extend(frequencies(panel, scope))
        rates, contrasts = bootstrap(panel, scope, 20261130 + si)
        bootstrap_rows.extend(rates)
        contrast_rows.extend(contrasts)
        selection = panel.rename(columns={'return': 'daily_return'})
        eligible = selection.iloc[14:-14]
        candidates = eligible.loc[eligible.daily_return.abs().ge(0.05), ['date', 'daily_return']].copy()
        candidates['magnitude'] = candidates.daily_return.abs()
        candidates = candidates.sort_values(['magnitude', 'date'], ascending=[False, True])
        centers = []
        for priority, row in enumerate(candidates.itertuples(), 1):
            conflicts = [d for d in centers if abs((row.date - d).days) <= 28]
            retained = not conflicts
            candidate_rows.append(dict(scope=scope, date=row.date.strftime('%Y-%m-%d'), daily_return=row.daily_return, priority=priority, retained=retained, reason='Retained' if retained else 'Within 28 days of a larger absolute-return center', conflicting_centers='|'.join((d.strftime('%Y-%m-%d') for d in conflicts))))
            if retained:
                centers.append(row.date)
        centers = sorted(centers)
        assert all(((b - a).days > 28 for a, b in zip(centers, centers[1:])))
        for center in centers:
            r = float(panel.loc[panel.date.eq(center), 'return'].item())
            event_rows.append(dict(scope=scope, event_date=center.strftime('%Y-%m-%d'), daily_return=r, group='Loss' if r < 0 else 'Gain', source='Frozen Bitcoin closing-price returns', selection='Absolute daily return >=5%, joint 28-day exclusion'))
        times, paths = timing(panel, centers, scope)
        timing_rows.extend(times)
        path_rows.extend(paths)
    contrasts = pd.DataFrame(contrast_rows)
    finite = contrasts.p_two_sided.notna()
    ordered = contrasts.loc[finite].sort_values('p_two_sided').index
    adjustment = np.maximum.accumulate([(len(ordered) - i) * contrasts.loc[j, 'p_two_sided'] for i, j in enumerate(ordered)])
    contrasts['holm_p_20'] = np.nan
    contrasts.loc[ordered, 'holm_p_20'] = np.minimum(1, adjustment)
    times = pd.DataFrame(timing_rows)
    cfgi = times.loc[times.method.eq('Alternative.me'), ['scope', 'scale', 'event_date', 'window_days', 'absolute_offset', 'offset_days']].rename(columns={'absolute_offset': 'cfgi_absolute_offset', 'offset_days': 'cfgi_offset_days'})
    times = times.merge(cfgi, on=['scope', 'scale', 'event_date', 'window_days'], validate='many_to_one')
    times['absolute_offset_minus_cfgi'] = times.absolute_offset - times.cfgi_absolute_offset
    summary = []
    for key, block in times.groupby(['scope', 'scale', 'group', 'window_days', 'method'], sort=False):
        summary.append(dict(zip(['scope', 'scale', 'group', 'window_days', 'method'], key), events=len(block), median_signed_offset=float(block.offset_days.median()), median_absolute_offset=float(block.absolute_offset.median()), closer_than_cfgi=int(block.absolute_offset_minus_cfgi.lt(0).sum()), tied_with_cfgi=int(block.absolute_offset_minus_cfgi.eq(0).sum()), further_than_cfgi=int(block.absolute_offset_minus_cfgi.gt(0).sum()), events_with_ties=int(block.tie_count.gt(1).sum())))
    tables = {'daily_scores': pd.DataFrame(all_daily), 'calibration': pd.DataFrame(all_weights), 'scope_audit': pd.DataFrame(scope_rows), 'selected_events': pd.DataFrame(event_rows), 'event_candidate_audit': pd.DataFrame(candidate_rows), 'frequency_grid': pd.DataFrame(frequency_rows), 'timing_records': times, 'timing_summary': pd.DataFrame(summary), 'event_paths': pd.DataFrame(path_rows), 'bootstrap_rates': pd.DataFrame(bootstrap_rows), 'bootstrap_contrasts': contrasts, 'legacy_replication': pd.DataFrame(legacy_check)}
    for p, h in hashes.items():
        assert sha(p) == h
    OUT.mkdir(parents=True, exist_ok=False)
    for name, frame in tables.items():
        frame.to_csv(OUT / f'{name}.csv', index=False)
    report = dict(input_hashes=hashes, protocol_sha256=sha(WORK / 'PROTOCOL.md'), analysis_sha256=sha(__file__), price_return_maximum_error=return_error, reference_weight_records=42, reference_parameter_maximum_error=max(weight_errors), legacy_records=6, legacy_maximum_error=max((r['maximum_error'] for r in legacy_check)), versions=dict(python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__), tests=['input identity', 'daily calendar', 'price returns', '42 archived CW parameters', 'independent EW and CW arithmetic', 'counterfactual additivity', 'causal ECDF boundaries', 'six fixed-weight crisis results', 'non-overlapping event windows'], inference='Paired circular 60-day blocks, 4999 draws. Fixed models. Holm family of 20 primary contrasts. Exploratory conditional inference, not a sentiment ground-truth test.')
    (OUT / 'verification.json').write_text(json.dumps(report, indent=2) + '\n')
    (OUT / 'workbook_inputs.json').write_text(json.dumps({name: clean(frame) for name, frame in tables.items()}, allow_nan=False) + '\n')
    mainfreq = tables['frequency_grid'].query("scale == 'Common reference' and return_cutoff == '5%' and group == 'Loss' and score_cutoff == '75/25'")
    print(tables['scope_audit'].to_string(index=False))
    print(mainfreq[['scope', 'method', 'days', 'high_days', 'high_rate']].to_string(index=False))
    print(tables['selected_events'].groupby(['scope', 'group']).size().to_string())
    print('Holm rejections:', int(contrasts.holm_p_20.lt(0.05).sum()))
if __name__ == '__main__':
    main()
