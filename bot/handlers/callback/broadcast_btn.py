from aiogram import Router, F
from aiogram.types import CallbackQuery, FSInputFile

from bot.handlers.message.main_menu import generations

from bot.database.postgresql.select import check_model_exists, get_balance

from bot.keyboards.inline import manual_keyboard, select_number_photos

from bot.message.manual_msgs import first_manual_message
from bot.message.other_msgs import generation_balance_message


router = Router()


@router.callback_query(F.data == "generations")
async def generations_broadcast(callback: CallbackQuery):
    await generations(callback.message, callback.from_user.id)
    await callback.answer()


@router.callback_query(F.data == "try")
async def try_broadcast(callback: CallbackQuery):
    if await check_model_exists(callback.from_user.id) == False:
        await callback.message.answer_photo(
            photo=FSInputFile("image/manual_step_1.png"),
            caption=first_manual_message,
            reply_markup=manual_keyboard(2)
        )
        await callback.answer()
        return
    
    generation_balance = await get_balance(callback.from_user.id)
    # Отправляем сообщение о балансе
    if generation_balance >= 0:
        await callback.message.answer(
            text=generation_balance_message.format(generation_balance=generation_balance),
            reply_markup=select_number_photos()
        )
    await callback.answer()