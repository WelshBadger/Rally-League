"""Rally League points rules (v1). Pure functions, no database, fully unit-tested.

Every number lives in the tables below, so changing a rule means editing one line here.
Rules stack: a rally win earns start + finish + class + overall (+ international) points.
"""
import re

VERSION = "v1"

START_POINTS = 2
FINISH_POINTS = 5
CLASS_POINTS = {1: 5, 2: 3, 3: 1}                 # class win / 2nd / 3rd on any rally
# Overall-position scales: explicit top places, then down 1 per place, never below FLOOR.
RALLY_TOP = [25, 20, 18, 15, 14, 13]              # every rally (6th = 13, then 12, 11 ...)
INTL_RALLY_TOP = [50, 35, 25]                     # rally outside the co-driver's own country
NATIONAL_CHAMP_TOP = [50, 35, 25]                 # season-end national championship standings
INTL_CHAMP_TOP = [100, 75, 50]                    # season-end international championship
WORLD_CHAMP_TOP = [250, 200, 150, 100]            # season-end world championship
NATIONAL_CHAMP_CLASS = {1: 15, 2: 10, 3: 5}       # season-end national championship class
FLOOR = 1                                         # last place on any scale still scores 1

STARTERS = {"finished", "retired", "dsq"}          # dns earns nothing

# Small events: with fewer than SMALL_FIELD starters, position points are halved (rounded up).
# Top-level events are exempt: a British Championship round can have 16 cars, all of them quick.
SMALL_FIELD = 20
# The last two are championship rounds whose names do not say so. Add others here as they turn up.
TOP_LEVEL = re.compile(r"\bBRC\b|British Rally Championship|\bInternational\b"
                       r"|\bCambrian\b.*\bNational\b|\bTrackrod Rally Yorkshire\b", re.I)


def is_small_event(name, starters):
    return starters < SMALL_FIELD and not TOP_LEVEL.search(name or "")


def scale(pos, top, floor=FLOOR):
    """Points for finishing `pos` on a scale: listed top places, then -1 per place."""
    if not pos or pos < 1:
        return 0
    if pos <= len(top):
        return top[pos - 1]
    return max(floor, top[-1] - (pos - len(top)))


def _country(c):
    c = (c or "").strip().upper()
    return "GB" if c == "UK" else c


def is_international(event_country, nationality):
    """Outside your own country. A blank nationality counts as home (UK results rarely show a flag)."""
    nat, ev = _country(nationality), _country(event_country)
    return bool(nat and ev and nat != ev)


def score_result(status, overall_pos, class_pos, event_country, nationality, small=False):
    """Return [(kind, points), ...] for one co-driver's result on one rally."""
    if status not in STARTERS:
        return []
    out = [("start", START_POINTS)]
    if status != "finished":
        return out
    out.append(("finish", FINISH_POINTS))
    if class_pos in CLASS_POINTS:
        out.append(("class", CLASS_POINTS[class_pos]))
    if overall_pos:
        placed = [("overall", scale(overall_pos, RALLY_TOP))]
        if is_international(event_country, nationality):
            placed.append(("international", scale(overall_pos, INTL_RALLY_TOP)))
        if small:   # separate kinds, so the site can explain the points and count wins correctly
            placed = [(f"{kind}_small", (pts + 1) // 2) for kind, pts in placed]
        out += placed
    return out


def score_championship(level, overall_pos, class_pos=None):
    """Season-end championship points. level: national / international / world."""
    top = {"national": NATIONAL_CHAMP_TOP, "international": INTL_CHAMP_TOP,
           "world": WORLD_CHAMP_TOP}[level]
    out = []
    if overall_pos:
        out.append((f"championship_{level}", scale(overall_pos, top)))
    if level == "national" and class_pos in NATIONAL_CHAMP_CLASS:
        out.append(("championship_class", NATIONAL_CHAMP_CLASS[class_pos]))
    return out
