"""Download and parse the American Meteor Society's annual meteor shower list.

The AMS list is compiled from International Meteor Organization data (weak showers also from Masahiro Koseki).
It is published only as HTML tables, so this module saves the page locally and parses it into a CSV.
The AMS gives variable showers' rates only as "var", so their range of rates (min-max ZHR) is taken from
Stellarium's MeteorShowers plugin data. None of these files are committed to this repository.
"""
import json
import os
import re
from io import StringIO

import pandas as pd
import requests

AMS_LIST_URL = "https://www.amsmeteors.org/meteor-showers/2020-meteor-shower-list/"
AMS_HTML = "ams_meteor_shower_list.html"
AMS_CSV = "ams_showers.csv"

STELLARIUM_URL = ("https://raw.githubusercontent.com/Stellarium/stellarium/c266ab5e0d75503ff05d7767820a1d570ab20581/"
                  "plugins/MeteorShowers/resources/MeteorShowers.json")
STELLARIUM_JSON = "MeteorShowers.json"
# AMS codes that differ from Stellarium's: the AMS uses the old Giacobinids code for the Draconids
STELLARIUM_CODES = {"GIA": "DRA"}

# the page has one table per class, in this order
CLASSES = {'Major': 'major', 'Minor': 'minor', 'Variable': 'variable', 'Weak': 'weak'}

GREEK = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "zeta": "ζ", "eta": "η",
    "theta": "θ", "iota": "ι", "kappa": "κ", "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ",
    "omicron": "ο", "pi": "π", "rho": "ρ", "sigma": "σ", "tau": "τ", "upsilon": "υ", "phi": "φ",
    "chi": "χ", "psi": "ψ", "omega": "ω",
}
GREEK_WORD = re.compile(r"\b(" + "|".join(GREEK) + r")\s+", re.IGNORECASE)


def download(url=AMS_LIST_URL, filename=AMS_HTML):
    """Save a page (by default the AMS shower list) locally."""
    r = requests.get(url, headers={"User-Agent": "Mozilla/5.0 (meteor shower calendar)"}, timeout=30)
    r.raise_for_status()
    # the page is UTF-8 but its headers don't say so; keep the raw bytes rather than letting requests guess
    with open(filename, "wb") as f:
        f.write(r.content)
    return filename


def parse_solar_longitude(text):
    """Solar longitude in degrees from the list's inconsistent formats: 283.25°, 033°.6, 319°4, 270°65, 255°."""
    text = str(text).strip()
    if text in ("-", "", "nan"):
        return float("nan")
    return float(text.replace("°.", ".").replace("°", ".").rstrip("."))


def display_name(name):
    """'Southern delta Aquarids' -> 'Southern δ-Aquarids'."""
    return GREEK_WORD.sub(lambda m: GREEK[m.group(1).lower()] + "-", name)


def parse(html):
    """One row per shower: name, code, label, class, sl_peak (degrees), zhr (NaN for variable showers)."""
    headings = re.findall(r"(Major|Minor|Variable|Weak) Meteor Showers \(Class", html)
    tables = pd.read_html(StringIO(html))
    if len(tables) != len(headings) or set(headings) != set(CLASSES):
        raise ValueError(f"unexpected AMS page layout: tables {len(tables)}, headings {headings}")

    rows = []
    for heading, table in zip(headings, tables):
        table.columns = [" ".join(str(part) for part in col if not str(part).startswith("Unnamed")).strip()
                         for col in table.columns]
        for shower, sl, zhr in table[["Shower", "Maximum S. L.", "Max. ZHR"]].itertuples(index=False):
            name, code = re.fullmatch(r"(.+?)\s*\((\w+)\)", shower.strip()).groups()
            rows.append({
                "name": name,
                "code": code,
                "label": display_name(name),
                "class": CLASSES[heading],
                "sl_peak": parse_solar_longitude(sl),
                # 'var' -> unknown; '<2' (weak showers) -> 2
                "zhr": float("nan") if str(zhr) == "var" else float(str(zhr).lstrip("<")),
            })
    df = pd.DataFrame(rows)
    # the anthelion source is a broad, year-round background, not a shower with a peak
    return df[df["sl_peak"].notna()].reset_index(drop=True)


def variable_ranges(json_filename=STELLARIUM_JSON):
    """{Stellarium shower code: (min ZHR, max ZHR)} for showers Stellarium lists as variable."""
    if not os.path.exists(json_filename):
        print(f"Downloading {STELLARIUM_URL}")
        download(STELLARIUM_URL, json_filename)
    with open(json_filename, encoding="utf-8") as f:
        showers = json.load(f)["showers"]
    ranges = {}
    for code, shower in showers.items():
        for activity in shower["activity"]:
            if activity["year"] == "generic" and "variable" in activity:
                low, high = activity["variable"].split("-")
                ranges[code] = (int(low), int(high))
    return ranges


def build_csv(csv_filename=AMS_CSV, html_filename=AMS_HTML):
    """Parse the saved AMS page (downloading it first if needed) into a CSV and return the DataFrame.

    Variable showers get zhr_low/zhr_high from Stellarium's data.
    """
    if not os.path.exists(html_filename):
        print(f"Downloading {AMS_LIST_URL}")
        download(filename=html_filename)
    with open(html_filename, encoding="utf-8") as f:
        df = parse(f.read())

    ranges = variable_ranges()
    variable = df["class"] == "variable"
    matched = df.loc[variable, "code"].map(lambda c: ranges.get(STELLARIUM_CODES.get(c, c)))
    unmatched = df.loc[variable][matched.isna()]
    if not unmatched.empty:
        print(f"Warning: no rate range for variable showers: {', '.join(unmatched['name'])}")
    df.loc[variable, "zhr_low"] = matched.map(lambda r: r[0] if r else None)
    df.loc[variable, "zhr_high"] = matched.map(lambda r: r[1] if r else None)
    df.to_csv(csv_filename, index=False)
    print(f"Wrote {len(df)} showers to {csv_filename}")
    return df


if __name__ == "__main__":
    build_csv()
