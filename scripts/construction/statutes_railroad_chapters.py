import re
import sys
import pandas as pd

work = sys.argv[1]
output_path = sys.argv[2]
congresses = [31, 32, 34, 37, 38, 39, 40, 41, 42]
chapter_heading = re.compile(r"CHAP\.\s*([CLXVI]+)\s*\.\s*[-—–]+\s*(An\s+Act|Joint\s+Resolution|A\s+Resolution)(.{0,600}?)(Be\s+it\s+(enacted|resolved)|Resolved)", re.I | re.S)
approved = re.compile(r"APPROVED,?\s+([A-Z][a-z]+)\.?\s+(\d{1,2}),?\s+(18\d\d)", re.I)
roman = {"C": 100, "L": 50, "X": 10, "V": 5, "I": 1}


def roman_to_int(text):
    total = 0
    for current, following in zip(text, text[1:] + " "):
        value = roman[current]
        total += -value if following in roman and roman[following] > value else value
    return total


rows = []
for congress in congresses:
    pages = open(f"{work}/llsl-c{congress}.txt", encoding="utf-8", errors="ignore").read().split("\f")
    offsets = []
    position = 0
    for page in pages:
        offsets.append(position)
        position += len(page) + 1
    full = "\f".join(pages)

    def page_of(index):
        return max(i for i, start in enumerate(offsets) if start <= index) + 1

    headings = list(chapter_heading.finditer(full))
    for k, heading in enumerate(headings):
        end = headings[k + 1].start() if k + 1 < len(headings) else len(full)
        title = re.sub(r"\s+", " ", heading.group(2) + heading.group(3)).strip()
        if not re.search(r"rail\s*-?\s*road|railway|land", title, re.I):
            continue
        body = full[heading.start():end]
        approval = approved.search(body)
        flat = re.sub(r"\s+", " ", body)
        indian_title = re.search(r".{0,250}extinguish.{0,250}", flat, re.I)
        rows.append(dict(
            congress=congress,
            chapter=roman_to_int(heading.group(1).upper()),
            chapter_roman=heading.group(1).upper(),
            title_ocr=title[:400],
            approved_ocr=" ".join(approval.groups()) if approval else None,
            pdf_page_start=page_of(heading.start()),
            pdf_page_end=page_of(end - 1),
            mentions_extinguish=bool(re.search(r"extinguish", flat, re.I)),
            mentions_indian=bool(re.search(r"\bIndian", flat)),
            extinguish_context_ocr=indian_title.group(0) if indian_title else None,
        ))

table = pd.DataFrame(rows)
table = table[table.title_ocr.str.contains(r"rail\s*-?\s*road|railway", case=False, regex=True)]
table.to_csv(output_path, index=False)
print(len(table))
print(table.groupby("congress").size().to_string())
