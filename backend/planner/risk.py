"""The assessment's risk and load rules. No I/O here, so every rule is easy to test."""
from bisect import bisect_right

LEVELS = ["Low", "Moderate", "High", "Severe", "No Travel"]
LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = range(5)

# Where Moderate, High, Severe and No Travel begin.
WIND = [25, 35, 45, 55]  # mph
RAIN = [0.10, 0.25, 0.50, 1.00]  # inches per hour
SNOW = [0.5, 1.0, 2.0, 3.0]  # inches per hour


def wind_level(mph, load_lbs):
    level = bisect_right(WIND, mph)
    if level == SEVERE and load_lbs > 30_000:
        return NO_TRAVEL
    if level == HIGH and load_lbs > 40_000:
        return SEVERE
    return level


def _precipitation_level(value, limits):
    # The table puts exactly 1.00 in of rain and 3.0 in of snow in Severe; only more is No Travel.
    return SEVERE if value == limits[-1] else bisect_right(limits, value)


def assess(wind, rain, snow, load_lbs):
    """Return (level, causes). The worst condition sets the level."""
    levels = {
        "wind": wind_level(wind, load_lbs),
        "rain": _precipitation_level(rain, RAIN),
        "snow": _precipitation_level(snow, SNOW),
    }
    worst = max(levels.values())
    return worst, [name for name, level in levels.items() if level == worst and worst > LOW]


def heat(wind, rain, snow, load_lbs):
    """A smooth 0 to 4 value for the heatmap. Its whole part always equals the risk level."""
    level, _ = assess(wind, rain, snow, load_lbs)
    position = max(_position(wind, WIND), _position(rain, RAIN), _position(snow, SNOW))
    return round(min(max(position, level), level + 0.99, 4), 2)


def _position(value, limits):
    """0 at calm, 1 at the start of Moderate, 2 at High, and so on, with straight lines between."""
    level = bisect_right(limits, value)
    if level == len(limits):
        return 4.0
    low = limits[level - 1] if level else 0
    return level + (value - low) / (limits[level] - low)
