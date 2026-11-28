"""ORTAK SÖZLEŞME — İbrahim ve Ahmet'in kodu birbirine sadece buradan bağlanır.

Kural: Bu dosyayı değiştirmek = iki kişinin onayı (PR'da ikisi de 👍).
Alan EKLEMEK serbest (opsiyonel + default değerli olmalı), alan SİLMEK/ADINI DEĞİŞTİRMEK yasak.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

Region = Literal["US", "EU", "OTHER"]
Channel = Literal["voice", "whatsapp", "email"]
Outcome = Literal["order", "declined", "opt_out", "no_response", "error"]
RunMode = Literal["mock", "live"]


# ---------- Persona ----------
class Persona(BaseModel):
    id: str
    region: Region
    country: str
    # Sadece mock'ta dolu; gerçek API'de bilinmiyor.
    hidden: dict = Field(default_factory=dict)


# ---------- Konuşma ----------
class Turn(BaseModel):
    role: Literal["agent", "persona", "system"]
    channel: Channel
    text: str
    ts: Optional[datetime] = None


class Conversation(BaseModel):
    persona_id: str
    region: Region
    country: str
    turns: list[Turn] = Field(default_factory=list)
    offer_made: bool = False          # tek teklif kuralı: en fazla 1
    offer_turn: Optional[int] = None  # teklifin yapıldığı tur indeksi
    quote_id: Optional[str] = None
    ticket_type: Optional[str] = None
    price: Optional[float] = None     # sadece /quotes'tan gelen fiyat
    outcome: Outcome = "no_response"
    order_id: Optional[str] = None
    violations: list[str] = Field(default_factory=list)


# ---------- Koşu sonucu (dashboard bunu okur) ----------
class RegionStats(BaseModel):
    leads: int = 0
    offers: int = 0
    orders: int = 0


class RunMetrics(BaseModel):
    leads: int = 0
    conversations: int = 0
    offers: int = 0
    orders: int = 0
    opt_outs: int = 0
    conversion_rate: float = 0.0   # orders / leads
    revenue: float = 0.0
    violations: int = 0
    errors: int = 0
    sandbox_score: Optional[float] = None  # gerçek API puan dönerse


class ScenarioScore(BaseModel):
    scenario_id: str               # örn. "sc_02"
    passed: bool
    detail: str = ""


class RunResult(BaseModel):
    """Her koşu runs/<run_id>.json olarak yazılır."""
    run_id: str                    # örn. "live_07" / "mock_20261128_2210"
    mode: RunMode
    started_at: datetime
    finished_at: Optional[datetime] = None
    genome_id: Optional[str] = None
    agent_version: Optional[str] = None   # önce/sonra karşılaştırması için (örn. "v0.3")
    scenario_scores: list[ScenarioScore] = Field(default_factory=list)
    metrics: RunMetrics = Field(default_factory=RunMetrics)
    by_region: dict[Region, RegionStats] = Field(default_factory=dict)
    by_channel: dict[Channel, RegionStats] = Field(default_factory=dict)
    conversations: list[Conversation] = Field(default_factory=list)
    notes: str = ""


# ---------- Evrim (dashboard grafiği) ----------
class GenerationStat(BaseModel):
    gen: int
    best_fitness: float
    mean_fitness: float
    champion_id: str
    ts: Optional[datetime] = None


class EvolutionHistory(BaseModel):
    """runs/evolution/history.json"""
    experiment: str
    generations: list[GenerationStat] = Field(default_factory=list)
