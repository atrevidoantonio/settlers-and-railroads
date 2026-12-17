"""Parse every geographic element of a Heitman (1903) place entry into structured parts."""
import re
import sys
import pandas as pd

project = sys.argv[1]
heitman_folder = f"{project}/data/heitman"

state_labels = (r"(?:N\.? ?Mex|NMex|X Mex|Ariz(?: T)?|Tex|Kans|Mont|Dak|S Dak|N Dak|Wyo|Oreg|Ores|Greg|Ind\.? T(?:er)?|Idaho|Nebr|Colo|"
                r"Cal|Fla|Nev|Utah|Wash T|Minn|Ala|Ga|Ohio|Ind|Ill|111|Mich|N\.C|Alaska|Mexico|Sonora|N)")
ocr_repairs = [(r"\^", " "), (r"\bAV", "W"), (r"\bCarnp\b", "Camp"), (r"\bW infield\b", "Winfield"), (r"\bRi\s*v\s*\^?\s*er\b", "River"),
               (r"\bSno w\b", "Snow"), (r"\bTon to\b", "Tonto"), (r"\bTor to\b", "Tonto"), (r"\bMoun tains\b", "Mountains"),
               (r"\bScoxit\b", "Scout"), (r"\bWiehit;?-?\s*", "Wichita "), (r"\bConchp\b", "Concho"), (r"\bSuniner\b", "Sumner"),
               (r"\bDrv\b", "Dry"), (r"\bCaveCreek\b", "Cave Creek"), (r"NearNorthFork\.?", "Near North Fork "), (r"\bLittleW", "Little W"),
               (r"Penav'etitos", "Penasquitos"), (r"\s+'\s*s\b", "'s"), (r"\bMtn\.?(?=\s|,|$)", "Mountain"), (r"\bMts?\.?(?=\s|,|$)", "Mountains"),
               (r"\bFts\.?\s", "Forts "), (r"\bFt\.?\s*", "Fort "), (r"\bMt\.?\s", "Mount "), (r"\bCr\.?(?=\s|,|$)", "Creek"),
               (r"\bSt\.?\s", "Saint "), (r"^[\s!;'ij|tJ]+(?=[A-Z])", ""), (r"\s+", " ")]
compass = {"north": 0, "northeast": 45, "east": 90, "southeast": 135, "south": 180, "southwest": 225, "west": 270, "northwest": 315,
           "above": None, "below": None, "beyond": None, "from": None, "of": None}
activity_words = r"^(?:attack on|surrender of [^,]*? at|scouts? (?:in|on|from)|scout|expedition from|camp near|surprise of [^,]*)\s+"


def repair(text):
    text = str(text)
    for pattern, replacement in ocr_repairs:
        text = re.sub(pattern, replacement, text)
    return text.strip(" .;")


def split_state(text):
    match = re.search(rf",?\s*\b({state_labels})\.?\s*[\"'.^]*\s*$", text)
    if match:
        return text[:match.start()].strip(" ,"), match.group(1)
    return text, ""


def strip_activity(name):
    previous = None
    while previous != name:
        previous = name
        name = re.sub(activity_words, "", name.strip(), flags=re.I)
        name = re.sub(r"^(?:the|on the|on|at|in)\s+", "", name, flags=re.I)
    return name.strip(" ,.")


def element(role, name, **extra):
    return dict(role=role, name=strip_activity(name), **extra)


def parse_fragment(fragment):
    fragment = fragment.strip()
    elements = []
    near = bool(re.match(r"^(?:near|vicinity of|in the vicinity of)\b", fragment, flags=re.I))
    fragment = re.sub(r"^(?:near|vicinity of|in the vicinity of)\s+", "", fragment, flags=re.I)
    distance = re.match(r"^(\d+)\s+miles?\s+(north|south|east|west|northeast|northwest|southeast|southwest|above|below|beyond|from|of)"
                        r"(?:\s+of)?\s+(.+)$", fragment, flags=re.I)
    if distance:
        return [element("distance_anchor", distance.group(3), miles=int(distance.group(1)), direction=distance.group(2).lower())]
    direction = re.match(r"^(north|south|east|west)\s+(?:end\s+)?of\s+(.+)$", fragment, flags=re.I)
    if direction:
        return [element("direction_anchor", direction.group(2), direction=direction.group(1).lower())]
    between = re.match(r"^between\s+(.+?)\s+and\s+(.+)$", fragment, flags=re.I)
    if between:
        first, second = between.group(1), between.group(2)
        plural = re.search(r"\b(rivers|creeks|stations|mountains|forts)$", second, flags=re.I)
        if plural:
            generic = plural.group(1)[:-1].title()
            second = re.sub(r"s$", "", second)[:-len(generic)] + generic
            modifiers = r"^(?:Big|Little|North|South|East|West|Upper|Lower)$"
            first = f"{first} {second.split(' ', 1)[1]}" if re.match(modifiers, first) else f"{first} {generic}"
        return [element("between", first), element("between", second)]
    junction = re.match(r"^(?:junction|confluence)\s+of\s+(?:the\s+)?(.+?)\s+(?:with|and)\s+(?:the\s+)?(.+)$", fragment, flags=re.I)
    if junction:
        first, second = junction.group(1), junction.group(2)
        plural = re.search(r"\b(rivers|creeks)$", second, flags=re.I)
        if plural:
            second = re.sub(r"s$", "", second)
            first = f"{first} {plural.group(1)[:-1].title()}"
        return [element("junction_tributary", first, near=near), element("junction_main", second)]
    head = re.match(r"^(?:head ?waters|heads?|sources?)\s+of\s+(?:the\s+)?(.+)$", fragment, flags=re.I)
    if head:
        return [element("stream_head", head.group(1), near=near)]
    mouth = re.match(r"^mouth\s+of\s+(?:the\s+)?(.+)$", fragment, flags=re.I)
    if mouth:
        return [element("stream_mouth", mouth.group(1), near=near)]
    forks = re.match(r"^forks?\s+of\s+(?:the\s+)?(.+)$", fragment, flags=re.I)
    if forks:
        return [element("stream_forks", forks.group(1), near=near)]
    named_fork = re.match(r"^(.+?\s(?:Fork|Branch))\s+of\s+(?:the\s+)?(.+)$", fragment, flags=re.I)
    if named_fork:
        return [element("tributary", named_fork.group(1), near=near, parent=strip_activity(named_fork.group(2)))]
    within = re.match(r"^(.+?)\s+(?:in|on|of)\s+(?:the\s+)?(.+?\s(?:River|Creek|Mountains|Valley|Basin|Lake|Plateau|Range|Hills))$", fragment)
    if within:
        return [element("primary", within.group(1), near=near), element("context", within.group(2))]
    alternate = re.split(r",?\s+or\s+", fragment)
    if len(alternate) == 2:
        return [element("primary", alternate[0], near=near), element("alternate", alternate[1])]
    paired = re.split(r"\s+and\s+", fragment)
    if len(paired) == 2 and not re.search(r"\b(?:rivers|creeks|ranches)\b", fragment, flags=re.I):
        return [element("paired", paired[0], near=near), element("paired", paired[1])]
    plural_pair = re.match(r"^(.+?)\s+and\s+(.+?)\s+(rivers|creeks|ranches)$", fragment, flags=re.I)
    if plural_pair:
        generic = plural_pair.group(3)[:-1].title()
        return [element("paired", f"{plural_pair.group(1)} {generic}", near=near), element("paired", f"{plural_pair.group(2)} {generic}")]
    return [element("primary", fragment, near=near)]


generic_suffix = r"\s((?:Creek|River|Fork|Branch|Canyon|Springs?|Mountains?|Lake|Station|Valley|Pass|Peak))$"
descriptor_words = r"^(?:Scouts?|Surrender|Foot|Ford|Big Bend|Cascades|Canyon|Caves?|Southern Base|Base|Expedition)$"
fork_words = r"^(?:North|South|East|West|Middle|Main|Upper|Lower)\s(?:Fork|Branch)$"


def split_fork(name):
    match = re.match(r"^(?:the\s+)?(.+?\s(?:Fork|Branch))\s+of\s+(?:the\s+)?(.+)$", name, flags=re.I)
    return (match.group(1), match.group(2)) if match else (name, None)


def normalize_elements(elements):
    for part in elements:
        if part["role"] in ("stream_head", "stream_mouth", "stream_forks", "tributary"):
            if part["role"] == "tributary" and re.match(r"^(?:head ?waters?|heads?|head of|sources? of)\s", part["name"], flags=re.I):
                part["role"] = "stream_head"
                part["name"] = re.sub(r"^(?:head ?waters?|heads?|sources?)(?:\s+of)?\s+", "", part["name"], flags=re.I)
            name, parent = split_fork(part["name"])
            if parent:
                part["name"], part["parent"] = name, parent
        two_heads = re.match(r"^(.+?)\s+and\s+(.+?)\s+(River|Creek)s?$", part["name"]) if part["role"] in ("stream_head", "stream_mouth") else None
        if two_heads:
            part["name"] = f"{two_heads.group(1)} {two_heads.group(3)}"
            elements.append(dict(part, name=f"{two_heads.group(2)} {two_heads.group(3)}"))
        compass_context = re.match(r"^(north|south|east|west|northeast|northwest|southeast|southwest)\s+of\s+(.+)$", part["name"], flags=re.I)
        if compass_context and part["role"] == "context":
            part.update(role="direction_anchor", name=compass_context.group(2), direction=compass_context.group(1).lower())
    for index, part in enumerate(elements):
        if part["role"] in ("between", "paired") and index + 1 < len(elements) and elements[index + 1]["role"] == part["role"]:
            following = elements[index + 1]
            shared = re.search(generic_suffix, following["name"], flags=re.I) if " of " not in following["name"] else None
            if shared and not re.search(generic_suffix, part["name"], flags=re.I):
                stem = following["name"][:shared.start()]
                if re.match(r"^(?:Big|Little|North|South|East|West|Upper|Lower)$", part["name"]) and re.match(r"^(?:Big|Little|North|South|East|West|Upper|Lower)\s", stem):
                    part["name"] = part["name"] + " " + stem.split(" ", 1)[1] + shared.group(0)
                elif part["role"] == "paired" and re.match(r"^(?:Valley|Mountains?)$", following["name"]):
                    following["name"] = part["name"].rsplit(" ", 1)[0] + " " + following["name"]
                else:
                    part["name"] = part["name"] + shared.group(0)
            elif part["role"] == "paired" and re.match(r"^(?:Valley|Mountains?)$", following["name"]):
                following["name"] = part["name"].rsplit(" ", 1)[0] + " " + following["name"]
        if part["role"] == "primary" and index + 1 < len(elements) and elements[index + 1]["role"] == "alternate":
            shared = re.search(generic_suffix, elements[index + 1]["name"], flags=re.I)
            if shared and not re.search(generic_suffix, part["name"], flags=re.I) and len(part["name"].split()) <= 2:
                part["name"] = part["name"] + shared.group(0)
    for index, part in enumerate(elements):
        following = elements[index + 1] if index + 1 < len(elements) else None
        if part["role"] == "primary" and following is not None and following["role"] == "context":
            if re.match(fork_words, part["name"], flags=re.I):
                part.update(role="tributary", parent=following["name"])
                following["role"] = "dropped"
            elif re.match(descriptor_words, part["name"], flags=re.I):
                part["role"] = "descriptor"
                following["role"] = "primary"
    return [part for part in elements if part["role"] != "dropped"]


def parse_place(place):
    text = repair(place)
    notes = "; ".join(re.findall(r"\(([^)]*)\)", text))
    text = re.sub(r"\s*\([^)]*\)\s*", " ", text).strip(" ,")
    text, state = split_state(text)
    fragments = [part.strip() for part in re.split(r",\s*", text) if part.strip()]
    if not fragments:
        return state, notes, []
    fragments = [piece for fragment in fragments for piece in re.split(r"\s+and\s+(?=near\b)", fragment)]
    elements = parse_fragment(fragments[0])
    for fragment in fragments[1:]:
        parsed = parse_fragment(fragment)
        lead = re.match(r"^(near|on|in|at|or)\b", fragment, flags=re.I)
        for part in parsed:
            if part["role"] == "primary":
                part["role"] = "alternate" if lead and lead.group(1).lower() == "or" else "context"
            part["fragment_lead"] = lead.group(1).lower() if lead else ""
        elements += parsed
    for part in elements:
        part["name"] = re.sub(r"^or\s+", "", part["name"], flags=re.I)
        part.setdefault("near", False)
    elements = [part for part in elements if part["name"] and not re.match(rf"^{state_labels}\.?$", part["name"])]
    return state, notes, normalize_elements(elements)


if __name__ == "__main__":
    engagements = pd.read_csv(f"{heitman_folder}/heitman_geocoded.csv", low_memory=False)[["row_id", "year", "place", "state_or_territory"]]
    records = []
    for row in engagements.itertuples():
        state, notes, elements = parse_place(row.place)
        for order, part in enumerate(elements):
            records.append(dict(row_id=row.row_id, year=row.year, place=row.place, parsed_state=state, place_notes=notes,
                                element_order=order, **part))
        if not elements:
            records.append(dict(row_id=row.row_id, year=row.year, place=row.place, parsed_state=state, place_notes=notes, element_order=0, role="none", name=""))
    output = pd.DataFrame(records)
    output.to_csv(f"{heitman_folder}/heitman_place_elements.csv", index=False)
    print(output.role.value_counts().to_string())
