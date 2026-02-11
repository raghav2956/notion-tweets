from __future__ import annotations

import random
from datetime import datetime, time, timedelta

from app.models import FlightOffer, TripLeg
from app.providers.base import FlightProvider


class MockFlightProvider(FlightProvider):
    name = "mock-air"

    AIRLINES = ["IndiGo", "Air India", "Akasa Air", "SpiceJet"]

    def search(self, leg: TripLeg, adults: int, cabin: str) -> list[FlightOffer]:
        seed = f"{leg.origin_iata}{leg.destination_iata}{leg.departure_date.isoformat()}"
        rng = random.Random(seed)

        base_fare = rng.randint(3500, 9500)
        offers: list[FlightOffer] = []

        for idx in range(6):
            hour = rng.randint(5, 21)
            minute = rng.choice([0, 10, 15, 20, 30, 40, 45, 50])
            depart_dt = datetime.combine(leg.departure_date, time(hour=hour, minute=minute))
            duration = rng.randint(75, 210)
            stops = rng.choice([0, 0, 1])
            arrive_dt = depart_dt + timedelta(minutes=duration + (50 if stops else 0))
            bag = rng.choice([15, 15, 20, 25])
            refundable = rng.choice([False, False, True])
            cabin_multiplier = {
                "economy": 1.0,
                "premium_economy": 1.25,
                "business": 2.2,
                "first": 3.0,
            }.get(cabin, 1.0)

            per_pax = (base_fare + idx * rng.randint(280, 900)) * cabin_multiplier
            total = round(per_pax * adults, 2)

            offers.append(
                FlightOffer(
                    offer_id=f"{self.name}-{leg.origin_iata}-{leg.destination_iata}-{idx + 1}",
                    provider=self.name,
                    leg_index=0,
                    airline=rng.choice(self.AIRLINES),
                    flight_number=f"{rng.choice(['6E', 'AI', 'QP', 'SG'])}{rng.randint(100, 9999)}",
                    depart_at=depart_dt,
                    arrive_at=arrive_dt,
                    duration_minutes=duration,
                    stops=stops,
                    total_price_inr=total,
                    baggage_kg=bag,
                    refundable=refundable,
                    deeplink=f"https://example.com/book/{leg.origin_iata}/{leg.destination_iata}/{idx + 1}",
                )
            )

        return offers

    def book(self, offer_ids: list[str], payment_token: str) -> dict:
        pnr_rng = random.Random(payment_token)
        tickets = []
        for idx, _ in enumerate(offer_ids):
            pnr = ''.join(pnr_rng.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789') for _ in range(6))
            ticket = ''.join(pnr_rng.choice('0123456789') for _ in range(13))
            tickets.append({"leg_index": idx, "pnr": pnr, "ticket_number": ticket})

        booking_ref = ''.join(pnr_rng.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789') for _ in range(8))
        return {"booking_reference": booking_ref, "ticketed_legs": tickets, "manual_actions": []}
