from aiogram import Router, F
from aiogram.types import Message
from aiogram.filters import Command
from datetime import datetime
from bot.database.postgresql.insert import insert_support_request
from config import ADMIN

router = Router()


@router.message(Command("test_support"))
async def test_support(msg: Message):
    """Тестовая команда для записи обращения в поддержку"""
    if msg.from_user.id not in ADMIN:
        return
    
    # Записываем тестовое обращение в поддержку
    test_message = f"Тестовое обращение от {msg.from_user.username or msg.from_user.id}"
    await insert_support_request(
        userid=msg.from_user.id,
        message_text=test_message,
        date=datetime.now()
    )
    
    await msg.answer("✅ Тестовое обращение в поддержку записано!")
