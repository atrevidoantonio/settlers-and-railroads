"""Build /tmp/gnis_all.pkl and /tmp/gnis_variants.pkl from data/gnis."""
import glob
import re
import tempfile
from pathlib import Path
import sys
import pandas as pd

gnis_folder = f"{sys.argv[1]}/data/gnis"
columns = ["FEATURE_ID", "FEATURE_NAME", "FEATURE_CLASS", "STATE_ALPHA", "COUNTY_NAME", "PRIM_LAT_DEC", "PRIM_LONG_DEC", "SOURCE_LAT_DEC", "SOURCE_LONG_DEC"]
frames = []
for path in glob.glob(f"{gnis_folder}/MainDomestic_20210825/*_Features_20210825.txt"):
    frame = pd.read_csv(path, sep="|", dtype=str, encoding="utf-8-sig", usecols=columns)
    frame["FILE_STATE"] = re.search(r"(\w\w)_Features", path).group(1)
    frames.append(frame)
pd.concat(frames).to_pickle(Path(tempfile.gettempdir()) / "gnis_all.pkl")
variants = pd.concat(pd.read_csv(path, dtype=str) for path in glob.glob(f"{gnis_folder}/variant_names/*_names.csv"))
variants[variants.feature_name_official == "2"][["feature_id", "feature_name"]].drop_duplicates().to_pickle(Path(tempfile.gettempdir()) / "gnis_variants.pkl")
