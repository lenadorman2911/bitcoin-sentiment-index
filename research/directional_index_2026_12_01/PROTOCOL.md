# Parsimonious directional composite

Frozen before calculating new candidate outcomes. This is an exploratory specification after previous crisis and holdout results were examined, not a preregistration or untouched out-of-sample validation.

## Fixed definitions

Primary candidate: equal arithmetic mean of four positively signed rolling z-scores: 7-day Bitcoin momentum, retained Google Trends directional search balance, retained legacy Reddit VADER sentiment, and spot taker-buy quote-volume share. Each receives 25%. Sensitivity: remove momentum and equally average the remaining three. No stress fitting, PCA, screening, sign optimization or threshold search for the new candidates. The sensitivity is not a competing model from which a winner will be selected.

Exclude unsigned activity (trading volume, Wikipedia pageviews, GitHub commits), volatility and liquidation proxies, and dominance ratios. The new index is a formative candidate with directional interpretations, not a validated psychological scale. Momentum is a price outcome. Search terms, legacy Reddit and taker aggressor share each have construct limitations. Buying and selling volume balance mechanically, taker share describes the aggressor side rather than net market purchases. Spot taker share is not signed order flow and is not the futures share retained in Sample B.

Use the same frozen combined input (SHA256 0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc) and separately retained public spot file (SHA256 8e013cd7929bcca674f452bf690699c50f1068d18d9eeeaee2bca5ac78ac9278). Align by unique consecutive UTC dates. Reconstruct the spot share from its numerator and denominator. Apply a full-window rolling mean and sample SD, windows 7/30/60/90. Require all candidate components finite. No imputation or changing coefficients when a component is absent. Do not modify original inputs, previous results, Word files or GitHub.

## Fair percentile comparisons

Sample A spans 2021-11-01–2026-08-26, with formal analysis starting 90 calendar days later (2022-01-30). Retrospective comparisons use the same calendar and a common-date expanding reference restricted to Sample A, with at least 90 past/current observations, average ties. Each construction has its own value distribution on identical reference dates. Re-rank the existing full/reduced EW/CW on that same calendar. Preserve their original full-history expanding scores separately as legacy values. The new comparisons change multiple design choices and do not isolate an individual component's causal contribution.

Training ends 2024-12-31. Later evaluation uses 2025-01-01–2026-08-26. Use exactly the previous all-12-component/all-four-window complete training mapping dates after the formal start (705 expected), additionally requiring new candidate observations. Report exclusions rather than silently use a different reference. Freeze the weak empirical CDF, separately for each raw construction. CW uses existing training-only weights, fitted on all training dates under the original q90 stress rule, not evaluation outcomes. Reuse W90 prior full EW/CW/PCA/momentum-volatility scores without changing their definitions. The PCA comparison is W90 only. Other windows compare the two candidates, full/reduced EW/CW, momentum-volatility and Alternative.me. All comparisons use identical evaluation dates.

## Outputs and inference

Report retrospective LUNA 2022-05-11 and FTX 2022-11-08 raw values, new common-calendar percentiles and legacy baseline percentiles. Record individual candidate component contributions. Show all normalization windows. Crisis interpretations are retrospective and the two events have informed previous research.

Report all-date, severe-loss (daily return <= -5%) and severe-gain (>=5%) observation counts. High score >=75 and low score <=25. Sensitivities to severe-return magnitudes 3% and 7.5% and high/low thresholds 90/10 are descriptive. Show loss and gain diagnostics together, not just successful loss cases. Raw composite positivity is above recent component means, not proof of absolute optimism.

Formal uncertainty is limited to 12 paired later-period reference-correlation contrasts: primary four-component candidate minus full EW, full CW and momentum-volatility, across four windows. Paired circular block bootstrap, block 60 calendar days, 4,999 draws, seed 20261201, same date resamples across windows. Percentile 95% intervals, centered two-sided tail probability with plus-one correction, Holm family of 12. This conditions on frozen inputs/weights/CDFs and does not validate sentiment, account for model-design selection or establish economic value. No formal significance tests for rare crisis frequencies.

Report correlation with Alternative.me and contemporaneous Bitcoin returns, persistence, coverage, component contributions, and fixed-mapping endpoint saturation. Do not infer return predictability, advance warnings or trading profitability. Trading and extended forward-return tests are separate subsequent stages.

## Verification and delivery

Independently reconstruct both composites, source alignment, coverage, mappings, crisis contributions, reported metrics and Holm correction. Assert post-cutoff perturbations cannot alter fitted references. Verify prior W90 holdout scores exactly. Create one Excel workbook, supporting CSVs and a research note. Use native editable charts and clear numeric units. Recalculate, test representative formula dependencies, inspect saved formulas/caches and visually review every worksheet. Native Excel behavior is not claimed without opening it there.
