"""Predeclared sample sensitivity and fixed July 2023 association contrasts."""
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
PREV = ROOT / 'outputs/forward_returns_2026_12_01'
OUT = ROOT / 'outputs/sample_regime_2026_12_01'
spec = importlib.util.spec_from_file_location('forward', WORK.parent / 'forward_returns_2026_12_01/analyze.py')
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
METHODS = [m for m in prior.METHODS if m != 'PCA']
H = [1, 7, 14, 30, 90]
FORMS = ['Level + controls', 'Level only']
PANELS = ['Prior PCA eligibility', 'Expanded without PCA']
Z = prior.Z
BREAK = pd.Timestamp('2023-07-01')
CUT = prior.CUT

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def records(frame):

    def val(v):
        if pd.isna(v):
            return None
        if isinstance(v, pd.Timestamp):
            return v.isoformat()
        return v.item() if isinstance(v, np.generic) else v
    return [{k: val(v) for k, v in r.items()} for r in frame.to_dict('records')]

def interval(b, cov, r):
    r = np.asarray(r)
    effect = float(r @ b)
    se = math.sqrt(max(0, float(r @ cov @ r)))
    return (effect, se, effect - Z * se, effect + Z * se, math.erfc(abs(effect / se) / math.sqrt(2)))

def bounds(loss, ref, plan):
    values = []
    for start in range(0, len(plan), 150):
        ix = plan[start:start + 150]
        values.extend(1 - loss[ix].sum(axis=1) / ref[ix].sum(axis=1))
    return np.quantile(values, [0.025, 0.975])

def main():
    if OUT.exists():
        raise FileExistsError(OUT)
    data = pd.read_csv(prior.INPUT, parse_dates=['date'])
    dates = data.date
    pos = np.arange(len(data))
    logp = np.log(data.price)
    f = pd.read_csv(PREV / 'frozen_index_scores.csv', parse_dates=['date'], float_precision='round_trip')
    scores = {}
    for w, g in f.groupby('window', sort=False):
        assert g.date.reset_index(drop=True).equals(dates)
        scores[w] = g.drop(columns=['window', 'date']).dropna(axis=1, how='all').reset_index(drop=True)
    controls = data[['momentum_7d', 'volatility_30d', 'log_return']].shift(1).to_numpy()
    base = np.isfinite(controls).all(axis=1)
    old = base.copy()
    expanded = base.copy()
    for s in scores.values():
        old &= s.shift(1).notna().all(axis=1).to_numpy() & s.shift(2).notna().all(axis=1).to_numpy()
        ns = s.drop(columns=['PCA'], errors='ignore')
        expanded &= ns.shift(1).notna().all(axis=1).to_numpy() & ns.shift(2).notna().all(axis=1).to_numpy()
    assert np.all(~old | expanded)
    masks = dict(zip(PANELS, [old, expanded]))
    perf = []
    ledger = []
    wide = []
    samples = []
    scalings = []
    regime = []
    coefs = []
    regime_samples = []
    plans = {}
    losses = {}
    contrasts = []
    replication = []
    prior_perf = pd.read_csv(PREV / 'forecast_performance.csv')
    prior_ledger = pd.read_csv(PREV / 'forecast_ledger.csv', parse_dates=['date', 'target_end'])
    rng = np.random.default_rng(20261204)
    for h in H:
        y = (logp.shift(-h) - logp).to_numpy()
        ends = dates + pd.Timedelta(days=h)
        eligible_later = old & dates.ge('2025-01-01').to_numpy() & np.isfinite(y)
        assert np.array_equal(eligible_later, expanded & dates.ge('2025-01-01').to_numpy() & np.isfinite(y))
        oldtrain = old & dates.ge('2022-01-30').to_numpy() & ends.le(CUT).to_numpy() & np.isfinite(y)
        anchor = np.full(eligible_later.sum(), y[oldtrain].mean())
        anchor_loss = (y[eligible_later] - anchor) ** 2
        n = eligible_later.sum()
        block = max(60, h)
        starts = rng.integers(0, n, size=(4999, int(np.ceil(n / block))))
        plan = ((starts[:, :, None] + np.arange(block)) % n).reshape(4999, -1)[:, :n]
        plans[h] = plan
        for panel, common in masks.items():
            train = common & dates.ge('2022-01-30').to_numpy() & ends.le(CUT).to_numpy() & np.isfinite(y)
            later = eligible_later
            mu = controls[train].mean(axis=0)
            sd = controls[train].std(axis=0, ddof=1)
            c = (controls - mu) / sd
            xc = np.column_stack([np.ones(len(data)), c])
            bc, _, _ = prior.ols(xc[train], y[train])
            bp = xc[later] @ bc
            mp = np.full(later.sum(), y[train].mean())
            actual = y[later]
            cp = (actual - bp) ** 2
            ml = (actual - mp) ** 2
            altered = logp.to_numpy().copy()
            altered[dates.gt(CUT)] += 1000
            ya = np.r_[altered[h:] - altered[:-h], np.full(h, np.nan)]
            np.testing.assert_allclose(ya[train], y[train], atol=1e-13)
            samples.append(dict(panel=panel, horizon=h, training_n=int(train.sum()), training_first=dates[train].min(), training_last=dates[train].max(), training_target_last=ends[train].max(), later_n=int(later.sum()), later_first=dates[later].min(), later_last=dates[later].max(), later_target_last=ends[later].max(), nonoverlap_n=len(actual[::h]), added_training_n=int((train & ~oldtrain).sum()), luna_in_training=bool(train[dates.eq('2022-05-12')].item()), controls_sse=cp.sum(), mean_sse=ml.sum(), anchor_sse=anchor_loss.sum()))
            ww = pd.DataFrame(dict(panel=panel, horizon=h, date=dates[later], target_end=ends[later], actual=actual, controls_forecast=bp, mean_forecast=mp, anchor_forecast=anchor))
            for method in METHODS:
                s = scores[90][method]
                level = ((s.shift(1) - 50) / 25).to_numpy()
                for form in FORMS:
                    x, _ = prior.design(form, level, np.zeros(len(data)), c)
                    b, _, _ = prior.ols(x[train], y[train])
                    p = x[later] @ b
                    loss = (actual - p) ** 2
                    model = f'{panel}|{h}|{method}|{form}'
                    losses[panel, h, method, form] = loss
                    lo, hi = bounds(loss, ml, plan)
                    cl, ch = bounds(loss, cp, plan)
                    sse = loss.sum()
                    phase = np.arange(len(actual))[::h]
                    row = dict(model_id=model, panel=panel, horizon=h, method=method, form=form, training_n=int(train.sum()), later_n=len(actual), model_sse=sse, controls_sse=cp.sum(), mean_sse=ml.sum(), anchor_sse=anchor_loss.sum(), rmse=math.sqrt(loss.mean()), mae=np.abs(actual - p).mean(), direction_accuracy=np.mean((actual >= 0) == (p >= 0)), r2_mean=1 - sse / ml.sum(), mean_lower=lo, mean_upper=hi, r2_controls=1 - sse / cp.sum(), controls_lower=cl, controls_upper=ch, r2_anchor=1 - sse / anchor_loss.sum(), nonoverlap_n=len(phase), nonoverlap_r2_mean=1 - loss[phase].sum() / ml[phase].sum(), nonoverlap_r2_controls=1 - loss[phase].sum() / cp[phase].sum())
                    perf.append(row)
                    ledger.append(pd.DataFrame(dict(model_id=model, panel=panel, horizon=h, method=method, form=form, date=dates[later], target_end=ends[later], actual=actual, forecast=p, controls_forecast=bp, mean_forecast=mp, anchor_forecast=anchor)))
                    scalings.append(dict(model_id=model, control_means=json.dumps(mu.tolist()), control_sds=json.dumps(sd.tolist()), coefficients=json.dumps(b.tolist())))
                    if form == 'Level + controls':
                        ww[method] = p
                    if panel == PANELS[0]:
                        r = prior_perf[prior_perf.window.eq(90) & prior_perf.horizon.eq(h) & prior_perf.method.eq(method) & prior_perf.form.eq(form)].iloc[0]
                        ll = prior_ledger[prior_ledger.model_id.eq(r.model_id)]
                        error = float(np.max(np.abs(ll.forecast.to_numpy() - p)))
                        assert error < 1e-12 and abs(r.model_sse - sse) < 1e-11
                        replication.append(dict(horizon=h, method=method, form=form, maximum_forecast_error=error, sse_error=abs(r.model_sse - sse)))
            wide.append(ww)
        for method in METHODS:
            for form in FORMS:
                a = losses[PANELS[0], h, method, form]
                b = losses[PANELS[1], h, method, form]
                lo, hi = bounds(b, a, plan)
                contrasts.append(dict(horizon=h, method=method, form=form, prior_sse=a.sum(), expanded_sse=b.sum(), loss_improvement=1 - b.sum() / a.sum(), ci_lower=lo, ci_upper=hi, later_n=len(a)))
        pre = expanded & dates.ge('2022-01-30').to_numpy() & ends.lt(BREAK).to_numpy() & np.isfinite(y)
        post = expanded & dates.ge(BREAK).to_numpy() & np.isfinite(y)
        use = pre | post
        mu = controls[pre].mean(axis=0)
        sd = controls[pre].std(axis=0, ddof=1)
        c = (controls - mu) / sd
        regime_samples.append(dict(horizon=h, pre_n=int(pre.sum()), pre_first=dates[pre].min(), pre_last=dates[pre].max(), pre_target_last=ends[pre].max(), post_n=int(post.sum()), post_first=dates[post].min(), post_last=dates[post].max(), post_target_last=ends[post].max(), purged_boundary_origins=int((expanded & dates.lt(BREAK).to_numpy() & ends.ge(BREAK).to_numpy() & dates.ge('2022-01-30').to_numpy()).sum()), luna_pre=bool(pre[dates.eq('2022-05-12')].item())))
        for method in METHODS:
            level = ((scores[90][method].shift(1) - 50) / 25).to_numpy()
            for form in FORMS:
                x, names = prior.design(form, level, np.zeros(len(data)), c)
                k = x.shape[1]
                xx = np.column_stack([x[use] * pre[use, None], x[use] * post[use, None]])
                yy = y[use]
                b, u, bread = prior.ols(xx, yy)
                model = f'{h}|{method}|{form}'
                lag_floors = [30, 60, 90] if form == 'Level + controls' else [30]
                for floor in lag_floors:
                    L = max(floor, h)
                    cv = prior.covariance(xx, u, bread, pos[use], L)
                    rr = np.zeros(2 * k)
                    rr[k - 1] = -1
                    rr[-1] = 1
                    d = interval(b, cv, rr)
                    a = interval(b, cv, np.eye(2 * k)[k - 1])
                    z = interval(b, cv, np.eye(2 * k)[-1])
                    regime.append(dict(model_id=model, horizon=h, method=method, form=form, lag_floor=floor, hac_lags=L, pre_n=int(pre.sum()), post_n=int(post.sum()), pre_beta=a[0], pre_se=a[1], pre_lower=a[2], pre_upper=a[3], pre_p=a[4], post_beta=z[0], post_se=z[1], post_lower=z[2], post_upper=z[3], post_p=z[4], difference=d[0], difference_se=d[1], difference_lower=d[2], difference_upper=d[3], difference_p=d[4]))
                    if floor == 30:
                        for j, name in enumerate(names * 2):
                            se = math.sqrt(cv[j, j])
                            coefs.append(dict(model_id=model, horizon=h, method=method, form=form, period='Pre July 2023' if j < k else 'Post July 2023', term=name, estimate=b[j], se=se, ci_lower=b[j] - Z * se, ci_upper=b[j] + Z * se))
        print('Completed horizon', h, 'prior training', oldtrain.sum(), 'expanded training', samples[-1]['training_n'], 'pre/post', pre.sum(), post.sum(), flush=True)
    reg = pd.DataFrame(regime)
    reg['difference_holm'] = np.nan
    reg['pre_holm'] = np.nan
    reg['post_holm'] = np.nan
    for form in FORMS:
        for floor in [30, 60, 90] if form == FORMS[0] else [30]:
            ix = reg.index[reg.form.eq(form) & reg.lag_floor.eq(floor)]
            assert len(ix) == 40
            prior.holm(reg, ix, 'difference_p', 'difference_holm')
    marginal = []
    for i, r in reg[reg.form.eq(FORMS[0]) & reg.lag_floor.eq(30)].iterrows():
        for period in ['pre', 'post']:
            marginal.append(dict(row=i, period=period, p=r[f'{period}_p']))
    marginal = pd.DataFrame(marginal)
    marginal['q'] = np.nan
    prior.holm(marginal, marginal.index, 'p', 'q')
    for r in marginal.itertuples():
        reg.loc[r.row, f'{r.period}_holm'] = r.q
    tables = dict(forecast_results=pd.DataFrame(perf), panel_comparison=pd.DataFrame(contrasts), forecast_samples=pd.DataFrame(samples), regime_results=reg, regime_samples=pd.DataFrame(regime_samples), regime_coefficients=pd.DataFrame(coefs), forecast_ledger=pd.concat(ledger, ignore_index=True), primary_ledger=pd.concat(wide, ignore_index=True), forecast_parameters=pd.DataFrame(scalings), prior_replication=pd.DataFrame(replication))
    OUT.mkdir(parents=True)
    for name, t in tables.items():
        t.to_csv(OUT / f'{name}.csv', index=False)
    payload = {name: records(t) for name, t in tables.items() if name not in ['forecast_ledger', 'forecast_parameters']}
    (OUT / 'workbook_inputs.json').write_text(json.dumps(payload, allow_nan=False))
    assert sha(prior.INPUT) == '0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc'
    report = dict(input_sha256=sha(prior.INPUT), frozen_scores_sha256=sha(PREV / 'frozen_index_scores.csv'), protocol_sha256=sha(WORK / 'PROTOCOL.md'), analysis_sha256=sha(__file__), tables={n: len(t) for n, t in tables.items()}, maximum_prior_forecast_error=max((r['maximum_forecast_error'] for r in replication)), primary_differences_rejected=int((reg.form.eq(FORMS[0]) & reg.lag_floor.eq(30) & reg.difference_holm.lt(0.05)).sum()), secondary_differences_rejected=int((reg.form.eq(FORMS[1]) & reg.difference_holm.lt(0.05)).sum()), unchanged_sources=True)
    (OUT / 'verification.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    print('Expanded forecast R2 vs own mean:')
    print(tables['forecast_results'].query('panel=="Expanded without PCA" and form=="Level + controls"').pivot(index='method', columns='horizon', values='r2_mean').to_string())
    print('Adjusted period differences:')
    print(reg.query('lag_floor==30 and difference_holm<.05')[['horizon', 'method', 'form', 'pre_beta', 'post_beta', 'difference', 'difference_holm']].to_string(index=False))
if __name__ == '__main__':
    main()
