from datetime import datetime, timedelta

from app.models import FlightOffer
from app.ranking import rank_offers


def _offer(offer_id: str, price: float, minutes: int, stops: int, refundable: bool) -> FlightOffer:
    now = datetime(2026, 2, 18, 8, 0)
    return FlightOffer(
        offer_id=offer_id,
        provider="mock-air",
        leg_index=0,
        airline="IndiGo",
        flight_number="6E123",
        depart_at=now,
        arrive_at=now + timedelta(minutes=minutes),
        duration_minutes=minutes,
        stops=stops,
        total_price_inr=price,
        baggage_kg=20,
        refundable=refundable,
        deeplink="https://example.com",
    )


def test_rank_prefers_balanced_offer() -> None:
    offers = [
        _offer("a", 5400, 110, 0, False),
        _offer("b", 5100, 180, 1, True),
        _offer("c", 6200, 95, 0, True),
    ]

    ranked = rank_offers(offers)

    assert len(ranked) == 3
    assert ranked[0].offer.offer_id in {"a", "c"}
    assert ranked[0].score >= ranked[1].score >= ranked[2].score
