from datetime import datetime
from bot.database.postgresql.db import connect



async def insert_user(userid: int, date: datetime, username: str):
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            #'INSERT INTO "user" ("userid", "date", "username") VALUES($1, $2, $3)', 
             'INSERT INTO "user" ("userid", "date", "username") VALUES($1, $2, $3) ON CONFLICT (userid) DO NOTHING',
            userid, date, username
        )
        await con.execute(
            'INSERT INTO "generation" ("userid", "balance") VALUES($1, $2) ON CONFLICT (userid) DO NOTHING', 
            userid, 0
        )

async def insert_ad(
    userid: int,
    link: str,
    date: datetime
):
    """
    Вставляет запись в таблицу ad:
      - userid BIGINT PRIMARY KEY
      - link   VARCHAR
      - date   TIMESTAMP
    """
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            'INSERT INTO ad (userid, link, date) VALUES ($1, $2, $3) ON CONFLICT (userid) DO NOTHING',
            userid, link, date
        )


# Функция для записи всех данных в таблицу model
async def insert_model(userid: int, model: str, model_name: str, date: datetime, active: bool, gender: str, token_string: str):
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            'INSERT INTO model (userid, model, model_name, date, active, gender, token_string) '
            'VALUES($1, $2, $3, $4, $5, $6, $7) '
            'ON CONFLICT (userid, model) DO NOTHING',
            userid, model, model_name, date, active, gender, token_string
        )


async def insert_purchase_photo(userid: int, payment_id: str, amount: int, date: datetime, pay_system: str = "lavatop"):
    """Запись данных о покупке фото"""
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            'INSERT INTO "purchase_photo" (userid, payment_id, amount, date, pay_system) '
            'VALUES($1, $2, $3, $4, $5) '
            'ON CONFLICT (userid, payment_id) DO NOTHING',
            userid, payment_id, amount, date, pay_system
        )


async def insert_purchase_new_model(userid: int, payment_id: str, amount: int, date: datetime, pay_system: str = "lavatop"):
    """Запись данных о новой модели"""
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            'INSERT INTO "purchase_new_model" (userid, payment_id, amount, date, pay_system) '
            'VALUES($1, $2, $3, $4, $5) '
            'ON CONFLICT (userid, payment_id) DO NOTHING',
            userid, payment_id, amount, date, pay_system
        )


async def insert_purchase_access(userid: int, payment_id: str, amount: int, date: datetime, pay_system: str = "lavatop"):
    """Запись данных о покупке доступа"""
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            'INSERT INTO "purchase_access" (userid, payment_id, amount, date, pay_system) '
            'VALUES($1, $2, $3, $4, $5) '
            'ON CONFLICT (userid, payment_id) DO NOTHING',
            userid, payment_id, amount, date, pay_system
        )


async def insert_ad_link(
    userid: int,
    link: str,
    name: str,
    date: datetime
):
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            'INSERT INTO "ad_link" ("userid", "link", "name", "date") VALUES($1, $2, $3, $4) '
            'ON CONFLICT (userid, link) DO NOTHING',
            userid, link, name, date
        )


async def insert_referral(
    userid: int,
    referrer: int | None,
    link: str | None = None,
):
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            'INSERT INTO referral (userid, referrer, link) VALUES ($1, $2, $3) ON CONFLICT (userid) DO NOTHING',
            userid, referrer, link
        )

async def insert_referrer_data(
    userid: int,
    link: str,
    date: datetime,
    referral: int = 0,
    paid: int = 0,
    generation: int = 0,
) -> None:
    """
    Пытается вставить новую строку в referrer.
    • Если userid уже есть — делает DO NOTHING (ничего не меняет).
    """
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            """
            INSERT INTO referrer (userid, link, date, referral, paid, generation)
            VALUES ($1, $2, $3, $4, $5, $6)
            ON CONFLICT (userid) DO NOTHING
            """,
            userid, link, date, referral, paid, generation
        )



async def insert_advertisement(userid: int, date: datetime) -> None:
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            """
            INSERT INTO advertisement (userid, date)
            VALUES ($1, $2)
            ON CONFLICT (userid) DO NOTHING
            """,
            userid, date,
        )


async def insert_ttclid(userid: int, ttclid: str, date: datetime):
    """
    Вставляет запись в таблицу ttclid:
      - userid BIGINT PRIMARY KEY
      - ttclid VARCHAR
      - date TIMESTAMP
    """
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            'INSERT INTO ttclid (userid, ttclid, date) VALUES ($1, $2, $3)',
            userid, ttclid, date
        )

async def insert_generation_if_not_exists(userid: int):
    """
    Создаёт строку в таблице generation, если её нет.
    """
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            'INSERT INTO generation (userid, balance) VALUES ($1, $2) ON CONFLICT (userid) DO NOTHING',
            userid, 0
        )

async def insert_generation_with_bonus(userid: int, bonus_generations: int = 10):
    """
    Создаёт строку в таблице generation с бонусными генерациями или добавляет к существующим.
    """
    pool = await connect()
    async with pool.acquire() as con:
        # Пытаемся вставить новую запись
        await con.execute(
            'INSERT INTO generation (userid, balance) VALUES ($1, $2) ON CONFLICT (userid) DO UPDATE SET balance = generation.balance + $2',
            userid, bonus_generations
        )

async def insert_error_log(userid: int, err_text: str, err_module: str, date: datetime):
    """
    Логирует ошибку в таблицу error_log
    :param userid: TG ID пользователя, на котором произошла ошибка
    :param err_text: Текст ошибки
    :param err_module: Модуль/файл/процедура, где произошла ошибка
    :param date: Дата и время ошибки
    """
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            'INSERT INTO error_log (userid, err_text, err_module, "date") VALUES ($1, $2, $3, $4)',
            userid, err_text, err_module, date
        )


async def insert_pay_stat(userid: int, pay_system: str, date: datetime, type_event: str):
    """
    Записывает данные о формировании платежки в таблицу pay_stat
    :param userid: TG ID пользователя
    :param pay_system: Платежная система (yookassa/lavatop)
    :param date: Дата и время формирования платежки
    :param type_event: Тип события (Оплата генераций/Оплата доступа/Оплата новой модели)
    """
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            'INSERT INTO pay_stat (userid, pay_system, date, type_event) VALUES ($1, $2, $3, $4)',
            userid, pay_system, date, type_event
        )

async def insert_support_request(userid: int, message_text: str, date: datetime) -> None:
    """Записывает обращение в поддержку"""
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            """
            INSERT INTO support_requests (userid, message_text, date)
            VALUES ($1, $2, $3)
            """,
            userid, message_text, date
        )

async def insert_user_photo(userid: int, photo_id: str, file_id: str, photo_number: int, date: datetime) -> None:
    """Записывает загруженное пользователем фото для редактирования"""
    print(f"DEBUG: insert_user_photo called for user {userid}, photo_id: {photo_id}, photo_number: {photo_number}")
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            """
            INSERT INTO user_photos (userid, photo_id, file_id, photo_number, date)
            VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT (userid, photo_number) DO UPDATE SET
                photo_id = EXCLUDED.photo_id,
                file_id = EXCLUDED.file_id,
                date = EXCLUDED.date
            """,
            userid, photo_id, file_id, photo_number, date
        )
    print(f"DEBUG: insert_user_photo completed for user {userid}, photo_id: {photo_id}, photo_number: {photo_number}")