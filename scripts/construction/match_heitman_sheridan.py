import csv, re, sys, collections, pathlib

project = pathlib.Path(sys.argv[1])
heitman = [h for h in csv.DictReader(open(project / "data/heitman/heitman_engagements_1790_1902.csv", encoding="utf-8")) if h["opponent_class"] == "indian"]
sheridan = [s for s in csv.DictReader(open(project / "data/sheridan/sheridan_record_1868_1882.csv", encoding="utf-8")) if s["record_type"] == "dated_entry"]

heitman_state_to_sheridan = {"Kans": "Kansas", "Tex": "Texas", "N Mex": "New Mexico", "N. Mex": "New Mexico", "Mont": "Montana",
                             "Ind T": "Indian Territory", "Wyo": "Wyoming", "Colo": "Colorado", "Dak": "Dakota", "Nebr": "Nebraska",
                             "Idaho": "Idaho", "Ariz": "Arizona", "Mexico": "Mexico"}
stop_words = {"near", "on", "the", "of", "and", "at", "river", "creek", "fort", "ft", "camp", "mountains", "mts", "fork",
              "north", "south", "east", "west", "head", "mouth", "valley", "springs", "spring", "canyon", "station", "miles", "from"}
number_words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
                "twelve": 12, "fifteen": 15, "twenty": 20, "twenty-five": 25, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60}

def date_key(row):
    try:
        return int(float(row["year"])), int(float(row["month"])), int(float(row["day"]))
    except ValueError:
        return None

def tokens(text):
    return {t for t in re.findall(r"[a-z]{4,}", text.lower()) if t not in stop_words}

sheridan_by_date = collections.defaultdict(list)
for entry in sheridan:
    if date_key(entry):
        sheridan_by_date[date_key(entry)].append(entry)

offset_pattern = re.compile(r"(\d+|" + "|".join(number_words) + r")\s+miles?\s+(north|south|east|west|northeast|northwest|southeast|southwest)?\s*(?:of|from)\s+((?:Fort|Camp)\s+[A-Z][a-zA-Z.]+(?:\s+[A-Z][a-zA-Z.]+)?)", re.I)
near_pattern = re.compile(r"\b(at|near)\s+((?:Fort|Camp)\s+[A-Z][a-zA-Z.]+(?:\s+[A-Z][a-zA-Z.]+)?)")

pairs = []
for engagement in heitman:
    key = date_key(engagement)
    if not key or key not in sheridan_by_date:
        continue
    for entry in sheridan_by_date[key]:
        state = heitman_state_to_sheridan.get(engagement["state_or_territory"], "")
        state_agrees = bool(state) and (entry["location_state"] == state or state in entry["text"])
        shared = tokens(re.sub(r",[^,]*$", "", engagement["place"])) & tokens(entry["text"])
        if not (state_agrees and shared):
            continue
        offset = offset_pattern.search(entry["text"])
        near = near_pattern.search(entry["text"])
        pairs.append({
            "heitman_row_id": engagement["row_id"], "date": "-".join(map(str, key)), "heitman_place": engagement["place"],
            "heitman_state": engagement["state_or_territory"], "sheridan_record_id": entry["record_id"],
            "sheridan_page": entry["page_before"], "shared_place_tokens": " ".join(sorted(shared)),
            "sheridan_reference_post": (offset.group(3) if offset else near.group(2) if near else ""),
            "sheridan_offset_miles": (offset.group(1) if offset else ""), "sheridan_offset_direction": (offset.group(2) or "" if offset else ""),
            "sheridan_relation": ("offset" if offset else near.group(1) if near else "name only"),
            "sheridan_text": entry["text"][:600],
        })

with open(project / "data/heitman/heitman_sheridan_pairs.csv", "w", newline="", encoding="utf-8") as handle:
    writer = csv.DictWriter(handle, fieldnames=pairs[0].keys()); writer.writeheader(); writer.writerows(pairs)
print(len(pairs), len({p["heitman_row_id"] for p in pairs}), collections.Counter(p["sheridan_relation"] for p in pairs))
print(collections.Counter(p["sheridan_reference_post"] for p in pairs if p["sheridan_reference_post"]).most_common(40))
