from __future__ import annotations

from abc import ABC, abstractmethod

from app.models import FlightOffer, ManualAction, TicketedLeg, TripLeg


class FlightProvider(ABC):
    name: str

    @abstractmethod
    def search(self, leg: TripLeg, adults: int, cabin: str) -> list[FlightOffer]:
        raise NotImplementedError

    @abstractmethod
    def book(self, offer_ids: list[str], payment_token: str) -> dict[str, object]:
        """
        Returns a dict with:
        - booking_reference: str
        - ticketed_legs: list[TicketedLeg-like dicts]
        - manual_actions: list[ManualAction-like dicts]
        """
        raise NotImplementedError
