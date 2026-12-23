"""Publication exclusions must never change any other pair's observations."""
import itertools
import unittest
import numpy as np
import pandas as pd
import provider_checks as p
import provider_publication_views as v

class PublicationViewsTests(unittest.TestCase):
    def fixture(self):
        names=list(dict.fromkeys(n for pair in v.SELECTED for n in pair))
        values=[];pairs=[]
        dates=pd.date_range('2026-08-01',periods=4)
        for i,n in enumerate(names):
            values.extend(dict(provider=n,date=d,value=float(k+i)) for k,d in enumerate(dates))
        for a,b in itertools.combinations(names,2):
            i,j=names.index(a),names.index(b)
            pairs.append(p.pair_record(a,b,np.arange(4.)+i,np.arange(4.)+j,dates[0],dates[-1]))
        return {'provider_manifest':pd.DataFrame({'provider':names}),
                'provider_values':pd.DataFrame(values),'identity_pairs':pd.DataFrame(pairs)}

    def test_bmp_rejected(self):
        t=self.fixture()
        t['provider_manifest']=pd.DataFrame({'provider':t['provider_manifest'].provider.tolist()+[v.EXCLUDED]})
        with self.assertRaisesRegex(ValueError,'BMP'):v.build_views(t)

    def test_sensitivity_preserves_all_retained_pairs(self):
        t=self.fixture();o=v.build_views(t)
        a=o['publication_correlations'].set_index('provider')
        b=o['without_chart_correlations'].set_index('provider')
        self.assertNotIn(v.APPROXIMATE,b.index)
        pd.testing.assert_frame_equal(a.loc[b.index,b.columns],b)
        a=o['publication_overlap_counts'].set_index('provider')
        b=o['without_chart_overlap_counts'].set_index('provider')
        pd.testing.assert_frame_equal(a.loc[b.index,b.columns],b)
        self.assertEqual(len(o['selected_publication_pairs']),9)

    def test_duplicate_date_rejected(self):
        t=self.fixture();t['provider_values']=pd.concat([t['provider_values'],t['provider_values'].iloc[:1]])
        with self.assertRaisesRegex(ValueError,'Duplicate'):v.build_views(t)

    def test_missing_pair_rejected(self):
        t=self.fixture();t['identity_pairs']=t['identity_pairs'].iloc[1:]
        with self.assertRaisesRegex(ValueError,'Incomplete'):v.build_views(t)

if __name__=='__main__':unittest.main()
