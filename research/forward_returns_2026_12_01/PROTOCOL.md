# Forward-return associations and frozen chronological forecasts

Fixed before running this stage's outcomes. Exploratory follow-up after previous results and the later period were examined. No manuscript, GitHub, prior-output or original-input edits.

## Definitions and timing

Use the unchanged 3,297-date retained Bitcoin input, SHA256 0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc, and unchanged retained spot observations, SHA256 8e013cd7929bcca674f452bf690699c50f1068d18d9eeeaee2bca5ac78ac9278. Keep all component and index definitions from completed stages.

Target at origin t is log(P[t+h]/P[t]), h=1,7,14,30,90 calendar days. Inputs use score S[t-1], change S[t-1]-S[t-2], and market controls known at t-1. This conservative lag excludes same-origin-day inputs. It is a one-calendar-day predictor lag, not an intraday trade simulation. Future outcomes beyond 26 August 2026 remain unavailable, never zero.

All constructed scores use weights/PCA parameters and empirical CDFs trained through 31 December 2024, with the same 705 complete reference dates used previously. Alternative.me remains published. Reconstruct all historical scores under these fixed training-only definitions. Training-period associations are conditional on generated regressors calibrated in that period and are not independent predictive evidence.

Primary W90 methods: Alternative.me, full EW, full CW, reduced EW, reduced CW, PCA, momentum-volatility, directional four and without momentum. Robustness W7/W30/W60 excludes PCA because that archived comparator was W90 only. No new comparator is selected by its results.

Common eligibility across all windows and methods requires both lagged scores, controls and an observed horizon outcome. Training origins start 30 January 2022 and are purged so target end <=31 December 2024. Later origins begin 1 January 2025 and are purged at the archive end. The PCA/changes requirement can shorten the common training panel. Report exact counts and exclusions. Fit control scaling on eligible training origins only, separately by horizon. Never refit a forecast coefficient on evaluation outcomes.

## Fixed models

Controls: 7-day momentum, 30-day realized volatility and one-day log return, all lagged one calendar day and standardized using training means/sample SDs. Include an intercept.

Primary incremental model: controls plus (S[t-1]-50)/25.
Other W90 models: level alone, controls plus score change /25, controls plus fear<=25 and greed>=75 indicators, and controls plus two piecewise scores max(50-S,0)/25 and max(S-50,0)/25. All threshold choices are fixed and are not optimized. Piecewise symmetry tests beta_fear+beta_greed=0. Report marginal coefficients and joint tests separately. W7/W30/W60 robustness uses the primary incremental model only.

Estimate separate training and later association regressions. The later association fits use later outcomes and are explicitly NOT the coefficients used for chronological forecasts. Report pointwise 95% intervals and economic effect units. A level coefficient is a change in forward log return for a 25-point score increase. A change coefficient is for a 25-point daily index move. No investment-profitability interpretation.

Reverse-direction W90 regressions target future score level (S[t+h]-50)/25 using lagged score level, lagged score change and the three lagged controls. Test the lagged daily Bitcoin return coefficient. Require future scores for every method on identical reverse-test dates. These are reverse-direction associations, not a complete Granger-causality system or proof of causality.

## Inference

Calendar-day Bartlett/Newey-West covariance with L=max(30,h), finite-sample factor n/(n-k), asymptotic normal coefficient intervals and chi-square Wald tests (1 or 2 restrictions). Missing calendar observations contribute no score product rather than compressing the gap. Primary lag sensitivities use max(60,h) and max(90,h), not a significance-selected lag.

Primary multiple-test family: 45 later W90 controlled-level tests (9 methods x 5 horizons), Holm. Secondary family: 270 later W90 tests (level alone, change, extreme-state joint, piecewise joint, symmetry, reverse direction, 45 each), Holm. Window-robustness family: 120 later controlled-level tests (3 windows x 8 methods x 5 horizons), Holm. Training p-values are calibration diagnostics, not counted as independent discoveries. Repeat the primary 45-test adjustment within each HAC sensitivity view. This is not an adjustment for the entire historical research process. Individual multi-term confidence intervals are pointwise, not multiplicity-adjusted.

## Forecast evaluation

Freeze each model on purged training data and forecast the later period. Comparators: training historical-mean forecast and controls-only OLS, both on identical training/evaluation dates. Report SSE, RMSE, MAE, direction accuracy, out-of-sample R2 versus training mean, and incremental R2=1-SSE_model/SSE_controls. A negative R2 is retained. Include all 225 primary-window models and 120 other-window controlled-level models, not a selected best model.

For the 45 W90 primary controlled-level forecasts, add paired circular block-bootstrap percentile intervals for incremental R2, B=4,999, block length=max(60,h), seed 20261203. Fixed predictions/coefficients, no refitting. These are conditional pointwise uncertainty ranges, not selection-adjusted tests of a nested forecasting model. Do not attach naive nested-model loss-difference p-values. Report non-overlapping origin subsamples starting on 1 January 2025 every h calendar days. At h=90 this is a very small diagnostic sample, not a validation dataset.

## Verification and delivery

Independently verify price-target alignment, purging, unchanged source hashes, score reproduction versus the previous stage, OLS coefficients, calendar HAC using direct date-pair distances, key Wald tests, all forecast metrics and multiplicity adjustments. Test that altering post-cutoff prices cannot affect purged training outcomes or fitted forecasts. Export one Excel workbook, supporting machine-readable outputs and a research note. Use native formulas for primary loss totals/R2 and native editable charts. Recalculate and test formula dependencies, inspect saved caches and visually review every sheet. Native Excel behavior is not claimed unless actually tested.

Official HAC reference consulted: https://www.statsmodels.org/stable/generated/statsmodels.stats.sandwich_covariance.cov_hac.html and its public sandwich-covariance source. Standard row-based HAC is adapted to calendar-day distances here. No SciPy or statsmodels runtime is assumed.

## Recorded uncertainty extension after the first calculation

The first calculation showed positive point forecast comparisons in the level-only models as well as small controlled-model differences. To avoid selectively describing the positive cases without uncertainty, extend the exact same fixed-prediction bootstrap to ALL 225 W90 model specifications, adding intervals against BOTH controls-only and the training historical mean. No model, threshold, primary test family or forecast is changed. Keep the original paired draw plans, seed and 45 primary intervals unchanged. This extension is explicitly post-calculation, not preregistered, and its intervals are still pointwise and conditional rather than selection-adjusted significance tests.
