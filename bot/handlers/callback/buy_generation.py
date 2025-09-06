from aiogram import Router, F
from aiogram.types import CallbackQuery

from bot.keyboards.inline_factory import BuyPhoto
from bot.keyboards.inline import payment_method_keyboard, select_number_photos
from bot.payments.yookassa import create_payment

from bot.database.postgresql.select import get_balance
from bot.message.other_msgs import buy_generation_message

from config import FIRST_BUY_PHOTO_PRICE, SECOND_BUY_PHOTO_PRICE, THIRD_BUY_PHOTO_PRICE, FOURTH_BUY_PHOTO_PRICE


router = Router()

@router.callback_query(BuyPhoto.filter())
async def choice_count_generations(callback: CallbackQuery, callback_data: BuyPhoto):
    price = callback_data.value
    count_generations = 0
    if price == FIRST_BUY_PHOTO_PRICE:
        count_generations = 10
    if price == SECOND_BUY_PHOTO_PRICE:
        count_generations = 30
    if price == THIRD_BUY_PHOTO_PRICE:
        count_generations = 100
    if price == FOURTH_BUY_PHOTO_PRICE:
        count_generations = 500
    if price != FIRST_BUY_PHOTO_PRICE and price != SECOND_BUY_PHOTO_PRICE and price != THIRD_BUY_PHOTO_PRICE and price != FOURTH_BUY_PHOTO_PRICE:
        generation_balance = await get_balance(callback.from_user.id)
        await callback.message.answer(
            text=buy_generation_message.format(generation_balance=generation_balance),
            reply_markup=select_number_photos()
        )
        await callback.answer()
        return

    await callback.message.answer(
        text=f"💳 <b>К оплате: {price}₽</b>\n\nКоличество генераций: {count_generations}\n\nВыберите способ оплаты:",
        reply_markup=payment_method_keyboard(price)
    )
    await callback.answer()