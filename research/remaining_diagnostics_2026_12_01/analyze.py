"""Frozen exploratory diagnostics. Original sources are read, never rewritten."""
import research_paths as paths
import hashlib
import importlib.util
import itertools
import json
import math
import sys
from pathlib import Path
import numpy as np
import pandas as pd
WORK = Path(__file__).resolve().parent
ROOT = paths.RUN_ROOT
OUT = ROOT / 'outputs/remaining_diagnostics_2026_12_01'

def module(name, p):
    s = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m
old = module('forward', WORK.parent / 'forward_returns_2026_12_01/analyze.py')
base = old.base
PREV = ROOT / 'outputs/forward_returns_2026_12_01'
SAMPLE = ROOT / 'outputs/sample_regime_2026_12_01'
END = pd.Timestamp('2026-08-26')
CUT = pd.Timestamp('2024-12-31')
WINDOWS = [7, 30, 60, 90]
H = [1, 7, 14, 30, 90]
METHODS = [m for m in old.METHODS if m != 'PCA']
PARENTS = ['Full EW', 'Full CW', 'Reduced EW', 'Reduced CW']

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def corr(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    mask = np.isfinite(x) & np.isfinite(y)
    x = x[mask]
    y = y[mask]
    return float(np.corrcoef(x, y)[0, 1]) if len(x) > 1 and np.std(x) > 1e-14 and (np.std(y) > 1e-14) else np.nan

def serial(frame):

    def val(v):
        if pd.isna(v):
            return None
        if isinstance(v, pd.Timestamp):
            return v.isoformat()
        return v.item() if isinstance(v, np.generic) else v
    return [{k: val(v) for k, v in r.items()} for r in frame.to_dict('records')]

def plan(rng, n, block):
    st = rng.integers(0, n, size=(4999, int(np.ceil(n / block))))
    return ((st[:, :, None] + np.arange(block)) % n).reshape(4999, -1)[:, :n]

def bootcorr(x, y, ix):
    a = x[ix]
    b = y[ix]
    a = a - a.mean(axis=1, keepdims=True)
    b = b - b.mean(axis=1, keepdims=True)
    return (a * b).sum(axis=1) / np.sqrt((a * a).sum(axis=1) * (b * b).sum(axis=1))

def ci_loss(loss, ref, ix):
    result = []
    for start in range(0, 4999, 150):
        p = ix[start:start + 150]
        result.extend(1 - loss[p].sum(axis=1) / ref[p].sum(axis=1))
    return np.quantile(result, [0.025, 0.975])

def persistence(data, scores):
    dates = data.date
    train = dates.between('2022-01-30', CUT).to_numpy()
    later = dates.ge('2025-01-01').to_numpy()
    models = []
    metrics = []
    daily = []
    trans = {}
    for s in scores.values():
        train &= np.isfinite(s[METHODS]).all(axis=1).to_numpy() & np.isfinite(s[METHODS].shift(1)).all(axis=1).to_numpy()
    for w, s in scores.items():
        for method in METHODS:
            y = s[method].to_numpy()
            lag = s[method].shift(1).to_numpy()
            x = np.column_stack([np.ones(len(data)), lag])
            b = np.linalg.lstsq(x[train], y[train], rcond=None)[0]
            innovation = y - x @ b
            change = y - lag
            models.append(dict(window=w, method=method, training_n=int(train.sum()), intercept=b[0], phi=b[1]))
            trans[w, method] = {'Level': y[later], 'Daily change': change[later], 'AR1 innovation': innovation[later]}
        for method in METHODS:
            t = trans[w, method]
            ref = trans[w, 'Alternative.me']
            y = s[method].to_numpy()
            lag = s[method].shift(1).to_numpy()
            metrics.append(dict(window=w, method=method, later_n=int(later.sum()), training_n=int(train.sum()), phi=next((r['phi'] for r in models if r['window'] == w and r['method'] == method)), lag1_correlation=corr(y[later], lag[later]), level_correlation=corr(t['Level'], ref['Level']), change_correlation=corr(t['Daily change'], ref['Daily change']), innovation_correlation=corr(t['AR1 innovation'], ref['AR1 innovation'])))
            daily.append(pd.DataFrame(dict(window=w, method=method, date=dates[later], level=t['Level'], daily_change=t['Daily change'], innovation=t['AR1 innovation'])))
    ix = plan(np.random.default_rng(20261205), int(later.sum()), 60)
    contrasts = []
    for method in METHODS:
        if method == 'Alternative.me':
            continue
        for transform in ['Level', 'Daily change', 'AR1 innovation']:
            a = trans[7, method][transform]
            b = trans[90, method][transform]
            ra = trans[7, 'Alternative.me'][transform]
            rb = trans[90, 'Alternative.me'][transform]
            point = corr(b, rb) - corr(a, ra)
            values = []
            for start in range(0, 4999, 100):
                p = ix[start:start + 100]
                values.extend(bootcorr(b, rb, p) - bootcorr(a, ra, p))
            values = np.asarray(values)
            lo, hi = np.quantile(values, [0.025, 0.975])
            p = (1 + np.sum(np.abs(values - point) >= abs(point))) / 5000
            contrasts.append(dict(method=method, transformation=transform, correlation_w7=corr(a, ra), correlation_w90=corr(b, rb), difference=point, ci_lower=lo, ci_upper=hi, p_value=p))
    cc = pd.DataFrame(contrasts)
    cc['holm_p'] = np.nan
    old.holm(cc, cc.index)
    return dict(persistence_metrics=pd.DataFrame(metrics), ar_parameters=pd.DataFrame(models), window_contrasts=cc, persistence_daily=pd.concat(daily, ignore_index=True))

def downside(data, scores):
    dates = data.date
    ret = data['return']
    ordinary = ret.rolling(30).std(ddof=1)
    error = np.nanmax(np.abs(ordinary - data.volatility_30d))
    assert error < 1e-12
    down = np.sqrt(ret.clip(upper=0).pow(2).rolling(30).mean())
    cols = [c for g in base.GROUPS.values() for c in g]
    weights = pd.read_csv(ROOT / 'outputs/directional_index_2026_12_01/baseline_weights.csv')
    mapping = dates.between('2022-01-30', CUT).to_numpy()
    for w in WINDOWS:
        mapping &= np.isfinite(data[[f'{c}_rz_{w}' for c in cols]]).all(axis=1).to_numpy()
    assert mapping.sum() == 705
    daily = []
    events = []
    metrics = []
    components = []
    refs = []
    replacement_scores = {}
    replications = []
    for w in WINDOWS:
        dm = down.rolling(w).apply(np.mean, raw=True)
        ds = down.rolling(w).apply(lambda a: np.std(a, ddof=1), raw=True)
        z = (down - dm) / ds
        components.append(pd.DataFrame(dict(window=w, date=dates, simple_return=ret, ordinary_volatility=ordinary, downside_deviation=down, downside_z=z, ordinary_z=data[f'volatility_30d_rz_{w}'])))
        for kind in ['Full', 'Reduced']:
            families = {f: g for f, g in base.GROUPS.items() if kind == 'Full' or f != 'Derivatives'}
            cc = [c for g in families.values() for c in g]
            x = data[[f'{c}_rz_{w}' for c in cc]].copy().replace([np.inf, -np.inf], np.nan)
            x.columns = cc
            nx = x.copy()
            nx['volatility_30d'] = z
            wt = weights[weights.window.eq(w) & weights.component_set.eq(kind) & weights.calibration.eq('Training')].set_index('component').weight
            a, coeff = base.aggregate(x, families, wt)
            b, _ = base.aggregate(nx, families, wt)
            for suffix, key in [('EW', 'EW equal families'), ('CW', 'CW global')]:
                parent = kind + ' ' + suffix
                raw = a[key].to_numpy()
                new = b[key].to_numpy()
                co = coeff[key][:, cc.index('volatility_30d')]
                predicted = -co * (z.to_numpy() - x.volatility_30d.to_numpy())
                valid = np.isfinite(raw) & np.isfinite(new) & np.isfinite(predicted)
                np.testing.assert_allclose(new[valid] - raw[valid], predicted[valid], atol=1e-12)
                ref = np.sort(raw[mapping])
                own = np.sort(new[mapping])
                assert np.isfinite(own).all()

                def scale(v, r):
                    return np.where(np.isfinite(v), 100 * np.searchsorted(r, v, side='right') / len(r), np.nan)
                bs = scale(raw, ref)
                common = scale(new, ref)
                ns = scale(new, own)
                np.testing.assert_allclose(bs, scores[w][parent], atol=1e-12, equal_nan=True)
                replications.append(dict(window=w, method=parent, maximum_score_error=float(np.nanmax(np.abs(bs - scores[w][parent])))))
                replacement_scores[w, parent, 'Baseline'] = bs
                replacement_scores[w, parent, 'Baseline reference'] = common
                replacement_scores[w, parent, 'Own reference'] = ns
                refs.extend((dict(window=w, method=parent, order=i + 1, baseline_reference=v, downside_reference=own[i]) for i, v in enumerate(ref)))
                daily.append(pd.DataFrame(dict(window=w, method=parent, date=dates, baseline_raw=raw, downside_raw=new, effective_volatility_weight=co, original_volatility_z=x.volatility_30d, downside_z=z, raw_change=new - raw, expected_raw_change=predicted, baseline_score=bs, shared_reference_score=common, own_reference_score=ns, cfgi=data.cfgi, simple_return=ret)))
                for event, date in [('LUNA', '2022-05-11'), ('FTX', '2022-11-08')]:
                    i = int(np.flatnonzero(dates.eq(date))[0])
                    events.append(dict(window=w, method=parent, event=event, date=date, baseline_raw=raw[i], downside_raw=new[i], raw_change=new[i] - raw[i], baseline_score=bs[i], shared_reference_score=common[i], own_reference_score=ns[i], effective_volatility_weight=co[i]))
                for scope, start in [('Formal retrospective', '2022-01-30'), ('Later evaluation', '2025-01-01')]:
                    use = dates.ge(start).to_numpy() & np.isfinite(bs) & np.isfinite(common) & np.isfinite(ns) & np.isfinite(data.cfgi)
                    for variant, score in [('Baseline', bs), ('Baseline reference', common), ('Own reference', ns)]:
                        loss = use & ret.le(-0.05).to_numpy()
                        gain = use & ret.ge(0.05).to_numpy()
                        metrics.append(dict(window=w, method=parent, scope=scope, variant=variant, n=int(use.sum()), reference_correlation=corr(score[use], data.cfgi[use]), loss_days=int(loss.sum()), high_on_loss=int((loss & (score >= 75)).sum()), gain_days=int(gain.sum()), low_on_gain=int((gain & (score <= 25)).sum())))
    control = data[['momentum_7d', 'volatility_30d', 'log_return']].shift(1).to_numpy()
    eligible = np.isfinite(control).all(axis=1)
    for s in scores.values():
        eligible &= np.isfinite(s[METHODS].shift(1)).all(axis=1).to_numpy() & np.isfinite(s[METHODS].shift(2)).all(axis=1).to_numpy()
    previous = pd.read_csv(SAMPLE / 'forecast_results.csv')
    previous_ledger = pd.read_csv(SAMPLE / 'forecast_ledger.csv')
    forecast = []
    ledger = []
    rng = np.random.default_rng(20261206)
    logp = np.log(data.price)
    forecast_rep = []
    for h in H:
        target = (logp.shift(-h) - logp).to_numpy()
        end = dates + pd.Timedelta(days=h)
        train = eligible & dates.ge('2022-01-30').to_numpy() & end.le(CUT).to_numpy() & np.isfinite(target)
        later = eligible & dates.ge('2025-01-01').to_numpy() & np.isfinite(target)
        c = (control - control[train].mean(axis=0)) / control[train].std(axis=0, ddof=1)
        xc = np.column_stack([np.ones(len(data)), c])
        bc = np.linalg.lstsq(xc[train], target[train], rcond=None)[0]
        cp = xc[later] @ bc
        mp = np.full(later.sum(), target[train].mean())
        actual = target[later]
        cl = (actual - cp) ** 2
        ml = (actual - mp) ** 2
        ix = plan(rng, len(actual), max(60, h))
        for parent in PARENTS:
            baseline_loss = None
            for variant in ['Baseline', 'Baseline reference', 'Own reference']:
                series = pd.Series(replacement_scores[90, parent, variant])
                level = ((series.shift(1) - 50) / 25).to_numpy()
                x = np.column_stack([xc, level])
                assert np.isfinite(x[train]).all() and np.isfinite(x[later]).all()
                b = np.linalg.lstsq(x[train], target[train], rcond=None)[0]
                p = x[later] @ b
                loss = (actual - p) ** 2
                if variant == 'Baseline':
                    baseline_loss = loss
                    rr = previous[previous.panel.eq('Expanded without PCA') & previous.horizon.eq(h) & previous.method.eq(parent) & previous.form.eq('Level + controls')].iloc[0]
                    ll = previous_ledger[previous_ledger.model_id.eq(rr.model_id)]
                    err = np.max(np.abs(ll.forecast - p))
                    assert err < 1e-12
                    forecast_rep.append(dict(horizon=h, method=parent, maximum_error=err))
                row = dict(horizon=h, method=parent, variant=variant, training_n=int(train.sum()), later_n=int(later.sum()), model_sse=loss.sum(), controls_sse=cl.sum(), mean_sse=ml.sum(), baseline_sse=baseline_loss.sum(), rmse=np.sqrt(loss.mean()), mae=np.abs(actual - p).mean(), r2_mean=1 - loss.sum() / ml.sum(), r2_controls=1 - loss.sum() / cl.sum(), r2_baseline=1 - loss.sum() / baseline_loss.sum())
                if variant != 'Baseline':
                    for prefix, ref in [('mean', ml), ('controls', cl), ('baseline', baseline_loss)]:
                        lo, hi = ci_loss(loss, ref, ix)
                        row[prefix + '_lower'] = lo
                        row[prefix + '_upper'] = hi
                forecast.append(row)
                ledger.append(pd.DataFrame(dict(horizon=h, method=parent, variant=variant, date=dates[later], target_end=end[later], actual=actual, forecast=p, mean_forecast=mp, controls_forecast=cp)))
        print('Downside forecasts completed horizon', h, flush=True)
    return (dict(downside_metrics=pd.DataFrame(metrics), downside_events=pd.DataFrame(events), downside_daily=pd.concat(daily, ignore_index=True), downside_components=pd.concat(components, ignore_index=True), downside_references=pd.DataFrame(refs), downside_forecasts=pd.DataFrame(forecast), downside_forecast_ledger=pd.concat(ledger, ignore_index=True), baseline_replication=pd.DataFrame(replications), forecast_replication=pd.DataFrame(forecast_rep)), float(error))

def main():
    from numerical_diagnostics import run
    run(globals())
if __name__ == '__main__':
    main()
