import random
import string
from datetime import datetime
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from bot.database.postgresql.insert import insert_ad_link
from bot.keyboards.admin_keyboard import admin_back_keyboard

from config import ADMIN


router = Router()


class CreateAdLinkStates(StatesGroup):
    waiting_for_link_name = State()


@router.callback_query(F.data == "admin_create_ad_link")
async def admin_create_ad_link_menu(callback: CallbackQuery, state: FSMContext):
    """Меню создания рекламной ссылки"""
    if callback.from_user.id not in ADMIN:
        await callback.answer("❌ У вас нет доступа к админ-панели")
        return
    
    await state.set_state(CreateAdLinkStates.waiting_for_link_name)
    
    text = "🔗 <b>Создать рекламную ссылку</b>\n\nВведите название для рекламной ссылки:"
    
    await callback.message.edit_text(
        text,
        reply_markup=admin_back_keyboard()
    )


@router.message(CreateAdLinkStates.waiting_for_link_name)
async def admin_handle_link_name(msg: Message, state: FSMContext):
    """Обработка названия рекламной ссылки"""
    if msg.from_user.id not in ADMIN:
        return
    
    link_name = msg.text.strip()
    
    if not link_name:
        await msg.answer("❌ Ошибка: название не может быть пустым")
        return
    
    # Генерируем уникальную строку из 6 случайных символов (буквы и цифры)
    link_code = ''.join(random.choices(string.ascii_letters + string.digits, k=6))

    # Сохраняем в базу: userid, текст и сгенерированный код
    try:
        await insert_ad_link(
            userid=msg.from_user.id,
            link=link_code,
            name=link_name,
            date=datetime.now()
        )
        
        await msg.answer(
            f"✅ Рекламная ссылка создана успешно!\n\n"
            f"Название: {link_name}\n"
            f"Ссылка: <code>https://t.me/clickpick_ai_bot?start={link_code}</code>"
        )
        
    except Exception as e:
        await msg.answer(f"❌ Ошибка при создании ссылки: {e}")
    
    await state.clear()


@router.message(Command("create_ad_link"))
async def create_ad_link(msg: Message, command: CommandObject):
    if msg.from_user.id in ADMIN:
        # Получаем текстовый параметр команды через CommandObject
        args: str = (command.args or "").strip()
        if not args:
            await msg.reply(
                "Пожалуйста, укажите текст после команды, например: /create_ad_link имя ссылки"
            )
            return

        # Генерируем уникальную строку из 6 случайных символов (буквы и цифры)
        link_code = ''.join(random.choices(string.ascii_letters + string.digits, k=6))

        # Сохраняем в базу: userid, текст и сгенерированный код
        try:
            await insert_ad_link(
                userid=msg.from_user.id,
                link=link_code,
                name=args,
                date=datetime.now()
            )
        except Exception as e:
            # Логируем ошибку при необходимости
            await msg.answer(f"Не удалось сохранить ссылку: {e}")
            return

        # Отправляем пользователю результат
        await msg.answer(
            f"Ваша рекламная ссылка:\n\n<code>https://t.me/clickpick_ai_bot?start={link_code}</code>"
        )
