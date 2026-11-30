"""The blind pilot model. Its only authored inputs are the Model YAML and JSON files."""
from __future__ import annotations

import calendar
import hashlib
import json
import math
import random
from datetime import date
from functools import lru_cache
from pathlib import Path

import yaml


MODEL_DIR = Path(__file__).resolve().parents[2] / "Background/Climate and Environment/Model"
MONTH_LENGTHS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
MONTH_START = tuple(sum(MONTH_LENGTHS[:m]) for m in range(12))
ANCHORS = tuple(start + 14 for start in MONTH_START)
MILES_PER_PIXEL = 0.6


def _day_number(day):
    if day.month == 2 and day.day == 29:
        raise ValueError("DR years have 365 days; February ends on the 28th.")
    return (day.year - 1) * 365 + MONTH_START[day.month - 1] + day.day - 1


def _from_number(number):
    year, index = divmod(number, 365)
    if not 0 <= year < 9999:
        raise ValueError("Date is outside the supported DR range of years 1–9999.")
    month = next(i for i in range(11, -1, -1) if MONTH_START[i] <= index)
    return date(year + 1, month + 1, index - MONTH_START[month] + 1)


def advance_date(day, days):
    return _from_number(_day_number(day) + days)


def _month(number):
    return next(i for i in range(11, -1, -1) if MONTH_START[i] <= number % 365)


def _interpolate(values, day):
    index = _day_number(day) % 365
    lower = (day.month - 1 if day.day >= 15 else day.month - 2) % 12
    upper = (lower + 1) % 12
    fraction = ((index - ANCHORS[lower]) % 365) / ((ANCHORS[upper] - ANCHORS[lower]) % 365)
    return values[lower] * (1 - fraction) + values[upper] * fraction


def _clip(value):
    return max(0.0, min(1.0, value))


def _band(value, thresholds, labels):
    return labels[sum(value >= threshold for threshold in thresholds)]


def _thermal(high_c):
    return _band(high_c, [8, 16, 21, 29, 36], ["cold", "cool", "mild", "warm", "hot", "very hot"])


def _temperatures(high, low):
    # Both units derive from the same underlying values. The viewer rounds for display.
    return {"high_c": round(high, 1), "low_c": round(low, 1),
            "high_f": round(high * 1.8 + 32, 1), "low_f": round(low * 1.8 + 32, 1)}


def _wetness(value):
    return _band(value, [0.15, 0.29, 0.48, 0.70],
                 ["rain is scarce", "isolated showers", "occasional wet spells",
                  "recurring rain", "frequent rain-bearing spells"])


def _in_polygon(x, y, vertices):
    inside = False
    for (x1, y1), (x2, y2) in zip(vertices, vertices[1:] + vertices[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def _line_signal(x, y, line, width):
    """Smooth falloff from a corridor; its peak strength can also vary along its length."""
    best = 0.0
    for a, b in zip(line, line[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        along = _clip(((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy))
        distance = math.hypot(x - a[0] - along * dx, y - a[1] - along * dy) * MILES_PER_PIXEL
        weight = a[2] + along * (b[2] - a[2]) if len(a) > 2 else 1.0
        best = max(best, weight * math.exp(-((distance / width) ** 2)))
    return best


def _lee(x, y, barrier):
    """Downwind shelter east of the pilot's W–SW-facing, north–south barrier."""
    spine = barrier["spine"]
    for (xa, ya), (xb, yb) in zip(spine, spine[1:]):
        if ya <= y <= yb:
            crest = xa + (xb - xa) * (y - ya) / (yb - ya)
            downwind = max(0, x - crest) * MILES_PER_PIXEL
            end_fade = _clip(min(y - spine[0][1], spine[-1][1] - y) * MILES_PER_PIXEL / barrier["downwind_ramp_miles"])
            return barrier["reduction"] * end_fade * (1 - math.exp(-downwind / barrier["downwind_ramp_miles"]))
    return 0.0


def _rng(*parts):
    key = json.dumps(parts, separators=(",", ":")).encode()
    return random.Random(int.from_bytes(hashlib.blake2b(key, digest_size=8).digest(), "big"))


@lru_cache(maxsize=4096)
def _air_mass_offset(region, seed, block):
    return _rng("air-temperature", region, seed, block).uniform(-1, 1)


def _daily_temperatures(site, seed, number, high, low, swing, rain, typical_rain, fog):
    # A regional air mass persists across days and sites. Interpolate four-day knots
    # on the common DR timeline so segmented requests reproduce a longer forecast.
    block, step = divmod(number, 4)
    weight = step / 4
    left = _air_mass_offset(site["region"], seed, block)
    right = _air_mass_offset(site["region"], seed, block + 1)
    anomaly = (left + weight * (right - left)) * swing
    # Deviations from local seasonal moisture preserve cool clear nights and
    # suppress afternoon heating on wet days. Sea fog can cool even a dry day.
    cloud_departure = rain - 0.64 * typical_rain
    high += anomaly - 5.0 * cloud_departure - (1.7 if fog else 0)
    low += anomaly + 2.6 * cloud_departure + (0.6 if fog else 0)
    return _temperatures(high, min(low, high - 1.0))


@lru_cache(maxsize=32768)
def _cell_noise(seed, region, number, i, j):
    return _rng("day", seed, region, number, i, j).uniform(-1, 1)


def _showers(seed, region, number, x, y, scale):
    # Interpolate the same daily field for nearby sites, independently of query order.
    fx, fy = x / scale, y / scale
    i, j = math.floor(fx), math.floor(fy)
    dx, dy = fx - i, fy - j
    return sum(wx * wy * _cell_noise(seed, region, number, i + col, j + row)
               for col, wx in enumerate((1 - dx, dx)) for row, wy in enumerate((1 - dy, dy)))


def _load(path):
    try:
        with path.open(encoding="utf-8") as handle:
            return json.load(handle) if path.suffix == ".json" else yaml.safe_load(handle)
    except (json.JSONDecodeError, yaml.YAMLError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def _require(test, message):
    if not test:
        raise ValueError(message)


def _numeric(values, length=None):
    return isinstance(values, list) and (length is None or len(values) == length) and all(
        type(v) in (int, float) and math.isfinite(v) for v in values)


def _validated(path, validator):
    data = _load(path)
    try:
        validator(data)
    except (AttributeError, TypeError, KeyError, IndexError, ValueError) as exc:
        raise ValueError(f"{path}: {exc}") from exc
    return data


def _check_shape(data):
    polygon = data["coverage"]
    _require(len(polygon) >= 3 and all(_numeric(p, 2) for p in polygon), "coverage needs at least three [x,y] vertices")
    for key, dimensions in [("routes", 3), ("thermal_routes", 3), ("extra_soil_water", 3), ("water_routes", 2)]:
        for field in data.get(key, []):
            line = field["line"]
            _require(field["width_miles"] > 0, f"{key} width_miles must be positive")
            _require(len(line) >= 2 and all(_numeric(p, dimensions) for p in line)
                     and all(a[:2] != b[:2] for a,b in zip(line, line[1:])), f"invalid {key} line geometry")
            if key == "thermal_routes":
                _require(all(0 <= p[2] <= 1 for p in line), "thermal route strengths must be between 0 and 1")
            if key == "water_routes":
                _require(field["bank_distance_miles"] > 0 and type(field["response_lag_days"]) is int
                         and field["response_lag_days"] >= 0, "invalid drainage bank distance or response lag")
    for field in data["barriers"]:
        spine = field["spine"]
        _require(len(spine) >= 2 and all(_numeric(p, 2) for p in spine) and
                 all(a[1] < b[1] for a,b in zip(spine, spine[1:])), "barrier spine must run north to south")
        _require(field["downwind_ramp_miles"] > 0 and 0 <= field["reduction"] <= 1, "invalid barrier ramp or reduction")


def _check_climate(data):
    for field in ("warmth", "background_rain", "maritime_rain", "thermal_moderation"):
        _require(_numeric(data[field], 12), f"{field} must contain 12 finite monthly values")
    for field in ("phases", "wind"):
        _require(isinstance(data[field], list) and len(data[field]) == 12
                 and all(isinstance(v, str) and v for v in data[field]), f"{field} needs 12 monthly labels")
    _require(data["coastal_scale_miles"] > 0, "coastal_scale_miles must be positive")
    temperature = data["temperature"]
    # Older profiles use the regional coastal scale and a constant latitude gradient.
    for field, default in (("coastal_scale_miles", data["coastal_scale_miles"]),
                           ("latitude_gradient_c_per_degree", 0.43), ("inland_maritime_weight", 0.0)):
        values = temperature.setdefault(field, [default] * 12)
        _require(_numeric(values, 12), f"temperature.{field} needs 12 finite monthly values")
    _require(min(temperature["coastal_scale_miles"]) > 0, "monthly coastal distances must be positive")
    _require(all(0 <= v <= 1 for v in temperature["inland_maritime_weight"]), "invalid inland maritime weight")
    fraction = temperature.setdefault("maritime_latitude_gradient_fraction", 1.0)
    _require(_numeric([fraction]) and 0 <= fraction <= 1, "invalid maritime latitude gradient fraction")
    for field in ("inland_high_c", "inland_low_c", "coast_high_c", "coast_low_c", "air_mass_swing_c"):
        _require(_numeric(temperature[field], 12), f"temperature.{field} needs 12 finite monthly values")
    for setting in ("inland", "coast"):
        _require(all(h > l for h, l in zip(temperature[f"{setting}_high_c"], temperature[f"{setting}_low_c"])),
                 f"temperature.{setting}_high_c must exceed its monthly lows")
    _require(min(temperature["air_mass_swing_c"]) >= 0, "temperature.air_mass_swing_c must be nonnegative")
    reduction = temperature["wet_interior_high_reduction_c"]
    _require(_numeric([reduction]) and reduction >= 0, "temperature.wet_interior_high_reduction_c must be nonnegative")


def _check_weather(data):
    _require(type(data["interval_days"]) is int and data["interval_days"] >= 1, "interval_days must be a positive integer")
    patterns = data["patterns"]
    for name, pattern in patterns.items():
        weights, duration, strength = (pattern[f] for f in ("weights", "duration_days", "strength"))
        _require(_numeric(weights, 12) and min(weights) >= 0, f"{name} needs 12 nonnegative monthly weights")
        _require(_numeric(duration, 2) and all(type(d) is int for d in duration)
                 and 1 <= duration[0] <= duration[1], f"{name} duration_days needs an increasing positive integer range")
        _require(_numeric(strength, 2) and strength[0] <= strength[1], f"{name} has an invalid strength range")
        _require(type(pattern["access_delay_days"]) is int and pattern["access_delay_days"] >= 0, f"{name} has an invalid delay")
    for month in range(12):
        _require(any(v["weights"][month] > 0 for v in patterns.values()),
                 f"no eligible weather pattern in {calendar.month_name[month+1]}")


def _check_habitats(data):
    factors = {"summer_rain", "winter_rain", "wet_quarter", "dry_quarter", "warm_quarter", "soil_moisture"}
    rules = data["rules"]
    _require(rules and rules[-1]["require"] == {} and all(r["require"] for r in rules[:-1]),
             "the last habitat rule must be the sole unconditional fallback")
    for rule in rules:
        for field in ("name", "description", "growing_conditions"):
            _require(isinstance(rule.get(field), str) and rule[field].strip(), f"habitat rule needs {field}")
        for field, bounds in rule["require"].items():
            _require(field in factors, f"unknown habitat input {field}")
            _require(_numeric(bounds, 2) and 0 <= bounds[0] <= bounds[1] <= 1, f"invalid {field} range in {rule['name']}")
    _require(_numeric(data["canopy_water_cycle"], 12), "canopy_water_cycle needs 12 finite monthly values")
    for field in ("river_patch_miles", "lake_patch_miles"):
        _require(data[field] > 0, f"{field} must be positive")
    _require(0 < data["drawn_cover_minimum"] <= 1, "drawn cover threshold must be above zero and at most one")
    for field in ("forest", "plains", "swamp"):
        label = data["drawn_cover"][field]["label"]
        _require(isinstance(label, str) and label.strip(), f"drawn cover needs a label for {field}")


class EnvironmentModel:
    def __init__(self, model_dir=MODEL_DIR):
        root = Path(model_dir)
        self.region_shapes = {p.stem: _validated(p, _check_shape) for p in sorted((root / "geography").glob("*.json"))}
        if not self.region_shapes:
            raise ValueError(f"No region shapes found in {root / 'geography'}")
        self.climates = {region: _validated(root / "climate" / f"{region}.yaml", _check_climate) for region in self.region_shapes}
        self.weathers = {region: _validated(root / "weather" / f"{region}.yaml", _check_weather) for region in self.region_shapes}
        self.habitats = _validated(root / "habitats/placement.yaml", _check_habitats)

    def _site(self, x, y, geo):
        region = next((key for key, shape in self.region_shapes.items() if _in_polygon(x, y, shape["coverage"])), None)
        if region is None or not geo["land"]:
            raise ValueError("Outside the two supported land areas in Dunmar and around the Gulf of Chardon.")
        shape = self.region_shapes[region]
        profile = self.climates[region]
        coast = math.exp(-geo["coast_miles"] / profile["coastal_scale_miles"])
        lake = math.exp(-geo["lake_miles"] / 12)
        access = profile["inland_access"] + coast * profile["coastal_access"]
        reasons = [f"The coast is {geo['coast_miles']:g} miles away."]
        routes = [(_line_signal(x, y, r["line"], r["width_miles"]), r["label"]) for r in shape["routes"]]
        if routes:
            strongest, label = max(routes)
            access = max(access, strongest)
            reasons.append(f"The strongest modeled moisture route is the {label} ({strongest:.0%} of its full influence).")
        for barrier in shape["barriers"]:
            loss = _lee(x, y, barrier)
            access *= 1 - loss
            if loss > 0.02:
                reasons.append(f"The {barrier['label']} reduces the remaining inflow by {loss:.0%}.")
        relief = geo["relief"]
        if relief >= 0.12:
            reasons.append(f"Nearby relief symbols give a rough-terrain index of {relief:.2f}. Actual altitude is unknown.")
        if lake > 0.15:
            reasons.append(f"Nearby lake water moderates temperature ({geo['lake_miles']:g} miles to the shore).")
        canopy = max((_line_signal(x, y, f["line"], f["width_miles"]) * f["strength"]
                      for f in shape.get("extra_soil_water", [])), default=0)
        winter_access, route = max(((_line_signal(x, y, f["line"], f["width_miles"]), f["label"])
                                    for f in shape.get("thermal_routes", [])), default=(0, ""))
        winter_access *= 1 - relief
        if winter_access > 0.10:
            reasons.append(f"Mild winter air can reach this site via the {route}. Nearby rough ground weakens its reach.")
        return dict(region=region, coast=coast, coast_miles=geo["coast_miles"], lake=lake, winter_access=winter_access, access=_clip(access),
                    relief=relief, latitude=geo["latitude_deg"], canopy=canopy, reasons=reasons)

    def _cycle(self, site):
        p = self.climates[site["region"]]
        cooling = site["relief"] * 0.18 + (site["latitude"] - p["reference_latitude"]) * 0.008
        maritime = max(site["coast"], 0.58 * site["lake"])
        heat = [_clip(v - cooling + maritime * delta) for v, delta in zip(p["warmth"], p["thermal_moderation"])]
        moisture = [_clip(base + wet * site["access"] * (1 + 0.20 * site["relief"]))
                    for base, wet in zip(p["background_rain"], p["maritime_rain"])]
        return heat, moisture

    def _temperature_cycle(self, site):
        profile = self.climates[site["region"]]
        t = profile["temperature"]
        # The same coarse relief symbol can represent many actual elevations.
        # Use a bounded hill-country cooling term, not an assumed height or lapse rate.
        latitude_difference = site["latitude"] - profile["reference_latitude"]
        highs, lows, swings = [], [], []
        for i, monsoon in enumerate(profile["maritime_rain"]):
            shore = math.exp(-site["coast_miles"] / t["coastal_scale_miles"][i])
            marine_air = max(shore, site["winter_access"] * t["inland_maritime_weight"][i])
            # Nearby lake water also tempers the part of the local climate still exposed to continental air.
            water = marine_air + (1 - marine_air) * 0.58 * site["lake"]
            latitude_gradient = t["latitude_gradient_c_per_degree"][i]
            latitude_offset = latitude_difference * latitude_gradient * (1 - water * (1 - t["maritime_latitude_gradient_fraction"]))
            high = (1 - water) * t["inland_high_c"][i] + water * t["coast_high_c"][i]
            low = (1 - water) * t["inland_low_c"][i] + water * t["coast_low_c"][i]
            wet_interior = (1 - water) * monsoon * site["access"] * t["wet_interior_high_reduction_c"]
            high -= latitude_offset + site["relief"] * 5.0 + wet_interior
            low -= latitude_offset + site["relief"] * 3.5 - 0.45 * wet_interior
            highs.append(high)
            lows.append(min(low, high - 1.0))
            swings.append(t["air_mass_swing_c"][i] * (1 - 0.40 * water))
        return highs, lows, swings

    def climate(self, x, y, geo, date):
        s = self._site(x, y, geo)
        p = self.climates[s["region"]]
        heat, moisture = self._cycle(s)
        highs, lows, _ = self._temperature_cycle(s)
        wet = _interpolate(moisture, date)
        temperature = _temperatures(_interpolate(highs, date), _interpolate(lows, date))
        warmth = _thermal(temperature["high_c"])
        nights = _band(temperature["high_c"] - temperature["low_c"], [9, 15],
                       ["little night cooling", "noticeably cooler nights", "a large day-to-night temperature drop"])
        phase = p["phases"][date.month - 1]
        summary = f"{phase.capitalize()}. {warmth.capitalize()} days with {nights}. {_wetness(wet).capitalize()}."
        return {"summary": summary, "system": s["region"], "phase": phase, "wind": p["wind"][date.month - 1],
                "thermal_band": warmth, "temperature": temperature, "moisture_band": _wetness(wet), "reasons": s["reasons"],
                "annual_cycle": [{"month": calendar.month_abbr[i + 1], "warmth": _thermal(round(highs[i], 1)),
                                  "temperature": _temperatures(highs[i], lows[i]),
                                  "rain": _wetness(w), "warmth_index": round(h, 3), "rain_index": round(w, 3)}
                                 for i, (h, w) in enumerate(zip(heat, moisture))]}

    def habitat(self, x, y, geo, date):
        _day_number(date)
        s = self._site(x, y, geo)
        heat, rain = self._cycle(s)
        summer = sum(rain[5:8]) / 3
        winter = (rain[-1] + rain[0] + rain[1]) / 3
        quarters = [sum((rain + rain)[i:i+3]) / 3 for i in range(12)]
        warm_quarter = max(sum((heat + heat)[i:i+3]) / 3 for i in range(12))
        stored = [_clip(water + s["canopy"] * weight) for water, weight in
                  zip(rain, self.habitats["canopy_water_cycle"])]
        soil_quarters = [sum((stored + stored)[i:i+3]) / 3 for i in range(12)]
        factors = {"summer_rain": summer, "winter_rain": winter, "wet_quarter": max(quarters),
                   "dry_quarter": min(soil_quarters), "warm_quarter": warm_quarter,
                   "soil_moisture": sum(stored) / 12}
        rule = next(rule for rule in self.habitats["rules"] if all(
            low <= factors[field] <= high for field, (low, high) in rule["require"].items()))
        reasons = s["reasons"] + [f"Summer moisture is {summer:.2f} and winter moisture is {winter:.2f}. "
                                  f"The habitat rule selects {rule['name'].lower()}."]
        if s["canopy"] >= 0.03:
            reasons.append(f"The sketched elven canopy-water influence supplies up to {s['canopy']:.2f} extra soil moisture during summer.")
        if geo["river_miles"] <= self.habitats["river_patch_miles"]:
            patch = "Riverside moisture can sustain a strip of vegetation along the channel."
        elif geo["lake_miles"] <= self.habitats["lake_patch_miles"]:
            patch = "Wet margins along the lakeshore interrupt the surrounding habitat."
        else:
            patch = ""
        if patch:
            reasons.append(f"Mapped water lies within the trial corridor ({geo['river_miles']:g} miles to river, {geo['lake_miles']:g} to lake).")
        habitat = rule["name"]
        cover = [self.habitats["drawn_cover"][field]["label"] for field in ("plains", "forest", "swamp")
                 if geo.get(field, 0) >= self.habitats["drawn_cover_minimum"]]
        if cover:
            features = ", ".join(cover[:-1]) + " and " + cover[-1] if len(cover) > 1 else cover[0]
            description = (f"The climate favors {habitat.lower()}. {rule['growing_conditions']} "
                           f"The surrounding map marks {features}.")
            reasons.append(f"The cover symbols identify {features} within the sampled neighborhood.")
        else:
            description = f"{habitat}. {rule['description']}"
        seasonal = _interpolate(stored, date)
        current_heat = _interpolate(heat, date)
        phase = "moist" if seasonal >= 0.55 else "dry" if seasonal <= 0.23 and current_heat > 0.63 else "moderate"
        seasonal_detail = self.habitats["seasonal_detail"][phase]
        summary = f"{description} {seasonal_detail}"
        if patch:
            summary += " " + patch
        return {"summary": summary, "habitat": habitat, "predicted_habitat": habitat,
                "patch": patch, "seasonal_detail": seasonal_detail, "mapped_cover": cover,
                "reasons": reasons, "system": s["region"]}

    @lru_cache(maxsize=8192)
    def _opportunity(self, region, seed, block):
        p = self.weathers[region]
        rng = _rng("episode", region, seed, block)
        span = p["interval_days"]
        onset = block * span + rng.randrange(span)
        month = _month(onset)
        candidates = list(p["patterns"].items())
        key, pattern = rng.choices(candidates, weights=[v["weights"][month] for _, v in candidates])[0]
        duration = rng.randint(*pattern["duration_days"])
        strength = rng.uniform(*pattern["strength"])
        return onset, duration, strength, key

    def _episode(self, region, seed, number):
        p = self.weathers[region]
        block = number // p["interval_days"]
        onset, duration, strength, key = self._opportunity(region, seed, block)
        if onset > number:
            onset, duration, strength, key = self._opportunity(region, seed, block - 1)
        if number - onset >= duration:
            return p["interlude"], 0, 1, p["interlude"]["strength"], None
        return p["patterns"][key], number - onset, duration, strength, key

    def _local_day(self, s, x, y, seed, number, moisture):
        p = self.climates[s["region"]]
        pattern, age, duration, strength, key = self._episode(s["region"], seed, number)
        # Pre-year-one lookbacks use the same 365-day climatology.
        day = _from_number(number % 365)
        base_rain = _interpolate(moisture, day)
        grain = _showers(seed, s["region"], number, x, y, 180)
        if key is None:
            sky = pattern["text"]
            if s["access"] < 0.25 and grain > -0.5:
                sky = "Thin cloud leaves the interior in sun."
        else:
            local_age = age - round((1 - s["access"]) * pattern["access_delay_days"])
            if local_age < 0:
                sky, strength = "Only distant cloud marks the approaching system.", -0.16
            elif local_age == 0:
                sky, strength = pattern["opening"], strength * (0.78 if strength > 0 else 1)
            elif age == duration - 1:
                sky, strength = pattern["clearing"], strength * (0.50 if strength > 0 else 1)
            else:
                sky = pattern["peak"]
        amplitude = (0.23 + 0.77 * s["access"]) if strength > 0 else 1
        rain = _clip(base_rain * 0.64 + strength * amplitude + grain * (0.26 if key == "thunder" else 0.10))
        intensity = _band(rain, [0.31, 0.52, 0.73], ["dry", "showers", "rain", "downpours"])
        if strength <= 0 and intensity in ("rain", "downpours"):
            intensity = "showers"
        fog = bool(pattern.get("fog") and s["coast"] > 0.45 and grain > -0.23)
        if fog:
            sky = "Morning sea fog or low cloud lifts into a brighter afternoon."
        wind = pattern.get("wind", "seasonal")
        if wind == "seasonal":
            wind = p["wind"][day.month - 1]
        return pattern["label"], sky, intensity, wind, fog, rain

    def weather(self, x, y, geo, date, days, seed):
        if type(days) is not int or days < 1:
            raise ValueError("Weather duration must be a positive integer.")
        s = self._site(x, y, geo)
        _, moisture = self._cycle(s)
        highs, lows, variability = self._temperature_cycle(s)
        start = _day_number(date)
        advance_date(date, days - 1)
        key = str(seed)
        water_route = next((route for route in self.region_shapes[s["region"]]["water_routes"]
                            if geo["river_miles"] <= route["bank_distance_miles"]
                            and _line_signal(x, y, route["line"], route["width_miles"]) > 0.5), None)
        recent = [self._local_day(s, x, y, key, n, moisture)[-1] for n in range(start - 3, start)]
        results = []
        for number in range(start, start + days):
            day = _from_number(number)
            episode, sky, intensity, wind, fog, rain = self._local_day(s, x, y, key, number, moisture)
            temperature = _daily_temperatures(s, key, number, _interpolate(highs, day), _interpolate(lows, day),
                                              _interpolate(variability, day), rain, _interpolate(moisture, day), fog)
            thermal = _thermal(temperature["high_c"])
            ground = "Wet ground persists from earlier rain." if max(recent) >= 0.58 else ""
            river = ""
            if water_route:
                lag = water_route["response_lag_days"]
                _, _, _, upstream_strength, upstream_key = self._episode(s["region"], key, number - lag)
                if upstream_key == "monsoon" and upstream_strength >= 0.30:
                    river = "Water from the earlier upstream monsoon pulse may be lifting the Hara here."
            precip = {"dry": "Dry locally", "showers": "Scattered local showers", "rain": "Periods of rain",
                      "downpours": "Heavy rain in bursts"}[intensity]
            summary = f"{sky} {precip}, with a {thermal} afternoon."
            if ground or river:
                summary += " " + " ".join(t for t in [ground, river] if t)
            reasons = [f"The regional episode is {episode.lower()}. Local access to maritime rain is {s['access']:.0%}.",
                       f"The precipitation index is {rain:.2f}. The wettest of the preceding three days reached {max(recent):.2f}."]
            if river:
                reasons.append(f"The sketched Hara drainage uses a provisional {lag}-day response lag.")
            results.append({"date": day.isoformat(), "episode": episode, "summary": summary,
                            "precipitation": intensity, "temperature": temperature, "warmth": thermal, "wind_from": wind, "ground": ground,
                            "river": river, "reasons": reasons})
            recent = recent[1:] + [rain]
        return results
