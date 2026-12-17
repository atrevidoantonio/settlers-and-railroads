import sys, re
import pandas as pd, geopandas as gpd
from shapely.geometry import LineString
from shapely.ops import linemerge, unary_union

project = sys.argv[1]
heitman_folder = f"{project}/data/heitman"
equal_area = "ESRI:102003"
geocoded = pd.read_csv(f"{heitman_folder}/heitman_geocoded.csv")
gnis = pd.read_pickle("/tmp/gnis_all.pkl").drop_duplicates("FEATURE_ID").set_index("FEATURE_ID")
states = gpd.read_file(f"{project}/data/boundaries/cb_2018_us_state_20m.shp").to_crs(equal_area)
rivers = gpd.read_file(f"{project}/data/natural_earth/ne_10m_rivers_lake_centerlines.shp").to_crs(equal_area)
rivers["name_key"] = rivers.name.fillna("").str.lower().str.replace(r"\b(river|creek|fork)\b", "", regex=True).str.replace(r"[^a-z]", "", regex=True)
cessions = gpd.read_file(f"{project}/data/indian_land_cessions.gpkg").to_crs(equal_area)[["cessnum", "geometry"]]
state_lookup = {"Ariz": "AZ", "Tex": "TX", "N Mex": "NM", "N. Mex": "NM", "Mont": "MT", "Kans": "KS", "Dak": ["SD", "ND"], "S Dak": "SD", "N Dak": "ND", "Wyo": "WY",
                "Ind T": "OK", "Idaho": "ID", "Oreg": "OR", "Nebr": "NE", "Colo": "CO", "Cal": "CA", "Fla": "FL", "Nev": "NV", "Utah": "UT", "Wash T": "WA",
                "Minn": "MN", "Ala": "AL", "Ga": "GA", "Ohio": "OH", "Ind": "IN", "Ill": "IL", "Mich": "MI", "N.C": "NC"}

records = []
for row in geocoded[(geocoded.place_type == "stream") & geocoded.gnis_feature_id.notna()].itertuples():
    abbreviations = state_lookup.get(str(row.state_or_territory), [])
    abbreviations = abbreviations if isinstance(abbreviations, list) else [abbreviations]
    state_shape = unary_union(states[states.STUSPS.isin(abbreviations)].geometry) if abbreviations else None
    key = re.sub(r"[^a-z]", "", re.sub(r"\b(river|creek|fork)\b", "", str(row.matched_name).lower()))
    natural_earth = rivers[rivers.name_key == key]
    line, line_source = None, ""
    if state_shape is not None and len(natural_earth):
        candidate = unary_union(natural_earth.geometry)
        if candidate.intersects(state_shape):
            line, line_source = candidate, "Natural Earth 10m river centerline"
    if line is None:
        feature = gnis.loc[str(int(float(row.gnis_feature_id)))] if str(int(float(row.gnis_feature_id))) in gnis.index else None
        if feature is not None and float(feature.SOURCE_LAT_DEC or 0) != 0:
            points = gpd.GeoSeries.from_xy([float(feature.PRIM_LONG_DEC), float(feature.SOURCE_LONG_DEC)], [float(feature.PRIM_LAT_DEC), float(feature.SOURCE_LAT_DEC)], crs=4326).to_crs(equal_area)
            line, line_source = LineString(list(points)), "GNIS mouth-to-source straight line"
    if line is None:
        records.append({"row_id": row.row_id, "stream_line_source": "none: no source point and no Natural Earth line"}); continue
    clipped = line.intersection(state_shape) if state_shape is not None else line
    if clipped.is_empty:
        records.append({"row_id": row.row_id, "stream_line_source": line_source, "stream_note": "line does not enter the state Heitman names"}); continue
    merged = linemerge(clipped) if clipped.geom_type == "MultiLineString" else clipped
    length_km = clipped.length / 1000
    longest = max(merged.geoms, key=lambda g: g.length) if merged.geom_type == "MultiLineString" else merged
    midpoint = gpd.GeoSeries([longest.interpolate(0.5, normalized=True)], crs=equal_area).to_crs(4326).iloc[0]
    crossed = cessions[cessions.intersects(clipped)].cessnum.astype(str).unique().tolist()
    records.append({"row_id": row.row_id, "stream_line_source": line_source, "stream_length_in_state_km": round(length_km, 1),
                    "stream_cessions_crossed": len(crossed), "stream_cession_numbers": "; ".join(sorted(crossed)),
                    "stream_crosses_multiple_cessions": len(crossed) > 1,
                    "stream_midpoint_latitude": round(midpoint.y, 6), "stream_midpoint_longitude": round(midpoint.x, 6)})

streams = pd.DataFrame(records)
geocoded = geocoded.drop(columns=[c for c in streams.columns if c != "row_id" and c in geocoded.columns]).merge(streams, on="row_id", how="left")
use = geocoded.stream_midpoint_latitude.notna() & geocoded.geocode_method.astype(str).str.startswith("GNIS stream")
geocoded.loc[use, "reported_latitude"] = geocoded.loc[use, "stream_midpoint_latitude"]
geocoded.loc[use, "reported_longitude"] = geocoded.loc[use, "stream_midpoint_longitude"]
geocoded.loc[use, "uncertainty_km"] = (geocoded.loc[use, "stream_length_in_state_km"] / 2).round(1)
geocoded.loc[use, "geocode_method"] = "stream: midpoint of the " + geocoded.loc[use, "stream_line_source"] + " within the state Heitman names; uncertainty half that length"
geocoded.to_csv(f"{heitman_folder}/heitman_geocoded.csv", index=False)
print(streams.stream_line_source.value_counts().to_string())
print("single cession:", int((streams.stream_cessions_crossed == 1).sum()), "multiple cessions:", int(streams.stream_crosses_multiple_cessions.fillna(False).sum()))
