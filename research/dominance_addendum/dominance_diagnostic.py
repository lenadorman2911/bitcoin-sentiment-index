"""Separate frozen-weight diagnostic; does not mutate the tested package."""
import hashlib
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys
import numpy as np
import pandas as pd

WORK=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--package',type=Path,default=WORK/'package',help='Eleven-stage research code directory')
parser.add_argument('--research-config',type=Path,default=WORK/'runs/full/research_config.json',help='Config written by the completed eleven-stage run')
parser.add_argument('--sources',type=Path,default=WORK,help='Root containing the four collected source-response paths')
parser.add_argument('--out',type=Path,default=WORK/'dominance_results')
args=parser.parse_args()
OUT=args.out.resolve();PACKAGE=args.package.resolve();SOURCES=args.sources.resolve()
os.environ['BITCOIN_RESEARCH_CONFIG']=str(args.research_config.resolve())
sys.path.insert(0,str(PACKAGE))
import research_paths as paths
spec=importlib.util.spec_from_file_location('frozen_base',PACKAGE/'research/weight_stability_2026_11_30/analyze.py')
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def main():
    if OUT.exists():raise FileExistsError(OUT)
    a=SOURCES/'source_resources_v12/coincodex_btc_historical_daily.response'
    b=SOURCES/'source_resources_v7/coincodex_total_daily.response'
    btc=pd.DataFrame(read(a)['data'])[['time_start','time_end','market_cap_usd','price_avg_usd']]
    btc['date']=pd.to_datetime(btc.time_start)
    assert (pd.to_datetime(btc.time_end)-btc.date).eq(pd.Timedelta(days=1)).all()
    btc=btc.set_index('date')
    total=pd.DataFrame(read(b)['SUM_ALL_COINS']['daily'],columns=['timestamp_ms','total_cap_usd'])
    total['date']=pd.to_datetime(total.timestamp_ms,unit='ms');total=total.set_index('date')
    expected=pd.date_range('2021-11-01','2026-08-26')
    assert btc.index.is_unique and total.index.is_unique
    assert btc.index.equals(expected) and total.index.equals(expected)
    daily=btc[['market_cap_usd','price_avg_usd']].join(total[['total_cap_usd']])
    assert (daily.market_cap_usd.gt(0)&daily.total_cap_usd.gt(daily.market_cap_usd)).all()
    independent=[]
    for name,symbol,col in [('btc','BTC','market_cap_usd'),('total','SUM_ALL_COINS','total_cap_usd')]:
        source=SOURCES/f'source_resources_v8/coincodex_{name}_cap_history.response'
        arr=read(source)[symbol]
        assert len(arr)==600
        keys=pd.to_datetime([x[0] for x in arr],unit='s')
        assert keys.is_unique and (keys==keys.normalize()).all()
        np.testing.assert_allclose(daily.loc[keys,col],[x[3] for x in arr],rtol=1e-12,atol=0)
        if name=='btc':np.testing.assert_allclose(daily.loc[keys,'price_avg_usd'],[x[1] for x in arr],rtol=1e-12,atol=0)
        independent.append(dict(source=source.name,observations=600,sha256=sha(source)))
    daily['btc_cap_dominance']=100*daily.market_cap_usd/daily.total_cap_usd
    data=pd.read_csv(paths.INPUT,parse_dates=['date']);dates=data.date
    cap=dates.map(daily.btc_cap_dominance)
    full=[c for g in base.GROUPS.values() for c in g]
    weights=pd.read_csv(paths.RUN_ROOT/'outputs/directional_index_2026_12_01/baseline_weights.csv')
    reference_scores=pd.read_csv(paths.RUN_ROOT/'outputs/directional_index_2026_12_01/daily_scores.csv',parse_dates=['date'])
    spot=pd.read_csv(paths.SPOT)
    share=spot.taker_buy_usdt/spot.volume_usdt
    mapping=dates.between('2022-01-30','2024-12-31')
    for w in [7,30,60,90]:
        mapping &= data[[f'{c}_rz_{w}' for c in full]].notna().all(axis=1)
        mapping &= ((share-share.rolling(w).mean())/share.rolling(w).std(ddof=1)).notna()
    assert mapping.sum()==705
    events=[];metrics=[];private=[];replications=[];zs=[]
    def rank(v,ref):
        q=np.asarray(v,float);return np.where(np.isfinite(q),100*np.searchsorted(np.sort(ref),q,side='right')/len(ref),np.nan)
    for w in [7,30,60,90]:
        z=(cap-cap.rolling(w).mean())/cap.rolling(w).std(ddof=1).replace(0,np.nan)
        zs.append(pd.DataFrame(dict(date=dates,window=w,dominance=cap,z_score=z)))
        for kind in ['Full','Reduced']:
            families={k:g for k,g in base.GROUPS.items() if kind=='Full' or k!='Derivatives'}
            cols=[c for g in families.values() for c in g]
            x=pd.DataFrame({c:data[f'{c}_rz_{w}'] for c in cols}).replace([np.inf,-np.inf],np.nan)
            wt=weights[weights.window.eq(w)&weights.component_set.eq(kind)&weights.calibration.eq('Training')].set_index('component').weight
            original,coeff=base.aggregate(x,families,wt)
            for suffix,key in [('EW','EW equal families'),('CW','CW global')]:
                method=f'{kind} {suffix}'
                raw=original[key].to_numpy()
                effective=coeff[key][:,cols.index('btc_dominance_proxy')]
                delta=-effective*(z-x.btc_dominance_proxy).to_numpy()
                candidate=raw+delta
                candidate[~np.isfinite(z)|~np.isfinite(x.btc_dominance_proxy)]=np.nan
                assert np.isfinite(candidate[mapping]).all()
                base_ref=raw[mapping];new_ref=candidate[mapping]
                bs=rank(raw,base_ref);common=rank(candidate,base_ref);own=rank(candidate,new_ref)
                old=reference_scores[reference_scores.scope.eq('Later evaluation')&reference_scores.window.eq(w)].set_index('date')
                ix=dates.isin(old.index)
                np.testing.assert_allclose(bs[ix],old.loc[dates[ix],method],atol=1e-10,rtol=1e-12)
                np.testing.assert_allclose(raw[ix],old.loc[dates[ix],method+' raw'],atol=1e-12,rtol=1e-12)
                replications.append(dict(window=w,method=method,observations=int(ix.sum()),maximum_score_error=float(np.max(abs(bs[ix]-old.loc[dates[ix],method].to_numpy())))))
                private.append(pd.DataFrame(dict(date=dates,window=w,method=method,baseline_raw=raw,candidate_raw=candidate,effective_weight=effective,old_z=x.btc_dominance_proxy,new_z=z,baseline_score=bs,shared_reference_score=common,own_reference_score=own)))
                for event,date in [('LUNA','2022-05-11'),('FTX','2022-11-08')]:
                    i=np.flatnonzero(dates.eq(date))[0]
                    events.append(dict(window=w,method=method,event=event,date=date,baseline_raw=raw[i],candidate_raw=candidate[i],raw_change=candidate[i]-raw[i],effective_weight=effective[i],old_z=x.btc_dominance_proxy.iloc[i],new_z=z.iloc[i],baseline_score=bs[i],shared_reference_score=common[i],own_reference_score=own[i]))
                for scope,start in [('Retrospective illustration','2022-01-30'),('Later evaluation','2025-01-01')]:
                    use=dates.between(start,'2026-08-26').to_numpy()&np.isfinite(raw)&np.isfinite(candidate)&np.isfinite(data.cfgi)
                    for variant,score in [('Baseline',bs),('Shared baseline CDF',common),('Own candidate CDF',own)]:
                        loss=use&data['return'].le(-.05).to_numpy();gain=use&data['return'].ge(.05).to_numpy()
                        metrics.append(dict(window=w,method=method,scope=scope,variant=variant,n=int(use.sum()),first=str(dates[use].min().date()),last=str(dates[use].max().date()),cfgi_correlation=base.correlation(score[use],data.cfgi[use]),loss_days=int(loss.sum()),high_on_loss=int((loss&(score>=75)).sum()),gain_days=int(gain.sum()),low_on_gain=int((gain&(score<=25)).sum())))
    OUT.mkdir()
    daily.to_csv(OUT/'source_daily_private.csv',index_label='date')
    pd.concat(private,ignore_index=True).to_csv(OUT/'daily_indices_private.csv',index=False)
    pd.concat(zs,ignore_index=True).to_csv(OUT/'rolling_components_private.csv',index=False)
    pd.DataFrame(events).to_csv(OUT/'event_results.csv',index=False)
    pd.DataFrame(metrics).to_csv(OUT/'comparison_metrics.csv',index=False)
    pd.DataFrame(replications).to_csv(OUT/'baseline_replication.csv',index=False)
    report=dict(daily_source_rows=len(daily),first=str(expected.min().date()),last=str(expected.max().date()),missing_dates=0,capitalization_checks=independent,mapping_dates=705,baseline_replications=len(replications),source_sha256={**{str(p.relative_to(SOURCES)):sha(p) for p in [a,b]},**{p.name:sha(p) for p in [WORK/'DOMINANCE_PROTOCOL.txt',Path(__file__)]}},interpretation='Exploratory fixed-weight substitution using newly retrieved provider-defined daily market capitalization. Not an untouched test or real-time-vintage source. No liquidation or stablecoin flow substitution.',summary_tables={'events':len(events),'metrics':len(metrics)})
    (OUT/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
    print(pd.DataFrame(events).query('window==90')[['method','event','baseline_score','shared_reference_score','own_reference_score']].to_string(index=False))
if __name__=='__main__':main()
