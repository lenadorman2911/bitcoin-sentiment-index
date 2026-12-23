"""Explicit, run-specific research inputs. No implicit local fallback paths."""
import json
import os
from pathlib import Path

PACKAGE=Path(__file__).resolve().parent
CONFIG_PATH=Path(os.environ['BITCOIN_RESEARCH_CONFIG']).resolve()
CONFIG=json.loads(CONFIG_PATH.read_text())
RUN_ROOT=Path(CONFIG['run_root']).resolve()
INPUT=Path(CONFIG['input']).resolve()
SPOT=PACKAGE/'data/public/binance_spot/btc_spot_taker_buy_daily_2017_2026.csv'
SOFR=Path(CONFIG['sofr_response']).resolve() if CONFIG.get('sofr_response') else None
RETAINED_USDT=Path(CONFIG['retained_usdt']).resolve() if CONFIG.get('retained_usdt') else None
