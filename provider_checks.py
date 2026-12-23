"""Offline comparisons of explicitly supplied frozen provider histories."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd

PACKAGE=Path(__file__).resolve().parent
END=pd.Timestamp('2026-08-26')
INPUT_SHA='0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc'
NS={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
    'r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def excel_date(serial,date1904=False):
    serial=float(serial)
    if not np.isfinite(serial) or serial<0:raise ValueError('Invalid Excel serial date')
    if not date1904 and int(serial)==60:raise ValueError('Excel fictitious 1900-02-29 is unsupported')
    offset=serial+(1 if not date1904 and 0<serial<60 else 0)
    return pd.Timestamp('1904-01-01' if date1904 else '1899-12-30')+pd.Timedelta(days=offset)


def read_short_xlsx(path,date_column,value_column):
    """Read typed cells of the first worksheet; reject formulas, never recalculate.

    This is a narrow data-only reader for the retained two-column input, not a
    general Excel engine. It supports shared/inline strings and both date epochs.
    """
    with ZipFile(path) as z:
        book=ET.fromstring(z.read('xl/workbook.xml'))
        props=book.find('s:workbookPr',NS)
        date1904=props is not None and props.attrib.get('date1904','0').lower() in ['1','true']
        shared=[]
        if 'xl/sharedStrings.xml' in z.namelist():
            shared=[''.join(n.text or '' for n in item.iter('{'+NS['s']+'}t')) for item in ET.fromstring(z.read('xl/sharedStrings.xml'))]
        sheet=book.find('s:sheets/s:sheet',NS)
        if sheet is None:raise ValueError('No worksheet')
        relid=sheet.attrib['{'+NS['r']+'}id']
        rels=ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
        rel=next(r for r in rels if r.attrib.get('Id')==relid)
        if rel.attrib.get('TargetMode')=='External':raise ValueError('External worksheet unsupported')
        target=rel.attrib['Target'];member=target.lstrip('/') if target.startswith('/') else str(PurePosixPath('xl')/target)
        if '..' in PurePosixPath(member).parts:raise ValueError('Unsafe worksheet path')
        raw=[]
        for row in ET.fromstring(z.read(member)).findall('s:sheetData/s:row',NS):
            values={}
            for cell in row.findall('s:c',NS):
                if cell.find('s:f',NS) is not None:raise ValueError('Formula found in frozen provider input')
                col=''.join(c for c in cell.attrib['r'] if c.isalpha());typ=cell.attrib.get('t','n')
                v=cell.find('s:v',NS)
                if typ=='inlineStr':value=''.join(n.text or '' for n in cell.iter('{'+NS['s']+'}t'))
                elif v is None:value=None
                elif typ=='s':value=shared[int(v.text)]
                elif typ in ['str','d']:value=v.text
                elif typ=='n':value=float(v.text)
                else:raise ValueError('Unsupported provider cell type: '+typ)
                values[col]=value
            raw.append(values)
        if not raw:raise ValueError('Empty provider workbook')
        header=raw.pop(0);columns={str(v):k for k,v in header.items()}
        if len(columns)!=len(header) or date_column not in columns or value_column not in columns:raise ValueError('Wrong or duplicate workbook headers')
        result=[]
        for row in raw:
            date=row.get(columns[date_column]);value=row.get(columns[value_column])
            if date is None and value is None:continue
            date=excel_date(date,date1904) if isinstance(date,(int,float)) else pd.to_datetime(date,errors='raise')
            result.append({date_column:date,value_column:value})
        return pd.DataFrame(result)


def preflight(manifest_path,input_path):
    if sha(input_path)!=INPUT_SHA:raise ValueError('Wrong frozen prepared-input SHA-256')
    expected=json.loads((PACKAGE/'research/provider_inputs_expected.json').read_text())
    supplied=json.loads(Path(manifest_path).read_text())['files']
    if set(supplied)!={r['id'] for r in expected['files']}:raise ValueError('Missing, extra, or renamed provider input')
    paths={}
    for row in expected['files']:
        path=Path(supplied[row['id']]).expanduser()
        if not path.is_absolute():path=Path(manifest_path).resolve().parent/path
        path=path.resolve()
        if not path.is_file():raise FileNotFoundError(row['id']+': '+str(path))
        if sha(path)!=row['sha256']:raise ValueError('Wrong provider input SHA-256: '+row['id'])
        paths[row['id']]=path
    provider_paths=[paths[r['id']] for r in expected['files'] if r['kind']=='provider']
    if len(set(provider_paths))!=len(provider_paths):raise ValueError('Each provider must have a distinct source file')
    return expected,paths


def read_frame(path,row):
    return read_short_xlsx(path,row['date_column'],row['value_column']) if row['date_format']=='Excel' else pd.read_csv(path,float_precision='round_trip')


def retained(frame,row):
    fmt=row['date_format'];dc=row['date_column'];vc=row['value_column']
    dates=pd.to_datetime(frame[dc],format='ISO8601' if fmt=='ISO' else fmt if fmt!='Excel' else None,errors='raise').dt.normalize()
    if dates.isna().any():raise ValueError('Missing provider date')
    value=pd.to_numeric(frame[vc],errors='raise')
    keep=np.isfinite(value)&dates.le(END)
    if row.get('approximate'):
        if 'Num_Image_Estimates' not in frame:raise ValueError('Missing chart-extraction observation count')
        keep &= pd.to_numeric(frame.Num_Image_Estimates,errors='raise').gt(0)
    selected=pd.DataFrame({'date':dates[keep],'value':value[keep]})
    if selected.empty:raise ValueError('No retained observations: '+row['id'])
    if selected.groupby('date').value.nunique().gt(1).any():raise ValueError('Conflicting values on duplicate provider dates')
    duplicate_count=int(selected.date.duplicated().sum())
    return selected.drop_duplicates('date').sort_values('date'),int((~keep).sum()),duplicate_count


def corr(x,y):
    x=np.asarray(x,float);y=np.asarray(y,float);ok=np.isfinite(x)&np.isfinite(y);x=x[ok];y=y[ok]
    return float(np.corrcoef(x,y)[0,1]) if len(x)>1 and np.std(x)>1e-14 and np.std(y)>1e-14 else np.nan


def pair_record(a,b,x,y,first=None,last=None):
    x=np.asarray(x,float);y=np.asarray(y,float);n=len(x)
    if n>1 and np.std(x)>1e-14 and np.std(y)>1e-14:
        X=np.column_stack([np.ones(n),x]);intercept,slope=np.linalg.lstsq(X,y,rcond=None)[0]
        e=y-X@np.array([intercept,slope]);max_res=float(np.max(abs(e)));rmse=float(np.sqrt(np.mean(e*e)))
    else:intercept=slope=max_res=rmse=np.nan
    exact=int(np.sum(x==y));approximate='CoinGlass chart' in [a,b]
    classification=('No overlap' if n==0 else 'Insufficient observations' if n<2 else 'Approximate chart comparison' if approximate else 'Exact retained values' if exact==n else 'Affine retained values' if np.isfinite(max_res) and max_res<=1e-9 else 'Not identical')
    return dict(provider_a=a,provider_b=b,n=n,first=first,last=last,pearson=corr(x,y),exact_matches=exact,match_share=exact/n if n else np.nan,
                maximum_absolute_difference=float(np.max(abs(y-x))) if n else np.nan,mean_absolute_difference=float(np.mean(abs(y-x))) if n else np.nan,
                mean_signed_difference=float(np.mean(y-x)) if n else np.nan,intercept=intercept,slope=slope,maximum_affine_residual=max_res,affine_rmse=rmse,
                classification=classification,short_overlap=n<30,approximate=approximate)


def snapshot_pair(name,earlier,later,path):
    pair=pd.concat([earlier.rename('earlier'),later.rename('later')],axis=1).dropna()
    return dict(provider=name,earlier_sha256=sha(path),shared_dates=len(pair),different_values=int(pair.earlier.ne(pair.later).sum()),max_difference=float((pair.earlier-pair.later).abs().max()))


def calculate(expected,paths,input_path):
    manifest=[];series={};aligned=[];pairs=[];lags=[];snapshots=[]
    for row in expected['files']:
        if row['kind']!='provider':continue
        name=row['id'];path=paths[name];frame=read_frame(path,row);selected,excluded,duplicates=retained(frame,row)
        s=selected.set_index('date').value.rename(name);series[name]=s
        manifest.append(dict(provider=name,input_basename=path.name,source_path=str(path),sha256=sha(path),input_rows=len(frame),retained_rows=len(s),excluded_rows=excluded,duplicate_identical=duplicates,first=s.index.min(),last=s.index.max(),missing_calendar_dates=int((s.index.max()-s.index.min()).days+1-len(s)),collection=row['collection_method'],source_url=row['source_url'],approximate=row['approximate'],non_crypto=row['non_crypto']))
        aligned.append(selected.assign(provider=name)[['provider','date','value']])
    for a,b in itertools.combinations(series,2):
        frame=pd.concat([series[a],series[b]],axis=1).dropna()
        pairs.append(pair_record(a,b,frame[a],frame[b],frame.index.min() if len(frame) else None,frame.index.max() if len(frame) else None))
    ref=series['Alternative.me']
    for name,s in series.items():
        if name=='Alternative.me':continue
        for lag in [-1,0,1]:
            shifted=s.copy();shifted.index-=pd.Timedelta(days=lag)
            paired=pd.concat([ref,shifted],axis=1).dropna()
            lags.append(dict(provider=name,provider_day_offset=lag,n=len(paired),pearson=corr(paired.iloc[:,0],paired.iloc[:,1]),exact_matches=int((paired.iloc[:,0]==paired.iloc[:,1]).sum())))
    earlier={}
    for row in expected['files']:
        if row['kind']!='earlier_snapshot':continue
        frame=read_frame(paths[row['id']],row);dc=row['date_column'];vc=row['value_column']
        # Preserve archived snapshot-vintage checks over all shared dates. The
        # later study-end filter is applied separately to the CoinStats/CMC views.
        s=pd.Series(pd.to_numeric(frame[vc],errors='raise').to_numpy(),index=pd.to_datetime(frame[dc],format='ISO8601'))
        if s.index.has_duplicates or not np.isfinite(s).all():raise ValueError('Invalid earlier snapshot')
        earlier[row['provider']]=s
        snapshots.append(snapshot_pair(row['provider'],s,series[row['provider']],paths[row['id']]))
    # CoinStats snapshot-versus-merged check uses the original full merged record,
    # not its end-truncated comparison series, as in the retained diagnostic.
    coinstats_row=next(r for r in expected['files'] if r['id']=='CoinStats')
    frame=read_frame(paths['CoinStats'],coinstats_row)
    merged=frame.assign(date=pd.to_datetime(frame.date)).set_index('date').value
    position=next(i for i,row in enumerate(snapshots) if row['provider']=='CoinStats')
    snapshots[position]=snapshot_pair('CoinStats',earlier['CoinStats'],merged,paths['CoinStats earlier snapshot'])
    cmc_frame=read_frame(paths['CoinMarketCap'],next(r for r in expected['files'] if r['id']=='CoinMarketCap'))
    cmc=cmc_frame.assign(date=pd.to_datetime(cmc_frame.date)).set_index('date').cmc_fgi
    snap=earlier['CoinStats'];vintages=[]
    for label,s in [('Original 365-day snapshot',snap),('Merged on original snapshot dates',merged.reindex(snap.index)),('Additional merged dates',merged[~merged.index.isin(snap.index)])]:
        frame=pd.concat([s.rename('CoinStats'),cmc.rename('CMC')],axis=1).dropna();frame=frame[frame.index<=END];d=frame.CoinStats-frame.CMC
        vintages.append(dict(period=label,n=len(frame),first=frame.index.min(),last=frame.index.max(),exact_matches=int(d.eq(0).sum()),pearson=corr(frame.CoinStats,frame.CMC),maximum_difference=d.abs().max(),mean_absolute_difference=d.abs().mean(),snapshot_sha256=sha(paths['CoinStats earlier snapshot'])))
    combined=pd.read_csv(input_path,parse_dates=['date']).set_index('date');checks=[]
    for name,field in [('Alternative.me','cfgi'),('CoinMarketCap','cmc_fgi')]:
        row=next(r for r in expected['files'] if r['id']==name)
        frame=read_frame(paths[name],row);other=frame.assign(date=pd.to_datetime(frame.date)).set_index('date')[field]
        pair=pd.concat([combined[field].rename('combined'),other.rename('raw')],axis=1).dropna();pair=pair[pair.index<=END];d=pair.combined-pair.raw
        checks.append(dict(provider=name,n=len(pair),different_values=int(d.ne(0).sum()),maximum_difference=d.abs().max(),first=pair.index.min(),last=pair.index.max()))
    return dict(provider_manifest=pd.DataFrame(manifest),identity_pairs=pd.DataFrame(pairs),identity_alignments=pd.DataFrame(lags),provider_values=pd.concat(aligned,ignore_index=True),snapshot_checks=pd.DataFrame(snapshots),coinstats_vintages=pd.DataFrame(vintages),retained_reference_checks=pd.DataFrame(checks))


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,required=True);p.add_argument('--input',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args(argv)
    if args.out.exists():raise FileExistsError('Refusing existing provider output')
    expected,paths=preflight(args.manifest,args.input)
    before={key:sha(path) for key,path in paths.items()};manifest_sha=sha(args.manifest)
    tables=calculate(expected,paths,args.input)
    assert len(tables['identity_pairs'])==78 and len(tables['identity_alignments'])==36
    assert before=={key:sha(path) for key,path in paths.items()} and sha(args.input)==INPUT_SHA and sha(args.manifest)==manifest_sha
    args.out.mkdir(parents=True,exist_ok=False)
    for name,frame in tables.items():frame.to_csv(args.out/f'{name}.csv',index=False)
    from provider_publication_views import build_views
    publication_tables=build_views(tables)
    for name,frame in publication_tables.items():frame.to_csv(args.out/f'{name}.csv',index=False)
    report=dict(providers=13,earlier_snapshots=3,provider_pairs=78,calendar_alignment_views=36,study_end=str(END.date()),
                input_sha256=INPUT_SHA,provider_manifest_sha256=manifest_sha,source_files_unchanged=True,
                tables={k:len(v) for k,v in {**tables,**publication_tables}.items()},approximate_provider='CoinGlass chart',
                excluded_provider='Bitcoin Magazine Pro',
                exclusion_reason='Original retained BMP values cannot be authenticated. No substitute is used.',
                sensitivity_excludes=['Bitcoin Magazine Pro','CoinGlass chart'],
                non_crypto_comparators=['CNN Fear and Greed','CNN VIX component'],
                limitations=['Frozen retained histories only, not new provider retrievals.','Exact equality refers only to retained overlapping dates.','Short overlaps, approximate chart readings, and common source dependence do not establish independent sentiment validity.'],
                outputs={x.name:sha(x) for x in args.out.iterdir() if x.is_file()})
    (args.out/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
