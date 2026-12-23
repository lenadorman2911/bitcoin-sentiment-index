# Frozen provider comparisons

This optional stage compares thirteen retained provider/comparator files over
their overlapping dates through the fixed study end. It also compares three
earlier download snapshots and checks Alternative.me and CoinMarketCap against
the prepared combined input. It does not collect new observations.

The provider files are private inputs. Their redistribution conditions are not
established by this package. Only identifiers, expected hashes, date/value
columns, and attribution are packaged in `research/provider_inputs_expected.json`.
Do not publish the files or an author-specific path manifest as part of the code.

Create an authorized local JSON manifest with a `files` object. Each key is an
`id` from the expected-input specification. Its value is the actual path to that
input file, either absolute or relative to the private manifest. Every expected
id must be present. The code refuses missing inputs, wrong hashes, repeated
provider source paths, conflicting duplicate-date values, and existing output
directories. Paths do not have to match the author's computer.

```bash
python provider_checks.py --manifest /authorized/provider_manifest.json --input /authorized/analysis_input.csv --out results/provider-checks
```

For the ordered numerical pipeline, add the optional manifest:

```bash
python run_research_extensions.py --input /authorized/analysis_input.csv --sofr-response /authorized/sofr_official_response.json --provider-manifest /authorized/provider_manifest.json --out results/research-with-providers
```

Supplying the frozen source snapshot and retained USDT input as described in
`NUMERICAL_CANDIDATE.md` enables the stablecoin-supply stage as well. With all
optional inputs supplied, the workflow executes eleven stages.

The provider stage writes seven diagnostic CSV tables: provider provenance and coverage,
retained dated values, all 78 pairwise comparisons, 36 fixed calendar-alignment
diagnostics, earlier-snapshot checks, CoinStats snapshot/merged comparisons, and
the two raw-versus-prepared reference checks. `source_path` is local provenance,
not an empirical variable. It changes when an authorized input copy is moved.

Five additional publication CSVs contain the thirteen-record correlation/count
matrices, twelve-record matrices excluding approximate CoinGlass, and nine
selected pairs with exact overlap dates. Bitcoin Magazine Pro is excluded from
both views because the original retained values cannot be authenticated. It is
not copied from Alternative.me or replaced by any other provider. The remaining
pair dates and coefficients are identical across these two views.

Primary comparisons use actual common calendar dates. The minus-one and
plus-one-day alignments are separate diagnostics, not a search for the best
reported correlation. CoinGlass chart-read values remain approximate, even
when a selected pair has equal retained values. Milk Road and Binance Square
remain short-collection diagnostics. The two CNN series remain non-crypto
comparators. A rounded correlation of 1.00 need not mean exact value equality.
Exact overlap equality does not identify a common formula or independent
measurement of sentiment.

The short Binance workbook is read with a narrow data-only OOXML reader. It
does not launch Excel, calculate formulas, or modify the workbook. Synthetic
tests cover both Excel date systems and reject formulas. The retained workbook
was also checked using an independent read-only spreadsheet parser.

The existing Word appendix is not a numerical reference for this stage. Any
table or heatmap based on other dates or another provider history must be
reconciled before it is represented as reproduced by these commands.
