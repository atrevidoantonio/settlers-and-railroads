import csv, re, sys, pathlib

project = pathlib.Path(sys.argv[1])
text_path = project / "data/heitman/outline_description_posts_1871_djvu.txt"
lines = text_path.read_text(encoding="utf-8", errors="ignore").splitlines()

washington_meridian_west_of_greenwich = 77 + 3 / 60 + 2.3 / 3600
heading_pattern = re.compile(r"^\s*((?:FORT|FOKT|PORT|CAMP|POST\s+OF|CANTONMENT)\s+[A-Z][A-Z .'&-]+?|[A-Z][A-Z .'&-]+?(?:BARRACKS|ARSENAL|DEPOT))\s*,\s*([A-Z][A-Z .]+?)\s*\.?\s*$")
coordinate_pattern = re.compile(
    r"[Ll]atitude[,.:]?\s*(?:north[,.]?\s*)?(\d{2})\s*[°c']?\s+(\d{1,2})\s*'?\s*(?:(\d{1,2})\s*\"?)?\s*(?:north)?\s*[;,:]\s*"
    r"(?:north\s+)?(?:longitude|lougitude)[,.:]?\s*(?:west\s+)?(?:from\s+(?:Greenwich|Washington)[,.]?\s*)?(\d{1,3})\s*[°c']?\s+(\d{1,2})\s*'?\s*(?:(\d{1,2})\s*\"?)?\s*(west\s+(?:from\s+)?(Greenwich|Washington))?")
territory_bounds = {
    "KANSAS": (37, 40, 94.5, 102.1), "NEBRASKA": (40, 43, 95.3, 104.1), "DAKOTA": (42.4, 49, 96.4, 104.1),
    "MONTANA": (44.3, 49, 104, 116.1), "WYOMING": (41, 45, 104, 111.1), "COLORADO": (37, 41, 102, 109.1),
    "TEXAS": (25.8, 36.5, 93.5, 106.7), "NEW MEXICO": (31.3, 37, 103, 109.1), "ARIZONA": (31.3, 37, 109, 114.9),
    "UTAH": (37, 42, 109, 114.1), "IDAHO": (42, 49, 111, 117.3), "NEVADA": (35, 42, 114, 120.1),
    "CALIFORNIA": (32.5, 42, 114.1, 124.5), "OREGON": (42, 46.3, 116.4, 124.6), "WASHINGTON": (45.5, 49, 116.9, 124.8),
    "INDIAN": (33.6, 37, 94.4, 103), "MINNESOTA": (43.5, 49.4, 89.5, 97.3), "IOWA": (40.4, 43.5, 90.1, 96.7),
    "ALASKA": (51, 72, 130, 180),
}

posts = []
current = None
for line_number, line in enumerate(lines, start=1):
    heading = heading_pattern.match(line)
    if heading and len(line.strip()) < 70:
        current = {"post_name_ocr": heading.group(1).strip(), "state_ocr": heading.group(2).strip(), "heading_line": line_number,
                   "established_text": "", "location_line": "", "location_text": ""}
        posts.append(current)
        continue
    if current is None:
        continue
    if not current["established_text"] and re.search(r"Establish", line) and line_number - current["heading_line"] < 6:
        current["established_text"] = line.strip()
    if not current["location_line"] and re.search(r"Lo\S{0,3}\s?ation", line[:20]) and line_number - current["heading_line"] < 15:
        current["location_line"] = line_number
        current["location_text"] = " ".join(l.strip() for l in lines[line_number - 1: line_number + 1])

rows = []
for post in posts:
    match = coordinate_pattern.search(post["location_text"])
    latitude = longitude = None
    meridian = ""
    status = "no coordinates parsed"
    if match:
        lat_d, lat_m, lat_s, lon_d, lon_m, lon_s, _, meridian = match.groups()
        latitude = int(lat_d) + int(lat_m) / 60 + (int(lat_s) if lat_s else 0) / 3600
        longitude_west = int(lon_d) + int(lon_m) / 60 + (int(lon_s) if lon_s else 0) / 3600
        meridian = meridian or ("Greenwich" if longitude_west > 60 else "Washington")
        if meridian == "Washington":
            longitude_west += washington_meridian_west_of_greenwich
        longitude = -longitude_west
        status = "parsed"
        if int(lat_m) >= 60 or int(lon_m) >= 60:
            status = "rejected: minutes over 59"
        territory = next((k for k in territory_bounds if post["state_ocr"].startswith(k)), None)
        if territory and status == "parsed":
            south, north, east, west = territory_bounds[territory]
            if not (south - 0.3 <= latitude <= north + 0.3 and east - 0.3 <= -longitude <= west + 0.3):
                status = "rejected: outside stated state or territory"
        elif not territory:
            status = status + "; state bounds not checked"
    rows.append({**post, "latitude": round(latitude, 5) if latitude else "", "longitude": round(longitude, 5) if longitude else "",
                 "longitude_meridian_in_source": meridian, "parse_status": status})

output = project / "data/heitman/outline_description_1871_post_coordinates.csv"
with open(output, "w", newline="", encoding="utf-8") as handle:
    writer = csv.DictWriter(handle, fieldnames=rows[0].keys()); writer.writeheader(); writer.writerows(rows)
from collections import Counter
print(len(rows), Counter(r["parse_status"] for r in rows))
