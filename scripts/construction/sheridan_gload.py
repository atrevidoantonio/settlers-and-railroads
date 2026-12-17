import pandas as pd,os,re
G=os.environ['HOME']+'/mnt/Great Sioux Nation/data/gnis/MainDomestic_20210825/'
cols=["FEATURE_ID","FEATURE_NAME","FEATURE_CLASS","STATE_ALPHA","COUNTY_NAME","PRIM_LAT_DEC","PRIM_LONG_DEC","SOURCE_LAT_DEC","SOURCE_LONG_DEC"]
def load(states='KS CO NM TX OK MT WY ND SD NE ID AZ'):
    fr=[pd.read_csv(G+f'{s}_Features_20210825.txt',sep='|',dtype=str,encoding='utf-8-sig',usecols=cols) for s in states.split()]
    g=pd.concat(fr)
    for c in cols[5:]: g[c]=pd.to_numeric(g[c],errors='coerce')
    g['key']=g.FEATURE_NAME.str.lower()
    return g
