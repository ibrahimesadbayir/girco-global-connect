"""Canlı API istemcisi. Sahibi: İbrahim. SAATTE 1 REQUEST — sadece bilinçli çağır.

TODO (İbrahim): Bearer auth, Idempotency-Key, 429/Retry-After, ETag/If-Match, hata şekli
{error: {code, message, details, request_id, retryable}}.
"""
import os

LIVE_URL = "https://hackathon.girisimciler.co/api/v1"
BASE_URL = os.getenv("SANDBOX_BASE_URL") or LIVE_URL
