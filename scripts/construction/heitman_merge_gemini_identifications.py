"""Merge the Gemini-assisted identifications of the 405 unlocated Heitman engagements and assign Royce polygons."""
import shutil, sys, tempfile
from pathlib import Path
import pandas as pd, numpy as np, geopandas as gpd
from shapely.geometry import Point
project = Path(sys.argv[1])
heitman_folder = project / "data/heitman"
geocoded = pd.read_csv(heitman_folder / "heitman_geocoded_before_gemini_merge.csv", low_memory=False)
gemini = pd.read_csv(heitman_folder / "heitman_gemini_geolocation_1790_1896.csv", keep_default_na=False)
uncertainty_by_tier = {"exact_site": 2.0, "fort_or_settlement": 5.0, "landmark_or_creek": 10.0, "river_or_range": 25.0, "region_or_expedition": 50.0}
gemini["uncertainty_km"] = gemini.precision_tier.map(uncertainty_by_tier)
gemini["outside_united_states"] = gemini.modern_admin.str.endswith(", Mexico")
gemini["identification"] = gemini.place_clean + " [" + gemini.precision_tier + "]; " + gemini.notes
gemini["location_source_citation"] = ("Heitman (1903), vol. 2, p. " + gemini.heitman_page.astype(str) + ", " + gemini.date_text + ", " + gemini.place_as_printed
    + "; " + gemini.source + "; identified with Gemini (Google Search grounding), 2026-11-29 to 2026-11-30")
identifications = gemini[["row_id", "identification", "latitude", "longitude", "uncertainty_km", "location_source_citation", "confidence", "precision_tier", "modern_admin", "outside_united_states"]].rename(columns={"confidence": "identification_confidence"})
identifications["candidate_feature_ids"] = ""
identifications.to_csv(heitman_folder / "heitman_engagement_identifications_gemini.csv", index=False)

with tempfile.TemporaryDirectory() as temporary_directory:
    working = Path(temporary_directory) / "cessions.gpkg"
    shutil.copy2(project / "data/indian_land_cessions.gpkg", working)
    cessions = gpd.read_file(working)[["cessnum", "geometry"]].to_crs(5070)
cessions = cessions.dropna(subset=["cessnum"])
cessions["cessnum"] = cessions.cessnum.astype(str)
cessions["geometry"] = cessions.geometry.make_valid()
cessions = cessions.dissolve("cessnum").reset_index()

for field in ["royce_id", "royce_ids", "royce_assignment_method", "nearest_royce_id", "royce_analysis_status", "location_status", "location_basis", "geocode_method", "location_source_citation", "candidate_royce_ids", "candidate_royce_shares", "outside_united_states", "fallback_state_flag", "stream_crosses_multiple_cessions"]:
    geocoded[field] = geocoded[field].astype(object)
target = geocoded.location_basis.eq("not located") & geocoded.row_id.isin(identifications.row_id)
assert target.sum() == 405
identifications = identifications.set_index("row_id")
for index in geocoded.index[target]:
    item = identifications.loc[geocoded.at[index, "row_id"]]
    geocoded.loc[index, ["reported_latitude", "reported_longitude", "uncertainty_km"]] = [item.latitude, item.longitude, item.uncertainty_km]
    geocoded.at[index, "geocode_method"] = item.identification
    geocoded.at[index, "location_source_citation"] = item.location_source_citation
    geocoded.at[index, "location_status"] = "identified from documented accounts (Gemini-assisted)"
    geocoded.at[index, "location_basis"] = "identified: Gemini-assisted research"
    geocoded.at[index, "fallback_state_flag"] = False
    geocoded.at[index, "candidate_royce_ids"] = np.nan
    geocoded.at[index, "candidate_royce_shares"] = np.nan
    geocoded.at[index, "stream_crosses_multiple_cessions"] = False
    for field in ["royce_id", "royce_ids", "royce_assignment_method", "nearest_royce_id", "nearest_distance_km", "assignment_tolerance_km"]:
        geocoded.at[index, field] = np.nan
    if item.outside_united_states:
        geocoded.at[index, "outside_united_states"] = True
        geocoded.at[index, "royce_analysis_status"] = "outside the United States"
        continue
    geocoded.at[index, "outside_united_states"] = False
    point = gpd.GeoSeries([Point(item.longitude, item.latitude)], crs=4326).to_crs(5070).iloc[0]
    tolerance_km = max(5.0, item.uncertainty_km)
    distances_km = cessions.distance(point) / 1000
    nearest_position = int(distances_km.values.argmin())
    nearest_id = cessions.cessnum.iloc[nearest_position]
    containing_ids = sorted(cessions[cessions.contains(point)].cessnum.unique().tolist(), key=lambda value: (len(value), value))
    geocoded.loc[index, ["nearest_royce_id", "nearest_distance_km", "assignment_tolerance_km"]] = [nearest_id, round(float(distances_km.iloc[nearest_position]), 2), tolerance_km]
    if containing_ids:
        ids, method = containing_ids, "contains point"
    elif distances_km.iloc[nearest_position] <= tolerance_km:
        ids, method = [nearest_id], "nearest within uncertainty"
    else:
        ids, method = [], ""
    geocoded.at[index, "royce_analysis_status"] = "assigned" if ids else "no polygon within tolerance"
    geocoded.at[index, "royce_assignment_method"] = method
    geocoded.at[index, "royce_ids"] = "; ".join(ids)
    geocoded.at[index, "royce_id"] = ids[0] if len(ids) == 1 else ""
geocoded.to_csv(heitman_folder / "heitman_geocoded.csv", index=False)
print(geocoded.location_basis.value_counts().to_string())
print("located:", int(geocoded.reported_latitude.notna().sum()), "of", len(geocoded))
print(geocoded.loc[target, "royce_analysis_status"].value_counts().to_string())
print(geocoded.loc[target, "royce_assignment_method"].value_counts().to_string())
print("multi-polygon:", int(geocoded.loc[target, "royce_ids"].fillna("").str.contains(";").sum()))
