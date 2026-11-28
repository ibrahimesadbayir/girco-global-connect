"""Sandbox arayüzü — mock ve gerçek API aynı arayüzü uygular.

Sahibi: İbrahim. Endpoint'ler: /simulations /quotes /messages /orders/confirm /leads /events /policies
API dokümanı gelince live.py bu sınıfı uygular; agent hangi sandbox'la konuştuğunu bilmez.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from contracts.models import Channel, Persona


class Sandbox(ABC):
    @abstractmethod
    def start_simulation(self) -> str: ...                     # POST /simulations → simulation_id

    @abstractmethod
    def leads(self) -> list[Persona]: ...                      # GET /leads

    @abstractmethod
    def policies(self) -> dict: ...                            # GET /policies

    @abstractmethod
    def send_message(self, persona_id: str, channel: Channel, text: str) -> str | None: ...  # POST /messages → cevap

    @abstractmethod
    def quote(self, persona_id: str, ticket_type: str) -> dict: ...   # POST /quotes → {quote_id, price, ...}

    @abstractmethod
    def confirm_order(self, persona_id: str, quote_id: str, idempotency_key: str) -> dict: ...  # POST /orders/confirm

    @abstractmethod
    def events(self) -> list[dict]: ...                        # GET /events
