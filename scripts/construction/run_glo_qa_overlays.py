"""Batch-fetch pre-georeferenced David Rumsey GLO XYZ maps, save local GeoTIFFs,
and plot verified_centerlines.gpkg + grant place-limit belts directly over each map.

Outputs:
  data/railroad_grants/route_maps/glo_*.tif   (georeferenced EPSG:3857 GeoTIFFs, if rasterio installed)
  figures/glo_qa/qa_*.png                     (high-res visual QA overlays)

Usage:
  python scripts/run_glo_qa_overlays.py
  python scripts/run_glo_qa_overlays.py --only montana kansas
  python scripts/run_glo_qa_overlays.py --no-geotiff
"""
from __future__ import annotations

import argparse
import io
import math
import urllib.request
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image

PROJECT = Path(__file__).resolve().parents[2]
GRANTS_DIR = PROJECT / "data/railroad_grants"
CORRIDOR_FILE = GRANTS_DIR / "charter_corridors_fixed.gpkg"
CENTERLINES_FILE = GRANTS_DIR / "verified_centerlines.gpkg"
MAPS_OUT_DIR = GRANTS_DIR / "route_maps"
QA_OUT_DIR = PROJECT / "figures/glo_qa"

WEB_MERCATOR_R = 20037508.342789244

RUMSEY_SHEETS = [
    {
        "slug": "montana_1883",
        "title": "GLO Montana Territory (1883) — Northern Pacific 40-mi Limits",
        "url": "https://wmts.oldmapsonline.org/maps/5fb1fc25-b155-54b7-9446-7c99ae15f3fc/2022-06-28T20:37:36.828219Z/{z}/{x}/{y}.png?key=TmpUefG04RzwcqpqRFAC",
        "bbox": (-116.2, 44.3, -104.0, 49.1),
        "zoom": 8,
        "road_filter": "Northern Pacific",
    },
    {
        "slug": "idaho_1883",
        "title": "GLO Idaho Territory (1883) — Northern Pacific Clark Fork / Pend d'Oreille",
        "url": "https://wmts.oldmapsonline.org/maps/128e4d91-380e-5031-a136-0bf9bdd797d4/2018-04-20T17:28:50.922743Z/{z}/{x}/{y}.png?key=TmpUefG04RzwcqpqRFAC",
        "bbox": (-117.3, 42.0, -111.0, 49.1),
        "zoom": 8,
        "road_filter": "Northern Pacific",
    },
    {
        "slug": "washington_1883",
        "title": "GLO Washington Territory (1883) — NP Main, Columbia & Cascade",
        "url": "https://wmts.oldmapsonline.org/maps/56060797-7500-5fc6-a10f-51fc19ff4ad5/2017-02-20T14:25:19.132722Z/{z}/{x}/{y}.png?key=TmpUefG04RzwcqpqRFAC",
        "bbox": (-124.8, 45.4, -116.8, 49.1),
        "zoom": 8,
        "road_filter": "Northern Pacific|Portland|Forest Grove",
    },
    {
        "slug": "dakota_1882",
        "title": "GLO Dakota Territory (1882) — Northern Pacific & Winona–St. Peter",
        "url": "https://wmts.oldmapsonline.org/maps/46c1c0fc-72de-590a-89b1-d81b92735a03/2019-01-12T00:09:04.820224Z/{z}/{x}/{y}.png?key=TmpUefG04RzwcqpqRFAC",
        "bbox": (-104.2, 42.4, -96.3, 49.1),
        "zoom": 8,
        "road_filter": "Northern Pacific|Winona|Hastings|Southern Minnesota|St. Paul",
    },
    {
        "slug": "arizona_1883",
        "title": "GLO Arizona Territory (1883) — Atlantic & Pacific, Texas & Pacific, SP",
        "url": "https://wmts.oldmapsonline.org/maps/a088b5ed-2084-5bad-8a50-a12737f9de55/2019-12-12T17:55:22.808456Z/{z}/{x}/{y}.png?key=TmpUefG04RzwcqpqRFAC",
        "bbox": (-115.0, 31.3, -108.9, 37.1),
        "zoom": 8,
        "road_filter": "Atlantic and Pacific|Texas Pacific|Southern Pacific",
    },
    {
        "slug": "kansas_1876",
        "title": "GLO State of Kansas (1876) — KP, AT&SF, Central Branch, St. Joseph, LL&G, MKT",
        "url": "https://wmts.oldmapsonline.org/maps/391192ba-1de8-5646-bf0a-264bb5108ec2/2018-08-27T23:52:43.700669Z/{z}/{x}/{y}.png?key=TmpUefG04RzwcqpqRFAC",
        "bbox": (-102.2, 36.9, -94.5, 40.1),
        "zoom": 8,
        "road_filter": "Kansas|Atchison|Leavenworth|Fort Riley|St. Joseph|Central Branch|Elwood|Hannibal",
    },
    {
        "slug": "map8_upper_midwest_1878",
        "title": "GLO 1878 Sheet 8 (MN/WI/MI) — NP, St. Vincent Ext., Winona, Hastings, S. Minn.",
        "url": "https://wmts.oldmapsonline.org/maps/9216a41c-cf84-52d5-a6c2-4272a39ac7ca/2019-10-03T15:46:41.360751Z/{z}/{x}/{y}.png?key=TmpUefG04RzwcqpqRFAC",
        "bbox": (-97.5, 43.3, -83.5, 49.2),
        "zoom": 7,
        "road_filter": "Northern Pacific|St. Paul|Winona|Hastings|Southern Minnesota|Stillwater|Minneapolis|Bay de Noquet|Fond du Lac|Madison",
    },
    {
        "slug": "map11_plains_1878",
        "title": "GLO 1878 Sheet 11 (WY/NE/CO/KS/SD) — UP, KP, Denver Pacific, B&MR, St. Joseph, AT&SF",
        "url": "https://wmts.oldmapsonline.org/maps/1c4e8a07-5c09-575a-a8b5-1af36fe7255d/2022-12-19T03:09:01.705130Z/{z}/{x}/{y}.png?key=TmpUefG04RzwcqpqRFAC",
        "bbox": (-111.2, 36.9, -95.2, 45.5),
        "zoom": 7,
        "road_filter": "Union Pacific|Kansas Pacific|Denver Pacific|Burlington|Sioux City|St. Joseph|Atchison|Central Branch|Leavenworth",
    },
]


def lonlat_to_tile(lon: float, lat: float, zoom: int) -> tuple[int, int]:
    n = 2 ** zoom
    x = int((lon + 180.0) / 360.0 * n)
    lat_rad = math.radians(max(min(lat, 85.0511), -85.0511))
    y = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    return max(0, min(n - 1, x)), max(0, min(n - 1, y))


def fetch_xyz_mosaic(xyz_url: str, bbox: tuple[float, float, float, float], zoom: int):
    min_lon, min_lat, max_lon, max_lat = bbox
    x0, y0 = lonlat_to_tile(min_lon, max_lat, zoom)
    x1, y1 = lonlat_to_tile(max_lon, min_lat, zoom)
    nx, ny = (x1 - x0 + 1), (y1 - y0 + 1)

    tiles: dict[tuple[int, int], Image.Image] = {}
    tw, th = 256, 256
    total = nx * ny
    for tx in range(x0, x1 + 1):
        for ty in range(y0, y1 + 1):
            url = xyz_url.replace("{z}", str(zoom)).replace("{x}", str(tx)).replace("{y}", str(ty))
            req = urllib.request.Request(url, headers={"User-Agent": "GreatSiouxNationQA/1.0"})
            try:
                with urllib.request.urlopen(req, timeout=20) as resp:
                    tile = Image.open(io.BytesIO(resp.read())).convert("RGBA")
                tw, th = tile.size
                tiles[(tx, ty)] = tile
            except Exception:
                pass

    canvas = Image.new("RGBA", (nx * tw, ny * th), (255, 255, 255, 255))
    for (tx, ty), tile in tiles.items():
        if tile.size != (tw, th):
            tile = tile.resize((tw, th), Image.Resampling.LANCZOS)
        canvas.alpha_composite(tile, ((tx - x0) * tw, (ty - y0) * th))

    tile_m = (2.0 * WEB_MERCATOR_R) / (2 ** zoom)
    extent_3857 = (
        -WEB_MERCATOR_R + x0 * tile_m,
        -WEB_MERCATOR_R + (x1 + 1) * tile_m,
        WEB_MERCATOR_R - (y1 + 1) * tile_m,
        WEB_MERCATOR_R - y0 * tile_m,
    )
    print(f"  Fetched {len(tiles)}/{total} tiles ({nx}x{ny} @ {tw}x{th}px, z={zoom})")
    return canvas, extent_3857, len(tiles)


def save_geotiff(img: Image.Image, extent_3857: tuple[float, float, float, float], out_tif: Path) -> None:
    try:
        import rasterio
        from rasterio.transform import from_bounds
    except ImportError:
        print("  [INFO] rasterio not installed; skipping GeoTIFF export (PNG QA still saved).")
        return

    arr = np.array(img.convert("RGB"))
    xmin, xmax, ymin, ymax = extent_3857
    transform = from_bounds(xmin, ymin, xmax, ymax, arr.shape[1], arr.shape[0])
    out_tif.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(
        out_tif,
        "w",
        driver="GTiff",
        height=arr.shape[0],
        width=arr.shape[1],
        count=3,
        dtype=arr.dtype,
        crs="EPSG:3857",
        transform=transform,
        compress="LZW",
    ) as dst:
        for b in range(3):
            dst.write(arr[:, :, b], b + 1)
    print(f"  Saved GeoTIFF -> {out_tif.relative_to(PROJECT)}")


def load_layers_3857():
    fb = gpd.read_file(CORRIDOR_FILE, layer="fixed_corridor_belts").to_crs(3857)
    cb = gpd.read_file(CORRIDOR_FILE, layer="corridor_grant_belts").to_crs(3857)
    # Drop legacy A&P corridor_grant_belts row to match grant_belts_cession_timing.py
    cb = cb.loc[~cb["road"].str.contains("Colorado Chiquito", case=False, na=False)]
    belts = gpd.GeoDataFrame(
        pd.concat([fb[["road", "geometry"]], cb[["road", "geometry"]]], ignore_index=True),
        crs=3857,
    )
    centerlines = (
        gpd.read_file(CENTERLINES_FILE).to_crs(3857) if CENTERLINES_FILE.exists() else None
    )
    return belts, centerlines


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", nargs="+", default=None, help="Filter sheets by slug substring (e.g. montana kansas)")
    parser.add_argument("--zoom-offset", type=int, default=0, help="Adjust zoom (-1 faster, +1 sharper)")
    parser.add_argument("--no-geotiff", action="store_true", help="Skip saving GeoTIFF files")
    args = parser.parse_args()

    QA_OUT_DIR.mkdir(parents=True, exist_ok=True)
    belts_all, centerlines_all = load_layers_3857()

    for sheet in RUMSEY_SHEETS:
        slug = sheet["slug"]
        if args.only and not any(tok.lower() in slug.lower() for tok in args.only):
            continue

        print(f"\n[{slug}] {sheet['title']}")
        zoom = max(5, min(10, sheet["zoom"] + args.zoom_offset))
        img, extent_3857, ok = fetch_xyz_mosaic(sheet["url"], sheet["bbox"], zoom)
        if ok == 0:
            print("  [WARN] 0 tiles returned; check network or zoom level.")
            continue

        if not args.no_geotiff:
            save_geotiff(img, extent_3857, MAPS_OUT_DIR / f"glo_{slug}.tif")

        fig, ax = plt.subplots(figsize=(15, 11), dpi=180)
        ax.imshow(img, extent=extent_3857, origin="upper")

        pat = sheet["road_filter"]
        sub_belts = belts_all.loc[belts_all["road"].str.contains(pat, case=False, na=False)]
        if not sub_belts.empty:
            sub_belts.plot(ax=ax, facecolor="#e8590c", alpha=0.16, edgecolor="#a63603", linewidth=1.3)

        if centerlines_all is not None:
            sub_cl = centerlines_all.loc[centerlines_all["road"].str.contains(pat, case=False, na=False)]
            if not sub_cl.empty:
                sub_cl.plot(ax=ax, color="#00ffff", linewidth=2.2, linestyle="--")

        ax.set_xlim(extent_3857[0], extent_3857[1])
        ax.set_ylim(extent_3857[2], extent_3857[3])
        ax.set_axis_off()
        ax.set_title(f"{sheet['title']}\n(Cyan dashed = verified_centerlines | Orange = statutory place limits)", fontsize=12)

        out_png = QA_OUT_DIR / f"qa_{slug}.png"
        fig.savefig(out_png, bbox_inches="tight", dpi=180)
        plt.close(fig)
        print(f"  Saved QA PNG  -> {out_png.relative_to(PROJECT)}")


if __name__ == "__main__":
    main()