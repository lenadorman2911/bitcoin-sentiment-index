"""Frozen-input descriptive statistics and coverage-only publication masks."""
import research_paths as paths
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
WORK = Path(__file__).resolve().parent
ROOT = paths.RUN_ROOT
OUT = ROOT / 'outputs/coverage_missingness_2026_11_30'
spec = importlib.util.spec_from_file_location('weights', WORK.parent / 'weight_stability_2026_11_30/analyze.py')
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
INPUT = paths.INPUT
GROUPS = old.GROUPS
LABELS = {**old.LABELS, 'taker_buy_volume_ratio': 'Futures taker-buy share', 'price': 'Bitcoin price', 'return': 'Bitcoin simple return', 'log_return': 'Bitcoin log return', 'cfgi': 'Alternative.me score', 'vix': 'US equity implied volatility'}
UNITS = {'momentum_7d': 'Fraction', 'volatility_30d': 'Daily return SD', 'btc_dominance_proxy': 'BTC / ETH price ratio', 'volume_usd_proxy': 'USD-volume proxy', 'usdt_dominance': 'Share as stored', 'funding_zscore': 'Standardized funding', 'liquidation_proxy': 'Absolute return x BTC volume', 'dvol': 'Index points', 'google_trends_sentiment_ratio': 'Search ratio', 'wikipedia_views_bitcoin': 'Pageviews', 'reddit_sentiment_score': 'VADER compound score', 'github_commits': 'Commits', 'taker_buy_volume_ratio': 'Buy-volume share', 'price': 'USD', 'return': 'Fraction', 'log_return': 'Log fraction', 'cfgi': '0-100 points', 'vix': 'Index points'}
COMPONENTS = [c for g in GROUPS.values() for c in g] + ['taker_buy_volume_ratio']
POLICIES = [('Available components', None), ('70% + half each family', 0.7), ('80% + half each family', 0.8), ('90% + half each family', 0.9), ('Complete case', 1.0)]
PANELS = [('A full', '2021-11-01', 'Full'), ('A reduced', '2021-11-01', 'Reduced'), ('B full', '2023-07-10', 'Full'), ('B reduced', '2023-07-10', 'Reduced'), ('B with futures', '2023-07-10', 'Full + futures')]
SCOPES = [('Archive', '2017-08-17', '2026-08-26'), ('Sample A', '2021-11-01', '2026-08-26'), ('Sample B', '2023-07-10', '2026-08-26'), ('A formal span', '2022-01-30', '2026-08-26'), ('B formal span', '2023-10-08', '2026-08-26'), ('A training', '2021-11-01', '2024-12-31'), ('B training', '2023-07-10', '2024-12-31'), ('Later evaluation', '2025-01-01', '2026-08-26')]

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def missing_runs(valid):
    v = np.asarray(valid, bool)
    a = np.r_[False, ~v, False].astype(int)
    starts = np.flatnonzero(np.diff(a) == 1)
    ends = np.flatnonzero(np.diff(a) == -1)
    if not v.any():
        return (len(v), len(v), 0)
    first = int(np.flatnonzero(v)[0])
    last = int(np.flatnonzero(v)[-1])
    interior = ~v[first:last + 1]
    b = np.r_[False, interior, False].astype(int)
    bs = np.flatnonzero(np.diff(b) == 1)
    be = np.flatnonzero(np.diff(b) == -1)
    return (int(max(ends - starts, default=0)), first, int(max(be - bs, default=0)))

def describe(s, dates):
    raw = np.asarray(s, float)
    valid = np.isfinite(raw)
    x = raw[valid]
    longest, leading, interior = missing_runs(valid)
    return dict(dates=len(raw), finite=int(valid.sum()), missing=int((~valid).sum()), missing_share=float((~valid).mean()), nonfinite=int(np.isinf(raw).sum()), zeros=int((x == 0).sum()), mean=float(x.mean()) if len(x) else np.nan, median=float(np.median(x)) if len(x) else np.nan, sd=float(x.std(ddof=1)) if len(x) > 1 else np.nan, minimum=float(x.min()) if len(x) else np.nan, maximum=float(x.max()) if len(x) else np.nan, first_available=dates.iloc[np.flatnonzero(valid)[0]].strftime('%Y-%m-%d') if len(x) else None, last_available=dates.iloc[np.flatnonzero(valid)[-1]].strftime('%Y-%m-%d') if len(x) else None, longest_missing_run=longest, leading_missing=leading, longest_interior_run=interior)

def families_for(kind):
    f = {k: dict(v) for k, v in GROUPS.items() if kind != 'Reduced' or k != 'Derivatives'}
    if kind == 'Full + futures':
        f['Derivatives']['taker_buy_volume_ratio'] = 1
    return f

def gates(x, families):
    observed = x.notna()
    count = observed.sum(axis=1)
    half = pd.concat([observed[list(g)].sum(axis=1).ge(int(np.ceil(len(g) / 2))) for g in families.values()], axis=1).all(axis=1)
    result = {}
    for name, q in POLICIES:
        result[name] = count.gt(0) if q is None else count.ge(int(np.ceil(q * len(x.columns) - 1e-12))) & (count.eq(len(x.columns)) if q == 1 else half)
    return result

def aggregates(x, families, w):
    raw, coef = old.aggregate(x, families, w)
    return (raw[['EW equal families', 'CW global']].rename(columns={'EW equal families': 'EW', 'CW global': 'CW'}), {'EW': coef['EW equal families'], 'CW': coef['CW global']})

def main():
    if OUT.exists() and '--refresh' not in sys.argv:
        raise FileExistsError(OUT)
    assert sha(INPUT) == '0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc'
    data = pd.read_csv(INPUT, parse_dates=['date'])
    dates = data.date
    assert dates.equals(pd.Series(pd.date_range('2017-08-17', '2026-08-26'), name='date'))
    OUT.mkdir(parents=True, exist_ok=True)
    rawstats = []
    normalized = []
    nonfinite = []
    reconstruct = []
    for scope, start, end in SCOPES:
        use = dates.between(start, end)
        for c in COMPONENTS + ['price', 'return', 'log_return', 'cfgi', 'vix']:
            rawstats.append(dict(scope=scope, component=c, label=LABELS[c], units=UNITS[c], **describe(data.loc[use, c], dates[use])))
        for w in old.WINDOWS:
            for c in COMPONENTS:
                col = f'{c}_rz_{w}'
                s = data.loc[use, col]
                valid = np.isfinite(s)
                rawvalid = np.isfinite(data.loc[use, c])
                normalized.append(dict(scope=scope, window=w, component=c, label=LABELS[c], raw_missing=int((~rawvalid).sum()), raw_present_normalized_missing=int((rawvalid & ~valid).sum()), **describe(s, dates[use])))
    for w in old.WINDOWS:
        for c in COMPONENTS:
            col = f'{c}_rz_{w}'
            stored = data[col].replace([np.inf, -np.inf], np.nan)
            r = data[c].replace([np.inf, -np.inf], np.nan)
            for i in data.index[np.isinf(data[col])]:
                nonfinite.append(dict(component=c, window=w, date=str(dates.iloc[i].date()), value=str(data.loc[i, col])))
            for minimum in [w, min(w, 30), min(w, 3)]:
                mean = r.rolling(w, min_periods=minimum).mean()
                sd = r.rolling(w, min_periods=minimum).std(ddof=1)
                calc = ((r - mean) / sd).replace([np.inf, -np.inf], np.nan)
                common = stored.notna() & calc.notna()
                reconstruct.append(dict(component=c, window=w, min_periods=minimum, stored_finite=int(stored.notna().sum()), reconstructed_finite=int(calc.notna().sum()), availability_disagreement=int((stored.notna() != calc.notna()).sum()), max_error=float((stored[common] - calc[common]).abs().max()) if common.any() else np.nan))
    policyrows = []
    daily = []
    fits = []
    weights = []
    events = []
    familyrows = []
    replications = []
    for panel, start, kind in PANELS:
        families = families_for(kind)
        cols = [c for g in families.values() for c in g]
        for w in old.WINDOWS:
            x = pd.DataFrame({c: data[f'{c}_rz_{w}'] for c in cols}).replace([np.inf, -np.inf], np.nan)
            gate = gates(x, families)
            count = x.notna().sum(axis=1)
            for scope_name, lo, hi in [('Sample span', start, '2026-08-26'), ('Formal span', str((pd.Timestamp(start) + pd.Timedelta(days=90)).date()), '2026-08-26'), ('Training', start, '2024-12-31'), ('Later evaluation', '2025-01-01', '2026-08-26')]:
                use = dates.between(lo, hi)
                for family, g in families.items():
                    fc = x[list(g)].notna().sum(axis=1)[use]
                    familyrows.append(dict(panel=panel, window=w, scope=scope_name, family=family, nominal_components=len(g), minimum_available=int(fc.min()), maximum_available=int(fc.max()), days_incomplete=int(fc.lt(len(g)).sum()), days_absent=int(fc.eq(0).sum()), dates=int(use.sum())))
            for fit_scope, end in [('Retrospective', '2026-08-26'), ('Training', '2024-12-31')]:
                wt, meta = old.fit(x, data.log_return, dates, start, end, 0.9)
                wt['label'] = wt.component.map(LABELS)
                fits.append(dict(panel=panel, window=w, fit_scope=fit_scope, start=start, end=end, **meta))
                wt = wt.assign(panel=panel, window=w, fit_scope=fit_scope, family=[next((f for f, g in families.items() if c in g)) for c in wt.component])
                weights.extend(wt.to_dict('records'))
                nominal = wt.set_index('component').weight if meta['fit_valid'] else pd.Series(1 / len(cols), index=cols)
                raw, coeff = aggregates(x, families, nominal)
                if not meta['fit_valid']:
                    raw['CW'] = np.nan
                score = pd.DataFrame(index=x.index)
                mapping_counts = {}
                cdfmask = dates.between(pd.Timestamp(start) + pd.Timedelta(days=90), '2024-12-31') & x.notna().all(axis=1)
                for method in ['EW', 'CW']:
                    reference = np.sort(raw.loc[cdfmask, method].dropna().to_numpy())
                    mapping_counts[method] = len(reference)
                    if fit_scope == 'Retrospective':
                        score[method] = raw[method].expanding().rank(pct=True) * 100
                    else:
                        score[method] = np.where(raw[method].notna(), 100 * np.searchsorted(reference, raw[method], side='right') / len(reference), np.nan) if len(reference) >= 30 else np.nan
                scopes = [('Sample span', start, '2026-08-26'), ('Formal span', str((pd.Timestamp(start) + pd.Timedelta(days=90)).date()), '2026-08-26'), ('Training', start, '2024-12-31')] if fit_scope == 'Retrospective' else [('Later evaluation', '2025-01-01', '2026-08-26')]
                for scope_name, lo, hi in scopes:
                    use = dates.between(lo, hi)
                    for method in ['EW', 'CW']:
                        base = use & score[method].notna()
                        ref = data.cfgi
                        base_corr = old.correlation(score.loc[base, method], ref[base])
                        for name, q in POLICIES:
                            keep = base & gate[name]
                            removed = base & ~gate[name]
                            masked = score[method].where(gate[name])
                            assert masked[keep].equals(score.loc[keep, method])
                            denom = (x.notna() * nominal).sum(axis=1)
                            n = int(keep.sum())
                            loss = keep & data['return'].le(-0.05)
                            policyrows.append(dict(panel=panel, window=w, scope=scope_name, method=method, policy=name, fit_scope=fit_scope, scope_start=lo, scope_end=hi, nominal_components=len(cols), minimum_required=1 if q is None else int(np.ceil(q * len(cols) - 1e-12)), family_floor=0 if q is None else 1 if q == 1 else 0.5, scope_dates=int(use.sum()), available_dates=int(base.sum()), retained_dates=n, removed_dates=int(removed.sum()), retained_share=n / int(base.sum()) if base.sum() else np.nan, score_cfgi_correlation=old.correlation(score.loc[keep, method], ref[keep]), baseline_cfgi_correlation=base_corr, selection_delta=old.correlation(score.loc[keep, method], ref[keep]) - base_corr, minimum_observed=int(count[keep].min()) if n else np.nan, minimum_cw_mass=float(denom[keep].min()) if n and meta['fit_valid'] else np.nan, maximum_coefficient=float(coeff[method][keep].max()) if n else np.nan, mapping_dates=mapping_counts[method] if fit_scope == 'Training' else np.nan, loss_days=int(loss.sum()), high_on_loss=int((loss & score[method].ge(75)).sum()), retained_max_score_change=0.0 if n else np.nan))
                if fit_scope == 'Retrospective':
                    use = dates.ge(start)
                    df = pd.DataFrame({'panel': panel, 'window': w, 'date': dates[use], 'observed': count[use], 'nominal': len(cols), 'minimum_family_share': pd.concat([x[list(g)].notna().sum(axis=1) / len(g) for g in families.values()], axis=1).min(axis=1)[use], 'observed_cw_mass': (x.notna() * nominal).sum(axis=1)[use] if meta['fit_valid'] else np.nan, 'EW_raw': raw.EW[use], 'CW_raw': raw.CW[use], 'EW_score': score.EW[use], 'CW_score': score.CW[use]})
                    for name, q in POLICIES:
                        df[name] = gate[name][use]
                    daily.append(df)
                    if panel.startswith('A'):
                        for event, date in [('LUNA', '2022-05-11'), ('FTX', '2022-11-08')]:
                            i = dates.eq(date).idxmax()
                            base = dict(panel=panel, window=w, event=event, date=date, observed=int(count[i]), nominal=len(cols), missing_components=', '.join((LABELS[c] for c in cols if not np.isfinite(x.loc[i, c]))), EW_score=float(score.EW[i]), CW_score=float(score.CW[i]), observed_cw_mass=float((x.notna() * nominal).sum(axis=1)[i]))
                            base.update({name: bool(gate[name][i]) for name, _ in POLICIES})
                            events.append(base)
                    if panel.startswith('A') and w == 90:
                        prior = pd.read_csv(ROOT / 'outputs/systematic_crisis_2026_11_30/daily_scores.csv', parse_dates=['date'])
                        prior = prior[prior.scope.eq('Retrospective')].set_index('date')
                        prefix = 'Full' if kind == 'Full' else 'Reduced'
                        for method in ['EW', 'CW']:
                            now = pd.Series(score[method].to_numpy(), index=dates).reindex(prior.index)
                            error = float(np.max(np.abs(now - prior[f'{prefix} {method}|Common reference'])))
                            assert error < 1e-10
                            replications.append(dict(reference='Crisis stage', panel=panel, method=method, dates=len(prior), max_error=error))
                elif panel == 'A full' and w == 90:
                    prior = pd.read_csv(ROOT / 'outputs/investment_extension_2026_11_30/daily_index_scores.csv', parse_dates=['date']).set_index('date')
                    for method in ['EW', 'CW']:
                        now = pd.Series(score[method].to_numpy(), index=dates).reindex(prior.index)
                        error = float(np.max(np.abs(now - prior[method])))
                        assert error < 1e-10
                        replications.append(dict(reference='Investment stage', panel=panel, method=method, dates=len(prior), max_error=error))
    tables = {'raw_statistics': pd.DataFrame(rawstats), 'normalized_coverage': pd.DataFrame(normalized), 'coverage_policies': pd.DataFrame(policyrows), 'daily_coverage': pd.concat(daily, ignore_index=True), 'event_checks': pd.DataFrame(events), 'family_coverage': pd.DataFrame(familyrows), 'calibration_fits': pd.DataFrame(fits), 'frozen_weights': pd.DataFrame(weights), 'normalization_reconstruction': pd.DataFrame(reconstruct).drop_duplicates(), 'nonfinite_inputs': pd.DataFrame(nonfinite), 'prior_stage_replication': pd.DataFrame(replications)}
    for name, tab in tables.items():
        tab.to_csv(OUT / f'{name}.csv', index=False)
    payload = {name: json.loads(tab.to_json(orient='records', date_format='iso', double_precision=15)) for name, tab in tables.items() if name not in ['daily_coverage']}
    payload['daily_primary'] = json.loads(tables['daily_coverage'].loc[tables['daily_coverage'].window.eq(90)].to_json(orient='records', date_format='iso', double_precision=15))
    (OUT / 'workbook_inputs.json').write_text(json.dumps(payload, allow_nan=False))
    report = dict(input_basename=INPUT.name, input_sha256=sha(INPUT), protocol_sha256=sha(WORK / 'PROTOCOL.md'), analysis_sha256=sha(__file__), rows=len(data), sample_end='2026-08-26', tables={name: len(tab) for name, tab in tables.items()}, eligible_fits=int(tables['calibration_fits'].fit_valid.sum()), fit_attempts=len(fits), source_unchanged=sha(INPUT) == '0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc')
    (OUT / 'verification.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    print(tables['raw_statistics'].query("scope == 'Sample A'")[['label', 'finite', 'missing', 'missing_share', 'longest_interior_run']].to_string(index=False))
    print(tables['coverage_policies'].query("window==90 and scope=='Sample span' and method=='EW'")[['panel', 'policy', 'available_dates', 'retained_dates', 'minimum_observed']].to_string(index=False))
if __name__ == '__main__':
    main()
