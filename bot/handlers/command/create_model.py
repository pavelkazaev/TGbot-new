import asyncio
import logging
from datetime import datetime
from pathlib import Path

from aiogram import Router, F, Bot
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, FSInputFile

from bot.database.postgresql.select import check_purchase_access, advertisement_exists
from bot.utils.after_delay import send_photos_first
from bot.service.model import model_start_training_access

from bot.keyboards.inline import proceed_to_payment

from bot.utils.files import cleanup_temp_files, prepare_dataset
from bot.utils.after_delay import send_remaining_photos
from bot.utils.states import PhotoUploadState
from bot.utils.middleware import AlbumMiddleware
from bot.utils.after_delay import dozhim_after_delay

from bot.message.requirement_upload_photo_message import first_upload_photo_message
from bot.message.payments_msgs import first_payment_message

from bot_settings import bot
from config import FIRST_PRICE

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)

router = Router()
router.message.middleware(AlbumMiddleware())

reminder_tasks = {}

# Просим пользователя загрузить 10 своих фото, чтобы начать обучение модели
async def start_upload(state: FSMContext, userid):
    temp_dir = Path(f"temp/{userid}")

    if temp_dir.exists():
        await cleanup_temp_files(temp_dir)

    temp_dir.mkdir(parents=True, exist_ok=True)

    await state.set_state(PhotoUploadState.waiting_for_photos)
    await state.update_data(
        temp_dir=str(temp_dir),
        files=[],
        count=0,
        model_info=None,
    )
    asyncio.create_task(send_photos_first(int(userid)))
    await bot.send_photo(
        chat_id=userid,
        photo=FSInputFile("image/instruction.png"),
        caption=first_upload_photo_message
    )

@router.message(PhotoUploadState.waiting_for_photos, F.media_group_id)
async def handle_media_group(msg: Message, album: list[Message], state: FSMContext, bot: Bot):
    photos = []
    for message in album:
        if message.photo:
            photos.append(message.photo[-1])
        elif (
            message.document
            and message.document.mime_type
            and message.document.mime_type.startswith("image/")
        ):
            photos.append(message.document)

    if photos:
        await handle_photos(msg, photos, bot, state)

@router.message(PhotoUploadState.waiting_for_photos, F.photo)
async def handle_single_photo(msg: Message, state: FSMContext, bot: Bot):
    await handle_photos(msg, [msg.photo[-1]], bot, state)

@router.message(PhotoUploadState.waiting_for_photos, F.document)
async def handle_single_document(msg: Message, state: FSMContext, bot: Bot):
    doc = msg.document
    if doc and doc.mime_type and doc.mime_type.startswith("image/"):
        await handle_photos(msg, [doc], bot, state)

async def handle_photos(msg: Message, photos: list, bot: Bot, state: FSMContext):
    data = await state.get_data()
    
    # Простая проверка на случай отсутствия ключей
    if 'count' not in data:
        data['count'] = 0
    if 'files' not in data:
        data['files'] = []
    if 'temp_dir' not in data:
        temp_dir = Path(f"temp/{msg.from_user.id}")
        temp_dir.mkdir(parents=True, exist_ok=True)
        data['temp_dir'] = str(temp_dir)
        await state.update_data(temp_dir=str(temp_dir))
    
    remaining = 10 - data['count']

    for media in photos[:remaining]:
        file_id = media.file_id

        if hasattr(media, "file_name") and media.file_name:
            ext = Path(media.file_name).suffix or ".jpg"
        else:
            ext = ".jpg"

        current_count = data['count']
        if current_count >= 10:
            break

        telegram_file = await bot.get_file(file_id)
        file_path = Path(data['temp_dir']) / f"photo_{current_count + 1}{ext}"
        await bot.download_file(telegram_file.file_path, file_path)

        await state.update_data(
            files=[*data['files'], file_path],
            count=current_count + 1
        )
        data = await state.get_data()

    # Обновляем данные после обработки
    data = await state.get_data()
    remaining = 10 - data['count']
    
    if remaining > 0:
        if task := reminder_tasks.get(msg.from_user.id):
            task.cancel()

        reminder_tasks[msg.from_user.id] = asyncio.create_task(
            send_remaining_photos(msg.from_user.id, state, remaining)
        )
        await msg.answer(f"✅ Получено {data['count']} фото. Осталось: {remaining}")
    else:
        userid = msg.from_user.id
        temp_dir = Path("/home/photo_dataset")

        await prepare_dataset(data['files'], userid, temp_dir)

        await state.clear()
        await finalize_upload(msg=msg, userid=userid)

# Отправка сообщения с ссылкой на оплату доступа или сразу запускает генерацию, если уже оплачен
async def finalize_upload(msg: Message, userid: int):
    try:
        if not await check_purchase_access(userid):
            asyncio.create_task(dozhim_after_delay(msg))

            price = FIRST_PRICE

            try:
                # Проверяем бесплатный доступ по userid
                if await advertisement_exists(userid):
                    price = 1
            except Exception as e:
                logging.exception("Ошибка при проверке рекламы: %s", e)

            await msg.answer_photo(
                photo=FSInputFile("image/payment.png"),
                caption=first_payment_message,
                reply_markup=proceed_to_payment(price),
            )
        else:
            await model_start_training_access(userid)

    except Exception as e:
        logging.exception("Ошибка в finalize_upload: %s", e)
