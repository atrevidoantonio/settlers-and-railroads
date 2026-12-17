import json, re, sys, pathlib
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point

project = pathlib.Path(sys.argv[1])
folder = project / "data/heitman"
state_names = {"AL": "Alabama", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado", "FL": "Florida", "GA": "Georgia", "ID": "Idaho", "IL": "Illinois",
               "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri",
               "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NM": "New Mexico", "ND": "North Dakota", "SD": "South Dakota", "OK": "Oklahoma", "OR": "Oregon",
               "TX": "Texas", "UT": "Utah", "WA": "Washington", "WI": "Wisconsin", "WY": "Wyoming", "Indian Territory": "Oklahoma", "Dakota Territory": "Dakota"}
import geopandas as _states
state_names.update({row.STUSPS: row.NAME for row in _states.read_file(project / "data/boundaries/cb_2018_us_state_20m.shp").itertuples() if row.STUSPS not in state_names})
def key(name):
    name = re.sub(r"\(.*?\)|\bpost of\b|\bthe\b", "", str(name).lower())
    name = re.sub(r"\b(fort|camp|cantonment|barracks|arsenal|depot|post)\b", "", name)
    name = name.replace("philip kearny", "phil kearny").replace("mcdermitt", "mcdermit").replace("st. ", "saint ").replace("peña", "pena").replace("el dorado", "eldorado")
    return re.sub(r"[^a-z]", "", name)
def kind(name):
    found = re.search(r"\b(Fort|Camp|Cantonment|Barracks|Arsenal|Depot|Post)\b", str(name))
    return found.group(1).lower() if found else "post"

nara = pd.read_csv(folder / "nara_rg393_military_installations.csv")
nara["state"] = nara.state_or_territory.map(lambda s: state_names.get(str(s), str(s)))
nara["key"] = nara.name.map(key)
nara = nara[nara.state.isin(set(state_names.values()))]

gnis = pd.read_pickle("/tmp/gnis_all.pkl").drop_duplicates("FEATURE_ID")
gnis["lat"] = pd.to_numeric(gnis.PRIM_LAT_DEC, errors="coerce"); gnis["lon"] = pd.to_numeric(gnis.PRIM_LONG_DEC, errors="coerce")
gnis = gnis[(gnis.lat.abs() > 1) & (gnis.lon.abs() > 1)]
gnis = gnis[gnis.FEATURE_CLASS.isin(["Military", "Locale", "Park", "Building", "Area", "Civil", "Populated Place", "Cemetery"])]
gnis = gnis[gnis.FEATURE_NAME.str.contains(r"\b(?:Fort|Camp|Cantonment|Barracks)\b", regex=True)]
gnis = gnis[~gnis.FEATURE_NAME.str.contains(r"School|Church|Trail|Spring|Lake|Dam|Canal|Airport|Township|Census|Campground|Elementary|Mall|Shopping", regex=True)]
gnis["key"] = gnis.FEATURE_NAME.str.replace(r"\(historical\)|Historic Site|National Historic Site|State Historic Site|Historical Marker|Historical Monument|Historical Park|State Park|Historic District|Military Reservation|Post Cemetery|Cemetery|Ruins|^Old |^Site of ", "", regex=True).map(key)
gnis["state"] = gnis.STATE_ALPHA.map(state_names)
gnis["rank"] = gnis.FEATURE_NAME.str.contains(r"\(historical\)|Historic|Site of|^Old |Ruins|Military Reservation", regex=True).map({True: 0, False: 1}) + (gnis.FEATURE_CLASS != "Military").astype(int)

osm_rows = []
for path, label in [(folder / "sources/osm_forts.json", "OpenStreetMap"), (folder / "sources/ohm_forts.json", "OpenHistoricalMap")]:
    for element in json.load(open(path))["elements"]:
        tags = element.get("tags", {}); center = element.get("center", element)
        if "name" in tags and "lat" in center:
            osm_rows.append({"key": key(tags["name"]), "osm_name": tags["name"], "lat": center["lat"], "lon": center["lon"], "osm_source": f"{label} {element['type']}/{element['id']}",
                             "osm_start": tags.get("start_date", ""), "osm_end": tags.get("end_date", ""), "addr_state": tags.get("addr:state", "")})
osm = pd.DataFrame(osm_rows)
wikidata = pd.concat([pd.read_csv(folder / "wikidata_forts_us.csv"), pd.read_csv(folder / "wikidata_named_posts.csv")]).drop_duplicates(["item", "lat"])
wikidata = pd.concat([wikidata.assign(wikidata_name=wikidata.itemLabel)] + [wikidata.assign(wikidata_name=wikidata.aliases.fillna("").str.split("; ").str[i]) for i in range(4)])
wikidata = wikidata[wikidata.wikidata_name.fillna("") != ""].drop_duplicates(["item", "wikidata_name"])
wikidata["key"] = wikidata.wikidata_name.str.replace(r",.*$", "", regex=True).map(key)
wikidata["lat"] = pd.to_numeric(wikidata.lat, errors="coerce"); wikidata["lon"] = pd.to_numeric(wikidata.lon, errors="coerce")
wikidata = wikidata.dropna(subset=["lat"])
wikidata = wikidata[~wikidata.coordinate_sources.fillna("").str.contains("Geographic Names Information System")]

sites = pd.read_csv(folder / "army_posts_sites.csv")
sites = sites[sites.latitude.notna() & ~sites.status.astype(str).str.startswith("check")]
sites["key"] = sites.post_name.map(key)
army = pd.read_csv(folder / "army_posts.csv")
army["key"] = army.post_name.map(key)
supplement = pd.read_csv(folder / "army_posts_supplement.csv")
supplement["key"] = supplement.post_name.map(key)
places = pd.read_pickle("/tmp/gnis_all.pkl").drop_duplicates("FEATURE_ID")
places = places[places.FEATURE_CLASS == "Populated Place"]
def resolve(latitude, longitude):
    latitude, longitude = str(latitude), str(longitude)
    if latitude.startswith("gnis_place:"):
        _, name, state = latitude.split(":")
        hit = places[(places.FEATURE_NAME == name) & (places.STATE_ALPHA == state)].iloc[0]
        lat, lon = float(hit.PRIM_LAT_DEC), float(hit.PRIM_LONG_DEC)
        if longitude == "-2mi_west":
            lon -= 2 * 1.609 / (111.0 * __import__("math").cos(__import__("math").radians(lat)))
        return lat, lon
    try:
        return float(latitude), float(longitude)
    except ValueError:
        return None, None
supplement[["latitude", "longitude"]] = [resolve(a, b) for a, b in zip(supplement.latitude, supplement.longitude)]
dates_by_post = {**dict(zip(supplement.post_name, supplement.active_periods)), **{r.post_name: f"{r.active_from}-{r.active_to if str(r.active_to)[:2] in ('17', '18', '19') else 1871}" for r in army.itertuples()}}
documented_sites = pd.concat([supplement[["key", "post_name", "latitude", "longitude", "coordinate_source"]],
                              pd.DataFrame({"key": sites.key, "post_name": sites.post_name, "latitude": sites.latitude, "longitude": sites.longitude,
                                            "coordinate_source": "GNIS " + sites.gnis_name.astype(str) + sites.gnis_feature_id.map(lambda v: "" if pd.isna(v) else f" ({int(v)})") + "; confirmed against the Army 1871 figure"})],
                             ignore_index=True).dropna(subset=["latitude"])
period_labels = {"Indian Territory", "Dakota Territory"}
cross_label_states = {"AZ": ({"New Mexico"}, 1863, "Confederate Arizona was the part of New Mexico Territory south of the 34th parallel, with its capital at Mesilla (Wikipedia, Confederate Arizona, https://en.wikipedia.org/wiki/Confederate_Arizona)")}
relabeled_posts = set(supplement.loc[supplement.resolution_note.fillna("").str.contains("RG 393 guide labels this post"), "key"])
def active_overlap(periods, first, last):
    years = [int(y) for y in re.findall(r"1[789]\d\d", str(periods))]
    return bool(years) and min(years) <= last and max(years) + 1 >= first

state_shapes = gpd.read_file(project / "data/boundaries/cb_2018_us_state_20m.shp").to_crs(4326).set_index("NAME").geometry
state_shapes["Dakota"] = state_shapes["North Dakota"].union(state_shapes["South Dakota"])
state_tolerance = gpd.GeoSeries(state_shapes, crs=4326).to_crs(5070).buffer(2000).to_crs(4326)
def neighbors(state):
    return set(state_shapes.index[state_shapes.touches(state_shapes[state]) | state_shapes.intersects(state_shapes[state].buffer(0.05))]) - {state} if state in state_shapes.index else set()
def inside(lat, lon, state):
    return state in state_tolerance.index and state_tolerance[state].contains(Point(lon, lat))

records = []
for post in nara.itertuples():
    states = {post.state} | ({"North Dakota", "South Dakota", "Wyoming", "Montana"} if post.state == "Dakota" else set())
    record = {"name": post.name, "type": kind(post.name), "state": post.state, "guide_state_label": post.state_or_territory, "place_detail": post.place_detail if isinstance(post.place_detail, str) else "",
              "established": post.first_record_year, "abandoned": post.last_record_year, "date_basis": "National Archives, RG 393 record years (records coverage, not strictly operation)",
              "record_years": post.record_years, "military_branch": "Army", "date_source": "https://www.archives.gov/research/guide-fed-records/groups/393.html"}
    found = None
    for r in supplement[supplement.key == post.key].itertuples():
        try: lat, lon = float(r.latitude), float(r.longitude)
        except (TypeError, ValueError): continue
        if lat != lat: continue
        years = [int(y) for y in re.findall(r"1[78]\d\d", str(r.active_periods))]
        overlaps = years and min(years) <= post.last_record_year and max(years) + 1 >= post.first_record_year
        regional_label = post.state_or_territory in period_labels or isinstance(post.place_detail, str)
        if any(inside(lat, lon, s) for s in states) or (overlaps and regional_label):
            label_note = "" if any(inside(lat, lon, s) for s in states) else f"; the guide's label ({post.state_or_territory}) does not contain this location, matched by name and overlapping dates"
            found = (lat, lon, r.coordinate_source + label_note, "documented"); break
    if not found:
        for r in sites[sites.key == post.key].itertuples():
            if any(inside(r.latitude, r.longitude, s) for s in states):
                found = (r.latitude, r.longitude, f"GNIS {r.gnis_name}" + ("" if pd.isna(r.gnis_feature_id) else f" ({int(r.gnis_feature_id)})") + "; confirmed against the Army 1871 figure", "documented"); break
    if not found:
        candidates = wikidata[(wikidata.key == post.key) & (wikidata.wikidata_name.map(kind) == kind(post.name))]
        candidates = candidates[[any(inside(r.lat, r.lon, s) for s in states) for r in candidates.itertuples()]].drop_duplicates("item")
        if len(candidates):
            c = candidates.iloc[0]
            found = (c.lat, c.lon, f"Wikidata {c['item'].rsplit('/', 1)[1]} ({c.itemLabel}), coordinate from {c.coordinate_sources if isinstance(c.coordinate_sources, str) else 'Wikidata'}",
                     "approximate: Wikidata coordinate matched by name and state" + ("" if len(candidates) == 1 else f"; {len(candidates)} Wikidata items, check"))
    if not found and len(osm):
        candidates = osm[(osm.key == post.key) & (osm.osm_name.map(kind) == kind(post.name))]
        candidates = candidates[[any(inside(r.lat, r.lon, s) for s in states) for r in candidates.itertuples()]]
        if len(candidates):
            c = candidates.iloc[0]; found = (c.lat, c.lon, f"{c.osm_source} ({c.osm_name})", "approximate: OpenStreetMap or OpenHistoricalMap feature matched by name and state")
    if not found:
        candidates = gnis[(gnis.key == post.key) & gnis.state.isin(states) & (gnis.FEATURE_NAME.map(kind) == kind(post.name))].sort_values("rank")
        if len(candidates):
            c = candidates.iloc[0]
            spread_km = round(111 * max(candidates.lat.max() - candidates.lat.min(), candidates.lon.max() - candidates.lon.min()))
            found = (c.lat, c.lon, f"GNIS {c.FEATURE_NAME} ({c.FEATURE_ID})", "approximate: GNIS feature matched by name and state, not confirmed"
                     + ("" if len(candidates) == 1 else f"; {len(candidates)} candidates within {spread_km} km" if spread_km <= 25 else f"; {len(candidates)} candidates spread over {spread_km} km, check"))
    if not found:
        neighbor_states = set().union(*[neighbors(s) for s in states]) - states
        elsewhere = documented_sites[(documented_sites.key == post.key) & (documented_sites.post_name.map(kind) == kind(post.name))].drop_duplicates("post_name")
        elsewhere = elsewhere[[post.key in relabeled_posts or (any(inside(r.latitude, r.longitude, s) for s in neighbor_states) and active_overlap(dates_by_post.get(r.post_name, ""), post.first_record_year, post.last_record_year)) for r in elsewhere.itertuples()]]
        if len(elsewhere) == 1:
            e = elsewhere.iloc[0]
            found = (e.latitude, e.longitude, f"{e.coordinate_source}; the guide's label ({post.state_or_territory}) does not contain this site, the only documented post of this name", "documented; guide label inconsistent")
    if not found and kind(post.name) == "post":
        town = re.sub(r"\(?[Pp]ost of\)?|\bpost of\b", "", post.name).strip().replace("St. ", "Saint ")
        candidates = places[(places.FEATURE_NAME == town) & places.STATE_ALPHA.map(state_names).isin(states)]
        note = ""
        cross = cross_label_states.get(post.state_or_territory)
        if len(candidates) == 0 and cross and post.first_record_year <= cross[1]:
            candidates = places[(places.FEATURE_NAME == town) & places.STATE_ALPHA.map(state_names).isin(cross[0])]
            note = f"; the guide files this post under {post.state_or_territory}: {cross[2]}"
        if len(candidates) == 1:
            c = candidates.iloc[0]
            found = (float(c.PRIM_LAT_DEC), float(c.PRIM_LONG_DEC), f"GNIS populated place {c.FEATURE_NAME}, {c.STATE_ALPHA} ({c.FEATURE_ID}); the post was garrisoned at the town" + note,
                     "approximate: town where the post stood" + ("; guide label inconsistent" if note else ""))
    if not found:
        neighbor_states = set().union(*[neighbors(s) for s in states]) - states
        candidates = wikidata[(wikidata.key == post.key) & (wikidata.wikidata_name.map(kind) == kind(post.name))]
        candidates = candidates[[any(inside(r.lat, r.lon, s) for s in neighbor_states) and active_overlap(f"{r.founded} {r.closed}", post.first_record_year, post.last_record_year) for r in candidates.itertuples()]].drop_duplicates("item")
        if len(candidates) == 1:
            c = candidates.iloc[0]
            found = (c.lat, c.lon, f"Wikidata {c['item'].rsplit('/', 1)[1]} ({c.itemLabel}), coordinate from {c.coordinate_sources if isinstance(c.coordinate_sources, str) else 'Wikidata'}; the guide's label ({post.state_or_territory}) does not contain this site, the only Wikidata fort of this name in a neighboring state",
                     "approximate: Wikidata coordinate; guide label inconsistent")
    if found and ";" in str(post.record_years):
        found = (found[0], found[1], found[2], found[3] + "; record years combine several ranges, check that one post is meant")
    if found:
        record.update({"latitude": round(float(found[0]), 6), "longitude": round(float(found[1]), 6), "location_source": found[2], "location_accuracy": found[3]})
    else:
        record.update({"latitude": None, "longitude": None, "location_source": "not found", "location_accuracy": "not located"})
    records.append(record)

gazetteer = pd.DataFrame(records)
present_states = state_shapes.drop("Dakota")
def state_of(lat, lon):
    if pd.isna(lat): return None
    point = Point(lon, lat)
    hit = [name for name, shape in present_states.items() if shape.contains(point)]
    return hit[0] if hit else min(present_states.items(), key=lambda item: item[1].distance(point))[0]
label_holds = [pd.notna(a) and (inside(a, b, label) or (label == "Dakota" and (inside(a, b, "North Dakota") or inside(a, b, "South Dakota")))) for a, b, label in zip(gazetteer.latitude, gazetteer.longitude, gazetteer.state)]
located_state = [None if holds else state_of(a, b) for a, b, holds in zip(gazetteer.latitude, gazetteer.longitude, label_holds)]
located_state = [None if found == label else found for found, label in zip(located_state, gazetteer.state)]
gazetteer["state"] = [found or label for found, label in zip(located_state, gazetteer.state)]
gazetteer["state_note"] = [("" if found is None else
                            f"the RG 393 guide labels this post {label}; the site is in present {found}") for found, label in zip(located_state, gazetteer.guide_state_label)]
gazetteer = gazetteer[["name", "type", "state", "guide_state_label", "state_note"] + [c for c in gazetteer.columns if c not in ("name", "type", "state", "guide_state_label", "state_note")]]
gazetteer.to_csv(folder / "army_posts_gazetteer.csv", index=False)
features = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [r.longitude, r.latitude]},
             "properties": {k: (None if pd.isna(v) else v) for k, v in r._asdict().items() if k not in ("Index", "latitude", "longitude")}}
            for r in gazetteer[gazetteer.latitude.notna()].itertuples()]
json.dump({"type": "FeatureCollection", "features": features}, open(folder / "army_posts_gazetteer.geojson", "w"), default=str)
print(len(gazetteer), "installations;", gazetteer.location_accuracy.str.split(":").str[0].value_counts().to_dict())
