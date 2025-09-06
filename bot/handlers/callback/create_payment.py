from aiogram import Router, F
from aiogram.types import CallbackQuery

from bot.keyboards.inline import payment_method_keyboard

from config import FIRST_PRICE, SECOND_PRICE, THIRD_PRICE, NEW_MODEL_PRICE

router = Router()


@router.callback_query(F.data.startswith("payment_") & ~F.data.startswith("payment_yookassa_") & ~F.data.startswith("payment_lavatop_"))
async def create_payment_message(callback: CallbackQuery):
    """Показывает выбор способа оплаты"""
    amount = int((callback.data.split("_"))[-1])

    await callback.message.answer(
        text=f"💳 <b>К оплате: {amount}₽</b>\n\nВыберите способ оплаты:",
        reply_markup=payment_method_keyboard(amount)
    )
    await callback.answer()
