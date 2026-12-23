# Reproducing the manuscript results

This guide covers *Bitcoin Fear and Greed Indices: When Panic Looks Like Greed*, its eight main exhibits, and Supplemental Exhibit D7. Earlier median-switching investment tests and refitted-weight spot comparisons remain available. They are distinct from the current 25/75 investment specification and fixed-weight crisis diagnostic.

## Environment

Use a separate numerical environment. `requirements-tested.txt` records dependency versions. The verification report identifies the actual Python and platform checked, rather than claiming identical behavior everywhere.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-tested.txt
python -m unittest discover -s tests -v
python -m unittest discover -s reproduction/spot_crisis -p 'test_*.py' -v
python data/public/binance_spot/verify.py
```

On Windows, activate with `.venv\Scripts\activate`. Public tests use synthetic or supplied public data. They do not by themselves establish full numerical reproduction on private inputs.

## Inputs and access

The complete prepared input is not bundled. An authorized exact copy must match the SHA-256 in `data/input_manifest.json`. Selected Wikipedia, Google Trends, Alternative.me, and Binance spot inputs are public under their documented source terms. Those components alone do not reconstruct every retained input.

Reviewers can contact the corresponding author through the manuscript's contact information to discuss access. Access and onward redistribution depend on each source's rights. This package does not promise to distribute inputs whose redistribution permissions have not been established. A new live collection is a different data vintage.

The full extension also needs the frozen SOFR JSON identified in `research/frozen_external_inputs.json`. Its source URL is documented, but an exact replay needs the identified frozen response rather than an automatically substituted live response.

## Fixed-weight crisis diagnostic

This focused command needs the prepared input and already public spot dataset. It does not require SOFR or private provider histories.

```sh
python reproduce_manuscript_crises.py --input data/private/analysis_input.csv --out results/manuscript-crises
```

The main output is `results/manuscript-crises/outputs/fixed_weight_crisis_2026_11_30/event_results.csv`.

| Construction with baseline weights and baseline percentile reference | LUNA | FTX |
| --- | ---: | ---: |
| Original unsigned volume | 65.55 | 87.92 |
| Volume contribution set to zero | 2.44 | 28.72 |
| Volume replaced by spot taker-buy share | 0.85 | 6.15 |

The component weights, baseline available-weight denominator, and baseline expanding reference remain fixed. Raw composites and contributions are written too. These are retrospective diagnostics. Spot buying is not direct validation of beliefs or crisis forecasting.

## Ordered numerical extensions

Run from the repository root and choose a new output directory:

```sh
python run_research_extensions.py --input data/private/analysis_input.csv --sofr-response /authorized/sofr_official_response.json --out results/research
```

The nine default stages cover fixed-weight crises, investment rules, systematic events, weight stability, coverage, smaller composites, extended returns, sample/regime checks, and persistence/downside diagnostics. Dependencies use earlier outputs from this same run. The command does not read an author's former result directory.

The investment extension covers five index methods, three binary threshold bands and a gradual rule, each with daily, weekly, or monthly decisions. Sixty primary scenarios use 15-basis-point one-way frictions and a lagged SOFR cash proxy. Implementation sensitivities are separate. The evaluation period had already been examined and is not a new untouched test.

Extended returns distinguish later-period fitted associations from frozen-coefficient forecasts. The primary inference family contains 45 tests. Archived summaries include coefficients, confidence intervals, adjusted p-values, and numerical forecast-performance intervals.

Optional source and provider stages require explicit authorized inputs:

```sh
python run_research_extensions.py --input data/private/analysis_input.csv --sofr-response /authorized/sofr_official_response.json --source-snapshot /authorized/source_snapshot --retained-usdt /authorized/usdt_dominance.csv --provider-manifest /authorized/provider_manifest.json --out results/research-all
```

Input manifests and hashes are checked. Bitcoin Magazine Pro is excluded without substitution. CoinGlass remains approximate, with another matrix excluding it.

## Capitalization dominance

`research/dominance_addendum` replaces the price-ratio proxy with Bitcoin capitalization divided by total cryptocurrency capitalization. It retains the original trained weights and direction. Source collection instructions and checksums are included, but raw capitalization histories are not. A fresh collection can revise history.

After the research run, use an authorized matching snapshot:

```sh
python research/dominance_addendum/dominance_diagnostic.py --package . --research-config results/research/research_config.json --sources /authorized/dominance_sources --out results/dominance
```

## Boundaries of verification

`reference/manuscript/` contains selected author-generated summaries and exhibit-ready tables. The verification report identifies actual reruns and comparisons. Output agreement does not validate sentiment, point-in-time data availability, or investment usefulness.

The original expanded suite and optional LP quantile companion are separate workflows. The manuscript-update verification does not claim to rerun that entire historical suite. Original 30-day VIX regressions use unranked composites. Extended controlled-level regressions use fixed-reference 0–100 scores.

Word layout and finished charts are separate presentation steps. The [result map](MANUSCRIPT_RESULTS_MAP.md) identifies numerical sources and outputs requiring authorized inputs.
