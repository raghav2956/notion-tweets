from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


class CabinClass(str, Enum):
    economy = "economy"
    premium_economy = "premium_economy"
    business = "business"
    first = "first"


class TripLeg(BaseModel):
    origin_city: str
    destination_city: str
    origin_iata: str = Field(min_length=3, max_length=3)
    destination_iata: str = Field(min_length=3, max_length=3)
    departure_date: date

    @field_validator("origin_iata", "destination_iata")
    @classmethod
    def normalize_iata(cls, value: str) -> str:
        return value.upper()


class ParseItineraryRequest(BaseModel):
    text: str = Field(min_length=8)
    year: Optional[int] = None


class ParseItineraryResponse(BaseModel):
    legs: list[TripLeg]


class SearchRequest(BaseModel):
    itinerary_text: str = Field(min_length=8)
    year: Optional[int] = None
    adults: int = Field(default=1, ge=1, le=9)
    cabin: CabinClass = CabinClass.economy


class FlightOffer(BaseModel):
    offer_id: str
    provider: str
    leg_index: int
    airline: str
    flight_number: str
    depart_at: datetime
    arrive_at: datetime
    duration_minutes: int
    stops: int
    total_price_inr: float
    baggage_kg: int
    refundable: bool
    deeplink: Optional[str] = None


class RankedOffer(BaseModel):
    offer: FlightOffer
    score: float
    reasons: list[str]


class LegSearchResult(BaseModel):
    leg: TripLeg
    best_options: list[RankedOffer]


class SearchResponse(BaseModel):
    legs: list[TripLeg]
    results: list[LegSearchResult]


class Traveler(BaseModel):
    first_name: str
    last_name: str
    email: EmailStr
    phone: str


class SelectedOffer(BaseModel):
    leg_index: int
    offer_id: str
    provider: str


class BookingPrepareRequest(BaseModel):
    traveler: Traveler
    selected_offers: list[SelectedOffer] = Field(min_length=1)


class BookingIntent(BaseModel):
    intent_id: str
    created_at: datetime
    amount_inr: float
    currency: str = "INR"
    payment_provider: str
    payment_url: Optional[str] = None
    payment_order_id: Optional[str] = None
    checkout_key: Optional[str] = None
    expires_at: datetime


class BookingPrepareResponse(BaseModel):
    booking_intent: BookingIntent


class BookingConfirmRequest(BaseModel):
    intent_id: str
    payment_token: str = Field(min_length=8)


class TicketedLeg(BaseModel):
    leg_index: int
    pnr: str
    ticket_number: str


class ManualAction(BaseModel):
    leg_index: int
    provider: str
    message: str
    deeplink: Optional[str] = None


class BookingConfirmResponse(BaseModel):
    booking_reference: str
    status: str
    ticketed_legs: list[TicketedLeg]
    manual_actions: list[ManualAction] = Field(default_factory=list)


class RazorpayVerifyRequest(BaseModel):
    intent_id: str
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


class RazorpayVerifyResponse(BaseModel):
    payment_token: str
    verified: bool
