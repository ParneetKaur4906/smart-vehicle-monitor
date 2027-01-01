import re
from rapidfuzz import fuzz
from database import (
    add_to_watchlist,
    get_inside_vehicles,
    get_last_seen,
    get_recent_logs,
    get_watchlist,
    remove_from_watchlist,
)

STOP_WORDS = {"car", "card", "vehicle", "bike", "last", "seen", "scene", "see", "the", "and", "for", "from", "all", "records"}
INDIAN_PLATE_RE = re.compile(r"^[A-Z]{2}\d{2}[A-Z]{1,2}\d{4}$")


def normalize_plate(raw: str) -> str:
    p = re.sub(r"[^A-Za-z0-9]", "", raw).upper()
    if len(p) >= 9:
        chars = list(p)
        to_digit = {"O": "0", "Q": "0", "I": "1", "L": "1", "Z": "2", "S": "5", "B": "8"}
        for idx in (2, 3):
            if chars[idx] in to_digit:
                chars[idx] = to_digit[chars[idx]]
        for idx in range(len(chars) - 4, len(chars)):
            if chars[idx] in to_digit:
                chars[idx] = to_digit[chars[idx]]
        p = "".join(chars)
    return p


def extract_plate(text: str, require_strict: bool = True) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9 ]", "", text).upper()
    compact = cleaned.replace(" ", "")
    match = re.search(r"[A-Z]{2}\d{1,2}[A-Z]{1,2}\d{3,4}", compact)
    if match:
        candidate = normalize_plate(match.group(0))
        if not require_strict or INDIAN_PLATE_RE.match(candidate):
            return candidate
    if not require_strict:
        tokens = [t for t in cleaned.split() if any(c.isdigit() for c in t) and len(t) >= 4]
        return normalize_plate(tokens[-1]) if tokens else ""
    return ""


def fuzzy_match_watchlist(candidate: str) -> str:
    """Finds the closest plate already in the watchlist if speech slightly misheard it."""
    if not candidate:
        return ""
    best_plate, best_score = "", 0
    for item in get_watchlist():
        score = fuzz.ratio(candidate, item["plate"])
        if score > best_score:
            best_score, best_plate = score, item["plate"]
    return best_plate if best_score >= 75 else ""


def extract_label(text: str) -> tuple[str, str]:
    lower = text.lower()
    m = re.search(r"\bas\s+(.+)$", lower)
    if m:
        label = m.group(1).strip()
        # Clean common Google en-IN mishearings
        for bad, good in [
            ("pandit", "parneet"),
            ("praneeth", "parneet"),
            ("paneer", "parneet"),
            ("kaur kaur", "kaur's car"),
            ("kaur scar", "kaur's car"),
            ("kaur skar", "kaur's car"),
            ("course ka", "kaur's car"),
            ("card", "car"),
            ("families", "family"),
        ]:
            label = label.replace(bad, good)
        label = label.title()
        tag = "Family" if "family" in lower else "VIP" if "vip" in lower else "Resident" if "resident" in lower else "Alert"
        return label, tag
    return "Manual", "Alert"


def find_plate_by_owner_or_tag(cmd: str) -> str:
    wl = get_watchlist()
    cmd_words = set(re.findall(r"[a-z]+", cmd.lower())) - STOP_WORDS
    for item in wl:
        owner_words = set(re.findall(r"[a-z]+", item["owner"].lower())) - STOP_WORDS
        if owner_words and (owner_words & cmd_words):
            return item["plate"]
    for item in wl:
        if item["tag"].lower() in cmd_words:
            return item["plate"]
    return ""


def handle_command(command: str) -> str:
    cmd = command.strip().lower()

    if "watchlist" in cmd and ("show" in cmd or "list" in cmd):
        wl = get_watchlist()
        if not wl:
            return "Your watchlist is currently empty."
        lines = [f"- {w['plate']} ({w['owner']} - {w['tag']})" for w in wl]
        return "Watchlist:\n" + "\n".join(lines)

    if any(k in cmd for k in ["clear watchlist", "remove all", "delete all"]):
        wl = get_watchlist()
        for item in wl:
            remove_from_watchlist(item["plate"])
        return f"Cleared {len(wl)} item(s) from watchlist."

    if any(k in cmd for k in ["remove ", "delete "]):
        raw_plate = extract_plate(command, require_strict=False)
        plate = raw_plate if INDIAN_PLATE_RE.match(raw_plate) else fuzzy_match_watchlist(raw_plate)
        if not plate:
            return "Could not find that plate in the watchlist."
        remove_from_watchlist(plate)
        return f"Removed {plate} from watchlist."

    is_add = any(k in cmd for k in ["add ", "at ", "update ", "save ", "register "]) and any(
        k in cmd for k in ["watchlist", "car", "vehicle", " as "]
    )
    if is_add:
        plate = extract_plate(command, require_strict=True)
        if not plate:
            plate = fuzzy_match_watchlist(extract_plate(command, require_strict=False)) or find_plate_by_owner_or_tag(cmd)
        if not plate:
            return "Could not find a valid Indian plate number."
        owner, tag = extract_label(command)
        add_to_watchlist(plate, owner=owner, tag=tag)
        return f"Saved {plate} as {owner}."

    if "inside" in cmd:
        rows = get_inside_vehicles()
        if not rows:
            return "No vehicles are currently inside."
        return "Currently inside: " + ", ".join(r["plate"] for r in rows)

    if any(k in cmd for k in ["last seen", "last scene", "last see", "find", "where", "search", "check"]):
        plate = extract_plate(command, require_strict=False)
        plate = plate if INDIAN_PLATE_RE.match(plate) else (fuzzy_match_watchlist(plate) or find_plate_by_owner_or_tag(cmd))
        if not plate:
            return "Please mention a plate number or owner to search."
        record = get_last_seen(plate)
        if not record:
            return f"No record found for {plate}."
        return f"{record['plate']} ({record['vehicle_type']}) was last seen at {record['last_seen']}."

    if any(k in cmd for k in ["recent", "list", "today", "summary", "logs"]):
        logs = get_recent_logs(limit=5)
        if not logs:
            return "No vehicles logged yet."
        lines = [f"- {r['plate']} at {r['first_seen']}" for r in logs]
        return "Recent vehicles:\n" + "\n".join(lines)

    return "Try: 'add HR08AA9898 as family car', 'last seen HR08AA9898', or 'who is inside'."
