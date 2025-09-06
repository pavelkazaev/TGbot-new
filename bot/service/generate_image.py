import logging

from aiogram.utils.media_group import MediaGroupBuilder
from aiogram.exceptions import TelegramForbiddenError
from uuid import uuid4
from datetime import datetime

from bot_settings import bot

from bot.database.redis.redis_storage import delete_user_field
from bot.utils.message_utils import send_photo_with_retry, send_media_group_with_retry
from config import MAX_RETRIES, PHOTO_TIMEOUT, MEDIA_GROUP_TIMEOUT

from replicate_api.replicate_flux_lora_api import ReplicateModelManager
from bot.database.postgresql.select import get_active_model
from bot.database.redis.redis_storage import set_user_data
from bot.utils.files import log_error_to_db


logger = logging.getLogger("generate_image")
logger.setLevel(logging.INFO)                    
if not logger.handlers:                          
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter(
        "[%(asctime)s] [%(levelname)s] %(message)s"))
    logger.addHandler(_h)


async def start_generate_image(promts: list, userid: int, token_string: str, title: str = None):
    from bot.database.redis.redis_storage import get_user_data
    from bot.utils.settings import get_user_aspect_ratio
    
    manager = ReplicateModelManager()

    model_version = await get_active_model(userid)
    model_version = (model_version.split(":"))[-1]

    generations_id = str(uuid4())

    # Получаем выбранное разрешение пользователя
    aspect_ratio = await get_user_aspect_ratio(userid)
    
    # Сохраняем метаданные в Redis
    await set_user_data(key=generations_id, field="num_image", value=len(promts), ex=None)
    await set_user_data(key=model_version, field="userid", value=userid, ex=None)
    await set_user_data(key=generations_id, field="title_for_generation", value=title, ex=None)
    
    logger.info(f"Начинаем генерацию {len(promts)} изображений для пользователя {userid}, generations_id={generations_id}")
    
    for i, prompt in enumerate(promts, 1):
        # Просто запускаем в фоне — не ждём
        logger.info(f"Отправляем запрос {i}/{len(promts)} для пользователя {userid}, generations_id={generations_id}")
        manager.generate_images(model_version=model_version, prompt=prompt, generations_id=generations_id, token_string=token_string, aspect_ratio=aspect_ratio)


async def send_images(images: list, userid: int, title: str):
    try:
        logging.info("userid=%s\nimages=%s\ntitle=%s\ndatetime=%s", userid, images, title, datetime.now())
        caption = """📸 <a href="https://t.me/clickpick_ai_bot">Сделано в КликПик</a>"""

        if title is not None:
            caption = f"""🎲 Твоё случайное творение готово!\n\n🖼 "{title}"\n\n📸 <a href="https://t.me/clickpick_ai_bot">Сделано в КликПик</a>"""
            logging.info(f"Отправляем одно фото пользователю {userid} с заголовком: {title}")
            
            # Используем send_photo_with_retry для надежной отправки
            result = await send_photo_with_retry(
                chat_id=userid, 
                photo=images[0], 
                caption=caption,
                max_retries=MAX_RETRIES,
                timeout=PHOTO_TIMEOUT
            )
            
            if result is None:
                logging.error(f"Не удалось отправить фото пользователю {userid} после всех попыток")
                await log_error_to_db(userid, "Не удалось отправить фото после всех попыток", "generate_image.py/send_images")
                return
            else:
                logging.info(f"Фото успешно отправлено пользователю {userid}")

            await delete_user_field(
                key=int(userid),
                field="title_for_generation"
            )
            return

        logging.info(f"Отправляем группу из {len(images)} фото пользователю {userid}")
        media_group = MediaGroupBuilder(caption=caption)
        for url in images:
            media_group.add_photo(media=url)
        
        # Используем send_media_group_with_retry для надежной отправки
        result = await send_media_group_with_retry(
            chat_id=userid,
            media_group=media_group.build(),
            max_retries=MAX_RETRIES,
            timeout=MEDIA_GROUP_TIMEOUT
        )
        
        if result is None:
            logging.error(f"Не удалось отправить медиа-группу пользователю {userid} после всех попыток")
            await log_error_to_db(userid, "Не удалось отправить медиа-группу после всех попыток", "generate_image.py/send_images")
            return
        else:
            logging.info(f"Медиа-группа успешно отправлена пользователю {userid}")
    except TelegramForbiddenError:
        logger.info(f"Пользователь {userid} заблокировал бота, пропускаем отправку изображений")
        return
    except Exception as e:
        await log_error_to_db(userid, f"Ошибка отправки изображений пользователю: {e}", "generate_image.py/send_images")
        logging.error(f"Ошибка отправки изображений пользователю {userid}: {e}")
        raise