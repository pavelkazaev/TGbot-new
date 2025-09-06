import logging
from datetime import datetime
from aiogram import Router
from aiogram.types import Message
from aiogram.filters import Command, CommandObject
from aiogram.exceptions import TelegramNetworkError

from bot.database.postgresql.insert import insert_advertisement
from bot.utils.message_utils import send_message_with_retry

from config import ADMIN

# Если планируется сохранять данные о рекламе в БД,
# раскомментируйте нужный import и вызов функции ниже
# from bot.database.postgresql.insert import insert_advertisement

router = Router()
logger = logging.getLogger(__name__)


# Старая команда add_advs удалена - теперь используется новая версия с инлайн-кнопками