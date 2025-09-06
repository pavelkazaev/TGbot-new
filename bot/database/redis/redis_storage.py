from redis.asyncio import Redis
from typing import Optional, Any
import json

REDIS_URL = "redis://localhost:6379"
REDIS_CONFIG = {
    "decode_responses": True,
    "socket_connect_timeout": 5,
    "health_check_interval": 10
}


async def get_redis_connection() -> Redis:
    """Возвращает проверенное подключение к Redis"""
    redis = Redis.from_url(REDIS_URL, **REDIS_CONFIG)

    if not await redis.ping():
        raise ConnectionError("Redis connection failed")
    return redis


def _serialize(value: Any) -> str:
    """Сериализует значение в строку"""
    if isinstance(value, (str, int, float, bool, type(None))):
        return json.dumps(value)
    # Обрабатываем списки и другие структуры данных
    return json.dumps(value, ensure_ascii=False, default=str)


def _deserialize(value: Optional[str]) -> Any:
    """Пытается десериализовать строку обратно в оригинальный тип"""
    if value is None:
        return None
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        # Если не удалось десериализовать, возвращаем как есть
        # Это может быть обычная строка (например, URL изображения)
        return value


async def set_user_data(
    key: str,
    field: str,
    value: Any,
    ex: Optional[int] = None,  # None ⇒ не задаём TTL
) -> bool:
    """
    Сохраняет данные пользователя в хэш.
    :param ex: время жизни в секундах; None или 0 — сохранить навсегда
    """
    try:
        serialized_value = _serialize(value)
        
        async with await get_redis_connection() as redis:
            pipe = redis.pipeline()
            pipe.hset(key, field, serialized_value)
            if ex:                       # только если задано и >0
                pipe.expire(key, ex)
            await pipe.execute()
        return True
    except Exception as e:
        print(f"Ошибка сохранения в Redis: {e}")
        return False


async def get_user_data(key: str, field: str) -> Optional[Any]:
    """
    Получает данные пользователя из хэша и десериализует в исходный вид
    :param key: Идентификатор пользователя
    :param field: Название поля для получения
    :return: Данные в исходном типе (если сериализованы)
    """
    try:
        async with await get_redis_connection() as redis:
            raw_value = await redis.hget(key, field)
            return _deserialize(raw_value)
    except Exception as e:
        print(f"Ошибка получения данных из Redis: {e}")
        return None
    

async def delete_user_field(key: str, field: str) -> bool:
    """
    Удаляет поле из хэша пользователя в Redis.
    :param key: Ключ пользователя (например, 'user:123')
    :param field: Поле, которое нужно удалить (например, 'email')
    :return: True, если поле было удалено, иначе False
    """
    async with await get_redis_connection() as redis:
        result = await redis.hdel(key, field)
        return result == 1
