"""
Digitize railroad centerlines directly from georeferenced GLO GeoTIFFs
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from shapely.geometry import LineString

PROJECT = Path(__file__).resolve().parents[2]
GRANTS_DIR = PROJECT / "data/railroad_grants"
OUT_GPKG = GRANTS_DIR / "glo_traced_centerlines.gpkg"
LAYER_NAME = "glo_traced_centerlines"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tif", type=Path, required=True, help="Georeferenced GLO GeoTIFF (from run_glo_qa_overlays.py)")
    parser.add_argument("--road", type=str, required=True, help="Road name matching grant_widths_spec.csv")
    parser.add_argument("--rumsey-id", type=str, required=True, help="David Rumsey List No. (e.g. 2313.000)")
    args = parser.parse_args()

    tif_path = args.tif if args.tif.is_absolute() else PROJECT / args.tif
    with rasterio.open(tif_path) as src:
        rgb = np.transpose(src.read([1, 2, 3]), (1, 2, 0))
        bounds = src.bounds
        src_crs = src.crs

    to_4326 = Transformer.from_crs(src_crs, "EPSG:4326", always_xy=True)

    fig, ax = plt.subplots(figsize=(15, 11))
    extent = [bounds.left, bounds.right, bounds.bottom, bounds.top]
    ax.imshow(rgb, extent=extent, origin="upper")
    ax.set_title(
        f"Trace printed GLO line: {args.road} ({tif_path.name}, Rumsey {args.rumsey_id})\n"
        "Left-click = add vertex | Right-click = undo | Enter / 's' = save | 'q' = cancel",
        fontsize=11,
    )

    pts_src: list[tuple[float, float]] = []
    (line_artist,) = ax.plot([], [], color="#00ffff", linewidth=2.2, marker="o", markersize=4)
    saved = {"flag": False}

    def redraw() -> None:
        if pts_src:
            xs, ys = zip(*pts_src)
            line_artist.set_data(xs, ys)
        else:
            line_artist.set_data([], [])
        fig.canvas.draw_idle()

    def on_click(event) -> None:
        # Ignore clicks while pan/zoom toolbar mode is active
        if fig.canvas.toolbar is not None and fig.canvas.toolbar.mode != "":
            return
        if event.inaxes != ax or event.xdata is None or event.ydata is None:
            return
        if event.button == 1:
            pts_src.append((float(event.xdata), float(event.ydata)))
            redraw()
        elif event.button == 3 and pts_src:
            pts_src.pop()
            redraw()

    def on_key(event) -> None:
        if event.key in ("enter", "s"):
            if len(pts_src) < 2:
                print("Need at least 2 vertices before saving.")
                return
            saved["flag"] = True
            plt.close(fig)
        elif event.key in ("escape", "q"):
            plt.close(fig)

    fig.canvas.mpl_connect("button_press_event", on_click)
    fig.canvas.mpl_connect("key_press_event", on_key)
    plt.show()

    if not saved["flag"]:
        print("Cancelled; nothing saved.")
        return

    coords_4326 = [to_4326.transform(x, y) for x, y in pts_src]
    geom_4326 = LineString(coords_4326)
    length_mi = round(
        gpd.GeoSeries([geom_4326], crs=4326).to_crs(5070).length.iloc[0] / 1609.344, 1
    )

    new_row = gpd.GeoDataFrame(
        [{
            "road": args.road,
            "alignment_source": f"traced_from_glo_geotiff:{tif_path.name}",
            "rumsey_list_no": args.rumsey_id,
            "atack_independent": True,
            "n_vertices": len(coords_4326),
            "length_miles": length_mi,
            "traced_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "geometry": geom_4326,
        }],
        crs=4326,
    )

    if OUT_GPKG.exists():
        existing = gpd.read_file(OUT_GPKG, layer=LAYER_NAME)
        existing = existing.loc[existing["road"] != args.road]
        combined = gpd.GeoDataFrame(pd.concat([existing, new_row], ignore_index=True), crs=4326)
    else:
        combined = new_row

    combined.to_file(OUT_GPKG, layer=LAYER_NAME, driver="GPKG")
    print(f"Saved '{args.road}' ({len(coords_4326)} vertices, {length_mi} mi) -> {OUT_GPKG}")


if __name__ == "__main__":
    main()