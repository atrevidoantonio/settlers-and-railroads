"""Extract railroad land-grant paragraphs and figures from Poor's Manual of Railroads, 1885.

Usage: python poors_land_grants.py [poors_1885.txt]
Downloads the archive.org djvu text if no path is given. Writes:
  poors_1885_land_paragraphs.csv  every land paragraph, with state, company and page
  poors_1885_land_figures.csv     figures parsed from those paragraphs (check against text)
"""
import csv
import difflib
import re
import sys
import urllib.request
from pathlib import Path

source_url = "https://archive.org/download/poorsmanualofrai18newyuoft/poorsmanualofrai18newyuoft_djvu.txt"

running_head_pattern = re.compile(
    r"^(?:(\d{1,4})\s+)?([A-Z][A-Z .'&,]{2,30}?)\s*[—-]{1,2}\s*([A-Z][A-Z0-9 .'&,()-]{3,80}?)\.?\s*(\d{1,4})?\s*$"
)
section_label_pattern = re.compile(r"(?<=[.;)\s])\s*([A-Z][A-Za-z ,'&()]{2,60}?)\s?(?:\.|,)?\s?[—-]{1,2}\s?(?=[A-Z0-9$])")
state_names = [
    "ALABAMA", "ARIZONA", "ARKANSAS", "CALIFORNIA", "COLORADO", "CONNECTICUT", "DAKOTA", "DELAWARE",
    "DISTRICT OF COLUMBIA", "DOMINION OF CANADA", "FLORIDA", "GEORGIA", "IDAHO", "ILLINOIS", "INDIANA",
    "INDIAN TERRITORY", "IOWA", "KANSAS", "KENTUCKY", "LOUISIANA", "MAINE", "MARYLAND", "MASSACHUSETTS",
    "MEXICO", "MICHIGAN", "MINNESOTA", "MISSISSIPPI", "MISSOURI", "MONTANA", "NEBRASKA", "NEVADA",
    "NEW HAMPSHIRE", "NEW JERSEY", "NEW MEXICO", "NEW YORK", "NORTH CAROLINA", "OHIO", "OREGON",
    "PENNSYLVANIA", "RHODE ISLAND", "SOUTH CAROLINA", "TENNESSEE", "TEXAS", "UTAH", "VERMONT", "VIRGINIA",
    "WASHINGTON", "WEST VIRGINIA", "WISCONSIN", "WYOMING",
]
company_title_pattern = re.compile(r"^([A-Z][A-Z0-9 .,'&()]{4,90}?)\.?\s*(?:[—-]{1,2}.*)?$")
company_words = ["RAILROAD", "RAILWAY", "COMPANY"]
land_label_pattern = re.compile(r"\bLa[nu]d\b|LAND", re.IGNORECASE)
number = r"(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"

figure_patterns = {
    "grant_total_acres": [
        rf"(?:land\s+)?grant\s+(?:estimated\s+(?:to\s+be\s+)?(?:at\s+)?|amounting\s+in\s+all\s+to\s+|of\s+(?:about\s+)?)\$?{number}\s+acres",
        rf"total\s+(?:land\s+)?grant[^.;]{{0,60}}?\$?{number}\s+acres",
        rf"grants?\s+received\s+and\s+to\s+inure,?\s+\$?{number}",
    ],
    "sections_per_mile": [rf"{number}\s+sections\s+(?:of\s+land\s+)?(?:per|to\s+the|to\s+each)\s+mile"],
    "acres_per_mile": [rf"{number}\s+acres\s+(?:of\s+land\s+)?(?:per|to\s+the)\s+mile"],
    "certified_or_patented_acres": [
        rf"(?:total\s+of\s+)?\$?{number}\s+acres\s+(?:have\s+been\s+)?(?:certified|patented)",
        rf"(?:certified|patented)\s+(?:to\s+the\s+company\s+)?(?:to\s+[A-Z][a-z]+\.?\s+\d{{1,2}},\s+\d{{4}},?\s+)?\$?{number}\s+acres",
        rf"(?:acres|lands?)\s+received,?\s+\$?{number}",
    ],
    "sold_to_date_acres": [
        rf"(?:total|entire|aggregate)[^.;]{{0,60}}?sold[^.;]{{0,60}}?\$?{number}\s+acres",
        rf"sold\s+(?:and\s+contracted\s+)?(?:in\s+all\s+years\s+)?(?:up\s+)?to\s+(?:date|[A-Z][a-z]+\.?\s+\d{{1,2}},\s+\d{{4}}),?\s+\$?{number}\s+acres",
        rf"total\s+sales\s+of\s+[a-z ]*lands?,?\s+\$?{number}\s+acres",
    ],
    "sold_in_year_acres": [
        rf"sold\s+during\s+the\s+year[^.;]{{0,30}}?\$?{number}\s+acres",
        rf"sales[^.;]{{0,60}}?(?:in\s+1884|1884\s+|during\s+the\s+year|for\s+(?:the\s+)?year)[^.;]{{0,40}}?amounted\s+to\s+\$?{number}\s+acres",
        rf"there\s+were\s+sold\s+\$?{number}\s+acres",
    ],
    "sold_in_year_dollars": [rf"\$?{number}\s+acres[^.;]{{0,40}}?for\s+\${number}"],
    "average_price_per_acre": [rf"average\s+(?:price\s+)?(?:of\s+)?\${number}\s*\S?\s*per\s+acre", rf"\${number}\s+per\s+acre"],
    "unsold_acres": [
        rf"unsold[^.;$]{{0,50}}?\$?{number}\s+acres",
        rf"{number}\s+acres\s+(?:of\s+)?unsold",
        rf"remaining\s+unsold[^.;]{{0,60}}?\$?{number}",
    ],
}


def load_text(path_argument):
    if path_argument:
        return Path(path_argument).read_text(encoding="utf-8", errors="replace")
    with urllib.request.urlopen(source_url) as response:
        return response.read().decode("utf-8", errors="replace")


def as_number(text):
    return float(text.replace(",", ""))


def tag_lines_with_running_heads(lines):
    current_state, current_company, current_page = "", "", ""
    tagged = []
    for index, line in enumerate(lines):
        stripped = line.strip()
        match = running_head_pattern.match(stripped)
        if match and len(stripped) < 110 and stripped.upper() == stripped:
            left_part = re.sub(r"\s+", " ", match.group(2)).strip(" .")
            right_part = re.sub(r"\s+", " ", match.group(3)).strip(" .")
            if re.match(r"P\w{2,3}'?\s?S MANUAL", left_part):
                current_state = right_part
            else:
                current_state = left_part
                current_company = right_part
            closest_state = difflib.get_close_matches(current_state, state_names, n=1, cutoff=0.75)
            current_state = closest_state[0] if closest_state else current_state
            current_page = match.group(1) or match.group(4) or ""
            if not current_page:
                for following in lines[index + 1:index + 4]:
                    if following.strip().isdigit():
                        current_page = following.strip()
                        break
            continue
        title_match = company_title_pattern.match(re.sub(r"^[^A-Z]+", "", stripped))
        if title_match:
            title = re.sub(r"\s+", " ", title_match.group(1)).strip(" .,")
            last_word = re.sub(r"[^A-Z]", "", title.split(" ")[-1]) if title else ""
            if title.upper() == title and len(last_word) >= 6 and difflib.get_close_matches(last_word, company_words, n=1, cutoff=0.7):
                current_company = title
        tagged.append((current_state, current_company, current_page, index + 1, stripped))
    return tagged


def build_blocks(tagged_lines):
    blocks, current = [], []
    for state, company, page, line_number, text in tagged_lines:
        if not text:
            continue
        if current and (company != current[-1][1]):
            blocks.append(current)
            current = []
        current.append((state, company, page, line_number, text))
    if current:
        blocks.append(current)
    return blocks


def join_block_text(block):
    text = ""
    for _, _, _, _, line in block:
        if text.endswith("-") and line[:1].isalnum():
            text = text[:-1] + line
        else:
            text += " " + line
    text = re.sub(r"\s+", " ", text)
    return text.replace("$ ", "$").replace(" ,", ",")


def split_sections(text):
    starts = [0] + [match.start(1) for match in section_label_pattern.finditer(text)]
    return [text[start:end].strip() for start, end in zip(starts, starts[1:] + [len(text)]) if text[start:end].strip()]


def is_land_section(section):
    label = section[:60]
    mentions_acres = re.search(r"\bacres\b", section, re.IGNORECASE)
    land_heading = land_label_pattern.search(label) and re.search(r"(Department|Grant|Sales)", label, re.IGNORECASE)
    grant_with_acres = mentions_acres and re.search(r"\b(grant|certified|patented|Congress|land\s+sales|sold)", section, re.IGNORECASE)
    return bool(land_heading or grant_with_acres)


def parse_figures(section):
    figures = {}
    for field, patterns in figure_patterns.items():
        for pattern in patterns:
            match = re.search(pattern, section, re.IGNORECASE)
            if match:
                figures[field] = as_number(match.groups()[-1])
                break
    return figures


def main():
    text = load_text(sys.argv[1] if len(sys.argv) > 1 else None)
    tagged_lines = tag_lines_with_running_heads(text.splitlines())
    paragraph_rows, figure_rows = [], []
    for block in build_blocks(tagged_lines):
        state, company, page, first_line = block[0][0], block[0][1], block[0][2], block[0][3]
        for section in split_sections(join_block_text(block)):
            if not is_land_section(section):
                continue
            paragraph_rows.append({"state": state, "company": company, "page": page, "source_line": first_line, "text": section})
            figures = parse_figures(section)
            if figures:
                figure_rows.append({"state": state, "company": company, "page": page, "source_line": first_line, **figures, "text": section[:400]})

    with open("poors_1885_land_paragraphs.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["state", "company", "page", "source_line", "text"])
        writer.writeheader()
        writer.writerows(paragraph_rows)

    figure_fields = ["state", "company", "page", "source_line", *figure_patterns.keys(), "text"]
    with open("poors_1885_land_figures.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=figure_fields)
        writer.writeheader()
        writer.writerows(figure_rows)

    print(f"{len(paragraph_rows)} land paragraphs, {len(figure_rows)} with parsed figures")


if __name__ == "__main__":
    main()
