from __future__ import annotations

from .models import FlightOffer, RankedOffer


def _score_offer(offer: FlightOffer, min_price: float, min_duration: int) -> tuple[float, list[str]]:
    reasons: list[str] = []

    price_component = min_price / offer.total_price_inr
    duration_component = min_duration / offer.duration_minutes
    stops_component = 1.0 / (1 + offer.stops)
    baggage_component = min(offer.baggage_kg / 20.0, 1.0)
    refundable_component = 1.0 if offer.refundable else 0.0

    score = (
        price_component * 0.45
        + duration_component * 0.25
        + stops_component * 0.15
        + baggage_component * 0.1
        + refundable_component * 0.05
    )

    if offer.total_price_inr == min_price:
        reasons.append("Lowest price")
    if offer.duration_minutes == min_duration:
        reasons.append("Fastest duration")
    if offer.stops == 0:
        reasons.append("Non-stop")
    if offer.baggage_kg >= 20:
        reasons.append("Good baggage allowance")
    if offer.refundable:
        reasons.append("Refundable fare")

    return score, reasons


def rank_offers(offers: list[FlightOffer], top_k: int = 5) -> list[RankedOffer]:
    if not offers:
        return []

    min_price = min(o.total_price_inr for o in offers)
    min_duration = min(o.duration_minutes for o in offers)

    ranked: list[RankedOffer] = []
    for offer in offers:
        score, reasons = _score_offer(offer, min_price=min_price, min_duration=min_duration)
        ranked.append(RankedOffer(offer=offer, score=round(score, 4), reasons=reasons))

    ranked.sort(key=lambda r: r.score, reverse=True)
    return ranked[:top_k]
