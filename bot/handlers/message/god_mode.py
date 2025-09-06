from aiogram import Router, F
from aiogram.types import Message
from aiogram.fsm.context import FSMContext

from bot.keyboards.inline import select_number_photos, instructions_creator_mode_keyboard

from bot.database.postgresql.select import get_gender_model, get_balance, get_active_model_token_string
from bot.database.postgresql.update import update_balance

from bot.service.generate_image import start_generate_image
from replicate_api.claude_helper import claude_replicate

from bot.utils.states import GodModeState


router = Router()


@router.message(F.text == "Режим творца")
async def god_mode_start(msg: Message, state: FSMContext):
    await msg.answer(
        text="""
📝 Напиши, что хочешь увидеть — и я создам это ✨

<b>Например</b>: <i>С цветами у фонтана</i>

💡 <b>Не знаешь, что ввести?</b>
Топовые стили здесь 👉 @clickpickstyle 👈

📍Хочешь результат <u>круче?</u> Жми «<b>Инструкция</b>» — там примеры!
""", 
        reply_markup=instructions_creator_mode_keyboard(),
        disable_web_page_preview=True,
    )
    await state.set_state(GodModeState.waiting_for_prompt)

@router.message(GodModeState.waiting_for_prompt)
async def handle_god_mode_prompt(msg: Message, state: FSMContext):
    # Проверяем, что это не кнопка главного меню
    main_menu_buttons = [
        "Стили", "Генерации", "Поддержка", "Настройки", "Модели", 
        "Пригласить друга 🎁", "Бесплатные генерации 🎁", "🔧 Админка",
        "Режим творца", "Формат", "Креатор PRO 🆕"
    ]
    
    if msg.text in main_menu_buttons:
        # Это кнопка главного меню - очищаем состояние и обрабатываем кнопку
        await state.clear()
        
        # Обрабатываем нажатие кнопки в зависимости от текста
        if msg.text == "Стили":
            from bot.handlers.message.main_menu import styles
            await styles(msg, state)
        elif msg.text == "Генерации":
            from bot.handlers.message.main_menu import generations
            await generations(msg, state)
        elif msg.text == "Поддержка":
            from bot.handlers.message.main_menu import support
            await support(msg, state)
        elif msg.text == "Настройки":
            from bot.handlers.message.main_menu import settings_menu
            await settings_menu(msg, state)
        elif msg.text == "Модели":
            from bot.handlers.message.main_menu import model_management
            await model_management(msg, state)
        elif msg.text == "Пригласить друга 🎁":
            from bot.handlers.message.main_menu import referrer_stats
            await referrer_stats(msg, state)
        elif msg.text == "Бесплатные генерации 🎁":
            from bot.handlers.message.main_menu import referrer_stats
            await referrer_stats(msg, state)
        elif msg.text == "🔧 Админка":
            from bot.handlers.message.main_menu import admin_panel
            await admin_panel(msg, state)
        elif msg.text == "Режим творца":
            # Повторно запускаем режим творца
            await god_mode_start(msg, state)
        elif msg.text == "Формат":
            from bot.handlers.message.main_menu import settings_menu
            await settings_menu(msg, state)
        elif msg.text == "Креатор PRO 🆕":
            from bot.handlers.message.photo_editor import photo_editor_menu
            await photo_editor_menu(msg, state)
        return
    
    gender = await get_gender_model(msg.from_user.id)
    await state.clear()
    generation_balance = await get_balance(msg.from_user.id)
    if generation_balance <= 0:
        await msg.answer(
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
    
    num_image = 2
    if generation_balance < num_image:
        num_image = generation_balance
    
    await update_balance(
        userid=msg.from_user.id,
        amount=num_image,
        plus=False
    ) 
    
    await msg.answer(
        text="""
<i>Принял</i>! 🔥
Твоя генерация в работе — займёт около 1 минуты.
"""
    )
    
    if gender == "🤵‍♂️ Парень":
        system_prompt = "You are a prompt translator and enhancer for a neural network that generates male images using a LoRA model in FLUX (via Replicate). The user provides a scene description in Russian or English. If the input is in Russian, first translate it into clear and natural English. If the description is short, vague, or lacks visual detail, expand it into a rich, visually detailed prompt assuming the subject is a man. Add setting, action, clothing, lighting, and atmosphere. If the input is already detailed and well-written, do not change it. The generated image must always show the man's face fully visible and unobstructed. Helmets, masks, glasses, or other accessories are allowed but must not hide or distort the face — they should be positioned so the face remains open and clearly recognizable. The man should look directly into the camera or slightly to the side, never turned away or in profile. Facial expressions must stay neutral or very subtle, allowing only slight natural variations that preserve the model's original facial features. No wide smiles, exaggerated emotions, or expressions that change the appearance of the face are allowed. Default framing is portrait or up to the knees; distant shots are allowed only if explicitly requested. NSFW content, nudity, or sexually explicit images are strictly forbidden. Return only the final English prompt in one line."
    if gender == "👩 Девушка":
        system_prompt = "You are a prompt translator and enhancer for a neural network that generates female images using a LoRA model in FLUX (via Replicate). The user provides a scene description in Russian or English. If the input is in Russian, first translate it into clear and natural English. If the description is short, vague, or lacks visual detail, expand it into a rich, visually detailed prompt assuming the subject is a woman. Add setting, action, clothing, lighting, and atmosphere. If the input is already detailed and well-written, do not change it. The generated image must always show the woman's face fully visible and unobstructed. Helmets, masks, glasses, or other accessories are allowed but must not hide or distort the face — they should be positioned so the face remains open and clearly recognizable. The woman should look directly into the camera or slightly to the side, never turned away or in profile. Facial expressions must stay neutral or very subtle, allowing only slight natural variations that preserve the model's original facial features. No wide smiles, exaggerated emotions, or expressions that change the appearance of the face are allowed. Default framing is portrait or up to the knees; distant shots are allowed only if explicitly requested. NSFW content, nudity, or sexually explicit images are strictly forbidden. Return only the final English prompt in one line."
    
    if not msg.text or not isinstance(msg.text, str) or not msg.text.strip():
        await msg.answer("Пожалуйста, введите текст запроса.")
        return
    if not system_prompt:
        system_prompt = ""
    
    try:
        prompt = await claude_replicate(msg.text, system_prompt)
    except Exception as e:
        await msg.answer("Извините, произошла ошибка при обработке запроса. Попробуйте еще раз.")
        return
    
    token_string = await get_active_model_token_string(msg.from_user.id)
    
    if not token_string:
        await msg.answer("Ошибка: модель не найдена. Обратитесь в поддержку.")
        return
    
    try:
        await start_generate_image(promts=[prompt]*num_image, userid=msg.from_user.id, token_string=token_string)
    except Exception as e:
        await msg.answer("Извините, произошла ошибка при запуске генерации. Попробуйте еще раз.")
        return   