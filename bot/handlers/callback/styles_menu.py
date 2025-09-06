from aiogram import Router, F
from aiogram.types import CallbackQuery
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
import random

from bot.keyboards.inline_factory import StyleMenuCallback

from bot.keyboards.reply import main_menu_kb_with_admin
from bot.keyboards.inline import styles_menu_inline_keyboard, select_number_photos

from bot.database.postgresql.select import get_balance, get_gender_model, get_btn_texts_by_gender, get_random_boy_promts, get_random_girl_promts, get_promt_name_by_button, get_random_all_promts, get_active_model_token_string
from bot.database.postgresql.update import update_balance

from bot.service.generate_image import start_generate_image

from bot.message.other_msgs import start_image_generating_message
from bot.utils.states import GodModeState


router = Router()


async def check_and_clear_god_mode(state: FSMContext) -> bool:
    """Проверяет, есть ли активное состояние режима творца, и очищает его"""
    current_state = await state.get_state()
    if current_state == GodModeState.waiting_for_prompt:
        await state.clear()
        return True
    return False


@router.callback_query(StyleMenuCallback.filter(F.action == "page"))
async def handle_page(callback: CallbackQuery, callback_data: StyleMenuCallback, state: FSMContext):
    # Быстрый ответ на callback, чтобы не получить "query is too old"
    try:
        await callback.answer()
    except TelegramBadRequest:
        pass
    
    # Проверяем и очищаем режим творца
    await check_and_clear_god_mode(state)
    
    gender = await get_gender_model(callback.from_user.id)
    promts_btn = await get_btn_texts_by_gender(gender)
    
    page_num = int(callback_data.value)
    
    try:
        await callback.message.edit_reply_markup(
            reply_markup=styles_menu_inline_keyboard(promts_btn, page_num)
        )
    except:
        pass

@router.callback_query(StyleMenuCallback.filter(F.action == "random"))
async def handle_random(callback: CallbackQuery, state: FSMContext):
    # Быстрый ack callback
    try:
        await callback.answer()
    except TelegramBadRequest:
        pass
    
    # Проверяем и очищаем режим творца
    await check_and_clear_god_mode(state)
    
    generation_balance = await get_balance(callback.from_user.id)
    if generation_balance <= 0:
        await callback.message.answer(
            """😱 Упс! Генерации закончились!
Не останавливайся — твои лучшие образы ещё впереди!

💎 Продолжай творить:
➤ 10 фото — 300₽
➤ 30 фото — 490₽ <b>(-45%)</b> ⭐️
➤ 100 фото — 1290₽ <b>(-55%)</b> 🔥
➤ 500 фото — 4990₽ <b>(-70%)</b> ⚡️

🚀 Каждое фото — это новая возможность удивить!
👇 Выбери пакет и создавай шедевры 👇""",
            reply_markup=select_number_photos()
        )
        return
    num_image = 3
    if generation_balance < num_image:
        num_image = generation_balance
    
    await update_balance(
        userid=callback.from_user.id,
        amount=num_image,
        plus=False
    ) 
    
    gender = await get_gender_model(callback.from_user.id)
    promts_btn = await get_btn_texts_by_gender(gender)
    
    if promts_btn:
        if gender == "🤵‍♂️ Парень":
            prompts = await get_random_all_promts(num_image, "boy_promt")
        else:
            prompts = await get_random_all_promts(num_image, "girl_promt")
        await callback.message.answer(
            text=start_image_generating_message,
            reply_markup=main_menu_kb_with_admin(callback.from_user.id)
        )
        token_string = await get_active_model_token_string(callback.from_user.id)
        await start_generate_image(promts=prompts, userid=callback.from_user.id, token_string=token_string)
    else:
        await callback.answer("Список стилей пуст!", show_alert=True)
        return

@router.callback_query(StyleMenuCallback.filter(F.action == "select_style"))
async def handle_style(callback: CallbackQuery, callback_data: StyleMenuCallback, state: FSMContext):
    # Быстрый ack callback
    try:
        await callback.answer()
    except TelegramBadRequest:
        pass
    
    # Проверяем и очищаем режим творца
    await check_and_clear_god_mode(state)
    
    generation_balance = await get_balance(callback.from_user.id)
    if generation_balance <= 0:
        await callback.message.answer(
            """😱 Упс! Генерации закончились!
Не останавливайся — твои лучшие образы ещё впереди!

💎 Продолжай творить:
➤ 10 фото — 300₽
➤ 30 фото — 490₽ <b>(-45%)</b> ⭐️
➤ 100 фото — 1290₽ <b>(-55%)</b> 🔥
➤ 500 фото — 4990₽ <b>(-70%)</b> ⚡️

🚀 Каждое фото — это новая возможность удивить!
👇 Выбери пакет и создавай шедевры 👇""",
            reply_markup=select_number_photos()
        )
        return
    
    # Получаем значение стиля из callback_data
    prompt = await get_promt_name_by_button(callback_data.value)
    gender = await get_gender_model(callback.from_user.id)
    
    num_image = 3
    if generation_balance < num_image:
        num_image = generation_balance
    
    await update_balance(
        userid=callback.from_user.id,
        amount=num_image,
        plus=False
    ) 

    if gender == "🤵‍♂️ Парень":
        prompts = await get_random_boy_promts(prompt, num_image)
    else:
        prompts = await get_random_girl_promts(prompt, num_image)
    
    await callback.message.answer(
        text=start_image_generating_message,
        reply_markup=main_menu_kb_with_admin(callback.from_user.id)
    )

    token_string = await get_active_model_token_string(callback.from_user.id)
    await start_generate_image(promts=prompts, userid=callback.from_user.id, token_string=token_string)

