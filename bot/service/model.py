import random
import string
import logging

from aiogram.types import BotCommand, BotCommandScopeChat

from datetime import datetime

from bot_settings import bot, dp

from bot.database.postgresql.insert import insert_model
from bot.database.postgresql.select import get_user_models, get_active_model, check_user_exists
from bot.database.postgresql.update import set_new_model_as_active

logger = logging.getLogger(__name__)

from bot.database.redis.redis_storage import get_user_data, set_user_data
from bot.keyboards.inline import styles_menu_inline_keyboard

from bot.database.postgresql.select import get_gender_model, get_btn_texts_by_gender, check_model_exists

from bot.message.payments_msgs import first_payment_accepted_message
from bot.message.models_msgs import start_training_model_message, choose_model_after_add_new_message, new_model_activated_message

from bot.keyboards.reply import main_menu_kb_with_admin, main_menu_kb
from bot.keyboards.inline import list_models_keyboard

from bot.utils.set_menu import set_menu

from replicate_api.replicate_flux_lora_api import ReplicateModelManager

from bot.message.other_msgs import model_successfully_trained_message, choice_style_image

from uuid import uuid4

from bot.utils.files import log_error_to_db


# Запуск обучения модели после покупки доступа
async def model_start_training_access(userid: int):
    check_model = await check_model_exists(int(userid))

    message_text = first_payment_accepted_message
    if check_model == True:
        message_text = start_training_model_message

    await bot.send_message(
        chat_id=userid,
        text=message_text,
    )
    manager = ReplicateModelManager()
    # destination = await manager.create_model(
    #     name=f"{userid}{(str(uuid4()))[:4]}"
    # )

    # Генерируем уникальную строку из 6 случайных символов (буквы и цифры)
    token_code = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
    token_string = f"TOK{userid}{token_code}"
    destination = "budka/users"
    training_id = await manager.train_model(
        destination=destination,
        input_images=f"https://clickpick.pro/dataset/{userid}.zip",
        token_string=token_string
    )
    
    await set_user_data(
        key=training_id,
        field="userid",
        value=userid
    )

    await set_user_data(
        key=userid,
        field="token_string",
        value=token_string
    )


# Уведомление о заверешии обучения модели
async def model_successfully_trained(model_version, userid): 
    # Проверяем существование пользователя перед обработкой модели
    user_exists = await check_user_exists(int(userid))
    if not user_exists:
        logger.error(f"Пользователь {userid} не найден в базе данных. Пропускаем обработку модели.")
        await log_error_to_db(
            userid=0, 
            err_text=f"Попытка создать модель для несуществующего пользователя: {userid}", 
            err_module="model.py/model_successfully_trained"
        )
        return

    gender = await get_user_data(
        key=int(userid),
        field="gender"
    )

    token_string = await get_user_data(
        key=int(userid),
        field="token_string",
    )

    model_name = "Моя модель (первая)"
    active = True

    # Если это не первое обучение
    check_model = await check_model_exists(int(userid))
    if check_model == True:
        model_name_db = await get_user_data(
            key=int(userid),
            field="model_name",
        )
        model_name = model_name_db if model_name_db is not None else "Моя модель (первая)"
        # Новая модель всегда будет активной
        active = True

    try:
        await insert_model(
            userid=int(userid),
            model=model_version,
            model_name=model_name,
            date=datetime.now(),
            active=active,
            gender=gender, 
            token_string=token_string
        )
        
        # Если это не первая модель, делаем её активной
        if check_model == True:
            await set_new_model_as_active(int(userid), model_version)
            logger.info(f"Новая модель активирована: userid={userid}, model={model_version}")
            
    except Exception as e:
        await log_error_to_db(userid if userid is not None else 0, f"Ошибка при insert_model: {e}", "model.py/model_successfully_trained")
        raise
    

    if check_model == False:
        await bot.send_message(
            chat_id=userid, 
            text=model_successfully_trained_message, 
            reply_markup=main_menu_kb()
        )

        gender = await get_gender_model(int(userid))
        promts_btn = await get_btn_texts_by_gender(gender)
        await bot.send_message(
            chat_id=userid,
            text=choice_style_image,
            reply_markup=styles_menu_inline_keyboard(promts_btn)
        )
        await set_menu(int(userid))
        return

    if check_model == True:
        active_model = await get_active_model(int(userid))
        model_names, model_ids = await get_user_models(int(userid))
        state = dp.fsm.get_context(         
            bot=bot,
            chat_id=int(userid),
            user_id=int(userid),
        )
        await state.set_data(
            {
                "model_names": model_names,
                "model_ids": model_ids,
                "selected_model": active_model,
            }
        )
        await bot.send_message(
            chat_id=userid,
            text=new_model_activated_message,
            reply_markup=main_menu_kb_with_admin(userid)
        )
        await set_menu(int(userid))
        return