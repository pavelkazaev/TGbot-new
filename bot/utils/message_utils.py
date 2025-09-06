import asyncio
import logging
from typing import Optional, Union
from aiogram.types import Message, FSInputFile
from aiogram.exceptions import TelegramNetworkError, TelegramAPIError, TelegramRetryAfter
from bot_settings import bot
from bot.utils.files import log_error_to_db
from config import MESSAGE_TIMEOUT, PHOTO_TIMEOUT, MEDIA_GROUP_TIMEOUT, MAX_RETRIES, RETRY_DELAY_MAX

logger = logging.getLogger(__name__)


async def send_message_with_retry(
    chat_id: int,
    text: str,
    max_retries: int = MAX_RETRIES,
    timeout: int = MESSAGE_TIMEOUT,
    **kwargs
) -> Optional[Message]:
    """
    Отправляет сообщение с повторными попытками при ошибках сети.
    
    Args:
        chat_id: ID чата для отправки
        text: Текст сообщения
        max_retries: Максимальное количество попыток
        timeout: Таймаут в секундах
        **kwargs: Дополнительные параметры для bot.send_message
    
    Returns:
        Message объект или None при неудаче
    """
    for attempt in range(max_retries):
        try:
            logger.info(f"Попытка отправки сообщения {attempt + 1}/{max_retries} для пользователя {chat_id}")
            return await bot.send_message(
                chat_id=chat_id,
                text=text,
                request_timeout=timeout,
                **kwargs
            )
        except TelegramNetworkError as e:
            logger.warning(f"Сетевая ошибка при отправке сообщения (попытка {attempt + 1}/{max_retries}): {e}")
            if attempt < max_retries - 1:
                delay = min(2 ** attempt, RETRY_DELAY_MAX)  # Максимальная задержка из конфига
                logger.info(f"Ожидание {delay} секунд перед повторной попыткой")
                await asyncio.sleep(delay)
            else:
                logger.error(f"Не удалось отправить сообщение после {max_retries} попыток")
                await log_error_to_db(chat_id, f"Не удалось отправить сообщение после {max_retries} попыток: {e}", "message_utils.py/send_message_with_retry")
                return None
        except TelegramRetryAfter as e:
            wait_seconds = int(getattr(e, "retry_after", 1))
            logger.warning(f"Получен TelegramRetryAfter при отправке сообщения, ждём {wait_seconds} сек")
            await asyncio.sleep(wait_seconds)
        except TelegramAPIError as e:
            logger.error(f"Ошибка API Telegram: {e}")
            await log_error_to_db(chat_id, f"Ошибка API Telegram: {e}", "message_utils.py/send_message_with_retry")
            return None
        except Exception as e:
            logger.error(f"Неожиданная ошибка при отправке сообщения: {e}")
            await log_error_to_db(chat_id, f"Неожиданная ошибка при отправке сообщения: {e}", "message_utils.py/send_message_with_retry")
            return None
    
    return None


async def send_photo_with_retry(
    chat_id: int,
    photo: Union[str, FSInputFile],
    caption: Optional[str] = None,
    max_retries: int = MAX_RETRIES,
    timeout: int = PHOTO_TIMEOUT,  # Используем конфигурационный таймаут
    **kwargs
) -> Optional[Message]:
    """
    Отправляет фото с повторными попытками при ошибках сети.
    
    Args:
        chat_id: ID чата для отправки
        photo: Путь к файлу или FSInputFile объект
        caption: Подпись к фото
        max_retries: Максимальное количество попыток
        timeout: Таймаут в секундах
        **kwargs: Дополнительные параметры для bot.send_photo
    
    Returns:
        Message объект или None при неудаче
    """
    for attempt in range(max_retries):
        try:
            logger.info(f"Попытка отправки фото {attempt + 1}/{max_retries} для пользователя {chat_id}")
            return await bot.send_photo(
                chat_id=chat_id,
                photo=photo,
                caption=caption,
                request_timeout=timeout,
                **kwargs
            )
        except TelegramNetworkError as e:
            logger.warning(f"Сетевая ошибка при отправке фото (попытка {attempt + 1}/{max_retries}): {e}")
            if attempt < max_retries - 1:
                delay = min(2 ** attempt, RETRY_DELAY_MAX)  # Максимальная задержка из конфига
                logger.info(f"Ожидание {delay} секунд перед повторной попыткой")
                await asyncio.sleep(delay)
            else:
                logger.error(f"Не удалось отправить фото после {max_retries} попыток")
                await log_error_to_db(chat_id, f"Не удалось отправить фото после {max_retries} попыток: {e}", "message_utils.py/send_photo_with_retry")
                return None
        except TelegramRetryAfter as e:
            wait_seconds = int(getattr(e, "retry_after", 1))
            logger.warning(f"Получен TelegramRetryAfter при отправке фото, ждём {wait_seconds} сек")
            await asyncio.sleep(wait_seconds)
        except TelegramAPIError as e:
            logger.error(f"Ошибка API Telegram: {e}")
            await log_error_to_db(chat_id, f"Ошибка API Telegram: {e}", "message_utils.py/send_photo_with_retry")
            return None
        except Exception as e:
            logger.error(f"Неожиданная ошибка при отправке фото: {e}")
            await log_error_to_db(chat_id, f"Неожиданная ошибка при отправке фото: {e}", "message_utils.py/send_photo_with_retry")
            return None
    
    return None


async def send_media_group_with_retry(
    chat_id: int,
    media_group,
    max_retries: int = MAX_RETRIES,
    timeout: int = MEDIA_GROUP_TIMEOUT,  # Используем конфигурационный таймаут
    **kwargs
) -> Optional[list]:
    """
    Отправляет медиа-группу с повторными попытками при ошибках сети.
    
    Args:
        chat_id: ID чата для отправки
        media_group: Медиа-группа для отправки
        max_retries: Максимальное количество попыток
        timeout: Таймаут в секундах
        **kwargs: Дополнительные параметры для bot.send_media_group
    
    Returns:
        Список Message объектов или None при неудаче
    """
    for attempt in range(max_retries):
        try:
            logger.info(f"Попытка отправки медиа-группы {attempt + 1}/{max_retries} для пользователя {chat_id}")
            return await bot.send_media_group(
                chat_id=chat_id,
                media=media_group,
                request_timeout=timeout,
                **kwargs
            )
        except TelegramNetworkError as e:
            logger.warning(f"Сетевая ошибка при отправке медиа-группы (попытка {attempt + 1}/{max_retries}): {e}")
            if attempt < max_retries - 1:
                delay = min(2 ** attempt, RETRY_DELAY_MAX)  # Максимальная задержка из конфига
                logger.info(f"Ожидание {delay} секунд перед повторной попыткой")
                await asyncio.sleep(delay)
            else:
                logger.error(f"Не удалось отправить медиа-группу после {max_retries} попыток")
                await log_error_to_db(chat_id, f"Не удалось отправить медиа-группу после {max_retries} попыток: {e}", "message_utils.py/send_media_group_with_retry")
                return None
        except TelegramRetryAfter as e:
            wait_seconds = int(getattr(e, "retry_after", 1))
            logger.warning(f"Получен TelegramRetryAfter при отправке медиа-группы, ждём {wait_seconds} сек")
            await asyncio.sleep(wait_seconds)
        except TelegramAPIError as e:
            logger.error(f"Ошибка API Telegram: {e}")
            await log_error_to_db(chat_id, f"Ошибка API Telegram: {e}", "message_utils.py/send_media_group_with_retry")
            return None
        except Exception as e:
            logger.error(f"Неожиданная ошибка при отправке медиа-группы: {e}")
            await log_error_to_db(chat_id, f"Неожиданная ошибка при отправке медиа-группы: {e}", "message_utils.py/send_media_group_with_retry")
            return None
    
    return None 