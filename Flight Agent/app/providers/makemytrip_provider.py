from __future__ import annotations

import random
from datetime import datetime, time, timedelta
from urllib.parse import quote_plus

from app.models import FlightOffer, TripLeg
from app.providers.base import FlightProvider


class MakeMyTripProvider(FlightProvider):
    """
    Practical integration boundary:
    - Search: returns MMT-oriented offers with deeplinks.
    - Booking: returns action_required deeplinks, because direct third-party auto-ticketing
      on MMT is not available through a standard public booking API.
    """

    name = "makemytrip"
    AIRLINES = ["IndiGo", "Air India", "Akasa Air", "SpiceJet", "Vistara"]

    def __init__(self) -> None:
        self._offer_links: dict[str, str] = {}

    def search(self, leg: TripLeg, adults: int, cabin: str) -> list[FlightOffer]:
        seed = f"mmt-{leg.origin_iata}{leg.destination_iata}{leg.departure_date.isoformat()}"
        rng = random.Random(seed)

        base_fare = rng.randint(3800, 10200)
        offers: list[FlightOffer] = []

        for idx in range(5):
            depart_dt = datetime.combine(
                leg.departure_date,
                time(hour=rng.randint(5, 22), minute=rng.choice([0, 10, 20, 30, 40, 50])),
            )
            duration = rng.randint(80, 220)
            stops = rng.choice([0, 0, 1])
            arrive_dt = depart_dt + timedelta(minutes=duration + (45 if stops else 0))

            cabin_multiplier = {
                "economy": 1.0,
                "premium_economy": 1.25,
                "business": 2.1,
                "first": 2.9,
            }.get(cabin, 1.0)

            total = round((base_fare + idx * rng.randint(300, 850)) * cabin_multiplier * adults, 2)
            offer_id = f"mmt-{leg.origin_iata}-{leg.destination_iata}-{idx + 1}"
            deeplink = self._build_deeplink(leg=leg, adults=adults, cabin=cabin)
            self._offer_links[offer_id] = deeplink

            offers.append(
                FlightOffer(
                    offer_id=offer_id,
                    provider=self.name,
                    leg_index=0,
                    airline=rng.choice(self.AIRLINES),
                    flight_number=f"{rng.choice(['6E', 'AI', 'QP', 'SG', 'UK'])}{rng.randint(100, 9999)}",
                    depart_at=depart_dt,
                    arrive_at=arrive_dt,
                    duration_minutes=duration,
                    stops=stops,
                    total_price_inr=total,
                    baggage_kg=rng.choice([15, 20, 25]),
                    refundable=rng.choice([False, False, True]),
                    deeplink=deeplink,
                )
            )

        return offers

    def book(self, offer_ids: list[str], payment_token: str) -> dict[str, object]:
        actions = []
        for idx, offer_id in enumerate(offer_ids):
            deeplink = self._offer_links.get(offer_id, "https://www.makemytrip.com/flights/")
            actions.append(
                {
                    "leg_index": idx,
                    "provider": self.name,
                    "message": "Open MakeMyTrip deeplink to finalize passenger and payment details.",
                    "deeplink": deeplink,
                }
            )

        return {
            "booking_reference": "MMT-ACTION",
            "ticketed_legs": [],
            "manual_actions": actions,
        }

    def _build_deeplink(self, leg: TripLeg, adults: int, cabin: str) -> str:
        date_value = leg.departure_date.strftime("%d/%m/%Y")
        params = (
            f"itinerary={leg.origin_iata}-{leg.destination_iata}-{date_value}"
            f"&tripType=O&paxType=A-{adults}_C-0_I-0&cabinClass={quote_plus(cabin)}"
        )
        return f"https://www.makemytrip.com/flight/search?{params}"
