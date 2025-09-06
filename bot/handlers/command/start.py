from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message, FSInputFile
from aiogram.exceptions import TelegramForbiddenError

from datetime import datetime
import asyncio

from bot.database.postgresql.insert import insert_user, insert_ad, insert_referral, insert_ttclid
from bot.database.postgresql.select import get_balance, check_model_exists, get_referrer_by_link
from bot.database.postgresql.update import update_referrals
from bot.keyboards.inline import select_number_photos, manual_keyboard
from bot.keyboards.reply import main_menu_kb_with_admin

from bot.message.manual_msgs import first_manual_message
from bot.message.other_msgs import generation_balance_message
from bot.utils.files import log_error_to_db

router = Router()

@router.message(CommandStart())
async def start(msg: Message):
    try:
        text = msg.text or ""
        parts = text.split(maxsplit=1)
        start_param = parts[1].strip() if len(parts) > 1 else ""

        param_list = start_param.split("__") if "__" in start_param else [start_param]

        # Проверяем, есть ли у пользователя модель (активный пользователь)
        user_has_model = await check_model_exists(msg.from_user.id)
        
        # Вставляем пользователя только если его нет
        await insert_user(
            userid=msg.from_user.id,
            date=datetime.now(),
            username=msg.from_user.username
        )

        # Обрабатываем параметры только для новых пользователей или если есть реферальная ссылка
        for param in param_list:
            param = param.strip()

            if param.startswith("ttclid_"):
                ttclid = param.replace("ttclid_", "")
                await insert_ttclid(userid=msg.from_user.id, ttclid=ttclid, date=datetime.now())

            elif param.startswith("tt_test_id_"):
                test_id = param.replace("tt_test_id_", "")
                await insert_ttclid(userid=msg.from_user.id, ttclid=test_id, date=datetime.now())

            elif "_ref" in param:
                # Реферальные ссылки обрабатываем всегда (важно для начисления бонусов)
                referrer = await get_referrer_by_link(link=param)
                if referrer:
                    await insert_referral(userid=msg.from_user.id, referrer=int(referrer), link=param)
                    await update_referrals(userid=int(referrer), amount=1)

            elif "_ref" not in param and len(param) == 6:
                # Рекламные ссылки записываем только для новых пользователей
                if not user_has_model:
                    await insert_ad(userid=msg.from_user.id, link=param, date=datetime.now())

        # Проверяем, есть ли у пользователя модель
        if await check_model_exists(msg.from_user.id):
            generation_balance = await get_balance(msg.from_user.id)
            if generation_balance >= 0:
                try:
                    await msg.answer(
                        text=generation_balance_message.format(generation_balance=generation_balance),
                        reply_markup=select_number_photos()
                    )
                    # Добавляем главное меню только для пользователей с моделью
                    try:
                        keyboard = main_menu_kb_with_admin(msg.from_user.id)
                        print(f"Клавиатура создана: {type(keyboard)}")
                        await msg.answer("Главное меню", reply_markup=keyboard)
                    except Exception as e:
                        print(f"Ошибка при создании клавиатуры: {e}")
                        await msg.answer("Главное меню")
                except TelegramForbiddenError:
                    # Пользователь заблокировал бота, ничего не делаем
                    return
            return
        else:
            try:
                await msg.answer_photo(
                    photo=FSInputFile("image/manual_step_1.png"),
                    caption=first_manual_message,
                    reply_markup=manual_keyboard(2)
                )
            except TelegramForbiddenError:
                # Пользователь заблокировал бота, ничего не делаем
                return
            return

    except Exception as ex:
        await log_error_to_db(msg.from_user.id, f"Ошибка в start: {ex}", "start.py/start")
        pass
