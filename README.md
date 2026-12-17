# Settlers, Colonialism, and Primitive Accumulation

Replication files for the paper (`paper/settlers_colonialism_primitive_accumulation.tex`)

- the engagements data: battles and other engagements between U.S. forces or settlers and Indigenous nations, 1776 to 1911, from Heitman (1903), Sheridan (1882), Madley (2016), Dyer (1908) and the works cited in Wikipedia articles;
- the railroad grants analysis: grant belts, cession timing, engagement rates, the Royce area by year panel, the models and the figures.

## Layout

| Folder | Contents |
|---|---|
| `scripts/` | The pipeline, run in the order below from the repository root. |
| `scripts/construction/` | Scripts that built the source tables (transcription parsing, geocoding, grant corridors). Kept for provenance; see below. |
| `data/` | Transcriptions, geocoding inputs and corrections, and every derived table. |
| `docs/` | Method notes. Start with `docs/decisions.md`. |
| `paper/` | The paper's LaTeX source and bibliography. |
| `figures/`, `tables/` | Written by the scripts; not tracked. |

## External data

Scans, rasters, large public datasets and other binary files are not in git. They are on Google Drive, in the same `data/...` folder structure the scripts use:

**Google Drive folder:** https://drive.google.com/drive/folders/1709lnw_SAW3oseSaCobKA8VtiglA8Myy

`data_manifest_external.csv` lists every file (448 files, 2.0 GB) with its repository path, size, SHA-256 checksum, Google Drive file id, source, and whether the pipeline or only the construction scripts read it. `run_all.sh` downloads them first. To download them on their own:

```
python scripts/fetch_external_data.py                 # the 106 files the pipeline reads (380 MB)
python scripts/fetch_external_data.py --construction  # also the construction inputs (1.6 GB more)
```

Each file is downloaded by its Drive id to its path in the repository and checked against its checksum. Files already present with a matching checksum are skipped.

The pipeline files are the Atack (2016) railroads GIS file; the Royce cessions GeoPackage; Natural Earth; Haines and ICPSR (2010), ICPSR 2896; the Newberry Library Atlas of Historical County Boundaries; and Taylor's buffalo hide data. The construction inputs are the USGS Geographic Names Information System; Statutes at Large scans; General Land Office route maps with page images from Donaldson (1884) and the Land Decisions; page images from Heitman and the 1871 *Outline Description of the Posts*; terrain rasters; and the Wikipedia candidate article list.

## Environment

- Python 3.10 or later: `pip install -r environment/requirements.txt`
- R 4.3 or later: `Rscript environment/install_r_packages.R`
- LaTeX with `latexmk` for the paper.

`cession_timing_data.R`, `cession_timing_figures.R` and `great_sioux_reservation.R` download Census TIGER/Line boundaries through `tigris` and Natural Earth layers through `rnaturalearth`, so they need a network connection.

## Run order

`run_all.sh` runs everything. The steps, from the repository root:

1. `python scripts/merge_engagements.py` merges Heitman, Sheridan, the Wikipedia articles, Madley and Dyer into one record per engagement, assigns nations, nearest posts and campaigns, and writes `data/engagements_merged.json` and `data/army_posts_excluded.csv`.
2. `python scripts/engagements_combined_csv.py` writes `data/engagements_combined.csv` and the per-source tables.
3. `python scripts/grant_belts_cession_timing.py` intersects the grant belts with the Royce areas.
4. `Rscript scripts/atack_track_grantee_assignment.R` assigns Atack track to grantee companies.
5. `Rscript scripts/cession_timing_data.R` writes `data/cession_timing.csv` and `data/rail_first_map.gpkg`.
6. `python scripts/grant_belt_engagement_timing.py`, then again with `army`, writes the engagement rate tables.
7. `python scripts/polygon_year_panel.py` writes `data/polygon_year_panel.csv`.
8. `Rscript scripts/polygon_year_models.R` writes `tables/` and the event study coefficients.
9. The figure scripts: `cession_timing_figures.R`, `laramie_1851_plot.R`, `great_sioux_reservation.R`, `great_sioux_reservation_maps.R`, `bison_hunt.R`.
10. `latexmk -pdf settlers_colonialism_primitive_accumulation.tex` in `paper/`.


## Construction scripts

`scripts/construction/` contains the scripts that produced the source tables the pipeline starts from: `data/heitman/heitman_geocoded.csv`, `data/sheridan/sheridan_engagements.csv`, `data/wikipedia/wikipedia_engagements.csv`, `data/madley/madley_geo.json`, `data/dyer/dyer_geo.json`, the army posts and the grant corridor GeoPackages.
