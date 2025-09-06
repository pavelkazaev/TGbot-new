from aiogram import Router
from aiogram.types import Message
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext

from bot.database.postgresql.select import check_model_exists
from bot.handlers.command.start import start
from bot.keyboards.reply import main_menu_kb_with_admin

router = Router()


@router.message(Command("menu"))
async def send_main_menu(msg: Message, state: FSMContext):
    if await check_model_exists(msg.from_user.id) == False:
        await start(msg)
        return
    
    await msg.answer("Главное меню", reply_markup=main_menu_kb_with_admin(msg.from_user.id))
