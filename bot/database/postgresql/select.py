import random
from bot.database.postgresql.db import connect
from typing import List, Dict, Optional



# Функция проверки активной модели
async def get_model_active(userid: int, model: str) -> bool:
    pool = await connect()
    async with pool.acquire() as con:
        return await con.fetchval(
            'SELECT active FROM model WHERE userid = $1 AND model = $2',
            userid, model
        )
    

# Получение списков model_name и model
async def get_user_models(userid: int) -> tuple[list, list]:
    pool = await connect()
    async with pool.acquire() as con:
        records = await con.fetch(
            'SELECT model_name, model FROM model WHERE userid = $1',
            userid
        )
    models = [r['model'] for r in records]
    model_names = [r['model_name'] for r in records]
    return model_names, models

async def get_balance(userid: int) -> int:
    """Получение текущего баланса пользователя"""
    pool = await connect()
    async with pool.acquire() as con:
        balance = await con.fetchval(
            'SELECT balance FROM generation WHERE userid = $1',
            userid
        )
    return balance or 0


async def get_active_model(userid: int) -> str | None:
    """Получение активной модели пользователя"""
    pool = await connect()
    async with pool.acquire() as con:
        return await con.fetchval(
            'SELECT model FROM model WHERE userid = $1 AND active = $2',
            userid, True
        )
    
async def get_active_model_token_string(userid: int) -> str | None:
    """
    Возвращает token_string активной модели пользователя.
    Если активной модели нет – вернёт None.
    """
    pool = await connect()
    async with pool.acquire() as con:
        return await con.fetchval(
            'SELECT token_string '
            'FROM model '
            'WHERE userid = $1 AND active = $2',
            userid, True
        )
    
async def get_gender_model(userid: int) -> str | None:
    """Получение активной модели пользователя"""
    pool = await connect()
    async with pool.acquire() as con:
        return await con.fetchval(
            'SELECT gender FROM model WHERE userid = $1 AND active = $2',
            userid, True
        )
    

async def check_purchase_access(userid: int) -> bool:
    """Проверка наличия пользователя в таблице покупки доступа"""
    pool = await connect()
    async with pool.acquire() as con:
        result = await con.fetchval(
            'SELECT userid FROM "purchase_access" WHERE userid = $1',
            userid
        )
    return result is not None


async def get_random_boy_promts(promt_name: str, count: int) -> list[str]:
    """Получение случайных промтов с циклическим повторением при нехватке"""
    pool = await connect()
    async with pool.acquire() as con:
        # Получаем все уникальные промты для указанного имени
        records = await con.fetch(
            'SELECT DISTINCT promt_text FROM "boy_promt" '
            'WHERE promt_name = $1',
            promt_name
        )
    
    if not records:
        return []

    # Извлекаем значения и создаем циклический итератор
    unique_promts = [r['promt_text'] for r in records]
    random.shuffle(unique_promts)
    
    # Генерируем результат с циклическим повторением
    return [
        unique_promts[i % len(unique_promts)]
        for i in range(count)
    ]


async def get_random_girl_promts(promt_name: str, count: int) -> list[str]:
    """Получение случайных промтов с циклическим повторением при нехватке"""
    pool = await connect()
    async with pool.acquire() as con:
        # Получаем все уникальные промты для указанного имени
        records = await con.fetch(
            'SELECT DISTINCT promt_text FROM "girl_promt" '
            'WHERE promt_name = $1',
            promt_name
        )
    
    if not records:
        return []

    # Извлекаем значения и создаем циклический итератор
    unique_promts = [r['promt_text'] for r in records]
    random.shuffle(unique_promts)
    
    # Генерируем результат с циклическим повторением
    return [
        unique_promts[i % len(unique_promts)]
        for i in range(count)
    ]


async def get_btn_texts_by_gender(gender: str) -> list[str]:
    """Получение всех текстов кнопок для указанного гендера"""
    pool = await connect()
    async with pool.acquire() as con:
        records = await con.fetch(
            'SELECT btn_text FROM text_button_styles WHERE gender = $1',
            gender
        )
    return [r['btn_text'] for r in records] if records else []


async def get_promt_name_by_button(btn_text: str) -> str | None:
    """Получение названия промта по тексту кнопки"""
    pool = await connect()
    async with pool.acquire() as con:
        return await con.fetchval(
            'SELECT promt_name FROM text_button_styles WHERE btn_text = $1',
            btn_text
        )


async def check_user_exists(userid: int) -> bool:
    """Проверка наличия пользователя в таблице user"""
    pool = await connect()
    async with pool.acquire() as con:
        result = await con.fetchval(
            'SELECT 1 FROM "user" WHERE userid = $1',
            userid
        )
    return result is not None

async def check_user_exists_anywhere(userid: int) -> bool:
    """Проверка наличия пользователя в любой таблице"""
    pool = await connect()
    async with pool.acquire() as con:
        # Список основных таблиц для проверки
        tables = [
            "user", "generation", "model", "advertisement", 
            "purchase_photo", "purchase_new_model", "purchase_access",
            "ad", "ad_link", "referral", "referrer", "ttclid"
        ]
        
        for table in tables:
            try:
                result = await con.fetchval(
                    f'SELECT 1 FROM "{table}" WHERE userid = $1',
                    userid
                )
                if result is not None:
                    return True
            except Exception:
                # Если таблица не существует или нет колонки userid, пропускаем
                continue
    
    return False

async def get_user_tables_info(userid: int) -> dict[str, str | int]:
    """Получение информации о том, в каких таблицах есть данные пользователя"""
    pool = await connect()
    async with pool.acquire() as con:
        # Список основных таблиц для проверки с русскими названиями
        tables = [
            "user", "generation", "model", "advertisement", 
            "purchase_photo", "purchase_new_model", "purchase_access",
            "ad", "ad_link", "referral", "referrer", "ttclid"
        ]
        
        # Словарь для перевода названий таблиц на русский
        table_names_ru = {
            "user": "Пользователи",
            "generation": "Генерации", 
            "model": "Модели",
            "advertisement": "Бесплатный доступ",
            "purchase_photo": "Покупка фото",
            "purchase_new_model": "Покупка новой модели",
            "purchase_access": "Покупка доступа",
            "ad": "Объявления",
            "ad_link": "Ссылки объявлений",
            "referral": "Рефералы",
            "referrer": "Рефереры",
            "ttclid": "TTCLID"
        }
        
        result = {}
        for table in tables:
            try:
                if table == "user":
                    # Для таблицы user проверяем наличие пользователя
                    exists = await con.fetchval(
                        'SELECT 1 FROM "user" WHERE userid = $1',
                        userid
                    )
                    if exists:
                        result[table_names_ru[table]] = "✅ Есть в базе"
                    else:
                        result[table_names_ru[table]] = "❌ Пользователя нет в таблице"
                elif table == "model":
                    # Для таблицы model проверяем наличие пользователя
                    exists = await con.fetchval(
                        'SELECT 1 FROM "model" WHERE userid = $1',
                        userid
                    )
                    if exists:
                        result[table_names_ru[table]] = "✅ Есть в базе"
                    else:
                        result[table_names_ru[table]] = "❌ Пользователя нет в таблице"
                elif table == "ad":
                    # Для таблицы ad получаем информацию о том, откуда пришел пользователь
                    ad_info = await con.fetchrow(
                        'SELECT a.link, al.name FROM ad a LEFT JOIN ad_link al ON a.link = al.link WHERE a.userid = $1',
                        userid
                    )
                    if ad_info:
                        if ad_info['name']:
                            result[table_names_ru[table]] = f"Пришел по ссылке '{ad_info['name']}'"
                        else:
                            result[table_names_ru[table]] = f"Пришел по ссылке {ad_info['link']}"
                elif table == "advertisement":
                    # Для таблицы advertisement показываем количество записей (бесплатные доступы)
                    count = await con.fetchval(
                        'SELECT COUNT(*) FROM advertisement WHERE userid = $1',
                        userid
                    )
                    if count and count > 0:
                        result[table_names_ru[table]] = f"{count} записей"
                elif table == "generation":
                    # Для таблицы generation получаем количество доступных генераций
                    balance = await con.fetchval(
                        'SELECT balance FROM generation WHERE userid = $1',
                        userid
                    )
                    if balance is not None:
                        result[table_names_ru[table]] = f"{balance} штук"
                elif table == "purchase_access":
                    # Для таблицы purchase_access получаем общую сумму покупок
                    total_amount = await con.fetchval(
                        'SELECT COALESCE(SUM(amount), 0) FROM purchase_access WHERE userid = $1',
                        userid
                    )
                    if total_amount and total_amount > 0:
                        result[table_names_ru[table]] = f"{total_amount}₽"
                elif table == "purchase_photo":
                    # Для таблицы purchase_photo получаем общую сумму и последнюю покупку
                    photo_info = await con.fetchrow(
                        'SELECT COALESCE(SUM(amount), 0) as total, COALESCE(MAX(amount), 0) as last FROM purchase_photo WHERE userid = $1',
                        userid
                    )
                    if photo_info and photo_info['total'] > 0:
                        result[table_names_ru[table]] = f"{photo_info['total']}₽ (последняя: {photo_info['last']}₽)"
                else:
                    # Для остальных таблиц просто считаем количество записей
                    count = await con.fetchval(
                        f'SELECT COUNT(*) FROM "{table}" WHERE userid = $1',
                        userid
                    )
                    if count and count > 0:
                        result[table_names_ru[table]] = count
            except Exception:
                # Если таблица не существует или нет колонки userid, пропускаем
                continue
    
    return result

async def get_random_all_promts(count: int, table: str) -> list[str]:
    """Получение случайных промтов с циклическим повторением при нехватке"""
    pool = await connect()
    async with pool.acquire() as con:
        # Получаем все уникальные промты для указанного имени
        records = await con.fetch(
            f'SELECT DISTINCT promt_text FROM "{table}" '
        )
    
    if not records:
        return []

    # Извлекаем значения и создаем циклический итератор
    unique_promts = [r['promt_text'] for r in records]
    random.shuffle(unique_promts)
    
    # Генерируем результат с циклическим повторением
    return [
        unique_promts[i % len(unique_promts)]
        for i in range(count)
    ]


async def get_referrer_by_link(link: str):
    """
    Ищет userid, которому принадлежит указанная реферальная ссылка.

    Returns:
        userid (int)  – если найдена
        None          – если записи нет
    """
    pool = await connect()
    async with pool.acquire() as con:
        row = await con.fetchval("SELECT userid FROM referrer WHERE link = $1", link)
    return row  # row == None ➔ не найдено


async def get_referrer_stats(userid: int):
    """
    Возвращает для заданного userid:
        {
            'link': 'https://t.me/your_bot?start=abc',
            'referral': 3,
            'paid': 2,
            'generation': 1
        }
    Если записи нет — возвращает None.
    """
    pool = await connect()
    async with pool.acquire() as con:
        row = await con.fetchrow(
            """
            SELECT link, referral, paid, generation
            FROM referrer
            WHERE userid = $1
            """,
            userid,
        )

    return dict(row) if row else None


async def fetch_referrer(userid: int):
    """
    Возвращает:
        • referrer (BIGINT)  – если запись с таким userid найдена;
        • False              – если userid отсутствует в таблице referral.
    """
    pool = await connect()
    async with pool.acquire() as con:
        referrer = await con.fetchval(
            "SELECT referrer FROM referral WHERE userid = $1",
            userid
        )
    return referrer if referrer is not None else False


async def advertisement_exists(userid: int) -> bool:
    """
    Проверяет, присутствует ли userid в таблице advertisement.
    Возвращает True, если запись найдена, иначе False.
    """
    pool = await connect()
    async with pool.acquire() as con:
        found = await con.fetchval(
            "SELECT 1 FROM advertisement WHERE userid = $1",
            userid,
        )
    return found is not None

# Проверить существует ли такой айди в таблице Generation
async def check_user_exists_gen(userid: int) -> bool:
    pool = await connect()
    async with pool.acquire() as con:
        result = await con.fetchval(
            'SELECT 1 FROM generation WHERE userid = $1',
            userid,
        )
    return result is not None
# Посмотреть сколько генераций у пользователя в таблице Generation
async def get_user_generations(userid: int):
    pool = await connect()
    async with pool.acquire() as con:
        result = await con.fetchval(
            'SELECT balance FROM generation WHERE userid = $1',
            userid,
        )
    return result

async def check_model_exists(userid: int) -> bool:
    pool = await connect()
    async with pool.acquire() as con:
        result = await con.fetchval(
            'SELECT 1 FROM model WHERE userid = $1',
            userid,
        )
    return result is not None

async def get_users_without_purchase_access() -> list[int]:
    pool = await connect()
    async with pool.acquire() as con:
        rows = await con.fetch(
            '''
            SELECT userid
            FROM "user"
            WHERE userid NOT IN (SELECT userid FROM purchase_access)
            '''
        )
    return [row['userid'] for row in rows]

async def get_all_user_ids() -> list[int]:
    """Получение всех userid из таблицы user"""
    pool = await connect()
    async with pool.acquire() as con:
        rows = await con.fetch(
            'SELECT userid FROM "user"'
        )
    return [row['userid'] for row in rows]

async def get_all_purchase_access_user_ids() -> list[int]:
    """Получение всех userid из таблицы purchase_access"""
    pool = await connect()
    async with pool.acquire() as con:
        rows = await con.fetch(
            'SELECT userid FROM purchase_access'
        )
    return [row['userid'] for row in rows]

async def get_ttclid(userid: int) -> str | None:
    """
    Возвращает ttclid по userid.
    Если записи нет — возвращает None.
    """
    pool = await connect()
    async with pool.acquire() as con:
        ttclid = await con.fetchval(
            'SELECT ttclid FROM ttclid WHERE userid = $1',
            userid
        )
    return ttclid


async def get_userid_by_username(username: str) -> int | None:
    """
    Возвращает userid по username.
    Если записи нет — возвращает None.
    """
    pool = await connect()
    async with pool.acquire() as con:
        userid = await con.fetchval(
            'SELECT userid FROM "user" WHERE username = $1',
            username
        )
    return userid


async def get_username_by_userid(userid: int) -> str | None:
    """
    Возвращает username по userid.
    Если записи нет — возвращает None.
    """
    pool = await connect()
    async with pool.acquire() as con:
        username = await con.fetchval(
            'SELECT username FROM "user" WHERE userid = $1',
            userid
        )
    return username


async def get_recent_support_users(limit: int = 15):
    """
    Получает последних пользователей, которые обращались в поддержку
    """
    pool = await connect()
    async with pool.acquire() as con:
        rows = await con.fetch(
            '''
            SELECT DISTINCT ON (s.userid) s.userid, u.username, 
                   SUBSTRING(s.message_text, 1, 50) as message_preview,
                   s.date
            FROM support_requests s
            LEFT JOIN "user" u ON s.userid = u.userid
            ORDER BY s.userid, s.date DESC
            LIMIT $1
            ''',
            limit
        )
    
    result = []
    for row in rows:
        userid = row['userid']
        username = row['username'] or f"ID: {userid}"
        message_preview = row['message_preview'] or ""
        result.append((userid, username, message_preview))
    
    return result

async def get_user_photos(userid: int) -> List[Dict]:
    """Получает все загруженные фотографии пользователя"""
    pool = await connect()
    async with pool.acquire() as con:
        rows = await con.fetch(
            '''
            SELECT photo_id, file_id, photo_number, date
            FROM user_photos 
            WHERE userid = $1
            ORDER BY photo_number
            ''',
            userid
        )
    
    return [dict(row) for row in rows]

async def get_user_photo_by_number(userid: int, photo_number: int) -> Optional[Dict]:
    """Получает конкретное фото пользователя по номеру"""
    pool = await connect()
    async with pool.acquire() as con:
        row = await con.fetchrow(
            '''
            SELECT photo_id, file_id, photo_number, date
            FROM user_photos 
            WHERE userid = $1 AND photo_number = $2
            ''',
            userid, photo_number
        )
    
    return dict(row) if row else None

async def get_user_photos_count(userid: int) -> int:
    """Получает количество загруженных фотографий пользователя"""
    pool = await connect()
    async with pool.acquire() as con:
        count = await con.fetchval(
            'SELECT COUNT(*) FROM user_photos WHERE userid = $1',
            userid
        )
    
    return count or 0