from __future__ import annotations

import uuid
from datetime import datetime, timedelta

from app.config import get_settings
from app.models import (
    BookingConfirmResponse,
    BookingIntent,
    BookingPrepareRequest,
    BookingPrepareResponse,
    FlightOffer,
    LegSearchResult,
    ManualAction,
    SearchRequest,
    SearchResponse,
    TicketedLeg,
)
from app.parser import parse_itinerary_text
from app.payments.razorpay import RazorpayClient
from app.providers.base import FlightProvider
from app.ranking import rank_offers


class BookingStore:
    def __init__(self) -> None:
        self._offers_by_id: dict[str, FlightOffer] = {}
        self._intents: dict[str, dict] = {}

    def save_offers(self, offers: list[FlightOffer]) -> None:
        for offer in offers:
            self._offers_by_id[offer.offer_id] = offer

    def get_offer(self, offer_id: str) -> FlightOffer:
        if offer_id not in self._offers_by_id:
            raise ValueError(f"Unknown offer_id: {offer_id}")
        return self._offers_by_id[offer_id]

    def create_intent(
        self,
        request: BookingPrepareRequest,
        amount: float,
        *,
        payment_provider: str,
        payment_url: str | None,
        payment_order_id: str | None,
        checkout_key: str | None,
    ) -> BookingIntent:
        intent_id = str(uuid.uuid4())
        now = datetime.utcnow()
        intent = BookingIntent(
            intent_id=intent_id,
            created_at=now,
            amount_inr=amount,
            payment_provider=payment_provider,
            payment_url=payment_url,
            payment_order_id=payment_order_id,
            checkout_key=checkout_key,
            expires_at=now + timedelta(minutes=20),
        )
        self._intents[intent_id] = {
            "intent": intent,
            "request": request,
        }
        return intent

    def get_intent(self, intent_id: str) -> dict:
        if intent_id not in self._intents:
            raise ValueError(f"Unknown intent_id: {intent_id}")
        return self._intents[intent_id]


class FlightAgentService:
    def __init__(self, providers: list[FlightProvider]) -> None:
        self.providers = providers
        self.store = BookingStore()
        settings = get_settings()
        self.razorpay = RazorpayClient(
            key_id=settings.razorpay_key_id,
            key_secret=settings.razorpay_key_secret,
        )

    def parse(self, text: str, year: int | None) -> list:
        return parse_itinerary_text(text, year=year)

    def search(self, request: SearchRequest) -> SearchResponse:
        legs = parse_itinerary_text(request.itinerary_text, year=request.year)

        leg_results: list[LegSearchResult] = []
        for leg_index, leg in enumerate(legs):
            all_offers: list[FlightOffer] = []
            for provider in self.providers:
                offers = provider.search(leg=leg, adults=request.adults, cabin=request.cabin.value)
                for offer in offers:
                    offer.leg_index = leg_index
                all_offers.extend(offers)

            self.store.save_offers(all_offers)
            ranked = rank_offers(all_offers, top_k=5)
            leg_results.append(LegSearchResult(leg=leg, best_options=ranked))

        return SearchResponse(legs=legs, results=leg_results)

    def prepare_booking(self, request: BookingPrepareRequest) -> BookingPrepareResponse:
        total = 0.0
        for selected in request.selected_offers:
            offer = self.store.get_offer(selected.offer_id)
            if offer.provider != selected.provider:
                raise ValueError(
                    f"Provider mismatch for offer {selected.offer_id}: {offer.provider} != {selected.provider}"
                )
            total += offer.total_price_inr

        amount = round(total, 2)
        payment_provider = "test"
        payment_url = f"https://payments.example.com/checkout?amount={amount}"
        payment_order_id = None
        checkout_key = None

        if self.razorpay.configured:
            receipt = f"flight-agent-{uuid.uuid4().hex[:10]}"
            order = self.razorpay.create_order(amount_inr=amount, receipt=receipt)
            payment_provider = "razorpay"
            payment_order_id = order["id"]
            checkout_key = self.razorpay.key_id
            payment_url = None

        intent = self.store.create_intent(
            request=request,
            amount=amount,
            payment_provider=payment_provider,
            payment_url=payment_url,
            payment_order_id=payment_order_id,
            checkout_key=checkout_key,
        )
        return BookingPrepareResponse(booking_intent=intent)

    def verify_razorpay(self, *, intent_id: str, order_id: str, payment_id: str, signature: str) -> str:
        stored = self.store.get_intent(intent_id)
        intent: BookingIntent = stored["intent"]

        if intent.payment_provider != "razorpay":
            raise ValueError("This booking intent is not using Razorpay")
        if intent.payment_order_id != order_id:
            raise ValueError("Razorpay order_id does not match booking intent")

        is_valid = self.razorpay.verify_payment_signature(
            order_id=order_id,
            payment_id=payment_id,
            signature=signature,
        )
        if not is_valid:
            raise ValueError("Razorpay signature verification failed")

        return f"razorpay:{payment_id}"

    def confirm_booking(self, intent_id: str, payment_token: str) -> BookingConfirmResponse:
        stored = self.store.get_intent(intent_id)
        request: BookingPrepareRequest = stored["request"]

        provider_offers: dict[str, list[str]] = {}
        for selected in request.selected_offers:
            provider_offers.setdefault(selected.provider, []).append(selected.offer_id)

        ticketed_legs: list[TicketedLeg] = []
        manual_actions: list[ManualAction] = []
        booking_ref = None

        for provider in self.providers:
            offers = provider_offers.get(provider.name, [])
            if not offers:
                continue

            result = provider.book(offers, payment_token)
            if booking_ref is None:
                booking_ref = str(result.get("booking_reference", "")) or None

            for t in result.get("ticketed_legs", []):
                ticketed_legs.append(TicketedLeg(**t))
            for action in result.get("manual_actions", []):
                manual_actions.append(ManualAction(**action))

        if not ticketed_legs and not manual_actions:
            raise ValueError("No offers were booked. Check provider names in selected_offers.")

        status = "ticketed" if ticketed_legs and not manual_actions else "action_required"

        return BookingConfirmResponse(
            booking_reference=booking_ref or str(uuid.uuid4())[:8].upper(),
            status=status,
            ticketed_legs=sorted(ticketed_legs, key=lambda x: x.leg_index),
            manual_actions=sorted(manual_actions, key=lambda x: x.leg_index),
        )
