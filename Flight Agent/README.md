# Flight Agent (UI + API)

This app supports:
- Natural-language itinerary input
- Multi-provider search and ranking
- MakeMyTrip deeplink integration for search/checkout handoff
- Razorpay payment order + signature verification
- Booking confirmation with `ticketed` vs `action_required` status

## What "MakeMyTrip integration" means here

A standard public third-party API for end-to-end auto-ticketing on MakeMyTrip is not available.
So this implementation integrates MakeMyTrip at the search + deeplink layer and returns manual checkout actions when a selected leg is from MMT.

## Run locally

```bash
cd "Flight Agent"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open:
- UI: `http://127.0.0.1:8000/`
- Swagger: `http://127.0.0.1:8000/docs`

## Environment

Copy `.env.example` and set:
- `RAZORPAY_KEY_ID`
- `RAZORPAY_KEY_SECRET`

Without Razorpay keys, the app falls back to test payment mode.

## API flow

1. `POST /flights/search`
- Input itinerary text, adults, cabin, year.
- Returns top options per leg from providers (`makemytrip`, `mock-air`).

2. `POST /bookings/prepare`
- Send traveler + selected offer IDs.
- Returns `booking_intent` with payment info.
- If Razorpay is configured, includes `payment_order_id` and `checkout_key`.

3. `POST /payments/razorpay/verify`
- Verifies Razorpay signature.
- Returns `payment_token`.

4. `POST /bookings/confirm`
- Finalizes booking by provider.
- `status=ticketed` for auto-ticket providers.
- `status=action_required` when manual steps remain (e.g., MMT deeplink checkout).

## File map

- `app/main.py`: API routes + static UI serving
- `app/services.py`: Orchestration logic
- `app/providers/makemytrip_provider.py`: MMT search/deeplink provider
- `app/payments/razorpay.py`: Razorpay order + signature utilities
- `app/ui/index.html`: UI page
- `app/ui/app.js`: UI workflow

## Security

Do not collect raw card numbers/CVV in your own backend. Keep payment inside Razorpay Checkout and only handle payment IDs/signatures server-side.
