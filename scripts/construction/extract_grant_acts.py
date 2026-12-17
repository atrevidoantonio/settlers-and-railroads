import json
import re
import subprocess
import sys
from pathlib import Path

volumes = Path(sys.argv[1])
output = Path(sys.argv[2])
output.mkdir(parents=True, exist_ok=True)
public_acts_offset = {9: 34, 10: 24, 11: 27, 12: 52, 13: 34, 14: 36, 16: 40}
index = json.loads((volumes / "page_index.json").read_text())
targets = [
    (9, 466, "LXI"), (10, 8, "XLV"), (10, 155, "LIX"), (11, 9, "XXVIII"), (11, 15, "XXXI"), (11, 17, "XLI"),
    (11, 18, "XLII"), (11, 20, "XLIII"), (11, 21, "XLIV"), (11, 30, "LXXXIII"), (11, 195, "XCIX"), (12, 489, "CXX"),
    (12, 772, "XCVIII"), (13, 64, "LXXIX"), (13, 66, "LXXX"), (13, 72, "LXXXIV"), (13, 356, "CCXVI"), (13, 365, "CCXVII"),
    (14, 87, "CLXVIII"), (14, 210, "CCXII"), (14, 236, "CCXLI"), (14, 239, "CCXLII"), (14, 289, "CCLXX"),
    (14, 292, "CCLXXVIII"), (16, 94, "LXIX"), (16, 573, "CXXII"),
]
for volume, page, chapter in targets:
    pages = (volumes / f"def-{volume}.txt").read_text(errors="ignore").split("\f")
    numbers = index[str(volume)]
    start = page + public_acts_offset[volume]
    if numbers[start - 1] not in (page, None):
        matches = [i + 1 for i, n in enumerate(numbers) if n == page]
        start = min(matches, key=lambda p: abs(p - start)) if matches else start
    span = {(12, 489): 10, (13, 356): 10, (13, 365): 9, (14, 292): 9, (16, 573): 8, (14, 239): 4}.get((volume, page), 3)
    end = start + span - 1
    text = "".join(f"\n[[printed page {page + p - start} | pdf page {p}]]\n" + pages[p - 1] for p in range(start, end + 1))
    stem = f"STATUTE-{volume}-Pg{page}_ch{chapter}"
    (output / f"{stem}.txt").write_text(text)
    subprocess.run(["qpdf", str(volumes / f"STATUTE-{volume}.pdf"), "--pages", ".", f"{start}-{end}", "--", str(output / f"{stem}.pdf")], capture_output=True)
    print(f"{volume} Stat. {page} ch {chapter}: pdf pages {start}-{end}, printed number on first page read as {numbers[start - 1]}")
