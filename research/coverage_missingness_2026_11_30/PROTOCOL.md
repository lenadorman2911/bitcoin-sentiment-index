# Descriptive statistics and component coverage

Frozen before inspecting current-stage outcomes. Exploratory follow-up, not a preregistration.

## Inputs and scope

Use the unchanged retained daily input, SHA-256 0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc. Nonfinite values are unavailable in working arrays. Do not overwrite the source, Word files or public repository.

Describe the 13 retained candidate components and Bitcoin price, daily simple/log returns, Alternative.me and VIX. Raw units remain as stored. Sample A starts 2021-11-01. Sample B starts 2023-07-10. End is 2026-08-26. Separate full sample spans, formal spans starting 90 calendar days after each sample start, training through 2024-12-31, and the previously examined 2025-01-01 onward evaluation period. Descriptive missingness does not identify the data provider's reason for missing observations.

Analyze normalization windows 7, 30, 60 and 90. Distinguish raw unavailable, raw available but normalized unavailable, and nonfinite normalized observations. Test reconstruction of rolling sample-standard-deviation z-scores without modifying retained transforms. Record any mismatch rather than silently replacing stored values. Initial availability and interior missing runs are descriptive diagnostics, not verified release timestamps.

## Constructions and policies

Five panels: Sample A full 12 and reduced 9, Sample B full 12, reduced 9 and full 13 including the retained futures taker-buy share. Futures share is in the derivatives family. No substitution of the separately collected spot series.

Existing EW first averages available signed components within each family and then averages available families. Existing CW globally renormalizes positive nominal weights across available components. Fit q90 absolute stress-return Spearman weights once per sample/window/set for retrospective histories and once through 2024-12-31 for later evaluation. Shift the outcome inside each fit period. Require at least 30 paired stress observations for every component, and finite correlations. If ineligible, report CW unavailable rather than relax the rule or drop a component.

Policies fixed in advance:
1. Existing available-component aggregation, no new coverage gate.
2. At least 70% of nominal components and at least 50% of each family, with integer counts rounded upward.
3. At least 80% overall and at least 50% of each family (candidate operational rule).
4. At least 90% overall and at least 50% of each family.
5. Complete case, all nominal components observed.

These are publication masks only. Keep the same weights, raw index values and score mapping on retained dates. No forward/backward filling, zero substitution, reweighting fit, component selection, or policy-specific re-ranking. The 80% rule is not an optimized or validated sentiment-quality threshold, and is not adopted in the manuscript here.

Retrospective scores use the baseline expanding rank distribution over the retained input history, average ties including current date, unchanged across masks. Later scores use the baseline training empirical CDF on complete dates after the 90-day formal start through 2024-12-31, weak CDF, frozen across policies. Each construction has its own baseline distribution. Show mapping counts explicitly. Compare correlations with Alternative.me on the retained dates and the original full available span. Their difference is a sample-selection change, not a change in the index on the same dates. No causal claims, new trading rules or formal significance tests.

## Diagnostics and verification

Report counts, mean, median, sample SD, min/max, zeros, missing shares, first/last available and longest missing runs. Zeros in observed counts and sentiments remain observed. Report each component's availability and each family's minimum daily count. Record observed nominal CW weight mass and daily coefficient concentration to show that 80% of components need not imply 80% of weight. For LUNA 2022-05-11 and FTX 2022-11-08, report component availability and whether each gate retains the observation. Do not interpret gate acceptance as independent sentiment validation.

Export supporting CSVs and one Excel workbook with plain-English labels, editable native charts and linked count/share formulas. Independently reconstruct coverage masks, aggregation, statistics and mapping invariance. Compare Sample A W90 baseline scores with the completed crisis stage and later W90 full EW/CW with the investment extension. Audit exported formulas/caches and visually review every sheet. Never present a raw-source gap as proof of an unobserved provider cause.
