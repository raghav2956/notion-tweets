from __future__ import annotations

import base64
import hashlib
import hmac
import json
from urllib import request


class RazorpayClient:
    def __init__(self, key_id: str, key_secret: str) -> None:
        self.key_id = key_id
        self.key_secret = key_secret

    @property
    def configured(self) -> bool:
        return bool(self.key_id and self.key_secret)

    def create_order(self, *, amount_inr: float, receipt: str) -> dict:
        if not self.configured:
            raise ValueError("Razorpay credentials are not configured")

        payload = {
            "amount": int(round(amount_inr * 100)),
            "currency": "INR",
            "receipt": receipt,
            "payment_capture": 1,
        }

        body = json.dumps(payload).encode("utf-8")
        req = request.Request(
            url="https://api.razorpay.com/v1/orders",
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Basic {self._basic_auth_token()}",
            },
        )

        with request.urlopen(req, timeout=15) as response:
            data = response.read().decode("utf-8")
            return json.loads(data)

    def verify_payment_signature(self, *, order_id: str, payment_id: str, signature: str) -> bool:
        if not self.configured:
            raise ValueError("Razorpay credentials are not configured")

        message = f"{order_id}|{payment_id}".encode("utf-8")
        expected = hmac.new(self.key_secret.encode("utf-8"), message, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature)

    def _basic_auth_token(self) -> str:
        token = f"{self.key_id}:{self.key_secret}".encode("utf-8")
        return base64.b64encode(token).decode("utf-8")
