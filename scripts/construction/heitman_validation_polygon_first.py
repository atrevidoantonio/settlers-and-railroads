"""Validate geocodes against documented ground truth: Royce polygon agreement first, then distance."""
import shutil
import sys
import tempfile
from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd

project = Path(sys.argv[1])
heitman_folder = project / "data/heitman"
equal_area = 5070
backup = heitman_folder / "heitman_geocode_validation_before_full_entry_parser.csv"
if not backup.exists():
    shutil.copy2(heitman_folder / "heitman_geocode_validation.csv", backup)

with tempfile.TemporaryDirectory() as temporary_directory:
    working = Path(temporary_directory) / "cessions.gpkg"
    shutil.copy2(project / "data/indian_land_cessions.gpkg", working)
    cessions = gpd.read_file(working)[["cessnum", "geometry"]].to_crs(equal_area)
cessions = cessions.dropna(subset=["cessnum"])
cessions["cessnum"] = cessions.cessnum.astype(str)

truth = pd.read_csv(heitman_folder / "heitman_ground_truth.csv")
geocoded = pd.read_csv(heitman_folder / "heitman_geocoded.csv", low_memory=False, dtype={"royce_id": str})
truth = truth.drop(columns=[c for c in ["place_type", "reported_latitude", "reported_longitude", "latitude", "longitude", "fallback_state_flag", "precision", "error_km"] if c in truth.columns])
truth = truth.merge(geocoded[["row_id", "place_type", "place_name_latitude", "place_name_longitude", "place_name_royce_ids", "place_name_status", "location_basis"]],
                    left_on="heitman_row_id", right_on="row_id", how="left")
truth = truth.rename(columns={"place_name_latitude": "reported_latitude", "place_name_longitude": "reported_longitude",
                              "place_name_royce_ids": "royce_ids", "place_name_status": "location_status"})

truth_points = gpd.GeoDataFrame(truth, geometry=gpd.points_from_xy(truth.ground_truth_longitude, truth.ground_truth_latitude), crs=4326).to_crs(equal_area)
truth_polygons = gpd.sjoin(truth_points[["ground_truth_id", "geometry"]], cessions, predicate="within").groupby("ground_truth_id").cessnum.apply(set)
truth["ground_truth_royce_ids"] = truth.ground_truth_id.map(lambda key: "; ".join(sorted(truth_polygons.get(key, set()))))


def polygon_agreement(row):
    truth_set = set(filter(None, str(row.ground_truth_royce_ids).split("; ")))
    assigned_ids = row.royce_ids
    if pd.isna(assigned_ids) or assigned_ids == "":
        return "no polygon assignment"
    geocoded_set = set(assigned_ids.split("; "))
    if not truth_set:
        return "reference point requires boundary review"
    return "same polygon" if truth_set & geocoded_set else "different polygon"


truth["polygon_agreement"] = truth.apply(polygon_agreement, axis=1)
radians = np.pi / 180
truth["error_km"] = (12742 * np.arcsin(np.sqrt(
    np.sin((truth.reported_latitude - truth.ground_truth_latitude) * radians / 2) ** 2
    + np.cos(truth.ground_truth_latitude * radians) * np.cos(truth.reported_latitude * radians)
    * np.sin((truth.reported_longitude - truth.ground_truth_longitude) * radians / 2) ** 2))).round(2)
truth.drop(columns=["row_id"]).to_csv(heitman_folder / "heitman_ground_truth_polygon_check.csv", index=False)

rows = []
strata = [("all", truth)] + [(f"place_type={value}", group) for value, group in truth.groupby(truth.place_type.fillna("none"))]
independent = truth[truth.ground_truth_id.str.startswith("GT-INDEPENDENT-")]
for place_type in ("stream", "other"):
    strata.append((f"independent {place_type}", independent[independent.place_type == place_type]))
for stratum, frame in strata:
    testable = frame[frame.polygon_agreement.isin(["same polygon", "different polygon"])]
    errors = frame.error_km.dropna()
    rows.append(dict(stratum=stratum, ground_truth_rows=len(frame), rows_with_geocode=int(frame.reported_latitude.notna().sum()),
                     rows_testable_for_polygon=len(testable),
                     share_same_polygon=round((testable.polygon_agreement == "same polygon").mean(), 3) if len(testable) else np.nan,
                     rows_requiring_reference_review=int((frame.polygon_agreement == "reference point requires boundary review").sum()),
                     median_error_km=round(errors.median(), 1) if len(errors) else np.nan,
                     p90_error_km=round(errors.quantile(0.9), 1) if len(errors) else np.nan))
summary = pd.DataFrame(rows)
summary.to_csv(heitman_folder / "heitman_geocode_validation.csv", index=False)
print(summary.to_string(index=False))
