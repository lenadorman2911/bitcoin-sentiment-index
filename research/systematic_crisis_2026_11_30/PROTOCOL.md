# Systematic retrospective crisis diagnostic

Audience: author and supervisor. One Excel research workbook, supported by CSV outputs and local scripts. No changes to Word documents, raw inputs, or GitHub.

This protocol is written before calculating the new event selection and frequency outcomes. Existing LUNA/FTX findings and the later evaluation period have already been examined. This is not preregistration or independent validation.

## Data and models

- Retain the frozen 3,297-day prepared input and public Binance spot observations. Check their archived SHA-256 identities before and after calculation.
- Use retained rolling 90-day z-scores. Reconstruct the spot taker-buy share with 90 observations, sample standard deviation and positive direction.
- Full baseline: 12 components across market, derivatives and behavioral families. Reduced baseline: 9 market and behavioral components. EW averages observed components within each family, then observed families. CW uses absolute Spearman correlation with next-day absolute log return on training stress dates at or above the 90th percentile, at least 30 pairs per component, normalized across components.
- Primary retrospective scope: 1 November 2021–26 August 2026. Fit CW through the end date. Secondary chronological scope: 1 January 2025–26 August 2026. Fit CW only through 31 December 2024. The latter period has already been studied and is not fresh independent evidence.
- Shift outcomes inside the calibration sample. The last training feature never receives an out-of-training outcome. Check all 42 CW weight records against the archived full/reduced, retrospective/training-only parameters.
- Nine main series: Alternative.me, full EW/CW, reduced EW/CW, reduced EW/CW with unsigned volume set to zero contribution, reduced EW/CW with volume replaced by spot taker-buy share. No refitting for the last four counterfactuals.
- For CW counterfactuals retain original weights and the original daily available-weight denominator. For EW retain the original daily family/component coefficients. Other component contributions do not change. A missing replacement remains missing, never zero.
- Transparent baseline scores use causal expanding weak empirical CDFs, including the current observation and all finite pre-sample history. Counterfactual primary scores use the corresponding reduced baseline CDF. Own-CDF counterfactual scores are a separate scale sensitivity. Alternative.me retains its native 0–100 values. Numerically equal thresholds are not validated equivalent sentiment categories.

## Frequency diagnostic

- Primary severe losses: simple daily return <= -5%. Positive counterpart: >= +5%. All other dates form the remainder. Use a common finite-date panel across the nine series within each scope and scale convention.
- Primary high reading: score >=75. Sensitivities: score >=90 and score >50. Report low counterparts <=25, <=10 and <50. Call them numerical score cutoffs, not verified psychological states.
- Return-cutoff sensitivities: 3%, 7.5%, and separately the observed lower/upper 5% daily-return quantiles in each evaluation scope. Quantile thresholds are retrospective descriptions.
- Report both high and low frequencies on loss, gain and other dates, their numerators and denominators, for common-reference and own-CDF scales. Missing values are excluded jointly, not independently per index.
- No claim that contemporaneous high readings are forecasting errors. Same-day features can use same-day price/volume information.

## Uncertainty

- Paired circular moving-block bootstrap, block length 60 calendar days, 4,999 draws, seed 20261130 for the primary scope and 20261131 for the secondary scope. Resample daily loss flags and all high-score flags together. Recompute conditional frequencies in each draw. Fixed model parameters, no refitting.
- Percentile 95% intervals on primary high-on-loss frequencies. Ten paired contrasts per scope: full CW-EW, reduced CW-EW, zero-volume minus original and spot minus original for reduced EW/CW, plus the four original transparent series minus Alternative.me. Holm adjustment covers these 20 contrasts only, not the paper's entire research process.
- Contrast inference uses a centered, two-sided bootstrap tail probability with a +1 finite-draw correction. Intervals and p-values are unavailable if fewer than 95% of draws have any severe loss. Always record valid-draw counts. Rare events and post-selection analysis limit interpretation. Failure to reject is not equivalence.

## Timing diagnostic

- Candidate centers satisfy absolute simple return >=5%. Require full +/-14-day windows inside each scope. Rank candidates by absolute return descending, earlier date breaking exact ties. Retain a center only if more than 28 calendar days from every retained center, jointly across loss and gain candidates. This ensures nonoverlapping widest windows. Publish the complete candidate audit, including rejection reasons.
- Use the same retained centers for +/-3, +/-7 (primary), and +/-14-day windows. No selection based on index readings. Price-selected events are not separately confirmed exogenous news shocks.
- For negative centers locate each series' window minimum, for positive centers its maximum. Report days from center, signed and absolute. Among tied extrema select the date closest to the center, then the earlier date. Also report earliest/latest tied offsets and all tied offsets. Use exact native-score ties, not rounded display values.
- Pair each transparent series with Alternative.me on the same events. Summarize signed and absolute offsets, and counts closer/tied/further from the center than Alternative.me, separately for negative and positive events and each window. Descriptive comparisons, no timing p-values and no claim of crisis warning.
- Earlier LUNA/FTX fixed-weight case studies remain separate. Reproduce their reduced-CW baseline, zero-volume and replacement results, but do not force them into the systematic event list.

## Verification and delivery

- Independent arithmetic checks of EW/CW sums, fixed contribution identities, price returns, counterfactual availability, weight reference matches and LUNA/FTX replication.
- Independently reconstruct selected event centers, all window extrema and frequency counts from saved daily outputs.
- One native Excel workbook with readable frequency/timing tables, source notes and two editable range-backed charts. Imported model scores and bootstrap outputs are labelled as external calculations. Summary count/rate formulas recalculate from daily scores. The statistical model does not rerun in Excel.
- Recalculate, scan formula errors, change/restore an input to test dependencies, check saved chart series bindings and inspect rendered sheets. Native Excel is not used unless explicitly recorded.
