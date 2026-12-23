"""Separate LP quantile candidate. Does not replace the historical IRLS release."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time

import numpy as np
import pandas as pd
from scipy.optimize import linprog
from scipy.sparse import csr_matrix, eye, hstack
from scipy.stats import norm, t

INPUT_SHA256 = '0a07ba4e54987a3d44c086adcb1fe019d6743c3378a28a5cf43f7945a526b9cc'
OPTIONS = {'dual_feasibility_tolerance': 1e-9, 'primal_feasibility_tolerance': 1e-9}
DROPS = ['github_commits', 'volume_usd_proxy', 'wikipedia_views_bitcoin', 'usdt_dominance', 'liquidation_proxy']
QUANTILES = [.25, .5, .75]
HORIZONS = [1, 7, 30, 60, 90]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def loss(y, X, beta, q):
    e = y - X @ beta
    return float(np.where(e >= 0, q * e, (q - 1) * e).sum())


def fit_lp(x, y, q, method='highs-ds'):
    x, y = np.asarray(x, float), np.asarray(y, float)
    if x.ndim != 1 or y.shape != x.shape or len(x) < 4 or not 0 < q < 1:
        raise ValueError('Invalid quantile regression dimensions or quantile')
    if not np.isfinite(x).all() or not np.isfinite(y).all() or np.ptp(x) < 1e-12:
        raise ValueError('Missing, nonfinite, or constant predictor')
    X = np.column_stack([np.ones(len(x)), x])
    fit = linprog(-y, A_eq=X.T, b_eq=np.zeros(2), bounds=(q - 1, q),
                  method=method, options=OPTIONS)
    if not fit.success:
        raise RuntimeError(f'Quantile LP failed: {fit.message}')
    beta = -fit.eqlin.marginals
    objective = loss(y, X, beta, q)
    dual_objective = float(y @ fit.x)
    dual_residual = float(np.max(np.abs(X.T @ fit.x)))
    bound_error = max(0., float(np.max(fit.x - q)), float(np.max(q - 1 - fit.x)))
    gap = abs(objective - dual_objective)
    if gap > 1e-7 * max(1., objective) or dual_residual > 1e-7 or bound_error > 1e-8:
        raise RuntimeError(f'Uncertified quantile solution: gap={gap}, residual={dual_residual}')
    return beta, dict(objective=objective, dual_objective=dual_objective,
                      duality_gap=gap, dual_residual=dual_residual, bound_error=bound_error,
                      solver_iterations=int(fit.nit))


def uncertainty(x, y, beta, q):
    """Explicit statsmodels 0.14.6 robust kernel formula, evaluated at LP beta.

    Numerical zero convention is specified here and in the protocol. No IRLS
    covariance is reused. These p-values are descriptive, not dependence-robust.
    """
    X = np.column_stack([np.ones(len(x)), x]); n = len(y)
    e = y - X @ beta
    z = norm.ppf(q)
    hprob = n**(-1 / 3) * norm.ppf(.975)**(2 / 3) * (
        1.5 * norm.pdf(z)**2 / (2 * z*z + 1))**(1 / 3)
    if not 0 < q - hprob < q + hprob < 1:
        raise ValueError('Insufficient sample for Hall-Sheather bandwidth')
    iqr = np.percentile(e, 75) - np.percentile(e, 25)
    bandwidth = min(np.std(y), iqr / 1.34) * (norm.ppf(q + hprob) - norm.ppf(q - hprob))
    if not np.isfinite(bandwidth) or bandwidth <= 0:
        raise ValueError('Undefined residual density bandwidth')
    u = e / bandwidth
    density = np.sum(.75 * (1 - u*u) * (np.abs(u) <= 1)) / (n * bandwidth)
    if not np.isfinite(density) or density <= 0:
        raise ValueError('Undefined residual density')
    zero_tol = 1e-9 * max(1., float(np.max(np.abs(y))))
    d = np.where(e > zero_tol, (q / density)**2, ((1 - q) / density)**2)
    bread = np.linalg.pinv(X.T @ X)
    covariance = bread @ (X.T * d) @ X @ bread
    se = float(np.sqrt(covariance[1, 1]))
    p = float(2 * t.sf(abs(beta[1] / se), n - 2))
    return dict(se_asymptotic=se, p_asymptotic_descriptive=p,
                bandwidth=bandwidth, residual_density=density,
                numerical_zero_residuals=int((np.abs(e) <= zero_tol).sum()))


def primal_check(x, y, q):
    X = np.column_stack([np.ones(len(x)), x]); n = len(y)
    matrix = hstack([csr_matrix(X), eye(n), -eye(n)], format='csr')
    fit = linprog(np.r_[np.zeros(2), np.full(n, q), np.full(n, 1-q)],
                  A_eq=matrix, b_eq=y, bounds=[(None, None)]*2 + [(0, None)]*(2*n),
                  method='highs-ds', options=OPTIONS)
    if not fit.success:
        raise RuntimeError(f'Independent primal failed: {fit.message}')
    return fit.x[:2], loss(y, X, fit.x[:2], q)


def solve_job(task):
    key, x, targets, row_numbers, independent = task
    records = []; max_beta_delta = max_se_delta = max_p_delta = 0.
    xperturbed = np.nextafter(x, np.inf)
    for h in HORIZONS:
        y = targets[h]; valid = np.isfinite(x) & np.isfinite(y)
        xx, yy = x[valid], y[valid]
        for q in QUANTILES:
            row = row_numbers[(h, q)]
            beta, meta = fit_lp(xx, yy, q)
            uncertainty_result = uncertainty(xx, yy, beta, q)
            bp, mp = fit_lp(xperturbed[valid], yy, q)
            up = uncertainty(xperturbed[valid], yy, bp, q)
            bd = float(np.max(np.abs(beta-bp)))
            sd = abs(uncertainty_result['se_asymptotic']-up['se_asymptotic'])
            pdiff = abs(uncertainty_result['p_asymptotic_descriptive']-up['p_asymptotic_descriptive'])
            max_beta_delta=max(max_beta_delta,bd); max_se_delta=max(max_se_delta,sd); max_p_delta=max(max_p_delta,pdiff)
            result = dict(source_row=row, n=len(yy), intercept=float(beta[0]), beta=float(beta[1]),
                          **meta, **uncertainty_result, one_ulp_beta_delta=bd,
                          one_ulp_se_delta=sd, one_ulp_p_delta=pdiff,
                          one_ulp_duality_gap=mp['duality_gap'])
            if row in independent:
                other, othermeta = fit_lp(xx, yy, q, method='highs-ipm')
                primal, primal_loss = primal_check(xx, yy, q)
                result.update(independent_ipm_beta_delta=float(np.max(np.abs(beta-other))),
                              independent_ipm_objective_delta=abs(meta['objective']-othermeta['objective']),
                              independent_primal_beta_delta=float(np.max(np.abs(beta-primal))),
                              independent_primal_objective_delta=abs(meta['objective']-primal_loss))
                assert result['independent_ipm_objective_delta'] < 1e-7*max(1,meta['objective'])
                assert result['independent_primal_objective_delta'] < 1e-7*max(1,meta['objective'])
            records.append(result)
    return records


def tasks(data, table):
    import scripts.build_cw_index_versions as b
    from reproduction.test_out_of_sample import fit_weights
    from reproduction.test_pca_momentum_baselines import fit_pca, apply_pca
    quantiles = table[table.test.eq('quantile')]
    independent = set(map(int, quantiles.index[::997])) | {147279,136330,73,45451,92677,126745,1044}
    targets = {h:data.log_return.rolling(h).sum().shift(-h).to_numpy() for h in HORIZONS}
    # Cache one setting/scope calibration across EW/CW/PCA without changing builder arithmetic.
    cached = {}
    for (sid, scope), group in quantiles.groupby(['strategy_id','scope'], sort=False):
        r=group.iloc[0]; w=int(r.window)
        begin = pd.Timestamp('2025-01-01') if scope=='fixed_training_holdout' else pd.Timestamp(b.SAMPLES[r['sample']])+pd.Timedelta(days=90)
        use=data.date.between(begin,'2026-08-26').to_numpy()
        if r.method=='cfgi':
            values=data.cfgi
        else:
            cachekey=(r['sample'],r.version,int(r['mask']),w,scope)
            if cachekey not in cached:
                drop={c for j,c in enumerate(DROPS) if int(r['mask']) & (1<<j)}
                families={f:{c:d for c,d in g.items() if c not in drop} for f,g in b.VERSIONS[r.version].items()}
                cut=pd.Timestamp('2024-12-31' if scope=='fixed_training_holdout' else '2026-08-26')
                weights=fit_weights(data,b.SAMPLES[r['sample']],cut,families,w,vars(b))[0]
                state=fit_pca(data,b.SAMPLES[r['sample']],cut,families,w,vars(b))
                pc=pd.Series(np.nan,index=data.index); complete=np.isfinite(data[state['columns']]).all(axis=1)
                pc.loc[complete]=apply_pca(data.loc[complete],state)
                cached[cachekey]={'ew':b.build_ew_index(data,families,w)[0],
                                  'cw':b.apply_cw_weights(data,families,w,weights),'pca':pc}
            values=cached[cachekey][r.method]
        x=values.to_numpy()[use]
        rows={(int(v.horizon),float(v['quantile'])):int(i) for i,v in group.iterrows()}
        assert len(rows)==15
        for h in HORIZONS:
            assert all(int(group[(group.horizon==h)&(group['quantile']==q)].iloc[0].n)==int((np.isfinite(x)&np.isfinite(targets[h][use])).sum()) for q in QUANTILES)
        yield (str(sid)+'|'+scope,x,{h:y[use] for h,y in targets.items()},rows,independent)
        # A group has three method paths; release the last completed setting.
        if r.method=='pca':
            cached.pop(cachekey,None)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--legacy-table',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--workers',type=int,default=4)
    args=parser.parse_args(argv)
    if args.out.exists(): raise FileExistsError('Refusing existing output directory')
    if sha(args.input)!=INPUT_SHA256: raise ValueError('Wrong frozen input SHA-256')
    if not 1<=args.workers<=8: raise ValueError('Workers must be 1 through 8')
    data=pd.read_csv(args.input,parse_dates=['date'])
    assert len(data)==3297 and data.date.diff().dropna().eq(pd.Timedelta(days=1)).all()
    table=pd.read_csv(args.legacy_table,float_precision='round_trip',low_memory=False)
    assert len(table)==172256 and table.test.eq('quantile').sum()==46140
    start=time.monotonic(); args.out.mkdir(parents=True,exist_ok=False)
    input_hashes={'prepared_input':sha(args.input),'legacy_table':sha(args.legacy_table)}
    records=[]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for j,result in enumerate(pool.map(solve_job,tasks(data,table),chunksize=1),1):
            records.extend(result)
            if j%100==0: print(f'Completed {j}/3076 groups ({len(records)} fits)',flush=True)
    fits=pd.DataFrame(records).set_index('source_row').sort_index()
    assert len(fits)==46140 and fits.index.is_unique
    expected=table.index[table.test.eq('quantile')]
    assert np.array_equal(fits.index.to_numpy(),expected.to_numpy())
    merged=table.copy()
    for c in ['beta','se_asymptotic','p_asymptotic_descriptive']:
        merged.loc[fits.index,c]=fits[c]
    # Do not relabel LP iterations as IRLS iterations or retain old convergence flags.
    merged.loc[fits.index,['iterations','iteration_limit']]=np.nan
    for c in ['intercept','objective','duality_gap','solver_iterations']:
        merged.loc[fits.index,c]=fits[c]
    merged.loc[fits.index,'quantile_solver']='HiGHS dual-simplex LP'
    for c in table.columns:
        pd.testing.assert_series_equal(table.loc[~table.test.eq('quantile'),c],merged.loc[~table.test.eq('quantile'),c])
    fits.to_csv(args.out/'quantile_lp_results.csv')
    merged.to_csv(args.out/'statistical_tests_lp_candidate.csv',index=False)
    differences=[]
    for c in ['beta','se_asymptotic','p_asymptotic_descriptive']:
        before=table.loc[fits.index,c].to_numpy(); after=fits[c].to_numpy()
        differences.append(dict(column=c,changed_rows=int((~np.isclose(before,after,atol=1e-10,rtol=1e-8)).sum()),maximum_absolute_change=float(np.max(np.abs(before-after)))))
    crosses=(table.loc[fits.index,'p_asymptotic_descriptive']<.05)!=(fits.p_asymptotic_descriptive<.05)
    crossing=table.loc[fits.index[crosses],['strategy_id','scope','horizon','quantile','p_asymptotic_descriptive']].copy()
    crossing=crossing.rename(columns={'p_asymptotic_descriptive':'legacy_descriptive_p'})
    crossing['lp_descriptive_p']=fits.loc[crossing.index,'p_asymptotic_descriptive']
    crossing.to_csv(args.out/'nominal_p_crossings.csv',index_label='source_row')
    independent=fits[fits.independent_primal_beta_delta.notna()]
    report=dict(status='separate numerical candidate, not a replacement of historical results',
                python=sys.version,platform=platform.platform(),numpy=np.__version__,pandas=pd.__version__,
                input_hashes=input_hashes,quantile_rows=len(fits),nonquantile_rows_unchanged=int(table.test.ne('quantile').sum()),
                all_fits_certified=True,max_duality_gap=float(fits.duality_gap.max()),max_dual_residual=float(fits.dual_residual.max()),
                max_one_ulp_coefficient_delta=float(fits.one_ulp_beta_delta.max()),max_one_ulp_se_delta=float(fits.one_ulp_se_delta.max()),max_one_ulp_p_delta=float(fits.one_ulp_p_delta.max()),
                one_ulp_coefficient_changes_over_1e_8=int(fits.one_ulp_beta_delta.gt(1e-8).sum()),
                independently_checked_fits=len(independent),independent_max_beta_delta=float(independent[['independent_ipm_beta_delta','independent_primal_beta_delta']].max().max()),
                independent_max_objective_delta=float(independent[['independent_ipm_objective_delta','independent_primal_objective_delta']].max().max()),
                legacy_comparison=differences,nominal_p_crossings=len(crossing),elapsed_seconds=time.monotonic()-start,
                inference_limit='Kernel-based descriptive p-values only; no time-dependence correction or multiplicity claim. LP optimum need not imply unique coefficients.',
                covariance_convention='Statsmodels 0.14.6 robust Epanechnikov/Hall-Sheather formula at LP estimate; Student-t n-2; |e| <= 1e-9*max(1,max|y|) treated as zero/non-positive.')
    assert input_hashes=={'prepared_input':sha(args.input),'legacy_table':sha(args.legacy_table)}
    report['outputs']={p.name:sha(p) for p in args.out.iterdir() if p.is_file()}
    (args.out/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2),flush=True)


if __name__=='__main__':
    main()
