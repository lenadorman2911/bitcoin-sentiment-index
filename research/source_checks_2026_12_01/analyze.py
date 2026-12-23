"""Fixed-weight supply-growth sensitivity. All previous artifacts are read-only."""
import research_paths as _source_inputs
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import numpy as np
import pandas as pd
WORK = Path(__file__).resolve().parent
ROOT = _source_inputs.RUN_ROOT
OUT = ROOT / 'outputs/source_checks_2026_12_01'
sp = importlib.util.spec_from_file_location('base', WORK.parent / 'weight_stability_2026_11_30/analyze.py')
base = importlib.util.module_from_spec(sp)
sp.loader.exec_module(base)
WINDOWS = [7, 30, 60, 90]
END = pd.Timestamp('2026-08-26')
CUT = pd.Timestamp('2024-12-31')

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def serial(df):

    def value(v):
        if pd.isna(v):
            return None
        if isinstance(v, pd.Timestamp):
            return v.isoformat()
        return v.item() if isinstance(v, np.generic) else v
    return [{k: value(v) for k, v in r.items()} for r in df.to_dict('records')]

def scale(v, r):
    return np.where(np.isfinite(v), 100 * np.searchsorted(r, v, side='right') / len(r), np.nan)

def source_frame(records, columns):
    rows = []
    for record in records:
        stamp = pd.to_datetime(int(record['date']), unit='s', utc=True)
        assert stamp == stamp.normalize(), str(stamp)
        rows.append({'date': stamp.tz_localize(None), **{name: record.get(field, {}).get('peggedUSD', np.nan) for name, field in columns.items()}})
    frame = pd.DataFrame(rows).sort_values('date')
    assert frame.date.is_unique
    return frame

def main():
    assert sha(base.INPUT) == '0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc'
    source_manifest = json.loads((OUT / 'request_manifest.json').read_text())
    for r in source_manifest:
        assert sha(OUT / 'raw' / r['file']) == r['sha256']
    raw = json.loads((OUT / 'raw/llama_total.json').read_text())
    total = source_frame(raw, {'nominal_usd_peg_supply': 'totalCirculating', 'usd_peg_market_value': 'totalCirculatingUSD'})
    usdt_obj = json.loads((OUT / 'raw/llama_usdt.json').read_text())
    usdc_obj = json.loads((OUT / 'raw/llama_usdc.json').read_text())
    assert (usdt_obj['symbol'], usdt_obj['pegType']) == ('USDT', 'peggedUSD')
    assert (usdc_obj['symbol'], usdc_obj['pegType']) == ('USDC', 'peggedUSD')
    usdt = source_frame(usdt_obj['tokens'], {'usdt_nominal_supply': 'circulating'})
    usdc = source_frame(usdc_obj['tokens'], {'usdc_nominal_supply': 'circulating'})
    data = pd.read_csv(base.INPUT, parse_dates=['date'])
    dates = data.date
    supply = pd.DataFrame({'date': dates}).merge(total, on='date', how='left').merge(usdt, on='date', how='left').merge(usdc, on='date', how='left')
    supply['retained_usdt_share'] = data.usdt_dominance
    supply['reconstructed_legacy_share'] = supply.usdt_nominal_supply / supply.usd_peg_market_value.where(supply.usd_peg_market_value.gt(0))
    supply['nominal_usdt_share'] = supply.usdt_nominal_supply / supply.nominal_usd_peg_supply.where(supply.nominal_usd_peg_supply.gt(0))
    supply['share_vintage_difference'] = supply.reconstructed_legacy_share - supply.retained_usdt_share
    supply['nominal_to_usd_gap'] = supply.nominal_usd_peg_supply / supply.usd_peg_market_value.where(supply.usd_peg_market_value.gt(0)) - 1
    n = supply.nominal_usd_peg_supply
    ratio = n.where(n.gt(0)) / n.shift(7).where(n.shift(7).gt(0))
    growth = ratio.map(lambda t: math.log(t) if pd.notna(t) and t > 0 else np.nan)
    supply['supply_growth_log_7d'] = growth
    assert dates.equals(pd.Series(pd.date_range('2017-08-17', END), name='date'))
    assert len(supply) == 3297
    cc = [c for g in base.GROUPS.values() for c in g]
    mapping = dates.between('2022-01-30', CUT).to_numpy()
    for w in WINDOWS:
        mapping &= np.isfinite(data[[f'{c}_rz_{w}' for c in cc]]).all(axis=1).to_numpy()
    assert mapping.sum() == 705
    weights = pd.read_csv(ROOT / 'outputs/directional_index_2026_12_01/baseline_weights.csv')
    frozen = pd.read_csv(ROOT / 'outputs/forward_returns_2026_12_01/frozen_index_scores.csv', parse_dates=['date'])
    metrics = []
    events = []
    paths = []
    refs = []
    replication = []
    coverage = []
    components = []
    for w in WINDOWS:
        mu = growth.rolling(w).apply(np.mean, raw=True)
        sd = growth.rolling(w).apply(lambda a: 0.0 if np.max(a) == np.min(a) else np.std(a, ddof=1), raw=True)
        z = ((growth - mu) / sd.where(sd.gt(0))).replace([np.inf, -np.inf], np.nan)
        components.append(pd.DataFrame({'window': w, 'date': dates, 'supply_growth_log_7d': growth, 'growth_mean': mu, 'growth_sd': sd, 'growth_z': z}))
        assert z[mapping].notna().all()
        for scope, start in [('Formal retrospective', '2022-01-30'), ('Training CDF', '2022-01-30'), ('Later evaluation', '2025-01-01')]:
            use = mapping if scope == 'Training CDF' else dates.ge(start).to_numpy()
            coverage.append(dict(window=w, scope=scope, requested_n=int(use.sum()), available_n=int((use & z.notna()).sum())))
        for kind in ['Full', 'Reduced']:
            families = {k: g for k, g in base.GROUPS.items() if kind == 'Full' or k != 'Derivatives'}
            cols = [c for g in families.values() for c in g]
            x = data[[f'{c}_rz_{w}' for c in cols]].copy().replace([np.inf, -np.inf], np.nan)
            x.columns = cols
            wt = weights[weights.window.eq(w) & weights.component_set.eq(kind) & weights.calibration.eq('Training')].set_index('component').weight
            a, coeff = base.aggregate(x, families, wt)
            for suffix, key in [('EW', 'EW equal families'), ('CW', 'CW global')]:
                parent = kind + ' ' + suffix
                old = a[key].to_numpy()
                co = coeff[key][:, cols.index('usdt_dominance')]
                delta = co * (z.to_numpy() + x.usdt_dominance.to_numpy())
                new = old + delta
                baseline_ref = np.sort(old[mapping])
                own_ref = np.sort(new[mapping])
                assert np.isfinite(own_ref).all()
                bs = scale(old, baseline_ref)
                ps = scale(new, baseline_ref)
                ns = scale(new, own_ref)
                archived = frozen[frozen.window.eq(w)].set_index('date')[parent].reindex(dates).to_numpy()
                np.testing.assert_allclose(bs, archived, atol=1e-12, equal_nan=True)
                replication.append(dict(window=w, method=parent, max_score_error=float(np.nanmax(abs(bs - archived)))))
                paths.append(pd.DataFrame(dict(window=w, method=parent, date=dates, baseline_raw=old, supply_raw=new, effective_weight=co, old_usdt_z=x.usdt_dominance, new_growth_z=z, raw_change=delta, baseline_score=bs, parent_reference_score=ps, own_reference_score=ns, cfgi=data.cfgi, simple_return=data['return'])))
                refs.extend((dict(window=w, method=parent, order=i + 1, baseline_reference=v, supply_reference=own_ref[i]) for i, v in enumerate(baseline_ref)))
                for event, date in [('LUNA', '2022-05-11'), ('FTX', '2022-11-08')]:
                    i = int(np.flatnonzero(dates.eq(date))[0])
                    events.append(dict(window=w, method=parent, event=event, date=date, baseline_score=bs[i], parent_reference_score=ps[i], own_reference_score=ns[i], raw_change=delta[i], growth_log_7d=growth[i], old_usdt_z=x.usdt_dominance[i], growth_z=z[i], effective_weight=co[i]))
                for scope, start in [('Formal retrospective', '2022-01-30'), ('Later evaluation', '2025-01-01')]:
                    mask = dates.ge(start).to_numpy() & np.isfinite(bs) & np.isfinite(ps) & np.isfinite(ns) & np.isfinite(data.cfgi)
                    loss = mask & data['return'].le(-0.05).to_numpy()
                    gain = mask & data['return'].ge(0.05).to_numpy()
                    for variant, score in [('Baseline', bs), ('Parent reference', ps), ('Own reference', ns)]:
                        metrics.append(dict(window=w, method=parent, scope=scope, variant=variant, n=int(mask.sum()), reference_correlation=base.correlation(score[mask], data.cfgi[mask]), loss_days=int(loss.sum()), high_on_loss=int((loss & (score >= 75)).sum()), gain_days=int(gain.sum()), low_on_gain=int((gain & (score <= 25)).sum())))
    coverage_source = []
    for name, frame, col in [('Total nominal USD-pegged supply', total, 'nominal_usd_peg_supply'), ('Total USD-pegged market value', total, 'usd_peg_market_value'), ('USDT nominal supply', usdt, 'usdt_nominal_supply'), ('USDC nominal supply', usdc, 'usdc_nominal_supply')]:
        valid = frame[col].notna()
        used = frame.date.le(END) & valid
        coverage_source.append(dict(series=name, returned_rows=len(frame), returned_first=frame.date.min(), returned_last=frame.date.max(), retained_source_rows=int(used.sum()), first_retained=frame.loc[used, 'date'].min(), last_retained=frame.loc[used, 'date'].max(), within_study_n=int(supply[col].notna().sum()), nonpositive=int((frame.loc[used, col] <= 0).sum()), gaps=int((frame.loc[used, 'date'].max() - frame.loc[used, 'date'].min()).days + 1 - used.sum())))
    vintage = []
    for scope, start in [('Formal retrospective', '2022-01-30'), ('Later evaluation', '2025-01-01')]:
        u = dates.ge(start) & supply.reconstructed_legacy_share.notna() & supply.retained_usdt_share.notna()
        dif = supply.loc[u, 'share_vintage_difference']
        vintage.append(dict(scope=scope, n=int(u.sum()), different_over_1e_6=int(dif.abs().gt(1e-06).sum()), mean_difference=float(dif.mean()), max_absolute_difference=float(dif.abs().max()), correlation=base.correlation(supply.loc[u, 'reconstructed_legacy_share'], supply.loc[u, 'retained_usdt_share'])))
    catalog = json.loads((OUT / 'raw/coinmetrics_catalog.json').read_text())
    cat = []
    for asset in catalog['data']:
        for metric in asset['metrics']:
            if any((k in metric['metric'] for k in ['Flow', 'CapMrkt', 'Sply'])):
                for f in metric['frequencies']:
                    if f['frequency'] == '1d':
                        cat.append(dict(asset=asset['asset'], metric=metric['metric'], first=f['min_time'], last=f['max_time'], community=f['community']))
    rp = _source_inputs.RETAINED_USDT
    retained_raw = pd.read_csv(rp, parse_dates=['date'])
    assert retained_raw.date.is_unique
    joined = data[['date', 'usdt_dominance']].merge(retained_raw, on='date', suffixes=('_combined', '_raw')).dropna()
    retained_check = pd.DataFrame([dict(source=rp.name, sha256=sha(rp), n=len(joined), different_over_1e_12=int((joined.usdt_dominance_combined - joined.usdt_dominance_raw).abs().gt(1e-12).sum()), max_absolute_difference=float((joined.usdt_dominance_combined - joined.usdt_dominance_raw).abs().max()))])
    tables = dict(supply_daily=supply, source_coverage=pd.DataFrame(coverage_source), vintage_comparison=pd.DataFrame(vintage), component_coverage=pd.DataFrame(coverage), component_daily=pd.concat(components, ignore_index=True), metrics=pd.DataFrame(metrics), events=pd.DataFrame(events), index_paths=pd.concat(paths, ignore_index=True), references=pd.DataFrame(refs), baseline_replication=pd.DataFrame(replication), community_catalog=pd.DataFrame(cat), retained_share_check=retained_check)
    for name, frame in tables.items():
        frame.to_csv(OUT / f'{name}.csv', index=False)
    payload = {k: serial(v) for k, v in tables.items() if k not in ['component_daily', 'index_paths', 'references']}
    payload['paths_w90'] = serial(tables['index_paths'].loc[lambda f: f.window.eq(90) & f.date.ge('2022-01-30')])
    payload['references_w90'] = serial(tables['references'].loc[lambda f: f.window.eq(90)])
    payload['requests'] = source_manifest
    (OUT / 'workbook_inputs.json').write_text(json.dumps(payload, allow_nan=False))
    report = dict(input_sha256=sha(base.INPUT), protocol_sha256=sha(WORK / 'PROTOCOL.md'), analysis_sha256=sha(__file__), training_reference_n=int(mapping.sum()), tables={k: len(v) for k, v in tables.items()}, max_parent_error=float(tables['baseline_replication'].max_score_error.max()), source_files_unchanged=sha(base.INPUT) == '0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc')
    (OUT / 'verification.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    print(tables['events'].query('window==90').to_string(index=False))
    print(tables['vintage_comparison'].to_string(index=False))
if __name__ == '__main__':
    main()
