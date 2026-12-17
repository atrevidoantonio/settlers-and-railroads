"""Rebuild and patch railroad grant place-limit belts from verified GLO centerlines & statutory widths.

Matches the exact GeoPackage schema of charter_corridors_fixed.gpkg:
- fixed_corridor_lines: ['act_date', 'citation', 'road', 'point_sequence',
                         'miles_each_side_states', 'miles_each_side_territories',
                         'states_at_act', 'fixed_points', 'length_miles']
- fixed_corridor_belts: ['citation', 'road', 'portion', 'miles_each_side']
- corridor_lines:       ['act_date', 'citation', 'road', 'point_sequence',
                         'miles_each_side', 'rule_points', 'length_miles']
- corridor_grant_belts: ['act_date', 'citation', 'road', 'point_sequence',
                         'miles_each_side', 'rule_points']

Leaves route_points, fixed_points, and all forfeiture layers untouched.
"""
from __future__ import annotations

import argparse
import shutil
import tempfile
from pathlib import Path

import fiona
import geopandas as gpd
import pandas as pd
from shapely.ops import unary_union

PROJECT = Path(__file__).resolve().parents[2]
GRANTS_DIR = PROJECT / "data/railroad_grants"
CORRIDOR_FILE = GRANTS_DIR / "charter_corridors_fixed.gpkg"
BACKUP_FILE = GRANTS_DIR / "charter_corridors_fixed_before_verified_patch.gpkg"
DEFAULT_SPEC = GRANTS_DIR / "grant_widths_spec.csv"
DEFAULT_STATES = PROJECT / "data/boundaries/cb_2018_us_state_20m.shp"

EQUAL_AREA_EPSG = 5070
STORAGE_EPSG = 4326
METRES_PER_MILE = 1609.344


def inspect_gpkg(gpkg_path: Path) -> None:
    layers = fiona.listlayers(gpkg_path)
    print(f"Layers in {gpkg_path.name}: {layers}\n")
    for layer in ("fixed_corridor_belts", "fixed_corridor_lines", "forfeiture_corridors"):
        if layer in layers:
            gdf = gpd.read_file(gpkg_path, layer=layer).drop(columns="geometry")
            print(f"=== {layer} ({len(gdf)} rows) ===")
            print(gdf.to_string(index=False))
            print()


def load_states_5070(states_path: Path | None) -> tuple[gpd.GeoDataFrame | None, str | None]:
    if states_path is None or not states_path.exists():
        return None, None
    states = gpd.read_file(states_path).to_crs(EQUAL_AREA_EPSG)
    for col in ("STUSPS", "postal", "POSTAL", "STATE_ABBR", "abbr", "stusps"):
        if col in states.columns:
            return states[[col, "geometry"]].copy(), col
    raise ValueError(f"No 2-letter state code column in {states_path}: {list(states.columns)}")


def detect_portion_labels(fixed_belts: gpd.GeoDataFrame) -> dict[str, object]:
    """Read existing portion labels from fixed_corridor_belts so we preserve exact conventions."""
    labels = {"all": "all", "states": "states", "territories": "territories"}
    if "portion" not in fixed_belts.columns:
        return labels
    counts = fixed_belts["road"].value_counts()
    single_roads = counts[counts == 1].index
    if len(single_roads) > 0:
        labels["all"] = fixed_belts.loc[fixed_belts["road"].isin(single_roads), "portion"].iloc[0]
    split_roads = counts[counts > 1].index
    if len(split_roads) > 0:
        sub = fixed_belts.loc[fixed_belts["road"] == split_roads[0]].sort_values("miles_each_side")
        if len(sub) >= 2:
            labels["states"] = sub["portion"].iloc[0]
            labels["territories"] = sub["portion"].iloc[-1]
    return labels


NON_FEDERAL_STATES = {"AK", "HI", "PR", "VI", "GU", "MP", "AS", "TX"}


def build_split_belts(
    line_4326,
    miles_states: float,
    miles_territories: float,
    states_at_act: list[str],
    states_gdf: gpd.GeoDataFrame | None,
    state_col: str | None,
) -> list[tuple[str, float, object]]:
    """Return list of (scope_key, width_miles, belt_geom_4326), clipped to lower-48 federal states (excl. TX)."""
    line_5070 = gpd.GeoSeries([line_4326], crs=STORAGE_EPSG).to_crs(EQUAL_AREA_EPSG).iloc[0]

    federal_land = None
    if states_gdf is not None and state_col is not None:
        federal_land = unary_union(
            states_gdf.loc[~states_gdf[state_col].isin(NON_FEDERAL_STATES), "geometry"].values
        )

    if miles_states == miles_territories or not states_at_act:
        width = miles_territories if not states_at_act else miles_states
        belt_5070 = line_5070.buffer(width * METRES_PER_MILE, cap_style="flat", join_style="round")
        if federal_land is not None:
            belt_5070 = belt_5070.intersection(federal_land)
        if belt_5070.is_empty:
            return []
        belt_4326 = gpd.GeoSeries([belt_5070], crs=EQUAL_AREA_EPSG).to_crs(STORAGE_EPSG).iloc[0]
        return [("all", width, belt_4326)]

    if states_gdf is None or state_col is None:
        raise ValueError(
            f"State/territory split ({miles_states} vs {miles_territories} mi for {states_at_act}) "
            f"requires --states (default not found: {DEFAULT_STATES})."
        )

    state_subset = states_gdf.loc[states_gdf[state_col].isin(states_at_act), "geometry"]
    if state_subset.empty:
        raise ValueError(f"None of states_at_act={states_at_act} matched column '{state_col}'.")
    states_union = unary_union(state_subset.values)

    results: list[tuple[str, float, object]] = []
    in_states = line_5070.intersection(states_union)
    in_terrs = line_5070.difference(states_union)

    if not in_states.is_empty:
        b_st = in_states.buffer(miles_states * METRES_PER_MILE, cap_style="flat", join_style="round")
        b_st = b_st.intersection(states_union)
        if federal_land is not None:
            b_st = b_st.intersection(federal_land)
        if not b_st.is_empty:
            b_st_4326 = gpd.GeoSeries([b_st], crs=EQUAL_AREA_EPSG).to_crs(STORAGE_EPSG).iloc[0]
            results.append(("states", miles_states, b_st_4326))

    if not in_terrs.is_empty:
        b_tr = in_terrs.buffer(miles_territories * METRES_PER_MILE, cap_style="flat", join_style="round")
        b_tr = b_tr.difference(states_union)
        if federal_land is not None:
            b_tr = b_tr.intersection(federal_land)
        if not b_tr.is_empty:
            b_tr_4326 = gpd.GeoSeries([b_tr], crs=EQUAL_AREA_EPSG).to_crs(STORAGE_EPSG).iloc[0]
            results.append(("territories", miles_territories, b_tr_4326))

    return results


JUNCTION_TOLERANCE_METRES = 3000
LEGACY_EXCLUDED_ROADS = {"Colorado Chiquito headwaters along the 35th parallel to the Colorado"}


def _as_coords(line):
    if line.geom_type == "LineString":
        return list(line.coords)
    return [c for part in line.geoms for c in part.coords]


def _local_run(coords: list, from_end: bool, length: float) -> list:
    """Vertices walking away from one end of a line for roughly `length` metres, junction first."""
    from shapely.geometry import LineString

    seq = coords[::-1] if from_end else coords
    line = LineString(seq)
    cut = min(length, line.length)
    out = [seq[0]]
    walked = 0.0
    for a, b in zip(seq, seq[1:]):
        step = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
        if walked + step >= cut:
            out.append(line.interpolate(cut).coords[0])
            break
        out.append(b)
        walked += step
    return out


def base_citation(citation) -> str | None:
    if citation is None or (isinstance(citation, float) and pd.isna(citation)):
        return None
    return " ".join(str(citation).split()) or None


def junction_endpoints(
    road: str, line_4326, network_5070: dict[str, object], network_citations: dict[str, str | None]
) -> list:
    """Endpoints shared with another line of the same grant act, which the act describes as one road.

    Returns (point, joined_local_line, other_road); termini shared with other grants keep flat caps.
    """
    from shapely.geometry import LineString, Point

    coords = _as_coords(gpd.GeoSeries([line_4326], crs=STORAGE_EPSG).to_crs(EQUAL_AREA_EPSG).iloc[0])
    probe = 20000
    found = []
    for self_from_end in (False, True):
        end = Point(coords[-1] if self_from_end else coords[0])
        for other, other_line in network_5070.items():
            if other == road:
                continue
            own_citation = network_citations.get(road)
            if own_citation is None or network_citations.get(other) != own_citation:
                continue
            other_coords = _as_coords(other_line)
            for other_from_end in (False, True):
                other_end = Point(other_coords[-1] if other_from_end else other_coords[0])
                if other_end.distance(end) > JUNCTION_TOLERANCE_METRES:
                    continue
                self_run = _local_run(coords, self_from_end, probe)
                other_run = _local_run(other_coords, other_from_end, probe)
                joined = LineString(self_run[::-1] + other_run[1:])
                found.append((end, joined, other))
    return found


def add_junction_caps(
    belt_pieces: list[tuple[str, float, object]],
    junctions: list,
    states_at_act: list[str],
    states_gdf: gpd.GeoDataFrame | None,
    state_col: str | None,
) -> list[tuple[str, float, object]]:
    if not junctions or not belt_pieces:
        return belt_pieces
    federal_land = None
    states_union = None
    if states_gdf is not None and state_col is not None:
        federal_land = unary_union(
            states_gdf.loc[~states_gdf[state_col].isin(NON_FEDERAL_STATES), "geometry"].values
        )
        if states_at_act:
            states_union = unary_union(
                states_gdf.loc[states_gdf[state_col].isin(states_at_act), "geometry"].values
            )
    capped = []
    for scope, width, geom_4326 in belt_pieces:
        geom_5070 = gpd.GeoSeries([geom_4326], crs=STORAGE_EPSG).to_crs(EQUAL_AREA_EPSG).iloc[0]
        radius = width * METRES_PER_MILE
        fill = unary_union([
            joined.buffer(radius, cap_style="flat", join_style="round").intersection(pt.buffer(radius))
            for pt, joined, _ in junctions
        ])
        if scope == "states" and states_union is not None:
            fill = fill.intersection(states_union)
        elif scope == "territories" and states_union is not None:
            fill = fill.difference(states_union)
        if federal_land is not None:
            fill = fill.intersection(federal_land)
        geom_5070 = geom_5070.union(fill)
        capped.append((scope, width, gpd.GeoSeries([geom_5070], crs=EQUAL_AREA_EPSG).to_crs(STORAGE_EPSG).iloc[0]))
    return capped


def parse_states(val) -> list[str]:
    if pd.isna(val) or not str(val).strip():
        return []
    return [s.strip().upper() for s in str(val).split(",") if s.strip()]


def build_row(template_cols: list[str], base_attrs: dict | None, updates: dict, geom) -> dict:
    row = {col: None for col in template_cols if col != "geometry"}
    if base_attrs:
        for k, v in base_attrs.items():
            if k in row and k != "geometry":
                row[k] = v
    for k, v in updates.items():
        if k in row or k in ("alignment_source", "grant_status", "amendment_citation"):
            row[k] = v
    row["geometry"] = geom
    return row


def patch_geopackage(
    spec_path: Path,
    centerlines_path: list[Path] | None,
    states_path: Path | None,
    widths_only: bool,
    dry_run: bool,
) -> None:
    spec = pd.read_csv(spec_path, dtype=str)
    states_gdf, state_col = load_states_5070(states_path)

    traced_lines: dict[str, object] = {}
    traced_sources: dict[str, str] = {}
    if centerlines_path and not widths_only:
        for one_path in centerlines_path:
            cl_path = one_path if one_path.is_absolute() else PROJECT / one_path
            cl_gdf = gpd.read_file(cl_path).to_crs(STORAGE_EPSG)
            if "road" not in cl_gdf.columns:
                raise ValueError(f"{cl_path} must contain a 'road' column matching grant_widths_spec.csv")
            loaded = 0
            for _, r in cl_gdf.iterrows():
                if r.geometry is not None and not r.geometry.is_empty:
                    road_name = str(r["road"]).strip()
                    traced_lines[road_name] = r.geometry
                    if "alignment_source" in cl_gdf.columns and pd.notna(r["alignment_source"]):
                        traced_sources[road_name] = str(r["alignment_source"])
                    loaded += 1
            print(f"Loaded {loaded} centerlines from {cl_path.name}")

    if not dry_run and not BACKUP_FILE.exists():
        shutil.copy2(CORRIDOR_FILE, BACKUP_FILE)
        print(f"Backup saved to {BACKUP_FILE.name}")

    with tempfile.TemporaryDirectory() as tmpdir:
        working = Path(tmpdir) / CORRIDOR_FILE.name
        shutil.copy2(CORRIDOR_FILE, working)

        fixed_lines = gpd.read_file(working, layer="fixed_corridor_lines")
        fixed_belts = gpd.read_file(working, layer="fixed_corridor_belts")
        corridor_lines = gpd.read_file(working, layer="corridor_lines")
        corridor_belts = gpd.read_file(working, layer="corridor_grant_belts")

        portion_labels = detect_portion_labels(fixed_belts)
        print(f"Detected fixed_corridor_belts portion labels: {portion_labels}")

        for gdf in (fixed_lines, fixed_belts, corridor_lines, corridor_belts):
            for col in ("alignment_source", "grant_status", "amendment_citation"):
                if col not in gdf.columns:
                    gdf[col] = None

        replaced_roads = {
            str(r).strip() for r, road in zip(spec["replaces_road"], spec["road"])
            if pd.notna(r) and str(r).strip() != str(road).strip()
        }
        network_4326 = {
            road: geom
            for layer in (corridor_lines.to_crs(STORAGE_EPSG), fixed_lines.to_crs(STORAGE_EPSG))
            for road, geom in zip(layer["road"], layer.geometry)
        }
        network_4326.update(traced_lines)
        network_citations = {
            road: base_citation(citation)
            for layer in (corridor_lines, fixed_lines)
            for road, citation in zip(layer["road"], layer["citation"])
        }
        network_citations.update({str(r).strip(): base_citation(c) for r, c in zip(spec["road"], spec["citation"])})
        network_5070 = {
            road: gpd.GeoSeries([geom], crs=STORAGE_EPSG).to_crs(EQUAL_AREA_EPSG).iloc[0]
            for road, geom in network_4326.items()
            if geom is not None and road not in replaced_roads and road not in LEGACY_EXCLUDED_ROADS
        }

        updated_count = 0
        skipped_no_geom = []

        for _, row in spec.iterrows():
            spec_road = str(row["road"]).strip()
            replaces = str(row["replaces_road"]).strip() if pd.notna(row["replaces_road"]) else ""
            target_layer = str(row["target_layer"]).strip()
            m_st = float(row["miles_each_side_states"])
            m_tr = float(row["miles_each_side_territories"])
            st_list = parse_states(row["states_at_act"])
            st_str = ",".join(st_list) if st_list else None

            has_traced = spec_road in traced_lines
            geom = traced_lines.get(spec_road)
            active_road = spec_road if (has_traced or not replaces) else replaces
            source_label = traced_sources.get(spec_road, row["alignment_source"]) if has_traced else "existing_chord_rebuffered"

            existing_line_attrs = None
            if geom is None:
                lookup_names = [n for n in (spec_road, replaces) if n]
                match_fl = fixed_lines.loc[fixed_lines["road"].isin(lookup_names)]
                if not match_fl.empty:
                    geom = match_fl.geometry.iloc[0]
                    existing_line_attrs = match_fl.iloc[0].to_dict()
                else:
                    match_cl = corridor_lines.loc[corridor_lines["road"].isin(lookup_names)]
                    if not match_cl.empty:
                        geom = match_cl.geometry.iloc[0]
                        existing_line_attrs = match_cl.iloc[0].to_dict()

            if geom is None:
                skipped_no_geom.append(spec_road)
                continue

            length_mi = round(
                gpd.GeoSeries([geom], crs=STORAGE_EPSG).to_crs(EQUAL_AREA_EPSG).length.iloc[0]
                / METRES_PER_MILE,
                1,
            )

            belt_pieces = build_split_belts(geom, m_st, m_tr, st_list, states_gdf, state_col)
            junctions = junction_endpoints(active_road, geom, network_5070, network_citations)
            belt_pieces = add_junction_caps(belt_pieces, junctions, st_list, states_gdf, state_col)
            if junctions:
                print(f"    junction fill: {spec_road} <> {'; '.join(o for _, _, o in junctions)}")
            drop_names = {n for n in (spec_road, replaces, active_road) if n}

            if target_layer == "fixed_corridor_belts":
                old_mask = fixed_belts["road"].isin(drop_names)
                existing_belt_attrs = (
                    fixed_belts.loc[old_mask].iloc[0].to_dict() if old_mask.any() else None
                )

                # Update fixed_corridor_lines
                fixed_lines = fixed_lines.loc[~fixed_lines["road"].isin(drop_names)].copy()
                line_updates = {
                    "road": active_road,
                    "act_date": row["act_date"],
                    "citation": row["citation"],
                    "amendment_citation": row["amendment_citation"],
                    "miles_each_side_states": m_st,
                    "miles_each_side_territories": m_tr,
                    "states_at_act": st_str,
                    "length_miles": length_mi,
                    "alignment_source": source_label,
                    "grant_status": row["grant_status"],
                }
                fixed_lines = pd.concat(
                    [
                        fixed_lines,
                        gpd.GeoDataFrame(
                            [build_row(list(fixed_lines.columns), existing_line_attrs, line_updates, geom)],
                            crs=STORAGE_EPSG,
                        ),
                    ],
                    ignore_index=True,
                )

                # Update fixed_corridor_belts (same road name across portions, exact portion values)
                fixed_belts = fixed_belts.loc[~old_mask].copy()
                new_belt_rows = []
                for scope, width_mi, b_geom in belt_pieces:
                    b_updates = {
                        "road": active_road,
                        "citation": row["citation"],
                        "portion": portion_labels[scope],
                        "miles_each_side": width_mi,
                        "amendment_citation": row["amendment_citation"],
                        "alignment_source": source_label,
                        "grant_status": row["grant_status"],
                    }
                    new_belt_rows.append(
                        build_row(list(fixed_belts.columns), existing_belt_attrs, b_updates, b_geom)
                    )
                fixed_belts = pd.concat(
                    [fixed_belts, gpd.GeoDataFrame(new_belt_rows, crs=STORAGE_EPSG)],
                    ignore_index=True,
                )

            elif target_layer == "corridor_grant_belts":
                old_line_mask = corridor_lines["road"].isin(drop_names)
                old_belt_mask = corridor_belts["road"].isin(drop_names)
                existing_belt_attrs = (
                    corridor_belts.loc[old_belt_mask].iloc[0].to_dict() if old_belt_mask.any() else None
                )

                corridor_lines = corridor_lines.loc[~old_line_mask].copy()
                line_updates = {
                    "road": active_road,
                    "act_date": row["act_date"],
                    "citation": row["citation"],
                    "amendment_citation": row["amendment_citation"],
                    "miles_each_side": m_st,
                    "length_miles": length_mi,
                    "alignment_source": source_label,
                    "grant_status": row["grant_status"],
                }
                corridor_lines = pd.concat(
                    [
                        corridor_lines,
                        gpd.GeoDataFrame(
                            [build_row(list(corridor_lines.columns), existing_line_attrs, line_updates, geom)],
                            crs=STORAGE_EPSG,
                        ),
                    ],
                    ignore_index=True,
                )

                corridor_belts = corridor_belts.loc[~old_belt_mask].copy()
                new_belt_rows = []
                for scope, width_mi, b_geom in belt_pieces:
                    belt_name = active_road if scope == "all" else f"{active_road} ({scope})"
                    b_updates = {
                        "road": belt_name,
                        "act_date": row["act_date"],
                        "citation": row["citation"],
                        "amendment_citation": row["amendment_citation"],
                        "miles_each_side": width_mi,
                        "alignment_source": source_label,
                        "grant_status": row["grant_status"],
                    }
                    new_belt_rows.append(
                        build_row(list(corridor_belts.columns), existing_belt_attrs, b_updates, b_geom)
                    )
                corridor_belts = pd.concat(
                    [corridor_belts, gpd.GeoDataFrame(new_belt_rows, crs=STORAGE_EPSG)],
                    ignore_index=True,
                )

            updated_count += 1
            pieces_desc = ", ".join(f"{portion_labels[s]}:{w:.0f}mi" for s, w, _ in belt_pieces)
            print(f"  [OK] {active_road} -> [{pieces_desc}], {length_mi} mi, source={source_label}")

        if states_gdf is not None and state_col is not None:
            federal_land_4326 = gpd.GeoSeries(
                [unary_union(states_gdf.loc[~states_gdf[state_col].isin(NON_FEDERAL_STATES), "geometry"].values)],
                crs=EQUAL_AREA_EPSG,
            ).to_crs(STORAGE_EPSG).iloc[0]
            legacy_acres_before = corridor_belts.to_crs(EQUAL_AREA_EPSG).area.sum() / 4046.856
            corridor_belts = corridor_belts.to_crs(STORAGE_EPSG)
            corridor_belts["geometry"] = corridor_belts.geometry.intersection(federal_land_4326)
            corridor_belts = corridor_belts.loc[~corridor_belts.geometry.is_empty].copy()
            legacy_acres_after = corridor_belts.to_crs(EQUAL_AREA_EPSG).area.sum() / 4046.856
            print(f"Clipped corridor_grant_belts to federal land: {legacy_acres_before - legacy_acres_after:,.0f} acres removed")

        print(f"\nUpdated {updated_count} grant specs.")
        if skipped_no_geom:
            print(f"Skipped {len(skipped_no_geom)} specs awaiting traced centerlines:")
            for s in skipped_no_geom:
                print(f"  - {s}")

        if dry_run:
            print("\nDry run complete; no files written.")
            return

        gpd.GeoDataFrame(fixed_lines, crs=STORAGE_EPSG).to_file(
            working, layer="fixed_corridor_lines", driver="GPKG"
        )
        gpd.GeoDataFrame(fixed_belts, crs=STORAGE_EPSG).to_file(
            working, layer="fixed_corridor_belts", driver="GPKG"
        )
        gpd.GeoDataFrame(corridor_lines, crs=STORAGE_EPSG).to_file(
            working, layer="corridor_lines", driver="GPKG"
        )
        gpd.GeoDataFrame(corridor_belts, crs=STORAGE_EPSG).to_file(
            working, layer="corridor_grant_belts", driver="GPKG"
        )
        shutil.copy2(working, CORRIDOR_FILE)
        print(f"\nWrote patched layers to {CORRIDOR_FILE}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--inspect", action="store_true", help="Print fixed belts/lines and forfeiture tables")
    parser.add_argument("--spec", type=Path, default=DEFAULT_SPEC)
    parser.add_argument("--centerlines", type=Path, nargs="+", default=None, help="Centerline GeoPackages; later files override earlier ones by road")
    parser.add_argument("--states", type=Path, default=DEFAULT_STATES, help="US state polygons")
    parser.add_argument("--widths-only", action="store_true", help="Only re-buffer existing lines with fixed widths")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.inspect:
        inspect_gpkg(CORRIDOR_FILE)
        return

    patch_geopackage(
        spec_path=args.spec,
        centerlines_path=args.centerlines,
        states_path=args.states,
        widths_only=args.widths_only,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    main()