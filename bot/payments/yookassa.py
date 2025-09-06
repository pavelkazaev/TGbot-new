import aiohttp
import uuid
import json

from config import SECRET_KEY, SHOP_ID


# Функция для привязки карты
async def create_payment(amount, metadata: dict):
    url = "https://api.yookassa.ru/v3/payments"
    headers = {
        "Content-Type": "application/json",
        "Idempotence-Key": str(uuid.uuid4()),
    }
    data = {
        "amount": {
            "value": amount,
            "currency": "RUB",
        },
        "confirmation": {
            "type": "redirect",
            "return_url": "https://t.me/clickpick_ai_bot"
        },
        "save_payment_method": False,
        "capture": True,     # Буду ли деньги списаны
        "description": "КликПик ИИ",
        "metadata": metadata,
      #  "payment_method_data": {
     #       "type": "bank_card",
    #        "card": {
   #             "card_type": "debit"  # Можно указать: "debit", "credit", "debit_or_credit"
          #  }
  #      },
        "receipt": {
            "customer": {
                "email": "clickpickpayai@gmail.com"  # Замените на реальный email клиента
            },
            "items": [
                {
                    "description": "КликПик ИИ",  # Четкое описание услуги
                    "quantity": "1.000",  # Всегда 1.000 для подписок
                    "amount": {
                        "value": amount,  # Сумма должна совпадать с основным amount.value
                        "currency": "RUB"
                    },
                    "vat_code": "6",  # Код "6" = без НДС (для УСН/самозанятых)
                    "payment_mode": "full_payment",  
                    "payment_subject": "service"  # Указываем, что это услуга
                }
            ]
        }
    }

    async with aiohttp.ClientSession() as session:
        async with session.post(url, headers=headers, data=json.dumps(data), auth=aiohttp.BasicAuth(SHOP_ID, SECRET_KEY)) as response:
            response_data = await response.json()
            return response_data
        

        
