"""Calendar-HAC associations and purged, frozen forward-return forecasts."""
import research_paths as paths
import hashlib
import importlib.util
import json
import math
import sys
from pathlib import Path
import numpy as np
import pandas as pd
WORK = Path(__file__).resolve().parent
ROOT = paths.RUN_ROOT
OUT = ROOT / 'outputs/forward_returns_2026_12_01'

def module(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m
base = module('base', WORK.parent / 'weight_stability_2026_11_30/analyze.py')
investment = module('investment', WORK.parent / 'investment_extension_2026_11_30/analyze.py')
INPUT = paths.INPUT
SPOT = paths.SPOT
METHODS = ['Alternative.me', 'Full EW', 'Full CW', 'Reduced EW', 'Reduced CW', 'PCA', 'Momentum-volatility', 'Directional four', 'Without momentum']
FORMS = ['Level only', 'Level + controls', 'Change + controls', 'Extremes + controls', 'Asymmetric + controls']
HORIZONS = [1, 7, 14, 30, 90]
CUT = pd.Timestamp('2024-12-31')
END = pd.Timestamp('2026-08-26')
Z = 1.959963984540054
CONTROL_NAMES = ['Lagged momentum', 'Lagged volatility', 'Lagged return']

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
PAYLOAD_TABLES = ['forecast_performance', 'association_models', 'association_coefficients', 'hypothesis_tests', 'primary_daily_forecasts', 'sample_audit']

def write_payload(tables):

    def scalar(value):
        if pd.isna(value):
            return None
        if isinstance(value, pd.Timestamp):
            return value.isoformat()
        if isinstance(value, np.generic):
            return value.item()
        return value
    payload = {name: [{k: scalar(v) for k, v in row.items()} for row in tables[name].to_dict('records')] for name in PAYLOAD_TABLES}
    (OUT / 'workbook_inputs.json').write_text(json.dumps(payload, allow_nan=False))

def prepare(data, spot):
    dates = data.date
    groups = base.GROUPS
    full = [c for g in groups.values() for c in g]
    share = spot.taker_buy_usdt / spot.volume_usdt
    assert dates.equals(spot.date)
    np.testing.assert_allclose(share, spot.buy_share_quote, atol=1e-14)
    xall = {w: pd.DataFrame({c: data[f'{c}_rz_{w}'] for c in full}).replace([np.inf, -np.inf], np.nan) for w in [7, 30, 60, 90]}
    mapping = dates.between('2022-01-30', CUT) & pd.concat([x.notna().all(axis=1) for x in xall.values()], axis=1).all(axis=1)
    assert mapping.sum() == 705
    weights = pd.read_csv(ROOT / 'outputs/directional_index_2026_12_01/baseline_weights.csv')
    scores = {}
    fitted = investment.fit(data)
    archived = fitted[1]
    assert fitted[3]['common_cdf_n'] == 705
    for w, x in xall.items():
        raw = pd.DataFrame({'Alternative.me': data.cfgi})
        for name, families in [('Full', groups), ('Reduced', {k: g for k, g in groups.items() if k != 'Derivatives'})]:
            cols = [c for g in families.values() for c in g]
            wt = weights[(weights.window == w) & weights.component_set.eq(name) & weights.calibration.eq('Training')].set_index('component').weight
            v, _ = base.aggregate(x[cols], families, wt)
            raw[name + ' EW'] = v['EW equal families']
            raw[name + ' CW'] = v['CW global']
        raw['Momentum-volatility'] = 0.5 * (x.momentum_7d - x.volatility_30d)
        nx = pd.DataFrame({'momentum': x.momentum_7d, 'Google': x.google_trends_sentiment_ratio, 'Reddit': x.reddit_sentiment_score, 'spot': (share - share.rolling(w).mean()) / share.rolling(w).std(ddof=1)})
        raw['Directional four'] = nx.mean(axis=1).where(nx.notna().all(axis=1))
        raw['Without momentum'] = nx[['Google', 'Reddit', 'spot']].mean(axis=1).where(nx[['Google', 'Reddit', 'spot']].notna().all(axis=1))
        result = raw.copy()
        for c in raw:
            if c == 'Alternative.me':
                continue
            ref = np.sort(raw.loc[mapping, c].to_numpy())
            assert len(ref) == 705 and np.isfinite(ref).all()
            result[c] = np.where(raw[c].notna(), 100 * np.searchsorted(ref, raw[c], side='right') / len(ref), np.nan)
        if w == 90:
            result['PCA'] = archived.PCA
        result = result[[m for m in METHODS if m in result]]
        scores[w] = result
    return (scores, mapping)

def ols(x, y):
    beta, _, rank, _ = np.linalg.lstsq(x, y, rcond=None)
    assert rank == x.shape[1] and len(y) > x.shape[1] + 30
    residual = y - x @ beta
    bread = np.linalg.inv(x.T @ x)
    return (beta, residual, bread)

def covariance(x, residual, bread, positions, lags):
    n, k = x.shape
    calendar = np.zeros((int(positions[-1] - positions[0]) + 1, k))
    calendar[positions - positions[0]] = x * residual[:, None]
    meat = calendar.T @ calendar
    for lag in range(1, lags + 1):
        cross = calendar[lag:].T @ calendar[:-lag]
        meat += (1 - lag / (lags + 1)) * (cross + cross.T)
    cov = bread @ meat @ bread * n / (n - k)
    cov = (cov + cov.T) / 2
    assert np.linalg.eigvalsh(cov).min() > -1e-09 and np.diag(cov).min() > 0
    return cov

def test(beta, cov, r):
    r = np.atleast_2d(r)
    effect = r @ beta
    v = r @ cov @ r.T
    stat = max(0, float(effect @ np.linalg.solve(v, effect)))
    return (stat, math.erfc(math.sqrt(stat / 2)) if len(r) == 1 else math.exp(-stat / 2))

def design(form, level, change, controls):
    if form == 'Level only':
        return (np.column_stack([np.ones(len(level)), level]), ['Intercept', 'Score level'])
    prefix = np.column_stack([np.ones(len(level)), controls])
    names = ['Intercept'] + CONTROL_NAMES
    if form == 'Level + controls':
        return (np.column_stack([prefix, level]), names + ['Score level'])
    if form == 'Change + controls':
        return (np.column_stack([prefix, change]), names + ['Score change'])
    if form == 'Extremes + controls':
        return (np.column_stack([prefix, level <= -1, level >= 1]), names + ['Fear indicator', 'Greed indicator'])
    if form == 'Asymmetric + controls':
        return (np.column_stack([prefix, np.maximum(-level, 0), np.maximum(level, 0)]), names + ['Fear intensity', 'Greed intensity'])
    if form == 'Reverse direction':
        return (np.column_stack([np.ones(len(level)), level, change, controls]), ['Intercept', 'Score level', 'Score change'] + CONTROL_NAMES)
    raise ValueError(form)

def holm(frame, idx, column='p_value', output='holm_p'):
    order = frame.loc[idx].sort_values(column).index
    frame.loc[order, output] = np.minimum(1, np.maximum.accumulate([(len(order) - i) * frame.loc[j, column] for i, j in enumerate(order)]))

def main():
    if OUT.exists() and '--refresh' not in sys.argv:
        raise FileExistsError(OUT)
    assert sha(INPUT) == '0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc' and sha(SPOT) == '8e013cd7929bcca674f452bf690699c50f1068d18d9eeeaee2bca5ac78ac9278'
    data = pd.read_csv(INPUT, parse_dates=['date'])
    spot = pd.read_csv(SPOT, parse_dates=['date'])
    dates = data.date
    scores, mapping = prepare(data, spot)
    positions = np.arange(len(data))
    logprice = np.log(data.price)
    previous = pd.read_csv(ROOT / 'outputs/directional_index_2026_12_01/daily_scores.csv', parse_dates=['date'])
    reproductions = []
    for w, s in scores.items():
        old = previous[(previous.window == w) & previous.scope.eq('Later evaluation')]
        use = dates.ge('2025-01-01')
        for method in s:
            error = float(np.nanmax(np.abs(s.loc[use, method].to_numpy() - old[method].to_numpy())))
            assert error < 1e-10
            reproductions.append(dict(window=w, method=method, maximum_error=error))
    rawcontrols = data[['momentum_7d', 'volatility_30d', 'log_return']].shift(1).to_numpy()
    common = np.isfinite(rawcontrols).all(axis=1)
    for s in scores.values():
        common &= s.shift(1).notna().all(axis=1).to_numpy() & s.shift(2).notna().all(axis=1).to_numpy()
    tables = {}
    coeff = []
    tests = []
    forecasts = []
    ledger = []
    panelrows = []
    models = []
    primarywide = []
    bootstrap_cases = {}
    states = []
    scores_out = []
    for w, s in scores.items():
        t = s.copy()
        t.insert(0, 'date', dates)
        t.insert(0, 'window', w)
        scores_out.append(t)
    for h in HORIZONS:
        y = (logprice.shift(-h) - logprice).to_numpy()
        target_end = dates + pd.Timedelta(days=h)
        train = common & dates.ge('2022-01-30').to_numpy() & target_end.le(CUT).to_numpy() & np.isfinite(y)
        later = common & dates.ge('2025-01-01').to_numpy() & np.isfinite(y)
        assert later.sum() == 603 - h
        mean = rawcontrols[train].mean(axis=0)
        sd = rawcontrols[train].std(axis=0, ddof=1)
        control = (rawcontrols - mean) / sd
        xc = np.column_stack([np.ones(len(data)), control])
        b0, _, _ = ols(xc[train], y[train])
        basepred = xc[later] @ b0
        meanpred = np.full(later.sum(), y[train].mean())
        altered = logprice.to_numpy().copy()
        altered[dates.gt(CUT)] *= 7
        alteredy = np.r_[altered[h:] - altered[:-h], np.full(h, np.nan)]
        np.testing.assert_allclose(alteredy[train], y[train], atol=1e-13)
        panelrows.append(dict(horizon=h, training_dates=int(train.sum()), training_start=str(dates[train].min().date()), training_last_origin=str(dates[train].max().date()), training_last_target=str(target_end[train].max().date()), evaluation_dates=int(later.sum()), evaluation_start=str(dates[later].min().date()), evaluation_last_origin=str(dates[later].max().date()), evaluation_last_target=str(target_end[later].max().date()), nonoverlap_dates=int(len(y[later][::h])), excluded_training_incomplete=int((dates.ge('2022-01-30') & target_end.le(CUT) & ~common).sum())))
        baseline_sse = float(np.square(y[later] - basepred).sum())
        mean_sse = float(np.square(y[later] - meanpred).sum())
        wide = pd.DataFrame({'horizon': h, 'date': dates[later], 'target_end': target_end[later], 'actual': y[later], 'Controls only': basepred, 'Historical mean': meanpred})
        for w, s in scores.items():
            for method in s:
                level = ((s[method].shift(1) - 50) / 25).to_numpy()
                change = (s[method].diff().shift(1) / 25).to_numpy()
                forms = FORMS if w == 90 else ['Level + controls']
                for form in forms:
                    x, names = design(form, level, change, control)
                    model_id = f'{w}|{h}|{method}|{form}'
                    beta_train = None
                    for sample, mask in [('Training', train), ('Later association', later)]:
                        xx = x[mask]
                        yy = y[mask]
                        beta, residual, bread = ols(xx, yy)
                        lags = max(30, h)
                        cov = covariance(xx, residual, bread, positions[mask], lags)
                        if sample == 'Training':
                            beta_train = beta.copy()
                        modelrow = dict(model_id=model_id, sample=sample, window=w, horizon=h, method=method, form=form, n=int(mask.sum()), parameters=len(beta), r_squared=float(1 - np.square(residual).sum() / np.square(yy - yy.mean()).sum()), first_origin=str(dates[mask].min().date()), last_origin=str(dates[mask].max().date()), last_target=str(target_end[mask].max().date()), calendar_hac_lags=lags)
                        models.append(modelrow)
                        for j, name in enumerate(names):
                            se = float(math.sqrt(cov[j, j]))
                            p = math.erfc(abs(beta[j] / se) / math.sqrt(2))
                            coeff.append(dict(modelrow, term=name, estimate=float(beta[j]), standard_error=se, ci_lower=float(beta[j] - Z * se), ci_upper=float(beta[j] + Z * se), p_value=p))
                        r = np.eye(len(beta))[-(2 if form in ['Extremes + controls', 'Asymmetric + controls'] else 1):]
                        stat, p = test(beta, cov, r)
                        family = 'Calibration' if sample == 'Training' else 'Primary 45' if w == 90 and form == 'Level + controls' else 'Secondary 270' if w == 90 else 'Other windows 120'
                        tests.append(dict(modelrow, test='Joint states' if len(r) == 2 else 'Index coefficient', statistic=stat, p_value=p, family=family, lag_plan='Primary'))
                        if form == 'Asymmetric + controls':
                            r = np.zeros(len(beta))
                            r[-2:] = 1
                            stat, p = test(beta, cov, r)
                            tests.append(dict(modelrow, test='Fear-greed symmetry', statistic=stat, p_value=p, family='Calibration' if sample == 'Training' else 'Secondary 270', lag_plan='Primary'))
                        if sample == 'Later association' and w == 90 and (form == 'Level + controls'):
                            for lag_floor in [60, 90]:
                                lc = max(lag_floor, h)
                                cv = covariance(xx, residual, bread, positions[mask], lc)
                                stat, p = test(beta, cv, np.eye(len(beta))[-1])
                                se = math.sqrt(cv[-1, -1])
                                tests.append(dict(modelrow, test='Index coefficient', statistic=stat, p_value=p, family=f'HAC minimum {lag_floor}', lag_plan=f'Minimum {lag_floor}', calendar_hac_lags=lc, estimate=beta[-1], ci_lower=beta[-1] - Z * se, ci_upper=beta[-1] + Z * se))
                    pred = x[later] @ beta_train
                    actual = y[later]
                    error = actual - pred
                    sse = float(error @ error)
                    phase = np.arange(len(actual))[::h]
                    forecasts.append(dict(model_id=model_id, window=w, horizon=h, method=method, form=form, training_dates=int(train.sum()), evaluation_dates=len(actual), model_sse=sse, controls_sse=baseline_sse, mean_sse=mean_sse, rmse=float(np.sqrt(sse / len(actual))), mae=float(np.abs(error).mean()), direction_accuracy=float(np.mean((pred >= 0) == (actual >= 0))), r2_vs_mean=1 - sse / mean_sse, incremental_r2=1 - sse / baseline_sse, nonoverlap_dates=len(phase), nonoverlap_incremental_r2=float(1 - np.square(error[phase]).sum() / np.square(actual[phase] - basepred[phase]).sum())))
                    ledger.append(pd.DataFrame({'model_id': model_id, 'date': dates[later], 'target_end': target_end[later], 'actual': actual, 'forecast': pred, 'controls_forecast': basepred, 'mean_forecast': meanpred}))
                    if w == 90 and form == 'Level + controls':
                        wide[method] = pred
                    if w == 90:
                        bootstrap_cases.setdefault(h, []).append((model_id, np.square(error), np.square(actual - basepred), np.square(actual - meanpred)))
                    states.append(dict(model_id=model_id, mean_momentum=mean[0], mean_volatility=mean[1], mean_return=mean[2], sd_momentum=sd[0], sd_volatility=sd[1], sd_return=sd[2], historical_mean=float(y[train].mean()), control_intercept=b0[0], control_momentum=b0[1], control_volatility=b0[2], control_return=b0[3]))
        primarywide.append(wide)
        future = scores[90].shift(-h)
        reverse_complete = future.notna().all(axis=1).to_numpy()
        for method in scores[90]:
            s = scores[90][method]
            level = ((s.shift(1) - 50) / 25).to_numpy()
            change = (s.diff().shift(1) / 25).to_numpy()
            target = ((future[method] - 50) / 25).to_numpy()
            x, names = design('Reverse direction', level, change, control)
            model_id = f'90|{h}|{method}|Reverse direction'
            for sample, parent in [('Training', train), ('Later association', later)]:
                mask = parent & reverse_complete
                xx = x[mask]
                yy = target[mask]
                beta, residual, bread = ols(xx, yy)
                cov = covariance(xx, residual, bread, positions[mask], max(30, h))
                modelrow = dict(model_id=model_id, sample=sample, window=90, horizon=h, method=method, form='Reverse direction', n=int(mask.sum()), parameters=len(beta), r_squared=float(1 - np.square(residual).sum() / np.square(yy - yy.mean()).sum()), first_origin=str(dates[mask].min().date()), last_origin=str(dates[mask].max().date()), last_target=str(target_end[mask].max().date()), calendar_hac_lags=max(30, h))
                models.append(modelrow)
                for j, name in enumerate(names):
                    se = math.sqrt(cov[j, j])
                    coeff.append(dict(modelrow, term=name, estimate=beta[j], standard_error=se, ci_lower=beta[j] - Z * se, ci_upper=beta[j] + Z * se, p_value=math.erfc(abs(beta[j] / se) / math.sqrt(2))))
                stat, p = test(beta, cov, np.eye(len(beta))[-1])
                tests.append(dict(modelrow, test='Returns predict future score', statistic=stat, p_value=p, family='Calibration' if sample == 'Training' else 'Secondary 270', lag_plan='Primary'))
        print('Completed horizon', h, 'training', train.sum(), 'later', later.sum(), flush=True)
    tt = pd.DataFrame(tests)
    tt['holm_p'] = np.nan
    for family, n in [('Primary 45', 45), ('Secondary 270', 270), ('Other windows 120', 120), ('HAC minimum 60', 45), ('HAC minimum 90', 45)]:
        idx = tt.index[tt.family.eq(family)]
        assert len(idx) == n, (family, len(idx))
        holm(tt, idx)
    perf = pd.DataFrame(forecasts)
    rng = np.random.default_rng(20261203)
    intervals = []
    for h in HORIZONS:
        n = len(bootstrap_cases[h][0][1])
        block = max(60, h)
        starts = rng.integers(0, n, size=(4999, int(np.ceil(n / block))))
        plan = ((starts[:, :, None] + np.arange(block)) % n).reshape(4999, -1)[:, :n]
        for model_id, loss, baseline, meanloss in bootstrap_cases[h]:
            values = []
            mean_values = []
            for first in range(0, 4999, 100):
                ix = plan[first:first + 100]
                values.extend((1 - loss[ix].sum(axis=1) / baseline[ix].sum(axis=1)).tolist())
                mean_values.extend((1 - loss[ix].sum(axis=1) / meanloss[ix].sum(axis=1)).tolist())
            lo, hi = np.quantile(values, [0.025, 0.975])
            ml, mh = np.quantile(mean_values, [0.025, 0.975])
            intervals.append(dict(model_id=model_id, ci_lower=lo, ci_upper=hi, mean_ci_lower=ml, mean_ci_upper=mh, block_days=block, draws=4999))
    perf = perf.merge(pd.DataFrame(intervals), on='model_id', how='left', validate='one_to_one')
    tables = {'forecast_performance': perf, 'association_models': pd.DataFrame(models), 'association_coefficients': pd.DataFrame(coeff), 'hypothesis_tests': tt, 'forecast_ledger': pd.concat(ledger, ignore_index=True), 'primary_daily_forecasts': pd.concat(primarywide, ignore_index=True), 'sample_audit': pd.DataFrame(panelrows), 'frozen_index_scores': pd.concat(scores_out, ignore_index=True), 'control_scaling': pd.DataFrame(states), 'score_replication': pd.DataFrame(reproductions)}
    OUT.mkdir(parents=True, exist_ok=True)
    for name, t in tables.items():
        t.to_csv(OUT / f'{name}.csv', index=False)
    write_payload(tables)
    report = dict(input_sha256=sha(INPUT), spot_sha256=sha(SPOT), protocol_sha256=sha(WORK / 'PROTOCOL.md'), analysis_sha256=sha(__file__), mapping_dates=int(mapping.sum()), score_series_reproduced=len(reproductions), maximum_score_replication_error=max((r['maximum_error'] for r in reproductions)), tables={name: len(t) for name, t in tables.items()}, primary_tests_rejected=int(((tt.family == 'Primary 45') & (tt.holm_p < 0.05)).sum()), secondary_tests_rejected=int(((tt.family == 'Secondary 270') & (tt.holm_p < 0.05)).sum()), primary_forecasts_positive_incremental_r2=int(((perf.window == 90) & perf.form.eq('Level + controls') & perf.incremental_r2.gt(0)).sum()), source_files_unchanged=sha(INPUT) == '0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc' and sha(SPOT) == '8e013cd7929bcca674f452bf690699c50f1068d18d9eeeaee2bca5ac78ac9278')
    (OUT / 'verification.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    print(perf.query('window==90 and form=="Level + controls"').pivot(index='method', columns='horizon', values='incremental_r2').to_string())
if __name__ == '__main__':
    if '--payload-only' in sys.argv:
        write_payload({name: pd.read_csv(OUT / f'{name}.csv', float_precision='round_trip') for name in PAYLOAD_TABLES})
        report = json.loads((OUT / 'verification.json').read_text())
        report['analysis_sha256'] = sha(__file__)
        (OUT / 'verification.json').write_text(json.dumps(report, indent=2))
        print('Round-trip precision payload refreshed. Analytical results unchanged.')
    else:
        main()
