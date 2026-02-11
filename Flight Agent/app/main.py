from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.models import (
    BookingConfirmRequest,
    BookingConfirmResponse,
    BookingPrepareRequest,
    BookingPrepareResponse,
    ParseItineraryRequest,
    ParseItineraryResponse,
    RazorpayVerifyRequest,
    RazorpayVerifyResponse,
    SearchRequest,
    SearchResponse,
)
from app.providers.makemytrip_provider import MakeMyTripProvider
from app.providers.mock_provider import MockFlightProvider
from app.services import FlightAgentService

app = FastAPI(title="Flight Booking Agent API", version="0.2.0")
service = FlightAgentService(providers=[MakeMyTripProvider(), MockFlightProvider()])

ui_dir = Path(__file__).resolve().parent / "ui"
app.mount("/ui", StaticFiles(directory=ui_dir), name="ui")


@app.get("/")
def root() -> FileResponse:
    return FileResponse(ui_dir / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/itineraries/parse", response_model=ParseItineraryResponse)
def parse_itinerary(request: ParseItineraryRequest) -> ParseItineraryResponse:
    try:
        legs = service.parse(request.text, year=request.year)
        return ParseItineraryResponse(legs=legs)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/flights/search", response_model=SearchResponse)
def search_flights(request: SearchRequest) -> SearchResponse:
    try:
        return service.search(request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/bookings/prepare", response_model=BookingPrepareResponse)
def prepare_booking(request: BookingPrepareRequest) -> BookingPrepareResponse:
    try:
        return service.prepare_booking(request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/payments/razorpay/verify", response_model=RazorpayVerifyResponse)
def verify_razorpay(request: RazorpayVerifyRequest) -> RazorpayVerifyResponse:
    try:
        payment_token = service.verify_razorpay(
            intent_id=request.intent_id,
            order_id=request.razorpay_order_id,
            payment_id=request.razorpay_payment_id,
            signature=request.razorpay_signature,
        )
        return RazorpayVerifyResponse(payment_token=payment_token, verified=True)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/bookings/confirm", response_model=BookingConfirmResponse)
def confirm_booking(request: BookingConfirmRequest) -> BookingConfirmResponse:
    try:
        return service.confirm_booking(intent_id=request.intent_id, payment_token=request.payment_token)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
