const statusText = document.getElementById("statusText");
const offersSection = document.getElementById("offersSection");
const travelerSection = document.getElementById("travelerSection");
const resultSection = document.getElementById("resultSection");
const offersContainer = document.getElementById("offersContainer");
const resultOutput = document.getElementById("resultOutput");

let latestSearch = null;
let bookingIntent = null;

function setStatus(message) {
  statusText.textContent = message;
}

function inr(amount) {
  return `INR ${Number(amount).toLocaleString("en-IN")}`;
}

function selectedOffersFromUI() {
  if (!latestSearch) {
    throw new Error("No search results available");
  }

  const selected = [];
  latestSearch.results.forEach((_, legIndex) => {
    const checked = document.querySelector(`input[name='leg-${legIndex}']:checked`);
    if (!checked) {
      throw new Error(`Select one option for leg ${legIndex + 1}`);
    }
    selected.push({
      leg_index: legIndex,
      offer_id: checked.dataset.offerId,
      provider: checked.dataset.provider,
    });
  });
  return selected;
}

function renderOffers(searchResponse) {
  offersContainer.innerHTML = "";

  searchResponse.results.forEach((legResult, legIndex) => {
    const legDiv = document.createElement("div");
    legDiv.className = "leg";

    const title = document.createElement("h3");
    title.textContent = `Leg ${legIndex + 1}: ${legResult.leg.origin_iata} -> ${legResult.leg.destination_iata} (${legResult.leg.departure_date})`;
    legDiv.appendChild(title);

    legResult.best_options.forEach((rankedOffer, offerIndex) => {
      const offer = rankedOffer.offer;

      const row = document.createElement("label");
      row.className = "offer";

      const radio = document.createElement("input");
      radio.type = "radio";
      radio.name = `leg-${legIndex}`;
      radio.dataset.offerId = offer.offer_id;
      radio.dataset.provider = offer.provider;
      if (offerIndex === 0) {
        radio.checked = true;
      }

      const meta = document.createElement("div");
      meta.className = "meta";
      meta.innerHTML = `
        <div><strong>${offer.airline} ${offer.flight_number}</strong> (${offer.provider})</div>
        <div>${new Date(offer.depart_at).toLocaleString()} -> ${new Date(offer.arrive_at).toLocaleString()}</div>
        <div>Stops: ${offer.stops} | Baggage: ${offer.baggage_kg}kg | Refundable: ${offer.refundable ? "Yes" : "No"}</div>
        <div>Reasons: ${rankedOffer.reasons.join(", ") || "-"}</div>
        <div><a href="${offer.deeplink || "#"}" target="_blank">Open Source Link</a></div>
      `;

      const price = document.createElement("div");
      price.className = "price";
      price.textContent = inr(offer.total_price_inr);

      row.appendChild(radio);
      row.appendChild(meta);
      row.appendChild(price);
      legDiv.appendChild(row);
    });

    offersContainer.appendChild(legDiv);
  });

  offersSection.classList.remove("hidden");
  travelerSection.classList.remove("hidden");
}

async function apiPost(path, body) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

  if (!res.ok) {
    const detail = await res.text();
    throw new Error(detail || `Request failed: ${res.status}`);
  }

  return res.json();
}

async function onSearch() {
  setStatus("Searching flights...");

  const itineraryText = document.getElementById("itinerary").value.trim();
  const year = Number(document.getElementById("year").value);
  const adults = Number(document.getElementById("adults").value);
  const cabin = document.getElementById("cabin").value;

  const data = await apiPost("/flights/search", {
    itinerary_text: itineraryText,
    year,
    adults,
    cabin,
  });

  latestSearch = data;
  renderOffers(data);
  setStatus("Search complete. Select one option per leg.");
}

async function onPayAndBook() {
  if (!latestSearch) {
    throw new Error("Search first.");
  }

  const traveler = {
    first_name: document.getElementById("firstName").value.trim(),
    last_name: document.getElementById("lastName").value.trim(),
    email: document.getElementById("email").value.trim(),
    phone: document.getElementById("phone").value.trim(),
  };

  if (!traveler.first_name || !traveler.last_name || !traveler.email || !traveler.phone) {
    throw new Error("Fill all traveler fields.");
  }

  const selected_offers = selectedOffersFromUI();

  setStatus("Preparing booking intent...");
  const prepare = await apiPost("/bookings/prepare", {
    traveler,
    selected_offers,
  });

  bookingIntent = prepare.booking_intent;

  if (bookingIntent.payment_provider === "razorpay") {
    setStatus("Opening Razorpay checkout...");
    openRazorpayCheckout(bookingIntent);
    return;
  }

  setStatus("Confirming booking (test payment flow)...");
  const confirm = await apiPost("/bookings/confirm", {
    intent_id: bookingIntent.intent_id,
    payment_token: "test-payment-token",
  });

  showResult(confirm);
}

function openRazorpayCheckout(intent) {
  const options = {
    key: intent.checkout_key,
    amount: Math.round(Number(intent.amount_inr) * 100),
    currency: intent.currency,
    order_id: intent.payment_order_id,
    name: "Flight Agent",
    description: "Flight itinerary payment",
    handler: async function (response) {
      try {
        setStatus("Verifying Razorpay payment...");
        const verified = await apiPost("/payments/razorpay/verify", {
          intent_id: intent.intent_id,
          razorpay_order_id: response.razorpay_order_id,
          razorpay_payment_id: response.razorpay_payment_id,
          razorpay_signature: response.razorpay_signature,
        });

        setStatus("Payment verified. Confirming booking...");
        const confirm = await apiPost("/bookings/confirm", {
          intent_id: intent.intent_id,
          payment_token: verified.payment_token,
        });
        showResult(confirm);
      } catch (err) {
        setStatus(`Payment/booking failed: ${err.message}`);
      }
    },
    theme: { color: "#15616d" },
  };

  const razorpay = new window.Razorpay(options);
  razorpay.on("payment.failed", function (res) {
    setStatus(`Payment failed: ${res.error.description}`);
  });
  razorpay.open();
}

function showResult(confirmResponse) {
  resultSection.classList.remove("hidden");
  resultOutput.textContent = JSON.stringify(confirmResponse, null, 2);

  if (confirmResponse.status === "action_required") {
    setStatus("Booking created with manual steps required for some legs (e.g., MakeMyTrip checkout links).");
  } else {
    setStatus("Booking ticketed successfully.");
  }
}

document.getElementById("searchBtn").addEventListener("click", async () => {
  try {
    await onSearch();
  } catch (err) {
    setStatus(`Search failed: ${err.message}`);
  }
});

document.getElementById("payBtn").addEventListener("click", async () => {
  try {
    await onPayAndBook();
  } catch (err) {
    setStatus(`Booking failed: ${err.message}`);
  }
});
