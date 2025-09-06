import aiohttp
import logging


async def fake_payment_data(metadata: dict):
    fake_payment_data = {
        "type": "notification",
        "event": "payment.succeeded",
        "object": {
            "id": "TEST BOT",
            "status": "succeeded",
            "paid": True,
            "amount": {
            "value": "2500.00",
            "currency": "RUB"
            },
            "authorization_details": {
            "rrn": "018162691437",
            "auth_code": "690243"
            },
            "captured_at": "2025-05-01T10:15:30.000Z",
            "created_at": "2025-05-01T10:14:55.000Z",
            "description": "Order #12345",
            "metadata": metadata,
            "payment_method": {
            "type": "bank_card",
            "id": "2669b9a3-000f-5000-9000-1bc95c3ceaac",
            "saved": True,
            "card": {
                "first6": "411111",
                "last4": "1111",
                "expiry_month": "12",
                "expiry_year": "2027",
                "card_type": "Visa",
                "issuer_country": "RU"
            },
            "title": "Bank card *1111"
            },
            "recipient": {
            "account_id": "700318",
            "gateway_id": "1712302"
            },
            "refundable": True,
            "refunded_amount": {
            "value": "0.00",
            "currency": "RUB"
            },
            "test": False
        }
    }

    WEBHOOK_URL = "https://clickpick.pro/api/yookassa/webhook"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(WEBHOOK_URL, json=fake_payment_data) as resp:
                resp.raise_for_status()
                return await resp.json()
    except Exception as e:
        logging.exception("Ошибка при отправке webhook-а Yookassa")
        raise