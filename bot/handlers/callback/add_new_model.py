from aiogram import Router, F
from aiogram.types import CallbackQuery

from bot.message.models_msgs import add_new_model_message
from bot.keyboards.inline import proceed_to_payment
from config import NEW_MODEL_PRICE


router = Router()


@router.callback_query(F.data == "add_new_model")
async def add_new_model(callback: CallbackQuery):
    await callback.message.answer(
        text=add_new_model_message,
        reply_markup=proceed_to_payment(NEW_MODEL_PRICE)
    )
    await callback.answer()


