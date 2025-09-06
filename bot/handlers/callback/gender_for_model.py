from aiogram import Router, F
from aiogram.types import CallbackQuery
from aiogram.fsm.context import FSMContext

from bot.database.postgresql.select import check_model_exists
from bot.handlers.command.create_model import start_upload, finalize_upload
from bot.database.redis.redis_storage import set_user_data

router = Router()

@router.callback_query(F.data.startswith("gender_"))
async def save_model_gender(callback: CallbackQuery, state: FSMContext):
    gender = "🤵‍♂️ Парень" if callback.data == "gender_boy" else "👩 Девушка"
    await set_user_data(
        key=callback.from_user.id,
        field="gender",
        value=gender,
        ex=None
    )

    await callback.answer()

    # if await check_model_exists(callback.from_user.id):
    #     await finalize_upload(callback.message, callback.from_user.id)
    #     return
    
    await start_upload(state, callback.from_user.id)
    