"""Combine element resolution, documented identifications and existing geocodes; assign Royce polygons."""
import re
import shutil
import sys
import tempfile
from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import LineString, Point
from shapely.ops import unary_union

project = Path(sys.argv[1])
heitman_folder = project / "data/heitman"
equal_area = 5070

geocoded = pd.read_csv(heitman_folder / "heitman_geocoded.csv", low_memory=False)
backup = heitman_folder / "heitman_geocoded_before_full_entry_parser.csv"
if not backup.exists():
    shutil.copy2(heitman_folder / "heitman_geocoded.csv", backup)
geocoded = pd.read_csv(backup, low_memory=False)
resolution = pd.read_csv(heitman_folder / "heitman_element_resolution.csv")
identifications_path = heitman_folder / "heitman_engagement_identifications.csv"
identifications = pd.read_csv(identifications_path) if identifications_path.exists() else pd.DataFrame(columns=["row_id"])
identifications["identification_source"] = "identified: hand-sourced documented account"
for derived_path, derived_label in ((heitman_folder / "heitman_engagement_identifications_wikipedia.csv", "identified: Wikipedia article"),
                                    (heitman_folder / "heitman_engagement_identifications_markers.csv", "identified: historical marker"),
                                    (heitman_folder / "heitman_engagement_identifications_sites.csv", "identified: article with named site"),
                                    (heitman_folder / "heitman_engagement_identifications_gemini.csv", "identified: Gemini-assisted research")):
    if derived_path.exists():
        derived = pd.read_csv(derived_path)
        derived = derived[~derived.row_id.isin(identifications.row_id)].assign(identification_source=derived_label)
        identifications = pd.concat([identifications, derived], ignore_index=True)

with tempfile.TemporaryDirectory() as temporary_directory:
    working = Path(temporary_directory) / "cessions.gpkg"
    shutil.copy2(project / "data/indian_land_cessions.gpkg", working)
    cessions = gpd.read_file(working)[["cessnum", "geometry"]].to_crs(equal_area)
cessions = cessions.dropna(subset=["cessnum"])
cessions["cessnum"] = cessions.cessnum.astype(str)
cessions["geometry"] = cessions.geometry.make_valid()
cessions = cessions.dissolve("cessnum").reset_index()
states = gpd.read_file(project / "data/boundaries/cb_2018_us_state_20m.shp").to_crs(equal_area)
rivers = gpd.read_file(project / "data/natural_earth/ne_10m_rivers_lake_centerlines.shp").to_crs(equal_area)
rivers["name_key"] = rivers.name.fillna("").str.lower().str.replace(r"\b(river|creek|fork)\b", "", regex=True).str.replace(r"[^a-z]", "", regex=True)
gnis = pd.read_pickle(Path(tempfile.gettempdir()) / "gnis_all.pkl").drop_duplicates("FEATURE_ID").set_index("FEATURE_ID")
posts = pd.read_csv(heitman_folder / "army_posts_gazetteer.csv")


def to_point(latitude, longitude):
    return gpd.GeoSeries([Point(longitude, latitude)], crs=4326).to_crs(equal_area).iloc[0]


def containing(point):
    return sorted(cessions[cessions.contains(point)].cessnum.unique().tolist(), key=lambda value: (len(value), value))


def feature_geometry(feature_id, state_codes):
    feature_id = str(feature_id).strip()
    if feature_id.startswith("segment:"):
        first_latitude, first_longitude, second_latitude, second_longitude = map(float, feature_id.replace("segment:", "").split("|"))
        return LineString([to_point(first_latitude, first_longitude), to_point(second_latitude, second_longitude)]), "straight line between the two documented end points"
    if feature_id.startswith("post gazetteer: "):
        post = posts[posts.name == feature_id.replace("post gazetteer: ", "")]
        return (to_point(post.latitude.iloc[0], post.longitude.iloc[0]), "army post gazetteer") if len(post) else (None, "")
    if feature_id not in gnis.index:
        return None, ""
    feature = gnis.loc[feature_id]
    latitude, longitude = float(feature.PRIM_LAT_DEC), float(feature.PRIM_LONG_DEC)
    if feature.FEATURE_CLASS != "Stream":
        return to_point(latitude, longitude), "GNIS primary point"
    state_shape = unary_union(states[states.STUSPS.isin(state_codes)].geometry) if state_codes else None
    key = re.sub(r"[^a-z]", "", re.sub(r"\b(river|creek|fork)\b", "", feature.FEATURE_NAME.lower()))
    natural_earth = rivers[rivers.name_key == key] if key else rivers.iloc[0:0]
    if len(natural_earth) and state_shape is not None:
        line = unary_union(natural_earth.geometry)
        mouth = to_point(latitude, longitude)
        if line.intersects(state_shape) and line.distance(mouth) < 25000:
            return line.intersection(state_shape), "Natural Earth 10m centerline within the period territory"
    source_latitude, source_longitude = pd.to_numeric(feature.SOURCE_LAT_DEC, errors="coerce"), pd.to_numeric(feature.SOURCE_LONG_DEC, errors="coerce")
    if pd.isna(source_latitude) or abs(source_latitude) < 1:
        return to_point(latitude, longitude), "GNIS stream mouth (no source point)"
    line = LineString([to_point(latitude, longitude), to_point(source_latitude, source_longitude)])
    clipped = line.intersection(state_shape) if state_shape is not None else line
    return (clipped if not clipped.is_empty else line), "GNIS mouth-to-source straight line within the period territory"


def line_shares(geometry):
    pieces = cessions[cessions.intersects(geometry)]
    total = geometry.length
    shares = {}
    for row in pieces.itertuples():
        shares[row.cessnum] = shares.get(row.cessnum, 0) + row.geometry.intersection(geometry).length / total
    return dict(sorted(shares.items(), key=lambda item: -item[1]))


def candidate_polygons(feature_ids, state_codes):
    polygons, shares, sources = set(), {}, set()
    feature_ids = [f for f in str(feature_ids).split("; ") if f and f != "nan"]
    for feature_id in feature_ids:
        geometry, source = feature_geometry(feature_id, state_codes)
        if geometry is None:
            continue
        sources.add(source)
        if geometry.geom_type in ("LineString", "MultiLineString") and geometry.length > 0:
            for cessnum, share in line_shares(geometry).items():
                shares[cessnum] = shares.get(cessnum, 0) + share / len(feature_ids)
                polygons.add(cessnum)
        else:
            for cessnum in containing(geometry):
                shares[cessnum] = shares.get(cessnum, 0) + 1 / len(feature_ids)
                polygons.add(cessnum)
    ordered = sorted(polygons, key=lambda c: (-shares.get(c, 0), c))
    return ordered, {c: shares[c] for c in ordered}, "; ".join(sorted(sources))


residue_points_path = heitman_folder / "heitman_residue_place_name_points.csv"
residue_points = pd.read_csv(residue_points_path).dropna(subset=["latitude"]).set_index("row_id") if residue_points_path.exists() else pd.DataFrame()
resolution = resolution.set_index("row_id")
identifications = identifications.set_index("row_id") if len(identifications) else identifications
records = []
for row in geocoded.itertuples():
    status = resolution.loc[row.row_id, "resolution_status"] if row.row_id in resolution.index else ""
    resolved = resolution.loc[row.row_id] if row.row_id in resolution.index else None
    state_codes = str(resolved.period_states).split("; ") if resolved is not None and isinstance(resolved.period_states, str) else []
    target = pd.isna(row.reported_latitude) or row.fallback_state_flag is True or str(row.fallback_state_flag) == "True"
    multi_stream = str(row.stream_crosses_multiple_cessions) == "True"
    output = dict(row_id=row.row_id, outside_united_states=status == "outside_united_states", candidate_royce_ids="", candidate_royce_shares="",
                  location_source_citation="", final_latitude=np.nan, final_longitude=np.nan, final_uncertainty_km=np.nan, final_method="", location_status="")
    territory_note = f"; period territory: {resolved.period_territory_citation}" if resolved is not None and isinstance(resolved.period_territory_citation, str) and resolved.period_territory_citation else ""
    if status == "outside_united_states":
        output.update(location_status="outside the United States", location_source_citation=f"Heitman (1903) places the engagement in {resolved.heitman_state_label}")
    elif status in ("located", "located_at_other_element") and (target or (multi_stream and "stream reach" in str(resolved.resolution_method))):
        output.update(final_latitude=resolved.resolved_latitude, final_longitude=resolved.resolved_longitude, final_uncertainty_km=resolved.resolved_uncertainty_km,
                      final_method=f"full-entry parse: {resolved.resolution_method}", location_status="located from Heitman's entry",
                      location_source_citation=f"Heitman (1903), vol. 2, entry as printed; {resolved.resolution_method}{territory_note}")
    elif not target and not multi_stream:
        output.update(final_latitude=row.reported_latitude, final_longitude=row.reported_longitude, final_uncertainty_km=row.uncertainty_km,
                      final_method=row.geocode_method, location_status="located (earlier pass)",
                      location_source_citation=f"Heitman (1903), vol. 2, entry as printed; {row.geocode_method}")
    else:
        if status in ("stream_line_only",) or multi_stream:
            feature_ids = resolved.stream_feature_id if resolved is not None and pd.notna(resolved.get("stream_feature_id", np.nan)) else row.gnis_feature_id
            feature_ids = str(int(float(feature_ids))) if pd.notna(feature_ids) and re.match(r"^[\d.]+$", str(feature_ids)) else str(feature_ids)
        else:
            feature_ids = resolved.get("candidate_feature_ids", "") if resolved is not None else ""
            if (not isinstance(feature_ids, str) or not feature_ids) and resolved is not None and isinstance(resolved.get("resolved_feature_ids", ""), str):
                feature_ids = resolved.resolved_feature_ids
        ids, shares, source = candidate_polygons(feature_ids, state_codes) if isinstance(feature_ids, str) and feature_ids and feature_ids != "nan" else ([], {}, "")
        note = resolved.resolution_note if resolved is not None and isinstance(resolved.get("resolution_note", ""), str) else ""
        output.update(candidate_royce_ids="; ".join(ids), candidate_royce_shares="; ".join(f"{c}:{s}" for c, s in shares.items()),
                      location_status="stream line only" if (status == "stream_line_only" or multi_stream) else (status or "unresolved"),
                      final_method=note + (f"; candidate geometry: {source}" if source else ""), location_source_citation="not found")
        if len(ids) == 1:
            output["royce_from_candidates"] = ids[0]
    output.update(place_name_latitude=output["final_latitude"], place_name_longitude=output["final_longitude"],
                  place_name_uncertainty_km=output["final_uncertainty_km"], place_name_status=output["location_status"])
    if row.row_id in identifications.index:
        output.update(final_latitude=np.nan, final_longitude=np.nan, final_uncertainty_km=np.nan, candidate_royce_ids="", candidate_royce_shares="")
        output.pop("royce_from_candidates", None)
        identified = identifications.loc[row.row_id]
        if pd.notna(identified.latitude):
            output.update(final_latitude=identified.latitude, final_longitude=identified.longitude, final_uncertainty_km=identified.uncertainty_km,
                          final_method=identified.identification, location_source_citation=identified.location_source_citation,
                          location_status={"identified: Wikipedia article": "identified from a Wikipedia article", "identified: historical marker": "identified from a historical marker",
                           "identified: article with named site": "identified from an article, placed at the named site",
                           "identified: Gemini-assisted research": "identified from documented accounts (Gemini-assisted)"}.get(identified.identification_source, "identified from a documented account"))
        else:
            output.update(location_source_citation=identified.location_source_citation, location_status="not found", final_method=identified.identification)
            if isinstance(identified.get("candidate_feature_ids", ""), str) and identified.get("candidate_feature_ids", ""):
                ids, shares, _ = candidate_polygons(identified.candidate_feature_ids, state_codes)
                output.update(candidate_royce_ids="; ".join(ids), candidate_royce_shares="; ".join(f"{c}:{s}" for c, s in shares.items()))
    if row.row_id not in identifications.index and pd.isna(output["final_latitude"]) and row.row_id in residue_points.index:
        residue_point = residue_points.loc[row.row_id]
        output.update(final_latitude=residue_point.latitude, final_longitude=residue_point.longitude, final_uncertainty_km=residue_point.uncertainty_km,
                      final_method=residue_point.method, location_source_citation=residue_point.location_source_citation,
                      location_status="residue: " + ("itinerary choice among same-name features" if residue_point.method.startswith("nearest") else "single candidate" if residue_point.method.startswith("single")
                                                   else "post gazetteer" if residue_point.method.startswith("post gazetteer") else "direction clue" if residue_point.method.startswith("direction clue") else "stream reach midpoint"), candidate_royce_ids="", candidate_royce_shares="")
        output.update(place_name_latitude=output["final_latitude"], place_name_longitude=output["final_longitude"],
                      place_name_uncertainty_km=output["final_uncertainty_km"], place_name_status=output["location_status"])
        output.pop("royce_from_candidates", None)
    if row.row_id in identifications.index:
        output["location_basis"] = identifications.loc[row.row_id, "identification_source"] if pd.notna(output["final_latitude"]) else "not located"
    elif pd.notna(output["final_latitude"]):
        output["location_basis"] = "place-name match"
        output["location_status"] = f"place-name match ({output['location_status']})"
    else:
        output["location_basis"] = "not located"
    records.append(output)

def assign_point(row):
    point = to_point(row.final_latitude, row.final_longitude)
    tolerance_km = max(5.0, row.final_uncertainty_km) if pd.notna(row.final_uncertainty_km) else 5.0
    distances_km = cessions.distance(point) / 1000
    nearest_position = int(distances_km.values.argmin())
    nearest_id = cessions.cessnum.iloc[nearest_position]
    nearest_distance_km = float(distances_km.iloc[nearest_position])
    result = dict(royce_id="", royce_ids="", royce_assignment_method="", nearest_royce_id=nearest_id,
                  nearest_distance_km=round(nearest_distance_km, 2), assignment_tolerance_km=tolerance_km,
                  royce_analysis_status="assigned", location_source_citation=row.location_source_citation)
    containing_ids = containing(point)
    reachable_ids = set(containing_ids) | set(cessions.cessnum[distances_km <= tolerance_km])
    treaty = "Treaty of Fort Laramie (1851), art. V, Sioux and Mandan territorial descriptions at the Heart and Missouri rivers, https://puc.sd.gov/commission/dockets/HydrocarbonPipeline/2014/HP14-001/ystexhibits/9000.pdf"
    rice = "the United States House of Representatives, Fort Rice Military Reservation, H. Rep. 628, p. 3, Cannon Ball and Missouri boundaries, https://www.govinfo.gov/content/pkg/SERIALSET-02007_00_00-041-0628-0000/pdf/SERIALSET-02007_00_00-041-0628-0000.pdf"
    boundary_pair, boundary_citation = None, ""
    if row.row_id in {1430, 1438, 1439, 1441, 1473, 1480, 1516}:
        boundary_pair, boundary_citation = {"516", "529"}, treaty + ". Royce (1899), Dakota 1, nos. 516 and 529, schedule pp. 786 and 848."
    elif row.row_id in {932, 1185}:
        boundary_pair, boundary_citation = {"516", "614"}, rice + ". Royce (1899), Dakota 1 and 2, nos. 516 and 614."
    if row.row_id == 108:
        ids = ["118"]
        result["royce_assignment_method"] = "documented boundary"
        result["location_source_citation"] += ". Treaty of Camp Moultrie (1823), arts. I and II, the Florida tribes relinquished their claims throughout Florida except the described inland reserve. The Atlantic coastal inlet lies on the ceded side. Royce (1899), no. 118, p. 704. https://www.floridamemory.com/learn/classroom/learning-units/seminoles/sets/1823_moultrie_creek/"
    elif boundary_pair and boundary_pair <= reachable_ids:
        ids = sorted(boundary_pair)
        result["royce_assignment_method"] = "documented boundary"
        result["location_source_citation"] += ". " + boundary_citation
    elif containing_ids:
        ids = containing_ids
        result["royce_assignment_method"] = "contains point"
    elif nearest_distance_km <= tolerance_km:
        ids = [nearest_id]
        result["royce_assignment_method"] = "nearest within uncertainty"
    else:
        ids = []
        result["royce_analysis_status"] = "no polygon within tolerance"
    if ids:
        result["royce_ids"] = "; ".join(ids)
        result["royce_id"] = ids[0] if len(ids) == 1 else ""
    return result


assigned = pd.DataFrame(records).merge(geocoded[["row_id", "state_or_territory"]], on="row_id", validate="one_to_one")
for index, row in enumerate(assigned.itertuples()):
    if pd.notna(row.final_latitude):
        for field, value in assign_point(row).items():
            assigned.at[index, field] = value
    else:
        ids = row.candidate_royce_ids.split("; ") if row.candidate_royce_ids else []
        single = len(ids) == 1
        assigned.at[index, "royce_id"] = ids[0] if single else ""
        assigned.at[index, "royce_ids"] = ids[0] if single else ""
        assigned.at[index, "royce_assignment_method"] = "single candidate polygon" if single else ""
        assigned.at[index, "royce_analysis_status"] = "assigned from candidate geometry" if single else ("candidate polygons only" if ids else row.location_status)
for index, row in enumerate(assigned.itertuples()):
    if pd.notna(row.place_name_latitude) and row.place_name_latitude == row.final_latitude and row.place_name_longitude == row.final_longitude:
        assigned.at[index, "place_name_royce_ids"] = assigned.at[index, "royce_ids"]
    elif pd.notna(row.place_name_latitude):
        place_name_row = row._replace(final_latitude=row.place_name_latitude, final_longitude=row.place_name_longitude, final_uncertainty_km=row.place_name_uncertainty_km)
        assigned.at[index, "place_name_royce_ids"] = assign_point(place_name_row)["royce_ids"]
assigned = assigned.drop(columns="state_or_territory")
output = geocoded.drop(columns=[c for c in ["location_source_citation", "candidate_royce_ids", "candidate_royce_shares", "outside_united_states", "royce_id"] if c in geocoded.columns])
output = output.merge(assigned.drop(columns=[c for c in ["royce_from_candidates"] if c in assigned.columns]), on="row_id", how="left")
output["reported_latitude"] = output.final_latitude
output["reported_longitude"] = output.final_longitude
output["uncertainty_km"] = output.final_uncertainty_km
output["geocode_method"] = output.final_method
output["fallback_state_flag"] = False
output["stream_crosses_multiple_cessions"] = output.reported_latitude.isna() & output.candidate_royce_ids.fillna("").str.contains(";")
output = output.drop(columns=["final_latitude", "final_longitude", "final_uncertainty_km", "final_method"])
output.to_csv(heitman_folder / "heitman_geocoded.csv", index=False)
print(output.location_status.value_counts().to_string())
print("located:", int(output.reported_latitude.notna().sum()), "with royce_id:", int(output.royce_id.fillna("").ne("").sum()))
print(output.location_basis.value_counts().to_string())
