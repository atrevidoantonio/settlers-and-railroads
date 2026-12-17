import re, html, csv, sys, pathlib

project = pathlib.Path(sys.argv[1])
raw = (project / "data/heitman/sources/nara_rg393_guide.html").read_text(encoding="utf-8", errors="ignore")
text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw)))
start = text.find("including: Fort Abercrombie")
end = text.find(" Maps ", start)
section = text[start + len("including: "): end if end > 0 else start + 60000]
section = re.sub(r"(\d)- (\d)", r"\1-\2", section)
entries = re.split(r";\s+|(?<!\b[A-Z])(?<!\bSt)(?<!\bFt)(?<!\bMt)\.\s+(?=[A-Z(])", section)
year_range = re.compile(r"(\d{4})(?:-(\d{2,4}))?(\*{0,2})")
rows = []
for entry in entries:
    entry = entry.strip().rstrip(".")
    ranges = list(year_range.finditer(entry))
    if not ranges:
        if rows and entry:
            rows[-1]["text"] += "; " + entry
        continue
    head = entry[: ranges[0].start()].strip().rstrip(",")
    parts = [p.strip() for p in head.split(",") if p.strip()]
    if not parts:
        if rows:
            rows[-1]["text"] += "; " + entry
            rows[-1]["record_years"] += "; " + entry
        continue
    state = parts[-1] if re.fullmatch(r"[A-Z]{2}|Indian Territory|Dakota Territory|Mexico|Santa Fe Route", parts[-1]) or len(parts[-1]) <= 3 else ""
    spans = []
    for r in ranges:
        first = int(r.group(1))
        last = r.group(2)
        last = int(last) if last and len(last) == 4 else int(str(first)[:2] + last) if last else first
        spans.append((first, last, r.group(3)))
    rows.append({"name": parts[0], "place_detail": ", ".join(parts[1:-1]) if state else ", ".join(parts[1:]), "state_or_territory": state,
                 "record_years": "; ".join(f"{a}-{b}{s}" for a, b, s in spans), "first_record_year": min(a for a, b, s in spans),
                 "last_record_year": max(b for a, b, s in spans), "text": entry})
out = project / "data/heitman/nara_rg393_military_installations.csv"
with open(out, "w", newline="", encoding="utf-8") as handle:
    writer = csv.DictWriter(handle, fieldnames=["name", "place_detail", "state_or_territory", "record_years", "first_record_year", "last_record_year", "text"])
    writer.writeheader(); writer.writerows(rows)
print(len(rows), "installations")
