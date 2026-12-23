"""Exploratory four-component directional composite and no-momentum ablation."""
import research_paths as paths
import hashlib
import importlib.util
import json
from pathlib import Path
import numpy as np
import pandas as pd
WORK = Path(__file__).resolve().parent
ROOT = paths.RUN_ROOT
OUT = ROOT / 'outputs/directional_index_2026_12_01'
sp = importlib.util.spec_from_file_location('base', WORK.parent / 'weight_stability_2026_11_30/analyze.py')
base = importlib.util.module_from_spec(sp)
sp.loader.exec_module(base)
INPUT = paths.INPUT
SPOT = paths.SPOT
FOUR = ['momentum_7d', 'google_trends_sentiment_ratio', 'reddit_sentiment_score', 'spot_buy_share']
THREE = FOUR[1:]
LABELS = {**base.LABELS, 'google_trends_sentiment_ratio': 'Google directional search balance', 'spot_buy_share': 'Spot taker-buy share'}
METHODS = ['Directional four', 'Without momentum', 'Full EW', 'Full CW', 'Reduced EW', 'Reduced CW', 'Momentum-volatility', 'Alternative.me']
WINDOWS = [7, 30, 60, 90]
START = '2021-11-01'
CUT = '2024-12-31'
END = '2026-08-26'

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def fixed_map(values, mask):
    history = np.sort(values[mask].dropna().to_numpy())
    v = values.to_numpy()
    return (pd.Series(np.where(np.isfinite(v), 100 * np.searchsorted(history, v, side='right') / len(history), np.nan), index=values.index), history)

def metrics(score, raw, reference, ret, dates):
    valid = score.notna() & reference.notna() & ret.notna()
    s = score[valid]
    r = ret[valid]
    v = raw[valid]
    return dict(observations=int(valid.sum()), start=str(dates[valid].min().date()), end=str(dates[valid].max().date()), pearson_cfgi=base.correlation(s, reference[valid]), raw_pearson_cfgi=base.correlation(v, reference[valid]), contemporaneous_return_correlation=base.correlation(s, r), lag_one_autocorrelation=base.correlation(s.iloc[1:], s.iloc[:-1]), lag_seven_autocorrelation=base.correlation(s.iloc[7:], s.iloc[:-7]), mean_score=float(s.mean()), sd_score=float(s.std(ddof=1)), zero_scores=int(s.eq(0).sum()), hundred_scores=int(s.eq(100).sum()))

def bootstrap(cases):
    rng = np.random.default_rng(20261201)
    n = 603
    draws = 4999
    block = 60
    plans = []
    for start in range(0, draws, 100):
        size = min(100, draws - start)
        starts = rng.integers(0, n, size=(size, int(np.ceil(n / block))))
        plans.append(((starts[:, :, None] + np.arange(block)) % n).reshape(size, -1)[:, :n])
    rows = []
    for w, scores, ref in cases:
        x = scores[['Directional four', 'Full EW', 'Full CW', 'Momentum-volatility']].to_numpy()
        y = ref.to_numpy()
        observed = np.array([base.correlation(x[:, j], y) for j in range(4)])
        samples = []
        for indices in plans:
            xx = x[indices]
            yy = y[indices]
            xx = xx - xx.mean(axis=1, keepdims=True)
            yy = yy - yy.mean(axis=1, keepdims=True)
            num = (xx * yy[:, :, None]).sum(axis=1)
            den = np.sqrt((xx * xx).sum(axis=1) * (yy * yy).sum(axis=1)[:, None])
            samples.append(num / den)
        sampled = np.vstack(samples)
        for j, name in enumerate(['Full EW', 'Full CW', 'Momentum-volatility'], 1):
            delta = sampled[:, 0] - sampled[:, j]
            effect = observed[0] - observed[j]
            ci = np.quantile(delta, [0.025, 0.975])
            p = (1 + np.sum(np.abs(delta - effect) >= abs(effect) - 1e-14)) / (draws + 1)
            rows.append(dict(window=w, comparison=name, difference=effect, ci_lower=ci[0], ci_upper=ci[1], p_unadjusted=p, draws=draws, block_days=block))
    table = pd.DataFrame(rows)
    ix = table.sort_values('p_unadjusted').index
    table['holm_p_12'] = np.nan
    table.loc[ix, 'holm_p_12'] = np.minimum(1, np.maximum.accumulate([(len(ix) - j) * table.loc[i, 'p_unadjusted'] for j, i in enumerate(ix)]))
    return table

def main():
    if OUT.exists():
        raise FileExistsError(OUT)
    assert sha(INPUT) == '0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc'
    assert sha(SPOT) == '8e013cd7929bcca674f452bf690699c50f1068d18d9eeeaee2bca5ac78ac9278'
    data = pd.read_csv(INPUT, parse_dates=['date'])
    spot = pd.read_csv(SPOT, parse_dates=['date'])
    assert data.date.equals(spot.date) and data.date.is_unique
    dates = data.date
    share = spot.taker_buy_usdt / spot.volume_usdt
    assert spot.volume_usdt.gt(0).all() and share.between(0, 1).all()
    np.testing.assert_allclose(share, spot.buy_share_quote, atol=1e-14, rtol=1e-14)
    full = [c for g in base.GROUPS.values() for c in g]
    xall = {w: pd.DataFrame({c: data[f'{c}_rz_{w}'] for c in full}).replace([np.inf, -np.inf], np.nan) for w in WINDOWS}
    newx = {w: pd.DataFrame({c: data[f'{c}_rz_{w}'] for c in FOUR[:-1]}).assign(spot_buy_share=(share - share.rolling(w).mean()) / share.rolling(w).std(ddof=1)).replace([np.inf, -np.inf], np.nan) for w in WINDOWS}
    complete_all = pd.concat([xall[w].notna().all(axis=1) & newx[w].notna().all(axis=1) for w in WINDOWS], axis=1).all(axis=1)
    mapmask = dates.between('2022-01-30', CUT) & complete_all
    assert int(mapmask.sum()) == 705
    later = dates.between('2025-01-01', END)
    assert later.sum() == 603 and complete_all[later].all()
    statistics = []
    frequencies = []
    events = []
    contributions = []
    daily = []
    fits = []
    weights = []
    coverage = []
    maps = []
    inference_cases = []
    replication = []
    component_values = []
    original_crisis = pd.read_csv(ROOT / 'outputs/systematic_crisis_2026_11_30/daily_scores.csv', parse_dates=['date'])
    original_crisis = original_crisis[original_crisis.scope.eq('Retrospective')].set_index('date')
    previous_later = pd.read_csv(ROOT / 'outputs/investment_extension_2026_11_30/daily_index_scores.csv', parse_dates=['date']).set_index('date').loc['2025-01-01':END]
    for w in WINDOWS:
        x = xall[w]
        nx = newx[w]
        candidate = pd.DataFrame({'Directional four': nx[FOUR].mean(axis=1).where(nx[FOUR].notna().all(axis=1)), 'Without momentum': nx[THREE].mean(axis=1).where(nx[THREE].notna().all(axis=1))})
        for c in FOUR:
            for i in data.index[dates.ge(START)]:
                component_values.append(dict(window=w, date=str(dates[i].date()), component=c, label=LABELS[c], z_score=float(nx.loc[i, c]) if pd.notna(nx.loc[i, c]) else np.nan))
        for calibration, end in [('Retrospective', END), ('Training', CUT)]:
            raw = candidate.copy()
            for name, families in [('Full', base.GROUPS), ('Reduced', {k: g for k, g in base.GROUPS.items() if k != 'Derivatives'})]:
                cols = [c for g in families.values() for c in g]
                wt, meta = base.fit(x[cols], data.log_return, dates, START, end, 0.9)
                assert meta['fit_valid']
                fits.append(dict(window=w, component_set=name, calibration=calibration, **meta))
                weights.extend(wt.assign(window=w, component_set=name, calibration=calibration).to_dict('records'))
                combined, _ = base.aggregate(x[cols], families, wt.set_index('component').weight)
                raw[name + ' EW'] = combined['EW equal families']
                raw[name + ' CW'] = combined['CW global']
            raw['Momentum-volatility'] = 0.5 * (x.momentum_7d - x.volatility_30d)
            raw['Alternative.me'] = data.cfgi
            shared = dates.between(START, END) & raw[METHODS].notna().all(axis=1)
            assert shared.sum() == 1760
            scores = pd.DataFrame(index=data.index)
            for method in METHODS:
                if method == 'Alternative.me':
                    scores[method] = data.cfgi
                    continue
                if calibration == 'Retrospective':
                    scores[method] = raw[method].where(shared).expanding(min_periods=90).rank(pct=True) * 100
                else:
                    scores[method], reference = fixed_map(raw[method], mapmask)
                    maps.extend((dict(window=w, method=method, position=j + 1, value=float(v)) for j, v in enumerate(reference)))
            if calibration == 'Retrospective':
                scope = 'Retrospective A'
                use = dates.between('2022-01-30', END)
            else:
                scope = 'Later evaluation'
                use = later
                if w == 90:
                    for method, oldmethod in [('Full EW', 'EW'), ('Full CW', 'CW'), ('Momentum-volatility', 'Momentum-volatility')]:
                        error = float(np.max(np.abs(scores.loc[later, method].to_numpy() - previous_later[oldmethod].to_numpy())))
                        assert error < 1e-10
                        replication.append(dict(method=method, reference='Previous W90 investment scores', observations=603, max_error=error))
                    scores['PCA'] = np.nan
                    scores.loc[later, 'PCA'] = previous_later.PCA.to_numpy()
                    raw['PCA'] = np.nan
            names = METHODS + (['PCA'] if calibration == 'Training' and w == 90 else [])
            assert scores.loc[use, names].notna().all().all()
            for method in names:
                result = metrics(scores.loc[use, method], raw.loc[use, method], data.loc[use, 'cfgi'], data.loc[use, 'return'], dates[use])
                statistics.append(dict(scope=scope, window=w, method=method, **result))
                for magnitude in [0.03, 0.05, 0.075]:
                    for high in [75, 90]:
                        loss = use & data['return'].le(-magnitude)
                        gain = use & data['return'].ge(magnitude)
                        low = 100 - high
                        frequencies.append(dict(scope=scope, window=w, method=method, return_threshold=magnitude, high_threshold=high, low_threshold=low, loss_days=int(loss.sum()), high_on_loss=int((scores[method].ge(high) & loss).sum()), low_on_loss=int((scores[method].le(low) & loss).sum()), gain_days=int(gain.sum()), high_on_gain=int((scores[method].ge(high) & gain).sum()), low_on_gain=int((scores[method].le(low) & gain).sum())))
                if calibration == 'Retrospective':
                    for event, date in [('LUNA', '2022-05-11'), ('FTX', '2022-11-08')]:
                        i = dates.eq(date).idxmax()
                        legacy = float(original_crisis.loc[date, f'{method}|Common reference']) if method in ['Full EW', 'Full CW', 'Reduced EW', 'Reduced CW'] else float(data.loc[i, 'cfgi']) if method == 'Alternative.me' else np.nan
                        events.append(dict(window=w, event=event, date=date, method=method, raw_value=float(raw.loc[i, method]), common_calendar_score=float(scores.loc[i, method]), reference_dates=int((shared & dates.le(date)).sum()), legacy_full_history_score=legacy if w == 90 or method == 'Alternative.me' else np.nan))
            if calibration == 'Retrospective':
                for event, date in [('LUNA', '2022-05-11'), ('FTX', '2022-11-08')]:
                    i = dates.eq(date).idxmax()
                    for method, cols in [('Directional four', FOUR), ('Without momentum', THREE)]:
                        for c in cols:
                            contributions.append(dict(window=w, event=event, date=date, method=method, component=c, label=LABELS[c], z_score=float(nx.loc[i, c]), weight=1 / len(cols), contribution=float(nx.loc[i, c] / len(cols))))
            frame = pd.DataFrame({'scope': scope, 'window': w, 'date': dates[use], 'bitcoin_return': data.loc[use, 'return']})
            for method in names:
                frame[method] = scores.loc[use, method]
                frame[method + ' raw'] = raw.loc[use, method]
            daily.append(frame)
            if calibration == 'Training':
                inference_cases.append((w, scores.loc[later, METHODS].reset_index(drop=True), data.loc[later, 'cfgi'].reset_index(drop=True)))
        for method, cols in [('Directional four', FOUR), ('Without momentum', THREE)]:
            for scope, mask in [('Sample A', dates.ge(START)), ('Formal A', dates.ge('2022-01-30')), ('Training CDF', mapmask), ('Later evaluation', later)]:
                coverage.append(dict(window=w, method=method, scope=scope, requested_dates=int(mask.sum()), complete_dates=int((mask & nx[cols].notna().all(axis=1)).sum()), required_components=len(cols)))
    ct = pd.DataFrame(contributions)
    for _, g in ct.groupby(['window', 'event', 'method']):
        target = next((r['raw_value'] for r in events if r['window'] == g.window.iloc[0] and r['event'] == g.event.iloc[0] and (r['method'] == g.method.iloc[0])))
        np.testing.assert_allclose(g.contribution.sum(), target, atol=1e-12)
    tables = {'comparison_metrics': pd.DataFrame(statistics), 'crisis_frequencies': pd.DataFrame(frequencies), 'event_scores': pd.DataFrame(events), 'event_contributions': ct, 'daily_scores': pd.concat(daily, ignore_index=True), 'coverage': pd.DataFrame(coverage), 'calibration_fits': pd.DataFrame(fits), 'baseline_weights': pd.DataFrame(weights), 'training_references': pd.DataFrame(maps), 'reference_correlation_inference': bootstrap(inference_cases), 'prior_stage_replication': pd.DataFrame(replication), 'candidate_component_values': pd.DataFrame(component_values)}
    OUT.mkdir(parents=True)
    for name, table in tables.items():
        table.to_csv(OUT / f'{name}.csv', index=False)
    payload = {name: json.loads(table.to_json(orient='records', double_precision=15, date_format='iso')) for name, table in tables.items() if name not in ['daily_scores', 'training_references', 'baseline_weights', 'candidate_component_values']}
    payload['daily_w90'] = json.loads(tables['daily_scores'].loc[tables['daily_scores'].window.eq(90)].to_json(orient='records', double_precision=15, date_format='iso'))
    payload['component_w90'] = json.loads(tables['candidate_component_values'].loc[tables['candidate_component_values'].window.eq(90)].to_json(orient='records', double_precision=15))
    report = dict(input_sha256=sha(INPUT), spot_sha256=sha(SPOT), protocol_sha256=sha(WORK / 'PROTOCOL.md'), analysis_sha256=sha(__file__), training_reference_dates=int(mapmask.sum()), training_reference_start=str(dates[mapmask].min().date()), training_reference_end=str(dates[mapmask].max().date()), later_dates=int(later.sum()), spot_reconstruction_error=float(np.max(np.abs(share - spot.buy_share_quote))), tables={name: len(t) for name, t in tables.items()}, source_files_unchanged=sha(INPUT) == '0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc' and sha(SPOT) == '8e013cd7929bcca674f452bf690699c50f1068d18d9eeeaee2bca5ac78ac9278')
    (OUT / 'workbook_inputs.json').write_text(json.dumps(payload, allow_nan=False))
    (OUT / 'verification.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    print(tables['event_scores'].query('window==90')[['event', 'method', 'common_calendar_score', 'legacy_full_history_score']].to_string(index=False))
    print(tables['comparison_metrics'].query('window==90 and scope=="Later evaluation"')[['method', 'pearson_cfgi', 'contemporaneous_return_correlation']].to_string(index=False))
if __name__ == '__main__':
    main()
