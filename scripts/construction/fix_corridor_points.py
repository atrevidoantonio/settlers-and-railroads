import sys
import shutil
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point, LineString
from shapely.ops import nearest_points

project = sys.argv[1]
gnis = pd.read_pickle(sys.argv[2]).drop_duplicates("FEATURE_ID").set_index("FEATURE_ID")
corridors = "/tmp/charter_corridors_input.gpkg"
shutil.copy(f"{project}/data/railroad_grants/charter_corridors.gpkg", corridors)
sources = pd.read_csv(f"{project}/data/railroad_grants/fixed_points_sources.csv", dtype=str).fillna("")
segments = pd.read_csv(f"{project}/data/railroad_grants/fixed_segments.csv", dtype=str).fillna("")
states = gpd.read_file(f"{project}/data/boundaries/cb_2018_us_state_20m.shp").to_crs(4326)
route_points = gpd.read_file(corridors, layer="route_points").set_index("point_key")

def gnis_point(feature_id):
    row = gnis.loc[feature_id]
    return Point(float(row.PRIM_LONG_DEC), float(row.PRIM_LAT_DEC))

geometries = {}
for row in sources.itertuples():
    if row.location_method == "gnis":
        geometries[row.point_key] = gnis_point(row.gnis_feature_id)
    elif row.location_method == "coordinates":
        geometries[row.point_key] = Point(float(row.longitude), float(row.latitude))
    elif row.location_method == "rule_nearest_boundary":
        boundary = states.loc[states.STUSPS == row.rule_state, "geometry"].iloc[0].boundary
        geometries[row.point_key] = nearest_points(boundary, gnis_point(row.rule_target_gnis))[0]
fixed_points = gpd.GeoDataFrame(sources.assign(charter_date=sources.statute_section.str.extract(r"^(\d+ Stat\. \d+)")[0].map(segments.drop_duplicates("citation").set_index("citation").act_date)).pipe(lambda d: d.assign(fixed_after_charter=d.document_date > d.charter_date)), geometry=[geometries[k] for k in sources.point_key], crs=4326)

def locate(key):
    return geometries[key] if key in geometries else route_points.loc[key, "geometry"]

lines = []
for row in segments.itertuples():
    keys = row.point_sequence.split(" > ")
    lines.append(dict(act_date=row.act_date, citation=row.citation, road=row.road, point_sequence=row.point_sequence,
                      miles_each_side_states=int(row.miles_each_side_states), miles_each_side_territories=int(row.miles_each_side_territories),
                      states_at_act=row.states_at_act, fixed_points=sum(k in geometries for k in keys),
                      geometry=LineString([locate(k) for k in keys])))
lines = gpd.GeoDataFrame(lines, crs=4326)
projected = lines.to_crs(5070)
lines["length_miles"] = (projected.length / 1609.344).round(1)
states_projected = states.to_crs(5070)
belts = []
for row, line in zip(lines.itertuples(), projected.geometry):
    in_states = states_projected.loc[states_projected.STUSPS.isin(row.states_at_act.split(",")), "geometry"].union_all() if row.states_at_act else None
    parts = [(line, row.miles_each_side_territories, "all")] if in_states is None else [
        (line.intersection(in_states), row.miles_each_side_states, "states"), (line.difference(in_states), row.miles_each_side_territories, "territories")]
    for part, miles, status in parts:
        if not part.is_empty:
            belts.append(dict(citation=row.citation, road=row.road, portion=status, miles_each_side=miles, geometry=part.buffer(miles * 1609.344, cap_style="flat")))
belts = gpd.GeoDataFrame(belts, crs=5070).to_crs(4326)

output = "/tmp/charter_corridors_fixed.gpkg"
shutil.copy(corridors, output)
fixed_points.to_file(output, layer="fixed_points", driver="GPKG")
lines.to_file(output, layer="fixed_corridor_lines", driver="GPKG")
belts.to_file(output, layer="fixed_corridor_belts", driver="GPKG")
shutil.copy(output, f"{project}/data/railroad_grants/charter_corridors_fixed.gpkg")
print(lines.drop(columns="geometry").to_string())
print(fixed_points[["point_key", "evidence_type", "document_date", "fixed_after_charter"]].assign(lon=fixed_points.geometry.x.round(4), lat=fixed_points.geometry.y.round(4)).to_string())
