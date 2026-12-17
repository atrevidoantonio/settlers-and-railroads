#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

python scripts/fetch_external_data.py

python scripts/merge_engagements.py
python scripts/engagements_combined_csv.py

python scripts/grant_belts_cession_timing.py
Rscript scripts/atack_track_grantee_assignment.R
Rscript scripts/cession_timing_data.R

python scripts/grant_belt_engagement_timing.py
python scripts/grant_belt_engagement_timing.py army
python scripts/polygon_year_panel.py
Rscript scripts/polygon_year_models.R

Rscript scripts/cession_timing_figures.R
Rscript scripts/laramie_1851_plot.R
Rscript scripts/great_sioux_reservation.R
Rscript scripts/great_sioux_reservation_maps.R
Rscript scripts/bison_hunt.R

cd paper
latexmk -pdf settlers_colonialism_primitive_accumulation.tex
