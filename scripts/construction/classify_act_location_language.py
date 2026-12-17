import csv, re, pathlib

project = pathlib.Path(__file__).resolve().parents[2]
act_text_directory = project / "data/statutes/act_text"
acts = list(csv.DictReader(open(project / "data/railroad_grants/railroad_grant_acts_coded.csv", encoding="utf-8")))

patterns = {
    "general_route_map": r"general(\W+\w+){0,4}?\W+route|designating(\W+\w+){0,7}?\W+route|map\s+designating|designated\s+route",
    "definite_location": r"defi-?\s?nitely(\W+\w+){0,6}?\W+(fixed|located)|defi-(\W+\w+){0,5}?\W+nitely\W+fixed|predefinitely\s+fixed|designated\s+by\s+a\s+plat|filing\s+a\s+plat|plat\s+thereof\s+filed|maps(\W+\w+){0,10}?\W+survey\s+and\s+location|file\s+a\s+map\s+thereof",
    "map_of_survey": r"map(\W+\w+){0,4}?\W+of\W+(\w+\W+){0,9}?the\W+survey\W+of\W+said\W+railroad",
    "withdrawal": r"withdraw[a-z]*(\W+\w+){0,8}?\W+(preemption|pre-emption|sale|market)",
}

def find_file(citation):
    volume, page = re.match(r"(\d+) Stat\. (\d+)", citation).groups()
    matches = sorted(p for p in act_text_directory.glob(f"STATUTE-{volume}-Pg{page}_ch*.txt") if not p.stem.endswith("L") or p.stem.endswith("XL"))
    return matches[0] if matches else None

def chapter_slice(text, roman):
    heading = re.search(r"C\s?[Hh]\s?[Aa]\s?[Pp]\s?\.\s*" + r"\s?".join(roman) + r"\s?\.", text)
    if heading is None:
        heading = re.search(r"C\s?[Hh]\s?[Aa]\s?[Pp]\s?\.\s*" + r"\s?".join(roman[:-1]) + r"\s?[IL]\s?[.,\u2014-]", text)
    if heading is None:
        return text, "chapter heading not found; whole file used"
    end = re.search(r"A\s?p\s?p\s?r\s?o\s?v\s?e\s?d\s?[,.]", text[heading.end():])
    stop = heading.end() + end.end() + 40 if end else len(text)
    return text[heading.start():stop], "sliced to chapter"

rows = []
for act in acts:
    path = find_file(act["citation"])
    base = {"act_date": act["act_date"], "citation": act["citation"], "grant_recipient": act["grant_recipient"]}
    if path is None:
        rows.append({**base, "act_text_file": "not found", "event_language": "act text not found"})
        continue
    roman = re.search(r"_ch([IVXLC]+)$", path.stem).group(1)
    full_text = re.sub(r"\s+", " ", path.read_text(encoding="utf-8", errors="ignore"))
    text, slice_note = chapter_slice(full_text, roman)
    section_marks = [(m.start(), m.group(1)) for m in re.finditer(r"S\s?ec\s?\.\s*(\d+)", text)]
    page_marks = [(m.start(), m.group(1)) for m in re.finditer(r"\[\[printed page (\d+)", full_text)]
    offset = full_text.find(text[:200])
    found = False
    for event_language, pattern in patterns.items():
        for match in re.finditer(pattern, text, flags=re.I):
            found = True
            section = next((s for position, s in reversed(section_marks) if position < match.start()), "1")
            page = next((p for position, p in reversed(page_marks) if position < offset + match.start()), "")
            rows.append({**base, "act_text_file": path.name, "slice_note": slice_note, "event_language": event_language,
                         "section": section, "printed_page": page,
                         "passage": text[max(0, match.start() - 160): match.end() + 160].strip()})
    if not found:
        rows.append({**base, "act_text_file": path.name, "slice_note": slice_note, "event_language": "none in act text"})

columns = ["act_date", "citation", "grant_recipient", "act_text_file", "slice_note", "event_language", "section", "printed_page", "passage"]
with open(project / "data/railroad_grants/grant_act_location_language.csv", "w", newline="", encoding="utf-8") as handle:
    writer = csv.DictWriter(handle, fieldnames=columns)
    writer.writeheader()
    writer.writerows(rows)

summary = {}
for row in rows:
    summary.setdefault((row["act_date"], row["citation"], row.get("slice_note", "")), set()).add(row["event_language"])
for key, value in summary.items():
    print(key[0], key[1], key[2], sorted(value))
