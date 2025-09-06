import aiohttp
import json
import uuid
import logging
import os
from datetime import datetime, timedelta

from config import LAVATOP_API_KEY, LAVATOP_API_URL, LAVATOP_OFFER_IDS
from bot.utils.files import log_error_to_db

logger = logging.getLogger(__name__)

# In-memory storage for payment metadata
_payment_metadata = {}

# File storage for payment metadata
METADATA_FILE = "temp/payment_metadata.json"

def ensure_temp_dir():
    """Создает директорию temp если её нет"""
    os.makedirs("temp", exist_ok=True)

def load_metadata_from_file():
    """Загружает метаданные из файла"""
    try:
        if os.path.exists(METADATA_FILE):
            with open(METADATA_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                # Очищаем старые записи (старше 24 часов)
                current_time = datetime.now()
                cleaned_data = {}
                for contract_id, item in data.items():
                    if isinstance(item, dict) and 'timestamp' in item:
                        stored_time = datetime.fromisoformat(item['timestamp'])
                        if current_time - stored_time < timedelta(hours=24):
                            cleaned_data[contract_id] = item['metadata']
                    else:
                        # Старый формат без timestamp
                        cleaned_data[contract_id] = item
                return cleaned_data
    except Exception as e:
        logger.error(f"Error loading metadata from file: {e}")
    return {}

def save_metadata_to_file():
    """Сохраняет метаданные в файл"""
    try:
        ensure_temp_dir()
        data = {}
        current_time = datetime.now().isoformat()
        for contract_id, metadata in _payment_metadata.items():
            data[contract_id] = {
                'metadata': metadata,
                'timestamp': current_time
            }
        with open(METADATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Error saving metadata to file: {e}")

# Загружаем метаданные при импорте модуля
_payment_metadata = load_metadata_from_file()

def store_payment_metadata(contract_id: str, metadata: dict):
    """Store payment metadata for later retrieval"""
    _payment_metadata[contract_id] = metadata
    save_metadata_to_file()

def get_payment_metadata(contract_id: str) -> dict:
    """Retrieve payment metadata by contract ID"""
    return _payment_metadata.get(contract_id, {})

def clear_payment_metadata(contract_id: str):
    """Clear payment metadata after processing"""
    if contract_id in _payment_metadata:
        del _payment_metadata[contract_id]
        save_metadata_to_file()

async def create_lavatop_payment(amount, metadata: dict, email: str = "no-reply@google.com"):
    """
    Создает платеж через Lavatop API с использованием USD и STRIPE для лучшего внешнего вида
    """
    url = f"{LAVATOP_API_URL}/api/v2/invoice"
    
    headers = {
        "accept": "application/json",
        "X-Api-Key": LAVATOP_API_KEY,
        "Content-Type": "application/json"
    }
    
    # Получаем тип платежа из метаданных
    type_purchase = metadata.get("type_purchase", "ACCESS_MANUALS")
    
    # Получаем соответствующий offer_id
    offer_id = LAVATOP_OFFER_IDS.get(type_purchase, "97531165-51e2-4bcf-bb98-a01a352cb63a")
    
    # Проверяем, что offer_id является валидным UUID
    if not offer_id or offer_id.startswith("your-uuid"):
        logger.warning(f"Invalid offer_id for type_purchase {type_purchase}, using default")
        offer_id = "97531165-51e2-4bcf-bb98-a01a352cb63a"  # Используем дефолтный UUID
    
    # Для нового пакета 30 фото используем существующий offer_id если новый не работает
    if type_purchase == "BUY_GENERAIONS_30":
        logger.info(f"Using offer_id for BUY_GENERAIONS_30: {offer_id}")
        # Если новый offer_id не работает, можно временно использовать существующий
        # offer_id = "982aae03-43eb-4136-8958-ddf5d1ef5a58"  # Используем offer_id для 10 фото
    
    # Создаем более подробное описание с метаданными
    userid = metadata.get("userid", "Unknown")
    description = f"ClickPick AI - {type_purchase} - User: {userid}"
    
    # Всегда используем USD и STRIPE для лучшего внешнего вида
    currency = "USD"
    payment_method = "STRIPE"
    
    # Валидация данных перед отправкой
    if not LAVATOP_API_KEY or LAVATOP_API_KEY == "your-api-key":
        error_msg = "LAVATOP_API_KEY не настроен или имеет значение по умолчанию"
        logger.error(error_msg)
        await log_error_to_db(metadata.get("userid", 0), error_msg, "lavatop.py/create_lavatop_payment")
        raise Exception(error_msg)
    
    # Проверяем формат API ключа
    if len(LAVATOP_API_KEY) < 20:
        error_msg = f"API ключ слишком короткий: {len(LAVATOP_API_KEY)} символов"
        logger.error(error_msg)
        await log_error_to_db(metadata.get("userid", 0), error_msg, "lavatop.py/create_lavatop_payment")
        raise Exception(error_msg)
    
    if not offer_id or len(offer_id) != 36:  # UUID должен быть 36 символов
        error_msg = f"Некорректный offer_id: {offer_id}"
        logger.error(error_msg)
        await log_error_to_db(metadata.get("userid", 0), error_msg, "lavatop.py/create_lavatop_payment")
        raise Exception(error_msg)
    
    # Проверяем, что offer_id не содержит недопустимых символов
    if not all(c in '0123456789abcdef-' for c in offer_id.lower()):
        error_msg = f"Offer_id содержит недопустимые символы: {offer_id}"
        logger.error(error_msg)
        await log_error_to_db(metadata.get("userid", 0), error_msg, "lavatop.py/create_lavatop_payment")
        raise Exception(error_msg)
    
    data = {
        "email": "clickpickpayai@gmail.com",
        "offerId": offer_id,
        "currency": currency,
        "paymentMethod": payment_method,
        "description": description
    }
    
    # Добавляем только основные метаданные в отдельные поля
    if "userid" in metadata:
        data["userid"] = str(metadata["userid"])
    if "type_purchase" in metadata:
        data["type_purchase"] = metadata["type_purchase"]
    if "count_generation" in metadata:
        data["count_generation"] = metadata["count_generation"]
    if "price" in metadata:
        data["price"] = metadata["price"]

    logger.info(f"Lavatop payment: {type_purchase} for user {userid}")

    try:
        timeout = aiohttp.ClientTimeout(total=30)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(url, headers=headers, data=json.dumps(data)) as response:
                response_text = await response.text()
                
                try:
                    response_data = json.loads(response_text)
                except json.JSONDecodeError as e:
                    logger.error(f"Lavatop JSON error: {e}")
                    raise Exception(f"Invalid JSON response from Lavatop: {response_text}")
                
                if response.status not in [200, 201]:
                    error_msg = f"Lavatop error: {response.status} - {response_data}"
                    logger.error(error_msg)
                    
                    # Специальная обработка для ошибки 500
                    if response.status == 500:
                        error_msg = "Lavatop сервер временно недоступен. Попробуйте позже."
                        logger.error(f"Lavatop server error 500: {response_data}")
                        await log_error_to_db(metadata.get("userid", 0), error_msg, "lavatop.py/create_lavatop_payment")
                        raise Exception(error_msg)
                    
                    # Попробуем самый простой запрос с дефолтным offer_id
                    simple_data = {
                        "email": "clickpickpayai@gmail.com",
                        "offerId": "97531165-51e2-4bcf-bb98-a01a352cb63a",
                        "currency": "USD",
                        "paymentMethod": "STRIPE",
                        "description": "Test payment"
                    }
                    
                    async with session.post(url, headers=headers, data=json.dumps(simple_data)) as retry_response:
                        retry_text = await retry_response.text()
                        
                        if retry_response.status in [200, 201]:
                            try:
                                retry_data = json.loads(retry_text)
                                return retry_data
                            except json.JSONDecodeError:
                                pass
                    
                    await log_error_to_db(metadata.get("userid", 0), error_msg, "lavatop.py/create_lavatop_payment")
                    raise Exception(error_msg)
                
                # Store metadata for this payment
                contract_id = response_data.get("id")
                if contract_id:
                    store_payment_metadata(contract_id, metadata)
                
                logger.info(f"Lavatop payment created: {contract_id}")
                return response_data
    except aiohttp.ClientError as e:
        error_msg = f"Lavatop network error: {e}"
        logger.error(error_msg)
        await log_error_to_db(metadata.get("userid", 0), error_msg, "lavatop.py/create_lavatop_payment")
        raise Exception(error_msg)
    except Exception as e:
        logger.error(f"Lavatop error: {e}")
        await log_error_to_db(metadata.get("userid", 0), f"Ошибка создания платежа через Lavatop: {e}", "lavatop.py/create_lavatop_payment")
        raise e 