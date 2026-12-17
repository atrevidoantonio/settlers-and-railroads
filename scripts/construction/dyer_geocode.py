import json, math, sys, pandas as pd
sys.path.insert(0, sys.argv[1]); from dyer_spec import SPEC
g = pd.read_pickle(sys.argv[2]).drop_duplicates('feature_id').set_index('feature_id')
posts = pd.read_csv(sys.argv[3]); combined = pd.read_csv(sys.argv[4]).set_index('id')
def km(a, b, c, d):
    r = math.radians; h = math.sin(r(c - a) / 2) ** 2 + math.cos(r(a)) * math.cos(r(c)) * math.sin(r(d - b) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))
out = {}
for k, s in SPEC.items():
    if s is None:
        out[k] = None; continue
    if s[0] in ('G', 'GH', 'GM'):
        r = g.loc[str(s[1])]; la, lo = float(r.prim_lat_dec), float(r.prim_long_dec)
        lab = f'GNIS feature {s[1]}, {r.feature_name}'
        if s[0] == 'G': c, u = lab, s[2]
        elif s[0] == 'GH': c, u = lab + ', mouth', s[2]
        else:
            sa, so = float(r.source_lat_dec), float(r.source_long_dec)
            u = max(5, round(km(la, lo, sa, so) / 2, 1)); la, lo = (la + sa) / 2, (lo + so) / 2
            c = lab + ', midpoint of mouth and source'
    elif s[0] == 'POST':
        r = posts[(posts.name == s[1]) & posts.latitude.notna()].iloc[0]; la, lo, u = r.latitude, r.longitude, s[2]
        c = f'Army posts gazetteer, {s[1]}'
    elif s[0] == 'ROW':
        r = combined.loc[s[1]]; la, lo, u = r.latitude, r.longitude, s[2]
        c = f'location of the Wikipedia entry “{r.place}”'
    out[k] = dict(lat=round(float(la), 4), lon=round(float(lo), 4), u=u, c=c)
if len(sys.argv) > 6:
    for r in pd.read_csv(sys.argv[6]).itertuples():
        out[r.dyer_id] = dict(lat=round(r.latitude, 4), lon=round(r.longitude, 4), u=r.uncertainty_km, c=r.basis, m='d')
json.dump(out, open(sys.argv[5], 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print(sum(v is not None for v in out.values()), 'placed', sum(v is None for v in out.values()), 'not found')
