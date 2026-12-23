# Investment extension: protocol fixed before calculating strategy performance

## Scope and provenance

This block extends the investment tests requested in the supervisor's latest letter. It does not change the manuscripts, previous outputs, input data or public repository. The existing holdout has already been examined. The new rules are fixed before this extension is run, but the exercise is not a fresh independent validation or a preregistered study.

Use the original prepared input, SHA-256 `0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc`. Main construction: full baseline with 12 retained components, without the Sample B futures taker-buy component, W = 90. Compare original Alternative.me CFGI, family-balanced EW, stress-informed CW, PCA, and the simple average of positive momentum and negative volatility. Do not introduce the new retrospective spot crisis variant into investment tests.

## Frozen calibration and scales

- CW estimation: 1 November 2021 through 31 December 2024, absolute Spearman correlation with absolute next-day log returns on the top-decile stress dates. The last training predictor cannot use a return after the cutoff. Require 30 valid stress pairs per component.
- PCA follows the retained code: training begins after the 90-day warmup, complete-case standardized direction-adjusted inputs, first principal component, sign aligned with training EW. Freeze means, standard deviations and loadings.
- Reproduce the archived W = 90 EW/CW/PCA median-switching results with zero cash yield and 10-basis-point costs before extending the strategies. Independently compare fitted CW and PCA parameters to the archived reference.
- For the new threshold rules, map EW/CW/PCA/momentum-volatility raw values to 0–100 using their empirical CDF on the same complete common training dates, from 30 January 2022 through the cutoff. Freeze these reference distributions. Use the fraction of training values at or below the current value. Do not update the reference with holdout observations or optimize the mapping. Report common training N and calendar bounds.
- Preserve the original Alternative.me 0–100 values, without percentile transforming the commercial series. The ordinal meanings are not independently validated as equivalent psychological constructs.
- Legacy median-switching replication uses the original method-specific available training observations, not the new common-date percentile mapping.

## Evaluation and timing

- Identical 600 daily portfolio returns, 4 January 2025 through 26 August 2026, matching the retained investment evaluation period. No gaps may be silently dropped. This is a subset of the previously examined 603-date chronological holdout.
- Main timing: signal dated t, execution at the close of t+1, first earned close-to-close return ending t+2. Thus a return dated u uses a signal dated u−2. Additional-delay sensitivity uses u−3. All methods and passive comparisons use the same return dates.
- No leverage, short sales, derivatives, borrowing, taxes or market-impact model. Start with one unit of cash capital. Charge entry and terminal liquidation costs. Treat frozen retrospective source series as research inputs, not proof of point-in-time availability. Publication delays and revisions remain limitations.

## Strategy grid

Five indices × four rules × three rebalancing schedules = 60 primary strategy definitions. Present the whole grid, not only a winning combination.

- Hysteresis at 20/80, 25/75 and 35/65: target 100% Bitcoin at or below the lower cutoff, 0% at or above the upper cutoff, otherwise preserve the previous binary state. Initial binary state is cash. Update only on scheduled execution dates. Report a separately labeled initial-Bitcoin-state sensitivity under the primary cash/cost/timing assumptions, without choosing between states based on results.
- Gradual rule: target Bitcoin weight `clip((75 − score)/50, 0, 1)`. It is 100% at scores of 25 or below and zero at 75 or above. Rebalance only on scheduled dates. No optimized slope, threshold or step size.
- Daily execution, weekly Monday-close execution, or first-calendar-day-of-month close execution. All schedules allow the initial execution at the common initial close on 3 January 2025. Thereafter the scheduled calendar applies. Bitcoin trades every calendar day. On unscheduled days do not reset the target: let Bitcoin/cash weights drift with realized returns.
- The designated central specification is 25/75 hysteresis, daily, for all five methods. It is selected before this extension is run. The other two hysteresis bands and gradual rule are planned comparisons, not retrospective optimization.

## Cash, costs and passive controls

- Obtain historical SOFR directly from the Federal Reserve Bank of New York official API, covering December 2024 through the evaluation end. Preserve the downloaded response, retrieval information and hash. This supplements, not replaces, the original input.
- Main cash proxy: latest SOFR observation published by the previous calendar close, using the following observed SOFR business date as publication date. Convert the percentage annual quote to a one-day return using ACT/360. Carry the latest available published rate over weekends/holidays. Daily accrual is a lagged SOFR proxy, not the official SOFR Index, a directly tradable instrument, or a guaranteed retail deposit return. It assumes access to the proxy yield and no additional cash-product fee.
- Cash sensitivities: zero yield and the lagged SOFR quote less 100 basis points, floored at zero. Never invent missing SOFR observations or fill them using future publication dates.
- Main one-way trading friction: 10 basis points fee plus 5 basis points assumed slippage. These are scenario assumptions, not estimates of an exchange's realized bid-ask spread. Show total one-way friction of 0, 10, 15, 25 and 50 basis points. Split fees and slippage only where a decomposition is explicitly specified (main: 10/5, 10: 10/0, 25: 10/15, 50: 10/40, zero: 0/0).
- Apply costs to actual traded notional, solve post-cost target weights exactly, and let weights drift when not rebalanced. Costs apply on both buys and sells, including initial entry and final liquidation. Report both turnover and monetary costs as fractions of initial capital.
- Fixed passive controls: Bitcoin buy-and-hold, daily rebalanced 25/75, 50/50 and 75/25 Bitcoin/cash, and cash. Apply identical dates, yields and applicable execution costs.
- For each strategy, additionally calculate a daily rebalanced constant Bitcoin-weight portfolio with its realized average pre-return Bitcoin exposure. This uses information from the evaluation period and is explicitly an ex-post exposure diagnostic, not an investable ex-ante rule. Recompute the diagnostic for each sensitivity.
- Evaluate the full cross-product of the 60 definitions, five cost assumptions, three cash assumptions and two signal delays. Do not select a favorable cost/cash/delay case as the main result. Initial-state sensitivities are separate, under main assumptions only.

## Metrics and uncertainty

Report cumulative return, CAGR, annualized daily volatility (365 days), Sharpe based on daily excess returns over the scenario's cash return, Sortino using the lower partial second moment of those excess returns over all days, maximum drawdown including the initial capital, Calmar (CAGR / absolute maximum drawdown), one-way turnover, mean pre-return Bitcoin exposure, number of nonzero executed orders including final liquidation, and total fee/slippage payments divided by initial capital. When a denominator is zero, report the ratio as unavailable rather than infinity or a fabricated zero. Sharpe annualization is descriptive, not a serial-correlation-adjusted significance test.

Also report differences from buy-and-hold, daily 50/50 and the ex-post matched-exposure control. Under main assumptions only, calculate paired circular moving-block bootstrap intervals for the annualized arithmetic mean daily net-return difference versus the matched-exposure control: block length 60 days, 4,999 draws, fixed seed 20261130. Use centered two-sided bootstrap p-values with a +1 correction and Holm adjustment over the 60 comparisons. These intervals condition on the estimated model, chosen rules and realized strategy/control paths. They do not refit models or capture strategy-selection uncertainty. Report exploratory status.

## Verification and deliverables

Validate source hashes before/after, daily dates, finite signals and returns, index scale bounds, CW/PCA reference agreement, archived median results, training-parameter invariance to changed post-cutoff data, trailing normalization checks, and exact execution-date alignment. Test pure cash, zero-cost accounting, buy-and-hold entry/exit costs, round trips, portfolio conservation, drift on unscheduled days, threshold ties, neutral hysteresis, missing signals and terminal liquidation. Cross-check selected full backtests against an independent units-and-cash implementation.

Save the protocol, analysis source, all performance metrics, primary daily paths, calibration parameters, aligned SOFR proxy and source attribution, paired comparison statistics, figures and a compact Excel workbook with native editable wealth/drawdown charts. Document that complex strategy simulation runs outside Excel. The workbook must distinguish imported simulation outputs from recalculating summary formulas. Do not upload the full private input or claim the remaining supervisor requests have all been completed.
