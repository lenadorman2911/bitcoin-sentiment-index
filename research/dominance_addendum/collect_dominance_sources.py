"""Collect four public CoinCodex source responses. No credentials or login.

CC BY-NC4.0 attribution/non-commercial terms: https://coincodex.com/page/api/
Live historical revisions may prevent exact replication of an earlier snapshot.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import urllib.request

URLS={
 'source_resources_v12/coincodex_btc_historical_daily.response':'https://coincodex.com/api/v1/coins/get_historical_data?slug=bitcoin&startDate=2021-11-01&endDate=2026-08-26&frequency=daily',
 'source_resources_v7/coincodex_total_daily.response':'https://coincodex.com/api/v1/assets/get_charts_period?symbol=SUM_ALL_COINS&period=daily&from=2021-11-01&to=2026-08-26',
 'source_resources_v8/coincodex_btc_cap_history.response':'https://coincodex.com/api/v1/coins/get_coin_history/BTC/2021-11-01/2026-08-26/2000',
 'source_resources_v8/coincodex_total_cap_history.response':'https://coincodex.com/api/v1/coins/get_coin_history/SUM_ALL_COINS/2021-11-01/2026-08-26/2000',
}
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=False)
    manifest=[]
    for name,url in URLS.items():
        request=urllib.request.Request(url,headers={'User-Agent':'Academic research source verification'})
        with urllib.request.urlopen(request,timeout=40) as response:
            raw=response.read(20000001);status=response.status
        if status!=200 or len(raw)>20000000:raise ValueError(f'Invalid response {name}: {status}')
        body=json.loads(raw)
        if name.endswith('historical_daily.response'):
            assert isinstance(body.get('data'),list) and len(body['data'])==1760
        elif name.endswith('total_daily.response'):
            assert len(body['SUM_ALL_COINS']['daily'])==1760
        else:
            assert len(body['BTC' if 'btc_cap' in name else 'SUM_ALL_COINS'])==600
        target=args.out/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
        manifest.append(dict(file=name,url=url,http_status=status,authenticated=False,retrieved_utc=datetime.now(timezone.utc).isoformat(),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()))
    (args.out/'request_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('Collected four source responses. The diagnostic must still validate daily alignment and market-cap fields.')
if __name__=='__main__':main()
