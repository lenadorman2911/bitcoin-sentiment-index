# Sample sensitivity and a fixed July 2023 comparison

Exploratory follow-up to the completed forward-return stage. This design is recorded before examining this stage's outcomes. The later period and alternative models were already examined in earlier stages. No manuscript, GitHub, original-source or previous-output edits.

## Unchanged definitions

Use the retained daily input and all 33 independently audited frozen score series from the prior forward-return stage. Keep all component definitions, weights, PCA parameters and 705-date reference distributions unchanged. Do not recalibrate an index to make the extended sample look better. Primary score normalization is W=90. The eight methods are Alternative.me, Full EW, Full CW, Reduced EW, Reduced CW, momentum-volatility, directional four and without momentum. PCA is not a tested method in this stage.

Forward log-return targets are log(P[t+h]/P[t]) for h=1,7,14,30,90 calendar days. Predictors are score t-1 and momentum, volatility and daily return at t-1. All use the existing frozen retrospective data snapshots, not reconstructed historical release vintages.

## Part 1: isolate the PCA eligibility requirement

Compare two training panels. Prior panel reproduces the previous common eligibility: all four windows, including W90 PCA, require finite scores at t-1 and t-2 and finite lagged controls. Expanded panel changes exactly one rule: remove PCA from that common-eligibility requirement. Keep the two-score lag requirement even though this stage fits level models only. Retain the all-window eligibility requirement so that the panel change isolates PCA, not window choice or missing-value treatment. Require identical eligible later origins in both panels and report coverage rather than silently changing that comparison.

Potential training origins begin 30 January 2022. Training outcomes must end by 31 December 2024. Later origins begin 1 January 2025 and targets must end by the 26 August 2026 archive limit. Missing outcomes are excluded. Report exact training dates, added origins and whether LUNA is included.

Fit W90 level-only and level-plus-controls models for all eight methods and five horizons in both panels: 160 forecasts. Controls are the existing 7-day momentum, 30-day realized volatility and daily return. Standardize controls using each panel's eligible training means and sample SDs, separately by horizon. Freeze forecast coefficients at the training boundary. Reproduce all 80 prior-panel forecasts and metrics from the earlier stage.

For each forecast report SSE, RMSE, MAE, direction accuracy and R2 relative to its own training historical mean and controls-only fit. Also report R2 against the FIXED prior-panel historical mean, which is identical across panels. Separate improvements due to the forecasting model from differences in the fitted benchmark. For each of the 80 paired models report loss improvement 1-SSE_expanded/SSE_prior_model. This comparison uses identical later outcomes and does not change the model family.

For all 160 forecasts, form conditional pointwise 95% percentile intervals against their own mean and controls-only. For all 80 panel comparisons form paired intervals for the loss improvement. Use identical circular paired blocks per horizon, length max(60,h), 4,999 draws, seed 20261204. Fixed forecasts only, no refitting and no selection-adjusted or formal nested-model test interpretation. Keep negative results. Report every-h origin diagnostics starting on 1 January 2025. Only six non-overlapping 90-day intervals remain.

## Part 2: fixed July 2023 association comparison

Use expanded-panel eligibility and W90 definitions. Define pre origins from 30 January 2022 with targets ending by 30 June 2023. Post origins start 1 July 2023 with targets ending by archive end. Purge outcomes crossing the boundary rather than mixing them into the pre period. Regimes are classified by forecast origin. The first post origin can use the preceding day's predictor. July 2023 is motivated by the existing sample discussion, not a searched or optimized break date.

Estimate fully interacted pooled regressions with separate intercepts and all slope coefficients for the two periods. Fit level-plus-controls (primary) and level-only (secondary), eight indices by five horizons: 80 fits. Use common pre-period means/SDs for controls, separately by horizon. Define the index coefficient per 25 score points in both periods. Report the pre coefficient, post coefficient, difference post minus pre, pointwise 95% intervals and formal equality-test p-values. A significant coefficient in only one period does not establish a significant difference.

Use calendar-day Bartlett/Newey-West covariance, finite-sample n/(n-k), lag max(30,h), asymptotic normal intervals and two-sided equality tests. Actual calendar gaps are retained, not compressed into adjacent row lags. Repeat primary differences with min HAC lags 60 and 90. Holm-adjust the 40 primary difference tests together, the 40 secondary differences separately, and the 80 primary marginal pre/post association tests together. Each primary lag sensitivity is a separate 40-test view, not an independent replication. Secondary marginal p-values remain labelled unadjusted. No adjustment covers the entire earlier research process.

These are retrospective association comparisons with index calibration through 2024. They are not forecasts trained before July 2023, causal tests, a search for structural breaks, or an exact replication of the paper's original overlapping Sample A/Sample B regressions. They cannot explain the economic cause of a difference by themselves.

## Verification and delivery

Check source hashes, coverage, training-target purging, identical later origins, frozen score identity and all 80 prior-model replications. Independently rebuild targets by summing daily log returns, estimate coefficients with QR, and calculate HAC using direct observed date-pair distances. Check all period contrasts and Holm corrections, every forecast and conditional interval. Perturb post-cutoff prices to verify training outcomes do not change. Create one Excel with linked forecast-loss calculations and editable charts. Test formula dependencies, scan errors, inspect exported values/native chart references and review every sheet visually. Native Excel behavior is not claimed unless tested.
