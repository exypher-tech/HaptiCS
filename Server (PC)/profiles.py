import json
import os
from pathlib import Path

GUNS = {
    "glock": "Glock-18", "hkp2000": "P2000", "usp_silencer": "USP-S",
    "elite": "Dual Berettas", "p250": "P250", "fiveseven": "Five-SeveN",
    "tec9": "Tec-9", "cz75a": "CZ75-Auto", "deagle": "Desert Eagle",
    "revolver": "R8 Revolver", "mac10": "MAC-10", "mp9": "MP9",
    "mp7": "MP7", "mp5sd": "MP5-SD", "ump45": "UMP-45", "p90": "P90",
    "bizon": "PP-Bizon", "nova": "Nova", "xm1014": "XM1014", "mag7": "MAG-7",
    "sawedoff": "Sawed-Off", "m249": "M249", "negev": "Negev",
    "galilar": "Galil AR", "famas": "FAMAS", "ak47": "AK-47", "m4a1": "M4A4",
    "m4a1_silencer": "M4A1-S", "ssg08": "SSG 08", "aug": "AUG",
    "sg556": "SG 553", "awp": "AWP", "g3sg1": "G3SG1", "scar20": "SCAR-20",
    "taser": "Zeus x27"
}
ITEMS = {**GUNS, "hegrenade": "High Explosive Grenade", "flashbang": "Flashbang",
         "smokegrenade": "Smoke Grenade", "molotov": "Molotov",
         "incgrenade": "Incendiary Grenade", "decoy": "Decoy Grenade",
         "knife": "Knife", "c4": "C4", "other": "Other / unarmed"}
PATH = Path(os.getenv("LOCALAPPDATA", Path.home())) / "HaptiCS" / "profiles.json"
DEFAULT = {"fire": 90, "damage": 100, "test": 100}


def item_id(name):
    key = (name or "").removeprefix("weapon_")
    if key.startswith("knife") or key == "bayonet":
        return "knife"
    return key if key in ITEMS else "other"


def matches(query):
    def norm(s):
        return "".join(c for c in s.lower() if c.isalnum())
    return sorted((k for k, name in ITEMS.items() if norm(query) in norm(name + k)),
                  key=ITEMS.get)


def load(path=PATH):
    try:
        data = json.loads(path.read_text(encoding="utf8"))
        return {k: v for k, v in data.items() if k.endswith(".fire") and type(v) is int and 70 <= v <= 100}
    except (OSError, ValueError, AttributeError):
        return {}


def save(values, path=PATH):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(values, indent=2), encoding="utf8")
    tmp.replace(path)


def strength(values, key, kind):
    if kind == "damage":
        return 100
    return values.get(f"{key}.{kind}", DEFAULT[kind])


def duration(key, category=""):
    named = {"awp": 90, "deagle": 60, "ak47": 36, "m4a1": 29, "m4a1_silencer": 24}
    if key in named:
        return named[key]
    if key in ("glock", "hkp2000", "usp_silencer", "elite", "p250", "fiveseven", "tec9", "cz75a", "revolver"):
        return 45
    if key in ("nova", "xm1014", "mag7", "sawedoff"):
        return 74
    if key in ("mac10", "mp9", "mp7", "mp5sd", "ump45", "p90", "bizon"):
        return 19
    if key in ("ssg08", "g3sg1", "scar20"):
        return 65
    return {"Shotgun": 74, "Pistol": 45, "Submachine Gun": 19, "SniperRifle": 65}.get(category, 28)
