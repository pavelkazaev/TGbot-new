import json

from aiogram import Router, F
from aiogram.types import CallbackQuery
from aiogram.fsm.context import FSMContext

from bot.keyboards.inline import select_number_photos

from bot.database.redis.redis_storage import set_user_data

from bot.database.postgresql.select import get_gender_model, get_balance, get_active_model_token_string
from bot.database.postgresql.update import update_balance

from bot.service.generate_image import start_generate_image
from replicate_api.claude_helper import claude_replicate
from bot.utils.files import log_error_to_db
from bot.utils.states import GodModeState


router = Router()


async def check_and_clear_god_mode(state: FSMContext) -> bool:
    """Проверяет, есть ли активное состояние режима творца, и очищает его"""
    current_state = await state.get_state()
    if current_state == GodModeState.waiting_for_prompt:
        await state.clear()
        return True
    return False


@router.callback_query(F.data=="random_creation")
async def start_random_creation(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    
    # Проверяем и очищаем режим творца
    await check_and_clear_god_mode(state)
    
    gender = await get_gender_model(callback.from_user.id)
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
    
    num_image = 1
    if generation_balance < num_image:
        num_image = generation_balance
    
    await update_balance(
        userid=callback.from_user.id,
        amount=num_image,
        plus=False
    ) 
    
    await callback.message.answer(
        text="""
<i>Принял</i>! 🔥
Твоя генерация в работе — займёт около 1 минуты.
"""
    )
    if gender == "🤵‍♂️ Парень":
        system_prompt = "You are a prompt translator and enhancer for a neural network that generates male images using a LoRA model in FLUX (via Replicate). The user provides a scene description in Russian or English. If the input is in Russian, first translate it into clear and natural English. If the description is short, vague, or lacks visual detail, expand it into a rich, visually detailed prompt assuming the subject is a man. Add setting, action, clothing, lighting, and atmosphere. If the input is already detailed and well-written, do not change it. The generated image must always show the man's face fully visible and unobstructed. Helmets, masks, glasses, or other accessories are allowed but must not hide or distort the face — they should be positioned so the face remains open and clearly recognizable. The man should look directly into the camera or slightly to the side, never turned away or in profile. Facial expressions must stay neutral or very subtle, allowing only slight natural variations that preserve the model's original facial features. No wide smiles, exaggerated emotions, or expressions that change the appearance of the face are allowed. Default framing is portrait or up to the knees; distant shots are allowed only if explicitly requested. NSFW content, nudity, or sexually explicit images are strictly forbidden. Return only the final English prompt in one line."
    if gender == "👩 Девушка":
        system_prompt = "You are a prompt translator and enhancer for a neural network that generates female images using a LoRA model in FLUX (via Replicate). The user provides a scene description in Russian or English. If the input is in Russian, first translate it into clear and natural English. If the description is short, vague, or lacks visual detail, expand it into a rich, visually detailed prompt assuming the subject is a woman. Add setting, action, clothing, lighting, and atmosphere. If the input is already detailed and well-written, do not change it. The generated image must always show the woman's face fully visible and unobstructed. Helmets, masks, glasses, or other accessories are allowed but must not hide or distort the face — they should be positioned so the face remains open and clearly recognizable. The woman should look directly into the camera or slightly to the side, never turned away or in profile. Facial expressions must stay neutral or very subtle, allowing only slight natural variations that preserve the model's original facial features. No wide smiles, exaggerated emotions, or expressions that change the appearance of the face are allowed. Default framing is portrait or up to the knees; distant shots are allowed only if explicitly requested. NSFW content, nudity, or sexually explicit images are strictly forbidden. Return only the final English prompt in one line."
    
    prompt = await claude_replicate("случайная генерация", system_prompt)
    token_string = await get_active_model_token_string(callback.from_user.id)
    await start_generate_image(promts=[prompt]*num_image, userid=callback.from_user.id, token_string=token_string) 