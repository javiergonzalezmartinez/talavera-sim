"""Parse an Overpass JSON extract of Talavera de la Reina into streets, buildings, POIs."""
from __future__ import annotations

import json
import math
import re
import unicodedata
from dataclasses import dataclass, field

from .geo import Projection, centroid, polygon_area

# --- street classes -------------------------------------------------------

WALKABLE = {
    "footway", "pedestrian", "living_street", "residential", "service",
    "unclassified", "tertiary", "tertiary_link", "secondary", "secondary_link",
    "primary", "primary_link", "steps", "path", "cycleway", "track", "corridor",
}
# relative walking comfort: lower is nicer, used as a small penalty multiplier
CLASS_PENALTY = {
    "footway": 1.00, "pedestrian": 1.00, "living_street": 1.02, "steps": 1.35,
    "residential": 1.03, "service": 1.05, "unclassified": 1.06, "cycleway": 1.10,
    "path": 1.10, "tertiary": 1.10, "tertiary_link": 1.12, "secondary": 1.22,
    "secondary_link": 1.24, "primary": 1.35, "primary_link": 1.38, "track": 1.30,
}
DRAW_CLASSES = set(CLASS_PENALTY) - {"corridor"}

MAJOR = {"primary", "secondary", "tertiary", "primary_link", "secondary_link",
         "tertiary_link", "unclassified", "residential", "living_street", "pedestrian"}

# --- business categories --------------------------------------------------

CATEGORY_RULES: list[tuple[str, set[str], set[str]]] = [
    ("supermercado", {"shop"}, {"supermarket", "convenience", "greengrocer", "butcher",
                                "fishmonger", "deli", "grocery", "frozen_food"}),
    ("panaderia", {"shop"}, {"bakery", "pastry", "confectionery", "cheese"}),
    ("moda", {"shop"}, {"clothes", "shoes", "boutique", "fashion", "bag", "jewelry",
                        "jewellery", "accessories", "fabric", "tailor", "leather",
                        "sports", "underwear", "hat", "watch"}),
    ("hogar", {"shop"}, {"furniture", "interior_decoration", "houseware", "kitchen",
                         "bed", "lighting", "curtain", "paint", "hardware", "doityourself",
                         "garden_centre", "florist", "appliance", "electronics",
                         "computer", "mobile_phone", "hifi", "photo", "camera"}),
    ("hosteleria", {"amenity"}, {"restaurant", "bar", "cafe", "pub", "fast_food",
                                 "ice_cream", "biergarten", "food_court", "tapas"}),
    ("servicios_personales", {"shop", "amenity", "leisure"}, {"hairdresser", "beauty",
                              "massage", "tattoo", "laundry", "dry_cleaning", "tailor",
                              "shoe_repair", "copyshop", "funeral_directors",
                              "spa", "nails"}),
    ("salud", {"amenity", "shop", "healthcare"}, {"pharmacy", "dentist", "doctors",
               "clinic", "hospital", "veterinary", "optician", "hearing_aids",
               "medical_supply", "physiotherapist", "alternative", "laboratory"}),
    ("banca", {"amenity"}, {"bank", "bureau_de_change", "atm", "post_office",
                            "money_transfer", "insurance"}),
    ("automocion", {"shop", "amenity"}, {"car", "car_repair", "car_parts", "tyres",
                    "motorcycle", "bicycle", "fuel", "car_wash", "car_rental",
                    "driving_school", "charging_station"}),
    ("ocio_cultura", {"amenity", "leisure", "tourism"}, {"cinema", "theatre", "library",
                       "museum", "arts_centre", "nightclub", "casino", "gallery",
                       "attraction", "viewpoint", "community_centre", "fitness_centre",
                       "sports_centre", "swimming_pool", "bowling_alley", "games_centre"}),
    ("educacion", {"amenity"}, {"school", "college", "university", "kindergarten",
                                "language_school", "music_school", "childcare",
                                "driving_school", "training"}),
    ("alimentacion_otros", {"shop"}, {"alcohol", "beverages", "wine", "tobacco",
                                      "coffee", "tea", "spices", "health_food",
                                      "farm", "nuts"}),
    ("otros_comercio", {"shop"}, set()),  # catch-all shop
    ("administracion", {"amenity", "office", "government"}, {"townhall", "police",
                        "fire_station", "courthouse", "public_building", "embassy",
                        "ranger_station", "social_facility", "employment_agency",
                        "research", "diplomatic"}),
    ("alojamiento", {"tourism", "amenity"}, {"hotel", "hostel", "guest_house",
                     "apartment", "motel", "camp_site"}),
]

OFFICE_CATEGORY = "oficinas"

NON_BUSINESS_AMENITIES = {
    "bench", "waste_basket", "waste_disposal", "recycling", "drinking_water",
    "fountain", "shelter", "toilets", "bicycle_parking", "parking", "parking_space",
    "parking_entrance", "bus_station", "bus_stop", "taxi", "post_box", "clock",
    "telephone", "vending_machine", "charging_station", "place_of_worship",
    "grave_yard", "cemetery", "bbq", "picnic_table", "watering_place", "grit_bin",
    "fire_hydrant", "defibrillator", "bicycle_repair_station", "monastery",
}


def slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()
    return text


@dataclass
class RoadWay:
    osm_id: int
    highway: str
    name: str | None
    geometry: list[tuple[float, float]]
    oneway: bool = False
    tags: dict[str, str] = field(default_factory=dict)


@dataclass
class Building:
    osm_id: int
    lat: float
    lon: float
    area_m2: float
    kind: str
    levels: float | None


@dataclass
class Poi:
    osm_id: int
    name: str
    category: str
    osm_kind: str
    osm_value: str
    lat: float
    lon: float
    tags: dict[str, str] = field(default_factory=dict)


def classify(tags: dict[str, str]) -> tuple[str, str, str] | None:
    """Return (category, osm_kind, osm_value) for a business-like element."""
    for kind in ("shop", "amenity", "office", "tourism", "leisure", "craft", "healthcare"):
        value = tags.get(kind)
        if not value:
            continue
        if kind == "amenity" and value in NON_BUSINESS_AMENITIES:
            continue
        if kind == "office":
            return (OFFICE_CATEGORY, kind, value)
        if kind == "craft":
            return ("servicios_personales", kind, value)
        for cat, kinds, values in CATEGORY_RULES:
            if kind in kinds and (value in values or not values):
                if not values and kind != "shop":
                    continue
                return (cat, kind, value)
        if kind == "shop":
            return ("otros_comercio", kind, value)
        if kind in ("tourism", "leisure"):
            return ("ocio_cultura", kind, value)
        if kind == "healthcare":
            return ("salud", kind, value)
    return None


def _geom_xy(geometry, proj: Projection) -> list[tuple[float, float]]:
    out = []
    for p in geometry:
        if isinstance(p, dict):
            out.append(proj.to_xy(p["lat"], p["lon"]))
        else:
            out.append(proj.to_xy(p[0], p[1]))
    return out


def load(path: str, proj: Projection) -> tuple[list[RoadWay], list[Building], list[Poi], dict]:
    """Load an Overpass extract. Returns (roads, buildings, pois, extras)."""
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)

    roads: list[RoadWay] = []
    buildings: list[Building] = []
    pois: list[Poi] = []
    landuse: list[dict] = []
    transit: list[dict] = []

    for el in data["elements"]:
        tags = el.get("tags") or {}
        kind = el["type"]

        if kind == "way" and "highway" in tags:
            geom = el.get("geometry") or []
            if len(geom) < 2:
                continue
            highway = tags["highway"]
            roads.append(RoadWay(
                osm_id=el["id"],
                highway=highway,
                name=tags.get("name"),
                geometry=[(p["lat"], p["lon"]) for p in geom],
                # el sentido único es para los coches: a pie solo cuenta si la vía lo dice
                oneway=tags.get("oneway:foot") in ("yes", "true", "1"),
                tags=tags,
            ))
            continue

        if kind == "way" and "building" in tags:
            geom = el.get("geometry") or []
            if len(geom) < 3:
                continue
            pts = _geom_xy(geom, proj)
            cx, cy = centroid(pts)
            lat, lon = proj.to_latlon(cx, cy)
            levels = None
            raw_levels = tags.get("building:levels")
            if raw_levels:
                try:
                    levels = float(str(raw_levels).replace(",", ".").split(";")[0])
                except ValueError:
                    levels = None
            buildings.append(Building(
                osm_id=el["id"], lat=lat, lon=lon,
                area_m2=polygon_area(pts), kind=tags["building"], levels=levels,
            ))
            continue

        if kind == "way" and "landuse" in tags:
            geom = el.get("geometry") or []
            if len(geom) >= 3:
                pts = _geom_xy(geom, proj)
                cx, cy = centroid(pts)
                lat, lon = proj.to_latlon(cx, cy)
                landuse.append({"kind": tags["landuse"], "lat": lat, "lon": lon,
                                "area_m2": polygon_area(pts)})
            continue

        if kind == "way" and any(k in tags for k in ("shop", "amenity", "office",
                                                     "tourism", "leisure", "craft", "healthcare")):
            geom = el.get("geometry") or []
            if not geom:
                continue
            cx, cy = centroid(_geom_xy(geom, proj))
            lat, lon = proj.to_latlon(cx, cy)
            cls = classify(tags)
            if cls and tags.get("name"):
                pois.append(Poi(el["id"], tags["name"], cls[0], cls[1], cls[2], lat, lon, tags))
            continue

        if kind == "node":
            lat, lon = el.get("lat"), el.get("lon")
            if lat is None:
                continue
            if tags.get("highway") == "bus_stop" or tags.get("public_transport") == "platform":
                transit.append({"kind": "bus_stop", "name": tags.get("name", ""),
                                "lat": lat, "lon": lon})
                continue
            if tags.get("amenity") == "parking":
                transit.append({"kind": "parking", "name": tags.get("name", ""),
                                "lat": lat, "lon": lon})
                continue
            if tags.get("amenity") in ("place_of_worship",):
                pois.append(Poi(el["id"], tags.get("name", "Iglesia"), "ocio_cultura",
                                "amenity", "place_of_worship", lat, lon, tags))
                continue
            cls = classify(tags)
            if cls:
                name = tags.get("name") or tags.get("operator") or ""
                if not name:
                    continue
                pois.append(Poi(el["id"], name, cls[0], cls[1], cls[2], lat, lon, tags))

    extras = {"landuse": landuse, "transit": transit}
    return roads, buildings, pois, extras


def road_segments(roads: list[RoadWay], proj: Projection):
    """Split road ways into node-to-node segments.

    Returns list of dicts: name, highway, a, b (node keys), length, geom (xy list), oneway.
    Node keys are coordinate strings rounded to ~0.1 m so shared nodes merge.
    """
    segs = []
    for way in roads:
        if way.highway not in WALKABLE:
            continue
        pts = _geom_xy(way.geometry, proj)
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            if a == b:
                continue
            length = math.dist(a, b)
            if length < 0.5:
                continue
            segs.append({
                "name": way.name,
                "highway": way.highway,
                "a": (round(a[0], 1), round(a[1], 1)),
                "b": (round(b[0], 1), round(b[1], 1)),
                "length": length,
                "geom": [a, b],
                "oneway": way.oneway,
            })
    return segs
