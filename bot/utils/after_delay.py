from datetime import datetime, timedelta
import logging
import sys

# Настраиваем локальный логгер так, чтобы INFO шёл в stdout и не попадал в error.log
logger = logging.getLogger(__name__)
logger.setLevel(logging.WARNING)
if not logger.handlers:
    _h = logging.StreamHandler(stream=sys.stdout)
    _h.setLevel(logging.WARNING)
    _h.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s"))
    logger.addHandler(_h)
# Отключаем всплытие к root, чтобы не дублировалось в stderr
logger.propagate = False

# «Дожим»: первое и второе сообщение
DOZHIM_DELAY = timedelta(hours=2)      # через сколько часов «дожать»
DOZHIM_MISFIRE = 600                   # запас (сек) на горячий рестарт (10 мин)

# «Загрузите фото»: напоминания
UPLOAD_FIRST_DELAY = timedelta(hours=2)
UPLOAD_SECOND_DELAY = timedelta(days=1)
UPLOAD_MISFIRE = 3600                  # 1 ч

# Короткое напоминание о «оставшихся фото»
REM_PHOTOS_DELAY = 10                  # сек


from aiogram.types import Message, FSInputFile
from aiogram.fsm.context import FSMContext
import asyncio

from config import SECOND_PRICE, UPLOAD_REMINDERS_ENABLED
from bot_settings import bot, dp
from bot.utils.scheduler import scheduler               
from bot.utils.files import file_exists       

from bot.utils.states import PhotoUploadState
from bot.database.postgresql.select import check_purchase_access, check_model_exists
from bot.keyboards.inline import dozhim_keyboard

from bot.message.payments_msgs import (
    second_payment_message,
    third_payment_message,
)
from bot.message.requirement_upload_photo_message import (
    first_notification_upload_photo,
    second_notification_upload_photo,
)
from bot.message.other_msgs import waiting_remaining_photos_message
from aiogram.exceptions import TelegramForbiddenError

# ──────────────────────────────────────────────────────────────────────────────
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ВРЕМЕНИ
# ──────────────────────────────────────────────────────────────────────────────

def _now_local() -> datetime:
    """Текущее время в тайм‑зоне планировщика (Europe/Moscow)."""
    return datetime.now(tz=scheduler.timezone)

# ──────────────────────────────────────────────────────────────────────────────
# UTIL
# ──────────────────────────────────────────────────────────────────────────────

def _job_id(prefix: str, *parts) -> str:
    """Делаем читаемый и уникальный id задачи."""
    return f"{prefix}-{'-'.join(map(str, parts))}"



# ──────────────────────────────────────────────────────────────────────────────
# Блок «дожим»: 2 ч + 2 ч
# ──────────────────────────────────────────────────────────────────────────────
# Покупка по второму дожиму
async def _dozhim_second_job(chat_id: int, user_id: int, reply_to: int):
    if await check_purchase_access(chat_id):
        return

    try:
        await bot.send_message(
            chat_id=chat_id,
            # photo=FSInputFile("image/dozhim.png"),
            text=third_payment_message,
            disable_web_page_preview=True
            # reply_markup=dozhim_keyboard(amount=THIRD_PRICE),
        )
    except TelegramForbiddenError:
        logger.warning(f"Пользователь {chat_id} заблокировал бота. Сообщение DOZHIM_SECOND не отправлено.")
        return
    logger.debug(
        "%s - Отправлено сообщение DOZHIM_SECOND: userid=%s, текст=%s",
        datetime.now().isoformat(),
        user_id,
        third_payment_message,
    )



# Покупка по первому дожиму
async def _dozhim_first_job(chat_id: int, user_id: int, reply_to: int):
    if await check_purchase_access(chat_id):
        return

    # ставим вторую «дожимку» ещё через 2 ч
    scheduler.add_job(
        _dozhim_second_job,
        "date",
        id=_job_id("dozhim-2", chat_id, reply_to),
        run_date=_now_local() + DOZHIM_DELAY,
        replace_existing=True,
        misfire_grace_time=DOZHIM_MISFIRE,
        kwargs={"chat_id": chat_id, "user_id": user_id, "reply_to": reply_to},
    )

    try:
        await bot.send_photo(
            chat_id=chat_id,
            photo=FSInputFile("image/dozhim.png"),
            caption=second_payment_message,
            reply_markup=dozhim_keyboard(amount=SECOND_PRICE, user_id=user_id),
        )
    except TelegramForbiddenError:
        logger.info(f"Пользователь {user_id} заблокировал бота, пропускаем отправку фото")
        return
    except Exception as e:
        logger.error(f"Ошибка отправки фото пользователю {user_id}: {e}")
        return
    logger.debug(
        "%s - Отправлено сообщение DOZHIM_FIRST: userid=%s, текст=%s",
        datetime.now().isoformat(),
        user_id,
        second_payment_message,
    )


async def dozhim_after_delay(msg: Message):
    """Ставим задачу «дожать» через 2 часа."""
    scheduler.add_job(
        _dozhim_first_job,
        "date",
        id=_job_id("dozhim-1", msg.chat.id, msg.message_id),
        run_date=_now_local() + DOZHIM_DELAY,
        replace_existing=True,
        misfire_grace_time=DOZHIM_MISFIRE,
        kwargs={
            "chat_id": msg.chat.id,
            "user_id": msg.from_user.id,
            "reply_to": msg.message_id,
        },
    )


async def dozhim_second_after_delay(msg: Message):
    """Оставлено для совместимости: проксирует на планировщик."""
    scheduler.add_job(
        _dozhim_second_job,
        "date",
        id=_job_id("dozhim-2", msg.chat.id, msg.message_id),
        run_date=_now_local() + DOZHIM_DELAY,
        replace_existing=True,
        misfire_grace_time=DOZHIM_MISFIRE,
        kwargs={
            "chat_id": msg.chat.id,
            "user_id": msg.from_user.id,
            "reply_to": msg.message_id,
        },
    )


# ──────────────────────────────────────────────────────────────────────────────
# Блок «загрузите фото»: 2 ч + 24 ч
# ──────────────────────────────────────────────────────────────────────────────
async def _upload_second_job(chat_id: int, user_id: int):
    if not UPLOAD_REMINDERS_ENABLED:
        return
    if await file_exists(filename=f"{user_id}.zip") == True:
        return
    try:
        await bot.send_message(chat_id, second_notification_upload_photo)
    except TelegramForbiddenError:
        logger.info(f"Пользователь {user_id} заблокировал бота, пропускаем отправку сообщения")
        return
    except Exception as e:
        logger.error(f"Ошибка отправки сообщения пользователю {user_id}: {e}")
        return

    ctx = dp.fsm.get_context(           
        bot=bot,
        chat_id=int(user_id),
        user_id=int(user_id),
    )
    await ctx.set_state(PhotoUploadState.waiting_for_photos)

    logger.info(
        "%s - Отправлено напоминание UPLOAD_SECOND: userid=%s, текст=%s",
        datetime.now().isoformat(),
        user_id,
        second_notification_upload_photo,
    )


async def _upload_first_job(chat_id: int, user_id: int):
    if not UPLOAD_REMINDERS_ENABLED:
        return
    scheduler.add_job(
        _upload_second_job,
        "date",
        id=_job_id("upload-2", user_id),
        run_date=_now_local() + UPLOAD_SECOND_DELAY,
        replace_existing=True,
        misfire_grace_time=UPLOAD_MISFIRE,
        kwargs={"chat_id": chat_id, "user_id": user_id},
    )

    if await file_exists(filename=f"{user_id}.zip") == True:
        return
    
    try:
        await bot.send_message(chat_id, first_notification_upload_photo)
    except TelegramForbiddenError:
        logger.info(f"Пользователь {user_id} заблокировал бота, пропускаем отправку сообщения")
        return
    except Exception as e:
        logger.error(f"Ошибка отправки сообщения пользователю {user_id}: {e}")
        return

    ctx = dp.fsm.get_context(           
        bot=bot,
        chat_id=int(user_id),
        user_id=int(user_id),
    )
    await ctx.set_state(PhotoUploadState.waiting_for_photos)

    logger.info(
        "%s - Отправлено напоминание UPLOAD_FIRST: userid=%s, текст=%s",
        datetime.now().isoformat(),
        user_id,
        first_notification_upload_photo,
    )


async def send_photos_first(user_id: int):
    if not UPLOAD_REMINDERS_ENABLED:
        return
    scheduler.add_job(
        _upload_first_job,
        "date",
        id=_job_id("upload-1", user_id),
        run_date=_now_local() + UPLOAD_FIRST_DELAY,
        replace_existing=True,
        misfire_grace_time=UPLOAD_MISFIRE,
        kwargs={"chat_id": user_id, "user_id": user_id},
    )



# ──────────────────────────────────────────────────────────────────────────────
# Короткий 10‑секундный таймер (оставили через sleep)
# ──────────────────────────────────────────────────────────────────────────────
async def send_remaining_photos(user_id: int, state: FSMContext, remaining: int):
    await asyncio.sleep(REM_PHOTOS_DELAY)
    data = await state.get_data()
    if data.get("count", 0) < 10 and await state.get_state() == PhotoUploadState.waiting_for_photos:

        msg_text = waiting_remaining_photos_message.format(remaining=remaining)
        try:
            await bot.send_message(
                chat_id=user_id,
                text=msg_text,
            )
        except TelegramForbiddenError:
            logger.info(f"Пользователь {user_id} заблокировал бота, пропускаем отправку сообщения")
            return
        except Exception as e:
            logger.error(f"Ошибка отправки сообщения пользователю {user_id}: {e}")
            return

        logger.info(
            "%s - Отправлено напоминание REMAINING_PHOTOS: userid=%s, текст=%s",
            datetime.now().isoformat(),
            user_id,
            msg_text,
        )
