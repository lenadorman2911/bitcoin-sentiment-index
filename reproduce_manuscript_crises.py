"""Reproduce the manuscript's fixed-weight crisis diagnostic offline."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    package = Path(__file__).resolve().parent
    if args.out.exists():
        raise FileExistsError('Choose a new output directory')
    input_path = args.input.resolve()
    expected = '0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc'
    if hashlib.sha256(input_path.read_bytes()).hexdigest() != expected:
        raise ValueError('The input does not match the frozen research snapshot')
    spot = package / 'data/public/binance_spot/btc_spot_taker_buy_daily_2017_2026.csv'
    if hashlib.sha256(spot.read_bytes()).hexdigest() != '8e013cd7929bcca674f452bf690699c50f1068d18d9eeeaee2bca5ac78ac9278':
        raise ValueError('The public spot input has changed')
    args.out.mkdir(parents=True, exist_ok=False)
    config = args.out / 'research_config.json'
    config.write_text(json.dumps({'input': str(input_path),
                                 'run_root': str(args.out.resolve())}, indent=2) + '\n')
    os.environ['BITCOIN_RESEARCH_CONFIG'] = str(config.resolve())
    runpy.run_path(str(package / 'research/fixed_weight_crisis_2026_11_30/analyze.py'),
                  run_name='__main__')

if __name__ == '__main__':
    main()
