
import logging
from datetime import datetime
from bot.database.postgresql.db import connect
from bot_settings import bot

logger = logging.getLogger(__name__)


# Обновление статуса активности
async def update_model_active(userid: int, model: str, active: bool):
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            'UPDATE model SET active = $3 WHERE userid = $1 AND model = $2',
            userid, model, active
        )


# Установка новой модели как активной (деактивирует все остальные)
async def set_new_model_as_active(userid: int, new_model: str):
    """Устанавливает новую модель как активную, деактивируя все остальные модели пользователя"""
    pool = await connect()
    async with pool.acquire() as con:
        # Сначала деактивируем все модели пользователя
        await con.execute(
            'UPDATE model SET active = false WHERE userid = $1',
            userid
        )
        # Затем активируем новую модель
        await con.execute(
            'UPDATE model SET active = true WHERE userid = $1 AND model = $2',
            userid, new_model
        )


# Обновление имени модели
async def update_model_name(userid: int, model: str, new_name: str):
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            'UPDATE model SET model_name = $3 WHERE userid = $1 AND model = $2',
            userid, model, new_name
        )


async def notify_admin_generations(userid: int, amount: int):
    """Отправляет уведомление пользователю о начислении генераций администратором"""
    try:
        if amount > 0:
            await bot.send_message(
                chat_id=userid,
                text=f"Администратор начислил на ваш баланс <b>{amount}</b> генераций 🎉",
                parse_mode="HTML"
            )
            logger.info(f"Уведомление о начислении {amount} генераций администратором отправлено пользователю {userid}")
    except Exception as e:
        logger.error(f"Ошибка отправки уведомления пользователю {userid} о начислении генераций администратором: {e}")


async def update_balance(userid: int, amount: int, plus: bool, notify_admin: bool = False):
    """Атомарное обновление баланса"""
    pool = await connect()
    async with pool.acquire() as con:
        if plus:
            await con.execute(
                'UPDATE generation SET balance = balance + $2 WHERE userid = $1',
                userid, amount
            )
            # Отправляем уведомление только при начислении администратором
            if notify_admin and amount > 0:
                await notify_admin_generations(userid, amount)
        if not plus:
            await con.execute(
                'UPDATE generation SET balance = balance - $2 WHERE userid = $1',
                userid, amount
            )


async def update_referrals(userid: int, amount: int) -> None:
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            'UPDATE referrer SET referral = referral + $2 WHERE userid = $1',
            userid,
            amount
        )

# Обновление баланса по id
async def update_balance_id(userid: int, gen_kol: int):
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
                'UPDATE generation SET balance = balance + $2 WHERE userid = $1',
                userid, gen_kol
            )
    # Отправляем уведомление только при положительном начислении
    if gen_kol > 0:
        await notify_admin_generations(userid, gen_kol)


async def update_generations(userid: int, amount: int):
    """Обновление количества генераций (добавление)"""
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            'UPDATE generation SET balance = balance + $2 WHERE userid = $1',
            userid, amount
        )
    # Отправляем уведомление только при положительном начислении
    if amount > 0:
        await notify_admin_generations(userid, amount)

async def update_paid_and_generation(
    userid: int,
    paid: int = 0,
    generation: int = 0,
) -> None:
    pool = await connect()
    async with pool.acquire() as con:
        await con.execute(
            """
            UPDATE referrer
            SET paid       = paid + $2,
                generation = generation + $3
            WHERE userid = $1
            """,
            userid,
            paid,
            generation,
        )


# Пере-нумерация фотографий пользователя: 1..N по возрастанию текущего номера
async def renumber_user_photos(userid: int) -> None:
    """Плотно перенумеровывает фото пользователя от 1 до N, сохраняя порядок."""
    pool = await connect()
    async with pool.acquire() as con:
        # Используем оконную функцию для назначения новых номеров
        await con.execute(
            """
            WITH ordered AS (
                SELECT photo_id,
                       ROW_NUMBER() OVER (ORDER BY photo_number, date) AS new_num
                FROM user_photos
                WHERE userid = $1
            )
            UPDATE user_photos up
            SET photo_number = o.new_num
            FROM ordered o
            WHERE up.userid = $1 AND up.photo_id = o.photo_id
            """,
            userid,
        )