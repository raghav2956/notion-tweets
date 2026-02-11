from __future__ import annotations

import re
from datetime import date
from typing import Iterable

from dateutil import parser as date_parser

from .models import TripLeg

_CITY_TO_IATA = {
    "nagpur": "NAG",
    "delhi": "DEL",
    "new delhi": "DEL",
    "amritsar": "ATQ",
    "jaipur": "JAI",
    "mumbai": "BOM",
    "bengaluru": "BLR",
    "bangalore": "BLR",
    "hyderabad": "HYD",
    "chennai": "MAA",
    "kolkata": "CCU",
    "pune": "PNQ",
    "goa": "GOI",
}

_MONTH_HINT = (
    "jan",
    "feb",
    "mar",
    "apr",
    "may",
    "jun",
    "jul",
    "aug",
    "sep",
    "oct",
    "nov",
    "dec",
)


def _normalize_city(value: str) -> str:
    city = re.sub(r"\s+", " ", value.strip().lower())
    return city


def to_iata(city: str) -> str:
    key = _normalize_city(city)
    if key in _CITY_TO_IATA:
        return _CITY_TO_IATA[key]
    letters_only = re.sub(r"[^a-z]", "", key)
    if len(letters_only) < 3:
        raise ValueError(f"Cannot infer IATA code for city '{city}'")
    return letters_only[:3].upper()


def _split_segments(text: str) -> Iterable[str]:
    normalized = re.sub(r"\s+", " ", text.strip())
    return [s.strip(" .") for s in re.split(r"\bthen\b|,", normalized, flags=re.IGNORECASE) if s.strip()]


def _parse_date(raw_date: str, year: int | None) -> date:
    current_year = date.today().year
    default_year = year or current_year
    parsed = date_parser.parse(f"{raw_date} {default_year}", fuzzy=True, dayfirst=True)

    # Roll to next year when month/day has already passed and year was not explicit.
    if year is None and parsed.date() < date.today():
        parsed = date_parser.parse(f"{raw_date} {default_year + 1}", fuzzy=True, dayfirst=True)
    return parsed.date()


def parse_itinerary_text(text: str, year: int | None = None) -> list[TripLeg]:
    pattern = re.compile(
        r"from\s+(?P<origin>[A-Za-z ]+?)\s+to\s+(?P<destination>[A-Za-z ]+?)\s+on\s+(?P<date>.+)$",
        flags=re.IGNORECASE,
    )

    legs: list[TripLeg] = []
    for segment in _split_segments(text):
        lowered = segment.lower()
        if "from" not in lowered or "to" not in lowered or "on" not in lowered:
            continue

        match = pattern.search(segment)
        if not match:
            continue

        raw_date = match.group("date").strip()
        if not any(m in raw_date.lower() for m in _MONTH_HINT):
            # Keep parser strict enough to avoid accidental matches from unrelated text.
            continue

        origin_city = re.sub(r"\s+", " ", match.group("origin").strip())
        destination_city = re.sub(r"\s+", " ", match.group("destination").strip())
        departure_date = _parse_date(raw_date, year=year)

        legs.append(
            TripLeg(
                origin_city=origin_city.title(),
                destination_city=destination_city.title(),
                origin_iata=to_iata(origin_city),
                destination_iata=to_iata(destination_city),
                departure_date=departure_date,
            )
        )

    if not legs:
        raise ValueError(
            "Could not parse itinerary text. Use format like: "
            "from Nagpur to Delhi on 18 Feb, then from Delhi to Jaipur on 20 Feb"
        )

    return legs
