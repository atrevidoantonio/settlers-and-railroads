import re
import sys
import pandas as pd

project = sys.argv[1]
source_path = f"{project}/data/sheridan/recordofengageme00unit_djvu.txt"
lines = open(source_path, encoding="utf-8").read().split("\n")

months = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
year_heading = re.compile(r"^\s*[1Il]\s*[8S]\s*([6-8])\s*([0-9OoSsIl])\s*[\.,:]?\s*$")
digit_fix = {"O": "0", "o": "0", "S": "5", "s": "5", "I": "1", "l": "1"}
page_number = re.compile(r"^\s*\d{1,3}\s*$")

states = ["Kansas", "Texas", "Indian Territory", "New Mexico", "Colorado", "Nebraska", "Dakota", "Montana",
          "Wyoming", "Idaho", "Utah", "Arizona", "Minnesota", "Iowa", "Missouri", "Old Mexico", "Mexico",
          "British America", "Oregon", "Nevada"]
state_pattern = "|".join(re.escape(state) for state in states)
location_pattern = re.compile(
    r"\b((?:on|near|at|in the vicinity of|between|about [\w-]+ miles [\w ]{1,40}? of|from)\s+[^.;]{2,120}?),?\s+("
    + state_pattern + r")\b")
army_terms = re.compile(r"\b(troops?|detachment|cavalry|infantry|company|soldiers?|scouts|lieutenant|captain|"
                        r"major|colonel|general|sergeant|corporal|command|escort|column)\b", re.I)

day_fix = str.maketrans({"l": "1", "I": "1", "]": "1", "O": "0", "o": "0"})
entry_start = re.compile(r"^\s*(" + "|".join(months) + r")\s+([\dlIO\]]{1,2})\s*(st|nd|rd|th|d)?\s*(?:and\s+[\dlIO\]]{1,2}\s*(?:st|nd|rd|th|d)?\s*)?[\.,>]\s*(?:(1\d{3}),)?")
mentioned_dates = re.compile(r"\b(" + "|".join(months) + r")\s+(\d{1,2})(?:st|nd|rd|th|d)\b|\b(\d{1,2})(?:st|nd|rd|th|d) of (" + "|".join(months) + r")\b")

text = "\n".join(lines)
paragraphs = re.split(r"\n\s*\n", text)
year = None
page = None
records = []
for paragraph in paragraphs:
    if not paragraph.strip():
        continue
    heading = year_heading.match(paragraph.strip())
    if heading and "\n" not in paragraph.strip():
        year = 1800 + int(heading.group(1)) * 10 + int(digit_fix.get(heading.group(2), heading.group(2)))
        continue
    if page_number.match(paragraph.strip()):
        page = int(paragraph.strip())
        continue
    if year is None:
        continue
    cleaned = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", paragraph)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    start = entry_start.match(cleaned)
    if start:
        records.append(dict(record_type="dated_entry", year_section=year, explicit_year=start.group(4),
                            month=months.index(start.group(1)) + 1, day=int(start.group(2).translate(day_fix)),
                            page_before=page, text=cleaned))
    elif records and (cleaned[0].islower() or cleaned[0] in ",;"):
        records[-1]["text"] += " " + cleaned
    else:
        records.append(dict(record_type="narrative_paragraph", year_section=year, explicit_year=None,
                            month=None, day=None, page_before=page, text=cleaned))

for number, record in enumerate(records):
    record["record_id"] = number
    record["year"] = int(record.pop("explicit_year")) if record.get("explicit_year") else record["year_section"]
    record["year_source"] = "explicit_in_entry" if record["year"] != record["year_section"] else "section_heading"
    location = location_pattern.search(record["text"])
    record["location_raw"] = location.group(1) if location else None
    record["location_state"] = location.group(2) if location else None
    record["army_terms_present"] = bool(army_terms.search(record["text"]))
    record["same_day_clauses"] = len(re.findall(r"\bthe same day\b", record["text"], re.I))
    record["dates_mentioned_in_text"] = "; ".join(
        f"{m[0]} {m[1]}" if m[0] else f"{m[3]} {m[2]}" for m in mentioned_dates.findall(record["text"]))
records = [{key: record[key] for key in ["record_id", "record_type", "year", "month", "day", "year_source",
            "location_raw", "location_state", "army_terms_present", "same_day_clauses",
            "dates_mentioned_in_text", "page_before", "text"]} for record in records]
output = pd.DataFrame(records)
output.to_csv(f"{project}/data/sheridan/sheridan_record_1868_1882.csv", index=False)
print(output.record_type.value_counts().to_string())
dated = output[output.record_type == "dated_entry"]
print(dated.groupby("year").size().to_string())
print("dated entries with location parsed:", dated.location_raw.notna().mean().round(3))
print("narrative paragraphs mentioning a date:", (output[output.record_type == "narrative_paragraph"].dates_mentioned_in_text != "").sum())
