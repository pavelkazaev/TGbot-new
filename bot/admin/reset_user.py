import logging
from datetime import datetime
from aiogram import Router
from aiogram.types import Message
from aiogram.filters import Command, CommandObject
from aiogram.exceptions import TelegramNetworkError

from bot.database.postgresql.delete import delete_user_data
from bot.database.postgresql.insert import insert_advertisement
from bot.utils.message_utils import send_message_with_retry
from bot_settings import bot

from config import ADMIN

router = Router()
logger = logging.getLogger(__name__)


# Старая команда checkuser удалена - теперь используется новая версия с инлайн-кнопками


# Старая команда resetuser удалена - теперь используется новая версия с инлайн-кнопками
