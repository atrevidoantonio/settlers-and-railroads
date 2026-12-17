"""Check that every file in data_manifest_external.csv is present with the recorded checksum."""
import csv
import hashlib
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
missing, mismatched = [], []
with open(root / 'data_manifest_external.csv', encoding='utf-8') as handle:
    rows = list(csv.DictReader(handle))
for row in rows:
    path = root / row['path']
    if not path.exists():
        missing.append(row['path'])
        continue
    digest = hashlib.sha256()
    with open(path, 'rb') as file:
        for block in iter(lambda: file.read(1 << 22), b''):
            digest.update(block)
    if digest.hexdigest() != row['sha256']:
        mismatched.append(row['path'])
print(f'{len(rows) - len(missing) - len(mismatched)} of {len(rows)} external files verified')
for path in missing:
    print('missing:', path)
for path in mismatched:
    print('checksum mismatch:', path)
sys.exit(1 if missing or mismatched else 0)
