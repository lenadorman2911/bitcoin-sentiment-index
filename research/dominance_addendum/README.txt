Separate exploratory BTC capitalization-dominance diagnostic

This addendum does not overwrite the candidate baseline or source input. The
main research package is at the repository root. Its full numerical run
requires authorized retained inputs as described in its README. First finish
that run; it produces a research_config.json and frozen baseline-weight CSVs.

Collect the four public CoinCodex responses (network access, no key):

python research/dominance_addendum/collect_dominance_sources.py --out source_responses

Then run, using the same scientific environment as the main package:

python -B research/dominance_addendum/dominance_diagnostic.py --package . --research-config path/to/completed-run/research_config.json --sources source_responses --out dominance_output

The protocol is DOMINANCE_PROTOCOL.txt. The script rejects duplicate/missing
dates, impossible capitalizations, inconsistencies with the separately queried
chart-cap fields, or baseline replication failures. A live refresh can revise
history; these commands do not guarantee the earlier frozen numerical outputs.
Reference source checksums and exact request URLs are provided without raw
daily histories. The main daily private input is not included.

All four normalization windows and all four parent constructions are retained.
The current source history and already-examined later calendar make this an
exploratory sensitivity, not an untouched prospective forecast. The retained
negative sign of capitalization dominance is assumed, not established by this
arithmetic comparison. It does not consistently improve the measured results.

CoinCodex attribution: https://coincodex.com/bitcoin-dominance/
API terms: https://coincodex.com/page/api/ (CC BY-NC4.0, non-commercial use).
Do not infer that raw-data redistribution or commercial/journal reuse of every
data product has been authorized. Verify relevant permissions before release.

No GitHub release, Zenodo deposit or manuscript update was made by preparing
this local archive. Existing historical release manifests in the main package
identify earlier releases; the delivered manifest identifies this candidate.
