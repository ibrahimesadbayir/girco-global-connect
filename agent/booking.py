"""Sipariş akışı (Track C — Reliable Booking & Recovery). Sahibi: güvenilirlik rolü.

Müşteri teklifi kabul ettikten sonra: onay kaydı → hold (15 dk) → confirm. Hepsi Idempotency-Key ile.
Burada ASLA müşteriye yeni teklif yapılmaz; sadece kabul edilen quote işlenir.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from sim.world import ApiError


@dataclass
class BookingResult:
    order: dict | None = None
    error_code: str | None = None
    notes: list = field(default_factory=list)   # olay kaydı (system turn olarak yazılır)


def book(world, lead_id: str, quote: dict) -> BookingResult:
    res = BookingResult()
    world.record_approval(lead_id, quote["quote_id"])
    key = f"{lead_id}:{quote['quote_id']}"
    try:
        hold = world.create_hold(lead_id, quote["quote_id"], idempotency_key=f"hold:{key}")
        order = world.confirm_order(lead_id, quote["quote_id"], hold["hold_id"], idempotency_key=f"order:{key}")
        # Ağ hatası simülasyonu: aynı confirm tekrar gönderilir → idempotency sayesinde çift sipariş olmaz
        again = world.confirm_order(lead_id, quote["quote_id"], hold["hold_id"], idempotency_key=f"order:{key}")
        assert again["order_id"] == order["order_id"]
        res.order = order
    except ApiError as e:
        res.error_code = e.code
        res.notes.append(f"order_failed:{e.code}")
    return res
