"""All-row objective audit and change ledger for the separate LP candidate."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from stable_quantiles import tasks, sha, INPUT_SHA256, loss, HORIZONS, QUANTILES


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,required=True);p.add_argument('--legacy-table',type=Path,required=True)
    p.add_argument('--candidate',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--author-archive-table',type=Path)
    args=p.parse_args()
    if args.out.exists():raise FileExistsError(args.out)
    assert sha(args.input)==INPUT_SHA256
    source=pd.read_csv(args.legacy_table,float_precision='round_trip',low_memory=False)
    fits=pd.read_csv(args.candidate/'quantile_lp_results.csv',index_col='source_row',float_precision='round_trip')
    verification=json.loads((args.candidate/'verification.json').read_text())
    assert sha(args.legacy_table)==verification['input_hashes']['legacy_table']
    assert sha(args.candidate/'quantile_lp_results.csv')==verification['outputs']['quantile_lp_results.csv']
    data=pd.read_csv(args.input,parse_dates=['date']);records=[]
    for key,x,targets,rows,independent in tasks(data,source):
        for h in HORIZONS:
            y=targets[h];valid=np.isfinite(x)&np.isfinite(y);xx,yy=x[valid],y[valid]
            X=np.column_stack([np.ones(len(xx)),xx])
            for q in QUANTILES:
                row=rows[(h,q)];before=source.loc[row];after=fits.loc[row]
                intercept=float(np.quantile(yy-float(before.beta)*xx,q,method='inverted_cdf'))
                previous_loss=loss(yy,X,np.array([intercept,float(before.beta)]),q)
                current_loss=loss(yy,X,after[['intercept','beta']].to_numpy(float),q)
                assert abs(current_loss-after.objective)<1e-10
                assert previous_loss-current_loss>=-1e-8*max(1,current_loss)
                records.append(dict(source_row=row,method=before.method,scope=before.scope,
                                    horizon=h,quantile=q,legacy_conditional_minimum_loss=previous_loss,
                                    lp_loss=current_loss,loss_improvement=previous_loss-current_loss,
                                    old_beta=float(before.beta),lp_beta=float(after.beta),
                                    legacy_descriptive_p=float(before.p_asymptotic_descriptive),
                                    lp_descriptive_p=float(after.p_asymptotic_descriptive)))
    table=pd.DataFrame(records).sort_values('source_row')
    assert len(table)==46140
    table['nominal_crossing']=(table.legacy_descriptive_p<.05)!=(table.lp_descriptive_p<.05)
    crossing=table[table.nominal_crossing]
    report=dict(rows=len(table),all_lp_losses_no_greater_than_conditional_legacy_minimum=True,
                maximum_objective_improvement=float(table.loss_improvement.max()),
                objective_improvements_over_1e_8=int(table.loss_improvement.gt(1e-8).sum()),
                nominal_crossings=len(crossing),crossings_by_method=crossing.method.value_counts().to_dict(),
                crossings_to_below_05=int((crossing.lp_descriptive_p<.05).sum()),
                crossings_to_above_or_equal_05=int((crossing.lp_descriptive_p>=.05).sum()),
                uncertainty_convention_sensitivity='Not a block-bootstrap or calendar-HAC test. Numerical zero residuals use an explicitly fixed covariance branch.',
                limitations='All-row objective audit reconstructs the same builder inputs. Independent primal/IPM checks cover the prespecified 54 fits, not all fits.')
    if args.author_archive_table:
        author=pd.read_csv(args.author_archive_table,float_precision='round_trip',low_memory=False)
        assert list(author)==list(source) and len(author)==len(source)
        for c in ['strategy_id','scope','test']:pd.testing.assert_series_equal(author[c],source[c])
        idx=fits.index;cross=(author.loc[idx,'p_asymptotic_descriptive']<.05)!=(fits.p_asymptotic_descriptive<.05)
        report['author_archive_comparison']=dict(sha256=sha(args.author_archive_table),nominal_p_crossings=int(cross.sum()),maximum_beta_change=float(np.max(abs(author.loc[idx,'beta']-fits.beta))))
    args.out.mkdir(parents=True,exist_ok=False)
    table.to_csv(args.out/'all_row_objective_audit.csv',index=False)
    (args.out/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
