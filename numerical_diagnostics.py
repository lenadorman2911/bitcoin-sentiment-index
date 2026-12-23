"""Run numerical diagnostics only; provider identities require separate inputs."""
import json
import pandas as pd


def run(ns):
    out=ns['OUT']; sha=ns['sha']; old=ns['old']; prev=ns['PREV']
    if out.exists(): raise FileExistsError(out)
    data=pd.read_csv(old.INPUT,parse_dates=['date'],float_precision='round_trip')
    assert sha(old.INPUT)=='0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc'
    f=pd.read_csv(prev/'frozen_index_scores.csv',parse_dates=['date'],float_precision='round_trip')
    scores={w:g.drop(columns=['date','window']).dropna(axis=1,how='all').reset_index(drop=True) for w,g in f.groupby('window')}
    tables=ns['persistence'](data,scores)
    dd,error=ns['downside'](data,scores);tables.update(dd)
    out.mkdir(parents=True,exist_ok=False)
    for name,table in tables.items():table.to_csv(out/f'{name}.csv',index=False)
    report=dict(input_sha256=sha(old.INPUT),frozen_scores_sha256=sha(prev/'frozen_index_scores.csv'),
                protocol_sha256=sha(ns['WORK']/'PROTOCOL.md'),analysis_sha256=sha(ns['__file__']),
                tables={n:len(t) for n,t in tables.items()},ordinary_volatility_reconstruction_error=error,
                window_holm_rejections=int(tables['window_contrasts'].holm_p.lt(.05).sum()),
                excluded=['Provider identity/vintage comparisons are provided by the optional separate provider_checks stage, not by this numerical stage.'],
                source_files_unchanged=sha(old.INPUT)=='0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc')
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2),flush=True)
