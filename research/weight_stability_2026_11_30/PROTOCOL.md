# Weight stability and family-allocation controls

Scientific research diagnostic for the author and supervisor. One Excel workbook plus local research outputs. No edits to the manuscript, supplement, repository or frozen input.

## Scope and timing

This protocol is fixed before calculating the new weight grid and its evaluation outcomes. Existing W=90 calibration and the 2025–2026 period have already been examined. The exercise is exploratory robustness, not preregistration or new independent validation.

Use the archived 3,297-day prepared input, retaining all component definitions and signs. Verify its SHA-256 identity before and after calculation. Normalization windows are 7, 30, 60 and 90 days. Full construction has 12 components in three families. Reduced construction has 9 components in the market and behavioral families.

Input-quality clarification before new results: the archived input contains 32 infinite normalized USDT observations in 2018 (3 at W=7, 29 at W=60). Treat nonfinite features as unavailable in working arrays and publish an observation audit. All are outside the training, mapping and evaluation periods. Do not overwrite the source or substitute zero.

## Calibration grid

Four training periods:

1. Expanded: 1 November 2021–31 December 2024 (primary).
2. Early: 1 November 2021–31 December 2023.
3. Recent two years: 1 January 2023–31 December 2024.
4. Recent one year: 1 January 2024–31 December 2024.

Three stress cutoffs: the 80th, 90th (primary) and 95th percentile of next-day absolute log returns within the respective training period. Shift returns only inside that period, leaving the final training predictor without an outcome. Component correlations use observed component-outcome pairs on stress days. Require at least 30 pairs and a defined Spearman correlation for every retained component. Invalid fits remain unavailable as whole constructions. Do not silently drop the failed component or lower the minimum.

The grid has 4 periods x 3 cutoffs x 4 normalization windows x 2 component sets = 96 attempted calibrations. Normalize absolute component correlations across all retained components for the original CW weights. Preserve the signed correlations and pair counts. Compare the eight primary weight vectors with the archived training-only parameters.

Report weight vectors, nominal family totals, effective number of components (inverse squared-weight sum), top components, and distances from the primary vector of the same window and component set. Distances are half the L1 difference, maximum absolute change, rank correlation, top-three overlap and changes in the sign of the underlying stress correlation. These are descriptive stability measures, not a significance test or proof that weights measure sentiment.

Summarize ranges only across eligible fits. Include eligibility counts and failure reasons beside those summaries. Variation can reflect sample composition, missing training observations and changing market relationships. Do not attribute it exclusively to regime change.

## Family-allocation controls

Evaluate these five constructions for every eligible fit:

- EW equal families: equal means of observed signed components within each family, then equal means of available families. This is the existing EW definition.
- CW global: original component-weighted construction, normalizing weights across available components.
- CW equal families: stress weights normalized within each available family, then equal family means. This isolates within-family weighting against EW equal families.
- EW matched CW families: equal within-family component means combined using the original CW's daily available family-weight shares. Compare CW global with this control to hold family allocations fixed.
- Shrunk CW equal families: 50% fitted within-family component weights plus 50% nominal uniform component weights, then available-component normalization inside each family and equal family means. Shrinkage strength is fixed, not selected by evaluation results.

Nominal family totals and effective daily coefficients are distinct when observations are missing. For any family with zero total stress weight, its weighted mean is unavailable rather than replaced silently with a uniform mean. With all components observed and positive family totals, the controlled constructions have the exact stated family allocations. Check this algebra explicitly. On complete dates the within-family and family-allocation changes must add to the original raw CW-EW difference through either decomposition path.

## Evaluation

Fixed evaluation period: 1 January 2025–26 August 2026. All calibration end dates precede it. An early-trained model deliberately has a one-year gap before evaluation.

Primary comparisons use the same finite evaluation dates across Alternative.me and all 12 components at all four normalization windows. Publish the date-panel audit and exclusions. Separately retain per-window results on that window's complete evaluation dates if they differ. No score-based date selection.

For each training configuration, map each transparent raw composite to a frozen training empirical CDF using the same full-12-component, all-window complete training dates for all five constructions. Include only dates after a common 90-calendar-day training warmup. The mapping uses weak ranks and never updates after calibration. Training periods and window lengths are not the same concept. If fewer than 30 common mapping dates exist, retain the fitted weight vector but mark the evaluation mapping unavailable. Report mapping counts, dates and evaluation scores outside the observed training range.

Report Pearson correlations with native Alternative.me scores for raw composites and frozen scores. Alternative.me is a reference, not observed true sentiment. Also report Pearson correlation with baseline EW, mean absolute score difference, and frequencies of scores >=75 on return <=-5% and >=+5% days. These are descriptive diagnostics, not trade returns, forecast errors or verified psychological categories. Do not generalize investment usefulness from correlation changes.

## Primary uncertainty comparisons

For the Expanded / 90th-percentile configuration only, use five paired contrasts for each of 4 windows and 2 component sets:

1. CW global minus EW equal families (original mixed change).
2. CW equal families minus EW equal families (equal-family control).
3. CW global minus EW matched CW families (matched-CW-family control).
4. Shrunk CW equal families minus EW equal families.
5. CW equal families minus CW global (family-allocation change).

The statistic is the difference in Pearson correlation with Alternative.me of frozen scores on identical common evaluation dates. Use paired circular moving blocks of 60 days, 4,999 draws and seed 20261130. Resample all five scores and Alternative.me jointly, using the same date resamples across all eight primary panels. Recompute correlations. Report percentile 95% intervals, centered two-sided bootstrap tail probabilities with a +1 correction, and Holm adjustment across these 40 contrasts. Suppress inference if fewer than 95% of draws have defined paired correlations.

The bootstrap conditions on fitted weights and mappings. It does not refit training weights or correct the entire historical research process. Weight variation across the calibration grid is reported separately. There is no search for a winning period, cutoff, normalization window or shrinkage strength.

## Verification and delivery

- Reproduce the 84 archived primary component weight/rho/count records (12+9 components across four windows).
- Check point weights sum to one, controlled coefficients sum to one on valid dates, and family shares match by construction on complete dates.
- Independently reconstruct every fit, score mapping and primary comparison from source observations and archived parameters where applicable.
- Test training-boundary isolation, unavailable fits, missing components, zero family weights, CDF ties and values outside training support.
- One native Excel workbook with editable, source-backed charts and transparent derived summaries. Complex fits and bootstrap results are imported calculations, not an Excel model-fitting engine.
- Recalculate formulas, test a representative input change and restore it, check export errors and native chart bindings, and review rendered populated regions on every sheet. State if native Microsoft Excel is not used.
