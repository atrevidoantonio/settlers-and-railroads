import re, sys, json, io, pathlib, urllib.request
from PIL import Image, ImageDraw
from concurrent.futures import ThreadPoolExecutor

hocr_path, output_folder = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
western = ("TEXAS", "ARIZONA", "NEW MEXICO", "KANSAS", "NEBRASKA", "DAKOTA", "MONTANA", "WYOMING", "COLORADO", "UTAH", "IDAHO",
           "INDIAN", "MINNESOTA", "NEVADA", "OREGON", "WASHINGTON", "CALIFORNIA", "IOWA")
image_base = ("https://iiif.archive.org/image/iiif/3/outlinedescripti00unitrich%2foutlinedescripti00unitrich_jp2.zip"
              "%2foutlinedescripti00unitrich_jp2%2foutlinedescripti00unitrich_{leaf:04d}.jp2/{x},{y},{w},{h}/max/0/default.jpg")

html = hocr_path.read_text(encoding="utf-8")
pages = re.split(r"<div class=['\"]ocr_page['\"]", html)[1:]
line_pattern = re.compile(r"<span class=['\"]ocr_line['\"][^>]*title=['\"]bbox (\d+) (\d+) (\d+) (\d+)[^>]*>(.*?)</span>\s*</span>", re.S)

entries = []
for leaf, page in enumerate(pages):
    lines = [(tuple(map(int, m.groups()[:4])), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(5))).strip()) for m in line_pattern.finditer(page)]
    for index, (box, text) in enumerate(lines):
        heading = re.match(r"^((?:FORT|FOKT|PORT|CAMP|POST OF)\s+.+?),\s*([A-Z][A-Z ]+?)\.?$", text)
        if not heading or not heading.group(2).strip().startswith(western):
            continue
        for later_box, later_text in lines[index + 1: index + 12]:
            if re.search(r"[Ll]atitude|LOCATION|Location", later_text):
                entries.append({"leaf": leaf, "heading": text, "box": later_box, "ocr": later_text})
                break

output_folder.mkdir(parents=True, exist_ok=True)
json.dump(entries, open(output_folder / "crop_index.json", "w"), indent=1)

def fetch(entry):
    x0, y0, x1, y1 = entry["box"]
    url = image_base.format(leaf=entry["leaf"], x=max(0, x0 - 20), y=max(0, y0 - 10), w=x1 - x0 + 40, h=y1 - y0 + 60)
    try:
        return Image.open(io.BytesIO(urllib.request.urlopen(url, timeout=90).read())).convert("RGB")
    except Exception as error:
        image = Image.new("RGB", (1700, 60), "white"); ImageDraw.Draw(image).text((10, 20), f"fetch failed {error}", fill="red")
        return image

sheet_size = 12
for sheet_number in range(0, len(entries), sheet_size):
    sheet_path = output_folder / f"sheet_{sheet_number // sheet_size:02d}.jpg"
    if sheet_path.exists():
        continue
    batch = entries[sheet_number: sheet_number + sheet_size]
    with ThreadPoolExecutor(max_workers=12) as pool:
        images = list(pool.map(fetch, batch))
    strips = []
    for number, (entry, image) in enumerate(zip(batch, images), start=sheet_number):
        label = Image.new("RGB", (image.width, 26), (225, 225, 225))
        ImageDraw.Draw(label).text((6, 6), f"[{number}] leaf {entry['leaf']}: {entry['heading']}", fill="black")
        strips.extend([label, image])
    width = max(s.width for s in strips)
    sheet = Image.new("RGB", (width, sum(s.height for s in strips)), "white")
    offset = 0
    for strip in strips:
        sheet.paste(strip, (0, offset)); offset += strip.height
    sheet.save(sheet_path, quality=85)
    print("wrote", sheet_path.name, flush=True)
print(len(entries), "entries")
