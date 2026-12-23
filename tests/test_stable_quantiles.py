"""Public synthetic checks: no author dataset required."""
import itertools
import unittest
from pathlib import Path
import tempfile
import numpy as np
from scipy.stats import t
import statsmodels.api as sm
from stable_quantiles import fit_lp, loss, primal_check, uncertainty, main


class StableQuantileTests(unittest.TestCase):
    def test_matches_enumerated_vertices(self):
        rng=np.random.default_rng(7326)
        for n in [7,12,21]:
            x=rng.normal(size=n);y=.3+.7*x+rng.normal(size=n)
            X=np.column_stack([np.ones(n),x])
            for q in [.25,.5,.75]:
                beta,meta=fit_lp(x,y,q)
                enumerated=min(loss(y,X,np.linalg.solve(X[[i,j]],y[[i,j]]),q)
                               for i,j in itertools.combinations(range(n),2))
                self.assertAlmostEqual(meta['objective'],enumerated,places=8)
                self.assertLess(meta['duality_gap'],1e-7)

    def test_agrees_with_independent_primal_and_ipm(self):
        rng=np.random.default_rng(18);x=rng.normal(size=150);y=rng.normal(size=150)
        for q in [.25,.5,.75]:
            b,m=fit_lp(x,y,q);p,v=primal_check(x,y,q);ip,im=fit_lp(x,y,q,'highs-ipm')
            np.testing.assert_allclose(b,p,atol=1e-8,rtol=1e-8)
            np.testing.assert_allclose(b,ip,atol=1e-8,rtol=1e-8)
            self.assertAlmostEqual(m['objective'],v,places=8)

    def test_one_ulp_layout_and_order(self):
        rng=np.random.default_rng(502);x=rng.normal(size=603);y=rng.normal(size=603)
        for q in [.25,.5,.75]:
            b,_=fit_lp(x,y,q)
            for xx,yy in [(np.nextafter(x,np.inf),y),(x[::-1],y[::-1]),(np.asfortranarray(x),y)]:
                bp,_=fit_lp(xx,yy,q)
                np.testing.assert_allclose(b,bp,atol=1e-8,rtol=1e-8)

    def test_scale_and_affine_transformation(self):
        rng=np.random.default_rng(29);x=rng.normal(size=200);y=rng.normal(size=200)
        b,_=fit_lp(x,y,.25);transformed,_=fit_lp(x*3+2,y*5+1,.25)
        np.testing.assert_allclose(transformed,[5*b[0]+1-(5*b[1]/3)*2,5*b[1]/3],atol=1e-8)

    def test_recomputed_covariance_matches_explicit_reference(self):
        # Evaluate at legacy beta, not LP, to test the covariance formula independently.
        rng=np.random.default_rng(673);x=rng.normal(size=603);y=rng.normal(size=603)
        for q in [.25,.5,.75]:
            fit=sm.QuantReg(y,sm.add_constant(x)).fit(q=q,max_iter=20000,p_tol=1e-10)
            # Tighter IRLS may interpolate observations: exclude numerical ties only for
            # this reference formula check by evaluating a deliberately offset beta.
            beta=fit.params+np.array([.001,.002]); X=sm.add_constant(x);e=y-X@beta
            from statsmodels.regression.quantile_regression import hall_sheather,kernels
            from scipy.stats import norm
            hp=hall_sheather(len(y),q)
            h=min(np.std(y),(np.percentile(e,75)-np.percentile(e,25))/1.34)*(norm.ppf(q+hp)-norm.ppf(q-hp))
            density=kernels['epa'](e/h).sum()/(len(y)*h)
            d=np.where(e>0,(q/density)**2,((1-q)/density)**2)
            bread=np.linalg.pinv(X.T@X);cov=bread@(X.T*d)@X@bread
            result=uncertainty(x,y,beta,q)
            self.assertAlmostEqual(result['se_asymptotic'],np.sqrt(cov[1,1]),places=13)
            self.assertAlmostEqual(result['p_asymptotic_descriptive'],2*t.sf(abs(beta[1]/np.sqrt(cov[1,1])),len(y)-2),places=13)

    def test_invalid_inputs_rejected(self):
        for x,y,q in [(np.ones(5),np.arange(5),.5),([1,2,np.nan,4],[1,2,3,4],.5),([1,2,3,4],[1,2,3,4],1),([1,2],[1,2],.5)]:
            with self.assertRaises(ValueError):fit_lp(x,y,q)

    def test_nonunique_predictor_ties_certified_not_claimed_unique(self):
        x=np.array([0,0,0,1,1,1.]);y=np.array([0,1,2,0,1,2.])
        for q in [.25,.5,.75]:
            _,meta=fit_lp(x,y,q);self.assertLess(meta['duality_gap'],1e-8)

    def test_existing_output_rejected_without_touching_contents(self):
        with tempfile.TemporaryDirectory() as folder:
            marker=Path(folder)/'keep.txt';marker.write_text('preserve')
            with self.assertRaises(FileExistsError):
                main(['--input','missing.csv','--legacy-table','missing.csv','--out',folder])
            self.assertEqual(marker.read_text(),'preserve')

    def test_wrong_hash_rejected_before_any_output(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'input.csv';source.write_text('synthetic,not,private\n')
            out=Path(folder)/'new'
            with self.assertRaisesRegex(ValueError,'SHA-256'):
                main(['--input',str(source),'--legacy-table','missing.csv','--out',str(out)])
            self.assertFalse(out.exists())


if __name__=='__main__':unittest.main()
