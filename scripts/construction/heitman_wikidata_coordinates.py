"""Coordinates (P625) and their references for Wikidata items of candidate articles, 50 items per request.
Usage: python heitman_wikidata_coordinates.py <work_folder> [seconds]"""
import json
import sys
import time
from pathlib import Path

work_folder = Path(sys.argv[1])
sys.path.insert(0, str(work_folder))
from wiki_client import wikidata

time_budget_seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 150
start_time = time.time()
output_path = work_folder / 'wikidata_coordinates.json'
coordinates = json.loads(output_path.read_text()) if output_path.exists() else {}
items = set()
for page_path in (work_folder / 'pages').glob('*.json'):
    item = json.loads(page_path.read_text()).get('wikibase_item')
    if item:
        items.add(item)
if len(sys.argv) > 3:
    items = set(Path(sys.argv[3]).read_text().split())
remaining = sorted(items - set(coordinates))
while remaining and time.time() - start_time < time_budget_seconds:
    batch, remaining = remaining[:50], remaining[50:]
    response = wikidata(action='wbgetentities', ids='|'.join(batch), props='claims')
    for item, entity in response.get('entities', {}).items():
        claims = entity.get('claims', {}).get('P625', [])
        record = []
        for claim in claims:
            value = claim.get('mainsnak', {}).get('datavalue', {}).get('value')
            if not value:
                continue
            references = []
            for reference in claim.get('references', []):
                for property_id, snaks in reference.get('snaks', {}).items():
                    for snak in snaks:
                        data = snak.get('datavalue', {}).get('value')
                        references.append({'property': property_id, 'value': data.get('id') if isinstance(data, dict) and 'id' in data else data})
            record.append({'latitude': value['latitude'], 'longitude': value['longitude'], 'precision': value.get('precision'), 'references': references})
        coordinates[item] = record
    for item in batch:
        coordinates.setdefault(item, [])
    output_path.write_text(json.dumps(coordinates))
print('items', len(coordinates), 'with P625', sum(1 for value in coordinates.values() if value), 'remaining', len(remaining))
