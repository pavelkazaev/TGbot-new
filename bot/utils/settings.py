from bot.database.redis.redis_storage import get_user_data, set_user_data


async def get_user_aspect_ratio(user_id: int) -> str:
    """Получить разрешение пользователя, по умолчанию 1:1"""
    aspect_ratio = await get_user_data(key=user_id, field="aspect_ratio")
    if not aspect_ratio:
        # Устанавливаем по умолчанию и возвращаем
        await set_user_aspect_ratio(user_id, "1:1")
        return "1:1"
    return aspect_ratio


async def set_user_aspect_ratio(user_id: int, aspect_ratio: str) -> None:
    """Установить разрешение пользователя"""
    await set_user_data(
        key=user_id,
        field="aspect_ratio",
        value=aspect_ratio,
        ex=None  # Без срока истечения
    )


def get_aspect_ratio_name(aspect_ratio: str) -> str:
    """Получить человекочитаемое название разрешения"""
    ratio_names = {
        "1:1": "Квадрат (1:1)",
        "3:4": "Портрет (3:4)", 
        "9:16": "Истории (9:16)",
        "16:9": "Широкий кадр (16:9)"
    }
    return ratio_names.get(aspect_ratio, aspect_ratio)
