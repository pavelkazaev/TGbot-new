import re
from typing import List, Tuple
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import InlineKeyboardButton
from bot.database.postgresql.db import connect


async def get_recent_users(limit: int = 15) -> List[Tuple[int, str]]:
    """Получает последних пользователей, которые обращались в поддержку"""
    from bot.database.postgresql.select import get_recent_support_users
    
    # Получаем последних пользователей из поддержки
    support_users = await get_recent_support_users(limit)
    
    # Формируем результат из обращений в поддержку
    result = []
    seen_user_ids = set()  # Множество уже добавленных ID пользователей
    
    for userid, username, message_preview in support_users:
        # Проверяем, что пользователь еще не добавлен
        if userid not in seen_user_ids:
            # Добавляем смайлик для пользователей, которые обращались в поддержку
            display_name = f"🆘 {username}"
            result.append((userid, display_name))
            seen_user_ids.add(userid)
    
    # Если обращений в поддержку меньше лимита, дозаполняем обычными пользователями
    if len(result) < limit:
        remaining_count = limit - len(result)
        pool = await connect()
        async with pool.acquire() as con:
            rows = await con.fetch(
                '''
                SELECT userid, username, date 
                FROM "user" 
                WHERE userid NOT IN (SELECT unnest($1::bigint[]))
                ORDER BY date DESC 
                LIMIT $2
                ''',
                list(seen_user_ids) if seen_user_ids else [],
                remaining_count
            )
        
        for row in rows:
            userid = row['userid']
            # Проверяем, что пользователь еще не добавлен
            if userid not in seen_user_ids:
                username = row['username'] or f"ID: {userid}"
                # Добавляем смайлик для обычных пользователей
                display_name = f"👤 {username}"
                result.append((userid, display_name))
                seen_user_ids.add(userid)
    
    return result


async def extract_user_ids_from_text(text: str) -> List[int]:
    """Извлекает ID пользователей из текста с помощью регулярных выражений"""
    from bot.database.postgresql.select import get_userid_by_username
    
    # Паттерны для поиска ID пользователей
    patterns = [
        r'\b(\d{8,})\b',  # ID от 8 цифр и больше
        r'user[_\s]?id[:\s]*(\d+)',  # user_id: 123456789
        r'id[:\s]*(\d+)',  # id: 123456789
        r'@(\w+)',  # @username
    ]
    
    user_ids = set()
    
    for pattern in patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        for match in matches:
            if match.isdigit():
                user_ids.add(int(match))
            elif match.startswith('@'):
                # Ищем username в базе данных
                username = match[1:]  # Убираем символ @
                userid = await get_userid_by_username(username)
                if userid:
                    user_ids.add(userid)
    
    return list(user_ids)


def create_user_selection_keyboard(action: str, recent_users: List[Tuple[int, str]]) -> InlineKeyboardBuilder:
    """Создает клавиатуру для выбора пользователя"""
    builder = InlineKeyboardBuilder()
    
    # Добавляем кнопки для последних пользователей
    for userid, username in recent_users:
        # Обрезаем username если он слишком длинный
        display_name = username[:20] + "..." if len(username) > 20 else username
        builder.add(
            InlineKeyboardButton(
                text=f"{display_name}",
                callback_data=f"admin_{action}_{userid}"
            )
        )
    
    # Добавляем кнопку для ручного ввода
    builder.add(
        InlineKeyboardButton(
            text="✏️ Ввести ID вручную",
            callback_data=f"admin_{action}_manual"
        )
    )
    
    # Настраиваем расположение кнопок (по 2 в строке)
    builder.adjust(2)
    
    return builder


def get_action_description(action: str) -> str:
    """
    Возвращает описание действия для админских команд
    """
    descriptions = {
        "checkuser": "Проверить данные пользователя",
        "resetuser": "Сбросить пользователя (удалить все данные)",
        "add_advs": "Выдать бесплатный доступ",
        "updgen": "Обновить количество генераций"
    }
    return descriptions.get(action, action)
