from aiogram import Router, F
from aiogram.types import CallbackQuery, FSInputFile

from bot.keyboards.inline import manual_keyboard

from bot.database.postgresql.select import check_purchase_access, check_model_exists

from bot.keyboards.inline import manual_keyboard, choice_gender_for_model

from bot.message.manual_msgs import first_manual_message, second_manual_message
from bot.message.other_msgs import choice_gender_for_model_message
from bot.message.manual_msgs import instructions_creator_mode_message


router = Router()


@router.callback_query(F.data=="manuals")
async def start_manuals(callback: CallbackQuery):
    await callback.message.answer_photo(
            photo=FSInputFile("image/manual_step_1.png"),
            caption=first_manual_message,
            reply_markup=manual_keyboard(2)
    ) 
    await callback.answer()


@router.callback_query(F.data=="manual_step_2")
async def manual_step_2(callback: CallbackQuery):
    await callback.message.answer_photo(
        photo=FSInputFile("image/manual_step_2.png"),
        caption=second_manual_message,
        reply_markup=manual_keyboard(3)
    )
    await callback.answer()


@router.callback_query(F.data=="manual_step_3")
async def manual_step_3(callback: CallbackQuery):
    if await check_purchase_access(callback.from_user.id) == False or await check_model_exists(callback.from_user.id) == False:
        await callback.message.answer(
            text=choice_gender_for_model_message,
            reply_markup=choice_gender_for_model()
        )
    await callback.answer()


@router.callback_query(F.data=="instructions_creator_mode")
async def instructions_creator_mode(callback: CallbackQuery):
    await callback.message.answer(
        text=instructions_creator_mode_message
    )
    await callback.answer()