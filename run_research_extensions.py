"""Offline ordered reproduction of the relocated numerical extension stages."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import shutil
import sys
import time

STAGES=['fixed_weight_crisis_2026_11_30','investment_extension_2026_11_30',
        'systematic_crisis_2026_11_30','weight_stability_2026_11_30',
        'coverage_missingness_2026_11_30','directional_index_2026_12_01',
        'forward_returns_2026_12_01','sample_regime_2026_12_01',
        'remaining_diagnostics_2026_12_01']
INPUT_SHA='0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc'


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,required=True)
    p.add_argument('--sofr-response',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--source-snapshot',type=Path,help='Optional authorized directory containing request_manifest.json and raw/ responses')
    p.add_argument('--retained-usdt',type=Path,help='Required with --source-snapshot; frozen raw share CSV')
    p.add_argument('--provider-manifest',type=Path,help='Optional explicit manifest for thirteen provider/comparator files and three earlier snapshots; unverified BMP excluded')
    args=p.parse_args();package=Path(__file__).resolve().parent
    if args.out.exists():raise FileExistsError('Refusing to overwrite research output')
    if digest(args.input)!=INPUT_SHA:raise ValueError('Wrong frozen input SHA-256')
    expected=json.loads((package/'research/frozen_external_inputs.json').read_text())
    if digest(args.sofr_response)!=expected['sofr_sha256']:raise ValueError('Wrong frozen SOFR response SHA-256')
    spot=package/'data/public/binance_spot/btc_spot_taker_buy_daily_2017_2026.csv'
    if digest(spot)!='8e013cd7929bcca674f452bf690699c50f1068d18d9eeeaee2bca5ac78ac9278':raise ValueError('Wrong public spot data SHA-256')
    if args.provider_manifest:
        from provider_checks import preflight
        preflight(args.provider_manifest,args.input)
    if bool(args.source_snapshot)!=bool(args.retained_usdt):raise ValueError('Supply both optional source inputs together')
    snapshot_manifest=None
    if args.source_snapshot:
        manifest_file=args.source_snapshot/'request_manifest.json'
        if digest(manifest_file)!=expected['source_snapshot_manifest_sha256']:raise ValueError('Wrong source snapshot manifest')
        if digest(args.retained_usdt)!=expected['retained_usdt_sha256']:raise ValueError('Wrong retained share CSV')
        snapshot_manifest=json.loads(manifest_file.read_text())
        for item in snapshot_manifest:
            if Path(item['file']).name!=item['file']:raise ValueError('Unsafe source manifest path')
            if digest(args.source_snapshot/'raw'/item['file'])!=item['sha256']:raise ValueError('Wrong frozen source response')
    args.out.mkdir(parents=True,exist_ok=False)
    config=dict(input=str(args.input.resolve()),sofr_response=str(args.sofr_response.resolve()),run_root=str(args.out.resolve()))
    if args.retained_usdt:config['retained_usdt']=str(args.retained_usdt.resolve())
    cfg=args.out/'research_config.json';cfg.write_text(json.dumps(config,indent=2)+'\n')
    env=os.environ.copy();env['BITCOIN_RESEARCH_CONFIG']=str(cfg.resolve())
    for key in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS']:env[key]='1'
    # Normal script import semantics; no inherited custom Python search directory.
    for key in ['PYTHONPATH','PYTHONHOME']:env.pop(key,None)
    ledger=[]
    stages=STAGES+(['source_checks_2026_12_01'] if args.source_snapshot else [])+(['provider_checks_2026_12_03'] if args.provider_manifest else [])
    for stage in stages:
        if stage=='source_checks_2026_12_01':
            dest=args.out/'outputs'/stage; (dest/'raw').mkdir(parents=True,exist_ok=False)
            shutil.copy2(args.source_snapshot/'request_manifest.json',dest/'request_manifest.json')
            for item in snapshot_manifest:shutil.copy2(args.source_snapshot/'raw'/item['file'],dest/'raw'/item['file'])
        start=time.monotonic();script=package/'research'/stage/'analyze.py'
        # runpy needs an explicit package root, not a path to an earlier author workspace.
        bootstrap='import runpy,sys;sys.path.insert(0,sys.argv[1]);runpy.run_path(sys.argv[2],run_name="__main__")'
        command=[sys.executable,'-B','-s','-E','-c',bootstrap,str(package),str(script)]
        if stage=='provider_checks_2026_12_03':
            script=package/'provider_checks.py'
            command=[sys.executable,'-B','-s','-E',str(script),'--manifest',str(args.provider_manifest.resolve()),'--input',str(args.input.resolve()),'--out',str((args.out/'outputs'/stage).resolve())]
        with (args.out/f'{stage}.log').open('w') as log:
            result=subprocess.run(command,cwd=package,env=env,stdout=log,stderr=subprocess.STDOUT)
        ledger.append(dict(stage=stage,returncode=result.returncode,elapsed_seconds=time.monotonic()-start,script_sha256=digest(script)))
        (args.out/'execution_ledger.json').write_text(json.dumps(ledger,indent=2)+'\n')
        print(stage,'returncode',result.returncode,flush=True)
        if result.returncode:raise RuntimeError(f'Stage failed; preserved log: {stage}.log')
    assert digest(args.input)==INPUT_SHA
    assert digest(args.sofr_response)==expected['sofr_sha256']
    if args.source_snapshot:
        assert digest(args.retained_usdt)==expected['retained_usdt_sha256']
        for item in snapshot_manifest:assert digest(args.source_snapshot/'raw'/item['file'])==item['sha256']
    report=dict(completed_stages=len(ledger),private_input_embedded=False,network_retrieval=False,
                source_files_unchanged=True,sofr_sha256=expected['sofr_sha256'],
                excluded=['Fresh/live provider access probes']+([] if args.provider_manifest else ['Provider identity/vintage block: optional authorized inputs were not supplied'])+([] if args.source_snapshot else ['Stablecoin-supply sensitivity: optional frozen source inputs were not supplied']),
                meaning='Execution and built-in checks only. Compare all CSV outputs separately before claiming numerical reproduction.')
    (args.out/'verification.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
