# Fixed-weight volume diagnostic

This protocol is fixed before running the new calculation. It extends, rather than replaces, the archived crisis analysis.

## Scope

Reduced market-and-behavioral CW index, 90-day normalization, original retained component inputs. Calibration: Sample A, 1 November 2021 to 26 August 2026. Event dates: LUNA, 11 May 2022, and FTX, 8 November 2022. The original Sample A calibration remains retrospective. These are not out-of-sample forecasts or independent validation of sentiment.

## Input and prerequisite

Use the original frozen prepared input with SHA-256 0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc, and the public Binance spot daily dataset with SHA-256 8e013cd7929bcca674f452bf690699c50f1068d18d9eeeaee2bca5ac78ac9278. First reproduce all six archived event results and 26 component-weight records using the existing portable reproducer. Do not modify source inputs or previous results.

## Prespecified calculations

1. Fit the original nine-component CW coefficients once using the archived rule: absolute Spearman correlation with absolute next-day log returns on Sample A stress dates, defined by the 90th percentile of next-day absolute returns. Minimum 30 paired stress observations per component.
2. Freeze those coefficients and the original component directions. Preserve the retained normalized input columns without recalculating them.
3. Define the baseline availability denominator D(t) as the sum of the frozen weights of observed original components on date t. A missing component is not a neutral observation. Contributions of observed components are direction times normalized component times frozen weight divided by D(t). Missing contributions remain missing in detailed output. The aggregate is missing if D(t) is zero.
4. Original: sum the observed baseline contributions.
5. Fixed-effective-weight exclusion: subtract the unsigned-volume contribution, preserving D(t). This is a zero-contribution counterfactual, not a unit-sum renormalized index. The remaining effective coefficients are unchanged.
6. Fixed-weight replacement: replace only that contribution with the Binance spot taker-buy quote share, standardized using its trailing 90 daily observations (sample standard deviation, minimum 90). Its sign is positive and its coefficient is the original unsigned-volume coefficient. Preserve D(t) and all other contributions. Report a replacement only where baseline volume and the replacement are both observed.
7. Separately label conventional deletion sensitivity: drop unsigned volume, retain relative baseline weights of the other components, and divide by their available total weight. This changes all remaining effective coefficients, so it is not the pure additive exclusion test.
8. Primary comparison uses unranked composite values. For a common percentile scale, compare every variant's value at t with the same baseline raw-score history through and including t, using 100 times the fraction of finite baseline observations less than or equal to that value. Do not use each counterfactual's own history for the primary comparison. This empirical-CDF convention includes all ties, unlike an average-rank convention. Preserve the archived own-history average-rank results separately for comparison.
9. Use all available baseline history before each event, including pre-Sample A history, consistently with the archived ranking procedure. Future observations do not enter the ranking reference, although the frozen coefficients themselves use retrospective Sample A outcomes.
10. Report missingness and available-weight coverage, component contributions, exact additivity checks, event summaries and waterfall charts. No threshold optimization, inference of investor motives, trading-performance claims or public upload is part of this block.

## Checks

Validate input identities, unique daily dates, numerical finiteness, share bounds and exact alignment. Reproduce archived results to tolerance 1e-10. Verify baseline aggregation and every counterfactual by independent summation, unchanged non-volume contributions and matching-date comparisons. Test empirical-CDF ties and boundaries, zero denominators, and unavailable replacement values. Check source hashes again after execution. Record output hashes and dependency versions.

## Presentation

Scientific research analysis for the author and supervisor. Results and figures are provisional empirical additions, not revised manuscript claims. A compact Excel workbook will expose component inputs, frozen coefficients, the availability denominator, formulas and event results. Machine-readable CSV outputs retain full precision. Figures use a common vertical scale across the two crises. Do not infer redistribution permission for the full input from permission to analyze it locally.
