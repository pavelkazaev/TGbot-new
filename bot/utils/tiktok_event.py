import aiohttp
import uuid
import time
import hashlib
import json
from datetime import datetime, timezone

async def send_tiktok_initiate_checkout(
        ttclid: str,
        amount: float,
        telegram_user_id: int | None = None,
        currency: str = "RUB",
        test_code: str | None = None,
):
    url = "https://business-api.tiktok.com/open_api/v1.3/event/track/"
    headers = {
        "Access-Token": "cb3773937bdf7fdfdfeb2f0ce00aa736224fd6e2",
        "Content-Type": "application/json",
    }

    # fallback external_id → хэшируем любой стабильный ID
    if telegram_user_id:
        external_id = hashlib.sha256(str(telegram_user_id).encode()).hexdigest()
    else:
        external_id = hashlib.sha256(ttclid.encode()).hexdigest()

    payload = {
        "pixel_code": "D100V7RC77UBFUIICHSG",                 # тот же ID, что и в Events Manager
        "event_source": "web",
        "event_source_id": "D100V7RC77UBFUIICHSG",            # обязателен для dedup
        "data": [{
            "event": "InitiateCheckout",
            "event_id": str(uuid.uuid4()),
            "event_time": int(time.time() * 1000),   # мс Unix
            "context": {
                "ad": {"callback": ttclid},
                "page": {"url": "https://clickpick.pro/"}
            },
            "user": {
                "external_id": hashlib.sha256(str(telegram_user_id).encode()).hexdigest(),
                "locale": "en_US",
                "ttclid": ttclid           # если есть
            },
            "properties": {
                "currency": currency,      # ISO‑4217
                "value": amount,           # float / int
                "content_type": "product",
                "contents": [{
                    "content_id": "121",
                    "content_name": "access",
                    "content_type": "product",
                    "quantity": 1
                }]
            }
        }]
    }
    if test_code:
        payload["test_event_code"] = test_code

    async with aiohttp.ClientSession() as s:
        async with s.post(url, headers=headers, json=payload) as r:
            body = await r.json()
            print(r.status, json.dumps(body, indent=2, ensure_ascii=False))
            return r.status, body


