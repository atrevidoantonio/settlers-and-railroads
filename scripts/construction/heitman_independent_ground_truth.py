"""Task 4 ground truth: engagements identified by date and units (or place) in Wikipedia or a historical marker, with coordinates
not sourced to the Geographic Names Information System. Replaces earlier GT-INDEPENDENT rows in heitman_ground_truth.csv.
Usage: python heitman_independent_ground_truth.py <project_folder>"""
import re
import shutil
import sys
from pathlib import Path

import pandas as pd

heitman_folder = Path(sys.argv[1]) / 'data/heitman'
truth_path = heitman_folder / 'heitman_ground_truth.csv'
backup = heitman_folder / 'heitman_ground_truth_before_wikipedia_rebuild.csv'
if not backup.exists():
    shutil.copy2(truth_path, backup)
truth = pd.read_csv(backup)
truth = truth[~truth.ground_truth_id.str.startswith('GT-INDEPENDENT-')]
engagements = pd.read_csv(heitman_folder / 'heitman_engagements_1790_1902.csv')[['row_id', 'year', 'place']]

sources = []
for file_name, basis in (('heitman_engagement_identifications_wikipedia.csv', 'Wikipedia article matched by date, state and place or units'),
                         ('heitman_engagement_identifications_markers.csv', 'historical marker; engagement identified in Wikipedia by date, state and place or units'),
                         ('heitman_engagement_identifications_sites.csv', 'article coordinates or National Register site; engagement identified by date and units')):
    path = heitman_folder / file_name
    if path.exists():
        sources.append(pd.read_csv(path).assign(ground_truth_basis=basis))
independent = pd.concat(sources, ignore_index=True).drop_duplicates('row_id', keep='last')
gnis_sourced = independent.location_source_citation.str.contains('Geographic Names Information System|army_posts_gazetteer', regex=True)
independent = independent[~gnis_sourced & independent.latitude.notna()]
independent = independent.merge(engagements, on='row_id', how='left')
urls = independent.location_source_citation.str.findall(r'https?://\S+?(?=[ ,;)]|$)').map(lambda found: ' ; '.join(dict.fromkeys(found)))
rows = pd.DataFrame({
    'ground_truth_id': 'GT-INDEPENDENT-' + independent.row_id.astype(str),
    'heitman_row_id': independent.row_id,
    'year': independent.year,
    'place': independent.place,
    'ground_truth_basis': independent.ground_truth_basis + ', confidence ' + independent.identification_confidence,
    'ground_truth_latitude': independent.latitude,
    'ground_truth_longitude': independent.longitude,
    'ground_truth_tolerance_note': 'radius ' + independent.uncertainty_km.astype(str) + ' km',
    'source_citation': independent.location_source_citation,
    'source_url': urls,
})
truth = pd.concat([truth, rows], ignore_index=True)
truth.to_csv(truth_path, index=False)
print('independent ground truth rows', len(rows), 'excluded as GNIS-sourced', int(gnis_sourced.sum()))
