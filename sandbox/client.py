"""HTTP istemcisi — mock ve canlı API için AYNI kod. Sahibi: İbrahim.

Hedef .env'deki SANDBOX_BASE_URL ile seçilir:
  mock  → http://localhost:8001/api/v1   (varsayılan, sınırsız)
  canlı → https://hackathon.girisimciler.co/api/v1   (saatte 1 request!)

TODO (İbrahim): Bearer auth, Idempotency-Key, 429/Retry-After, ETag/If-Match, hata şekli
{error: {code, message, details, request_id, retryable}}.
"""
import os

MOCK_URL = "http://localhost:8001/api/v1"
LIVE_URL = "https://hackathon.girisimciler.co/api/v1"
BASE_URL = os.getenv("SANDBOX_BASE_URL") or MOCK_URL
