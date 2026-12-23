"""Publication views of frozen provider comparisons, with explicit exclusions."""
import itertools
import numpy as np
import pandas as pd

EXCLUDED = 'Bitcoin Magazine Pro'
APPROXIMATE = 'CoinGlass chart'
SELECTED = [
    ('Alternative.me','BitDegree'),
    ('Alternative.me','CoinCodex'),
    ('CoinMarketCap','CoinStats'),
    ('Alternative.me','CFGI.io'),
    ('Alternative.me','CoinGlass chart'),
    ('Alternative.me','Adalytica'),
    ('Alternative.me','CNN Fear and Greed'),
    ('Alternative.me','CNN VIX component'),
    ('CNN Fear and Greed','CNN VIX component'),
]

def build_views(tables):
    manifest=tables['provider_manifest']
    names=manifest.provider.tolist()
    if EXCLUDED in names:raise ValueError('Unverified BMP must not enter publication comparisons')
    values=tables['provider_values']
    if values.duplicated(['provider','date']).any():raise ValueError('Duplicate provider-date keys')
    if set(values.provider)!=set(names):raise ValueError('Provider values and manifest differ')
    pairs=tables['identity_pairs']
    lookup={frozenset([r.provider_a,r.provider_b]):r for r in pairs.itertuples(index=False)}
    if len(lookup)!=len(names)*(len(names)-1)//2:raise ValueError('Incomplete or duplicate pairs')
    views={}
    for prefix,current in [('publication',names),('without_chart',[n for n in names if n!=APPROXIMATE])]:
        rows=[];counts=[]
        for a in current:
            cr={'provider':a};nr={'provider':a}
            v=values.loc[values.provider.eq(a),'value'].to_numpy(float)
            for b in current:
                if a==b:
                    cr[b]=1.0 if len(v)>1 and np.std(v)>1e-14 else np.nan
                    nr[b]=len(v)
                else:
                    r=lookup[frozenset([a,b])]
                    cr[b]=r.pearson;nr[b]=int(r.n)
            rows.append(cr);counts.append(nr)
        views[prefix+'_correlations']=pd.DataFrame(rows)
        views[prefix+'_overlap_counts']=pd.DataFrame(counts)
    selected=[]
    for a,b in SELECTED:
        r=lookup[frozenset([a,b])]
        # Absolute differences and exact counts are symmetric; signed/affine
        # fields are not relabeled when a pair's original order differs.
        selected.append(dict(provider_a=a,provider_b=b,n=int(r.n),first=r.first,last=r.last,
                             pearson=r.pearson,exact_matches=int(r.exact_matches),
                             maximum_absolute_difference=r.maximum_absolute_difference,
                             approximate=bool(r.approximate),short_overlap=bool(r.short_overlap)))
    views['selected_publication_pairs']=pd.DataFrame(selected)
    return views
