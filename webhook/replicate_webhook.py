import logging
import sys
from fastapi import APIRouter, Request, BackgroundTasks, Query
import asyncio
from datetime import datetime, timedelta

from bot.database.redis.redis_storage import get_user_data, set_user_data, delete_user_field
from bot.service.model import model_successfully_trained
from bot.service.generate_image import send_images
from bot.utils.files import log_error_to_db
from config import WEBHOOK_DUPLICATE_TTL


logger = logging.getLogger("replicate_webhook")
logger.setLevel(logging.INFO)                    
if not logger.handlers:                          
    _h = logging.StreamHandler(stream=sys.stdout)
    _h.setFormatter(logging.Formatter(
        "[%(asctime)s] [%(levelname)s] %(message)s"))
    logger.addHandler(_h)
logger.propagate = False

router = APIRouter()

# Словарь для отслеживания последних webhook'ов (в продакшене лучше использовать Redis)
_webhook_cache = {}

async def is_duplicate_webhook(webhook_id: str, data_hash: str, ttl_seconds: int = WEBHOOK_DUPLICATE_TTL) -> bool:
    """
    Проверяет, является ли webhook дублирующимся.
    
    Args:
        webhook_id: Уникальный идентификатор webhook'а
        data_hash: Хеш данных webhook'а
        ttl_seconds: Время жизни записи в секундах
    
    Returns:
        True если webhook дублирующийся, False если новый
    """
    current_time = datetime.now()
    
    # Очищаем старые записи
    expired_keys = [k for k, v in _webhook_cache.items() 
                   if current_time - v['timestamp'] > timedelta(seconds=ttl_seconds)]
    for key in expired_keys:
        del _webhook_cache[key]
    
    # Проверяем дублирование
    cache_key = f"{webhook_id}_{data_hash}"
    if cache_key in _webhook_cache:
        logger.warning(f"Обнаружен дублирующийся webhook: {webhook_id}, cache_key={cache_key}")
        return True
    
    # Сохраняем новый webhook
    _webhook_cache[cache_key] = {
        'timestamp': current_time,
        'data_hash': data_hash
    }
    
    logger.info(f"Новый webhook сохранен: {webhook_id}, cache_key={cache_key}, cache_size={len(_webhook_cache)}")
    return False


# ──────────────────────────────────────────────────────────────────────────────
# Watchdog: повторная попытка отправки через 45с, максимум 2 попытки
# ──────────────────────────────────────────────────────────────────────────────
async def _schedule_watchdog(gen_id: str, userid: int):
    try:
        sched_key = f"gen:{gen_id}:watchdog_scheduled"
        if await get_user_data(key=sched_key, field="v"):
            return
        # помечаем, что сторожок запланирован (10 минут TTL)
        await set_user_data(key=sched_key, field="v", value=1, ex=600)
        asyncio.create_task(_run_watchdog(gen_id=gen_id, userid=userid))
    except Exception as e:
        logger.error(f"Watchdog schedule error for {gen_id}: {e}")


async def _run_watchdog(gen_id: str, userid: int):
    try:
        logger.info(f"Watchdog запущен для gen_id={gen_id}, userid={userid}")
        max_attempts = 2
        delay_seconds = 45
        for attempt in range(1, max_attempts + 1):
            await asyncio.sleep(delay_seconds)
            logger.info(f"Watchdog попытка {attempt}/{max_attempts} для gen_id={gen_id}")

            sent_key = f"gen:{gen_id}:sent_done"
            in_progress_key = f"gen:{gen_id}:sent_in_progress"

            if await get_user_data(key=sent_key, field="v"):
                logger.info(f"Watchdog: sent_done already set for {gen_id}, exiting")
                return
            if await get_user_data(key=in_progress_key, field="v"):
                logger.info(f"Watchdog: in_progress for {gen_id}, skip attempt {attempt}")
                # Логируем срабатывание watchdog в базу ошибок
                try:
                    await log_error_to_db(
                        userid=int(userid), 
                        err_text=f"Watchdog: in_progress for {gen_id}, skip attempt {attempt}", 
                        err_module="replicate_webhook.py/_run_watchdog"
                    )
                except Exception as e:
                    logger.error(f"Failed to log watchdog event to DB: {e}")
                # ждём следующий цикл, не дублируем отправку
                continue

            # Собираем изображения из текущего gen_id или последнего gen для юзера
            images = await get_user_data(key=gen_id, field="images") or []
            title = await get_user_data(key=gen_id, field="title_for_generation")
            if not images:
                last_gen = await get_user_data(key=f"user:{userid}:last_gen", field="id")
                if last_gen:
                    images = await get_user_data(key=last_gen, field="images") or []
                    if title is None:
                        title = await get_user_data(key=last_gen, field="title_for_generation")

            if not images:
                logger.warning(f"Watchdog: no images found to send for gen={gen_id}, attempt={attempt}")
                # Логируем срабатывание watchdog в базу ошибок
                try:
                    await log_error_to_db(
                        userid=int(userid), 
                        err_text=f"Watchdog: no images found to send for gen={gen_id}, attempt={attempt}", 
                        err_module="replicate_webhook.py/_run_watchdog"
                    )
                except Exception as e:
                    logger.error(f"Failed to log watchdog event to DB: {e}")
                continue

            # Пытаемся отправить
            try:
                await set_user_data(key=in_progress_key, field="v", value=1, ex=120)
                await send_images(images=images, userid=int(userid), title=title)
                await set_user_data(key=sent_key, field="v", value=1, ex=3600)
                logger.info(f"Watchdog: resend success for gen={gen_id} on attempt {attempt}")
                # Логируем успешное срабатывание watchdog в базу ошибок
                try:
                    await log_error_to_db(
                        userid=int(userid), 
                        err_text=f"Watchdog: resend success for gen={gen_id} on attempt {attempt}", 
                        err_module="replicate_webhook.py/_run_watchdog"
                    )
                except Exception as e:
                    logger.error(f"Failed to log watchdog event to DB: {e}")
                return
            except Exception as e:
                logger.error(f"Watchdog: resend error on attempt {attempt} for gen={gen_id}: {e}")
                # Логируем ошибку watchdog в базу ошибок
                try:
                    await log_error_to_db(
                        userid=int(userid), 
                        err_text=f"Watchdog: resend error on attempt {attempt} for gen={gen_id}: {e}", 
                        err_module="replicate_webhook.py/_run_watchdog"
                    )
                except Exception as log_e:
                    logger.error(f"Failed to log watchdog error to DB: {log_e}")
            finally:
                await delete_user_field(key=in_progress_key, field="v")

        # Если дошли сюда — 2 попытки исчерпаны
        cause = (
            f"Watchdog: photos were not delivered after {max_attempts} attempts for gen={gen_id}, userid={userid}. "
            f"Possible causes: unstable network, Telegram API errors, or media group constraints."
        )
        logger.error(cause)
        try:
            await log_error_to_db(userid=int(userid), err_text=cause, err_module="replicate_webhook.py/_run_watchdog")
        except Exception:
            pass

        # Отправляем частично загруженные фото (fallback по вашей логике)
        try:
            images = await get_user_data(key=gen_id, field="images") or []
            title = await get_user_data(key=gen_id, field="title_for_generation")
            if not images:
                last_gen = await get_user_data(key=f"user:{userid}:last_gen", field="id")
                if last_gen:
                    images = await get_user_data(key=last_gen, field="images") or []
                    if title is None:
                        title = await get_user_data(key=last_gen, field="title_for_generation")

            if images:
                logger.warning(
                    f"Watchdog: sending partial set of {len(images)} images for gen={gen_id}, userid={userid} after failures"
                )
                await set_user_data(key=in_progress_key, field="v", value=1, ex=120)
                await send_images(images=images, userid=int(userid), title=title)
                await set_user_data(key=sent_key, field="v", value=1, ex=3600)
            else:
                logger.error(f"Watchdog: no images available even for partial send, gen={gen_id}, userid={userid}")
        except Exception as e:
            logger.error(f"Watchdog: partial send failed for gen={gen_id}, userid={userid}: {e}")
        finally:
            await delete_user_field(key=in_progress_key, field="v")
    except Exception as e:
        logger.error(f"Watchdog fatal error for gen={gen_id}: {e}")


async def process_training_webhook(data: dict):
    training_id = data.get("id")
    status = data.get("status")
    logger.info(f"Получен webhook для обучения модели: training_id={training_id}, status={status}")
    
    # Проверяем, что training_id получен
    if training_id is None:
        logger.error("training_id is None в webhook данных")
        await log_error_to_db(
            userid=0,
            err_text="training_id is None в webhook данных",
            err_module="replicate_webhook.py/process_training_webhook"
        )
        return
    
    output = data.get("output")
    status = data.get("status")
    
    # Убираем подробные логи
    # logger.info(f"training_id: {training_id}")
    # logger.info(f"status: {status}")
    # logger.info(f"output: {output}")

    # Проверяем статус обучения
    if status == "failed":
        logger.error(f"Обучение модели завершилось с ошибкой: {data}")
        userid = await get_user_data(key=training_id, field="userid")
        await log_error_to_db(
            userid=int(userid) if userid is not None else 0,
            err_text=f"Обучение модели завершилось с ошибкой: {data}",
            err_module="replicate_webhook.py/process_training_webhook"
        )
        return

    if output is None:
        logger.error(f"[ОШИБКА] В process_training_webhook: output == None для training_id={training_id}")
        logger.error(f"Полные данные webhook: {data}")
        
        # Логируем ошибку в базу
        userid = await get_user_data(key=training_id, field="userid")
        await log_error_to_db(
            userid=int(userid) if userid is not None else 0,
            err_text=f"output is None в process_training_webhook. Данные: {data}",
            err_module="replicate_webhook.py/process_training_webhook"
        )
        return

    # Проверяем структуру output
    if not isinstance(output, dict):
        logger.error(f"output не является словарем: {type(output)} - {output}")
        userid = await get_user_data(key=training_id, field="userid")
        await log_error_to_db(
            userid=int(userid) if userid is not None else 0,
            err_text=f"output не является словарем: {type(output)} - {output}",
            err_module="replicate_webhook.py/process_training_webhook"
        )
        return

    # Проверяем наличие version в output
    if 'version' not in output:
        logger.error(f"В output отсутствует поле 'version': {output}")
        userid = await get_user_data(key=training_id, field="userid")
        await log_error_to_db(
            userid=int(userid) if userid is not None else 0,
            err_text=f"В output отсутствует поле 'version': {output}",
            err_module="replicate_webhook.py/process_training_webhook"
        )
        return

    userid = await get_user_data(key=training_id, field="userid")
    
    # Проверяем, что userid получен и корректен
    if userid is None:
        logger.error(f"userid не найден в Redis для training_id={training_id}")
        await log_error_to_db(
            userid=0,
            err_text=f"userid не найден в Redis для training_id={training_id}",
            err_module="replicate_webhook.py/process_training_webhook"
        )
        return
    
    try:
        userid = int(userid)
    except (ValueError, TypeError) as e:
        logger.error(f"Невозможно преобразовать userid в int: {userid}, ошибка: {e}")
        await log_error_to_db(
            userid=0,
            err_text=f"Невозможно преобразовать userid в int: {userid}, ошибка: {e}",
            err_module="replicate_webhook.py/process_training_webhook"
        )
        return
    
    logger.info(f"Обрабатываем успешное обучение модели: training_id={training_id}, userid={userid}, version={output['version']}")

    try:
        await model_successfully_trained(
            model_version=output['version'],
            userid=userid
        )
        logger.info(f"Модель успешно обработана: {output['version']}")
    except Exception as e:
        logger.error(f"Ошибка при обработке обученной модели: {e}")
        await log_error_to_db(
            userid=userid,
            err_text=f"Ошибка при обработке обученной модели: {e}",
            err_module="replicate_webhook.py/process_training_webhook"
        )
        raise


@router.post("/webhook/training")
async def replicate_webhook_training(request: Request, background_tasks: BackgroundTasks):
    data = await request.json()
    background_tasks.add_task(process_training_webhook, data)
    return {"status": "received"}


@router.post("/webhook/generate")
async def replicate_webhook_generate(request: Request, id: str = Query(..., alias="id"),):
    data = await request.json()
    logger.info(f"Получен webhook для генерации изображений: id={id}, status={data.get('status')}")
    
    # Проверяем дублирование webhook'ов
    import hashlib
    data_hash = hashlib.md5(str(data).encode()).hexdigest()
    if await is_duplicate_webhook(id, data_hash):
        logger.info(f"Пропускаем дублирующийся webhook для id={id}")
        return {"status": "duplicate_skipped"}
    
    output = data.get("output")
    model_version = data.get("version")
    status = data.get("status")
    
    # Добавляем подробное логирование для отладки
    logger.info(f"Webhook детали: id={id}, status={status}, model_version={model_version}, output_length={len(output) if output else 0}")
    
    # Убираем подробные логи
    # logger.info(f"id: {id}")
    # logger.info(f"status: {status}")
    # logger.info(f"output: {output}")
    # logger.info(f"model_version: {model_version}")

    # Проверяем статус генерации
    if status == "failed":
        logger.error(f"Генерация изображений завершилась с ошибкой: {data}")
        userid = await get_user_data(key=model_version, field="userid")
        await log_error_to_db(
            userid=int(userid) if userid is not None else 0,
            err_text=f"Генерация изображений завершилась с ошибкой: {data}",
            err_module="replicate_webhook.py/replicate_webhook_generate"
        )
        return {"status": "error"}

    if output is None:
        logger.error(f"output is None для генерации изображений: {data}")
        userid = await get_user_data(key=model_version, field="userid")
        await log_error_to_db(
            userid=int(userid) if userid is not None else 0,
            err_text=f"output is None для генерации изображений: {data}",
            err_module="replicate_webhook.py/replicate_webhook_generate"
        )
        return {"status": "error"}

    # Проверяем, что output является списком
    if not isinstance(output, list):
        logger.error(f"output не является списком: {type(output)} - {output}")
        userid = await get_user_data(key=model_version, field="userid")
        await log_error_to_db(
            userid=int(userid) if userid is not None else 0,
            err_text=f"output не является списком: {type(output)} - {output}",
            err_module="replicate_webhook.py/replicate_webhook_generate"
        )
        return {"status": "error"}

    # Получаем лимит и пользователя
    num_image = await get_user_data(key=id, field="num_image")
    userid = await get_user_data(key=model_version, field="userid")
    title = await get_user_data(key=id, field="title_for_generation")

    logger.info(f"num_image: {num_image}, userid: {userid}, title: {title}")

    # Загружаем текущий список; если по id пусто, попробуем склеиться по последней генерации пользователя
    images = await get_user_data(key=id, field="images") or []
    if not images and userid is not None:
        last_gen = await get_user_data(key=f"user:{int(userid)}:last_gen", field="id")
        if last_gen and last_gen != id:
            fallback_images = await get_user_data(key=last_gen, field="images") or []
            if fallback_images:
                images = fallback_images

    # Уже отправлено?
    if len(images) >= num_image:
        logger.info(f"Уже есть {len(images)} изображений, не сохраняем новое. {int(userid) if userid is not None else 0}")
        return {"status": "skipped"}

    # Добавляем новое
    if len(output) > 0:
        new_image = output[-1]
        images.append(new_image)
        logger.info(f"Добавлено новое изображение: {new_image}")
    else:
        logger.error(f"output пустой: {output}")
        userid = await get_user_data(key=model_version, field="userid")
        await log_error_to_db(
            userid=int(userid) if userid is not None else 0,
            err_text=f"output пустой: {output}",
            err_module="replicate_webhook.py/replicate_webhook_generate"
        )
        return {"status": "error"}

    if len(images) >= num_image:
        logger.info("Отправляем %s изображений для %s", len(images), userid)
        await delete_user_field(key=id, field="images")
        
        # Добавляем небольшую задержку для стабилизации
        await asyncio.sleep(1)
        
        # Запланируем сторожок на случай, если доставка не завершится
        try:
            if userid is not None:
                await _schedule_watchdog(gen_id=id, userid=int(userid))
        except Exception as e:
            logger.error(f"Watchdog scheduling failed for gen={id}: {e}")

        # Идемпотентность: если уже отметили отправку — пропускаем
        sent_key = f"gen:{id}:sent_done"
        if await get_user_data(key=sent_key, field="v"):
            logger.info(f"Отправка для id={id} уже отмечена как завершенная, пропускаем дубль")
            return {"status": "already_sent"}
        # флаг in_progress, чтобы отсечь гонки
        in_progress_key = f"gen:{id}:sent_in_progress"
        if await get_user_data(key=in_progress_key, field="v"):
            logger.info(f"Отправка для id={id} уже выполняется другим воркером, пропускаем")
            return {"status": "in_progress"}
        await set_user_data(key=in_progress_key, field="v", value=1, ex=120)

        try:
            await send_images(images=images, userid=int(userid), title=title)
            logger.info(f"Изображения успешно отправлены пользователю {userid}")
            await set_user_data(key=sent_key, field="v", value=1, ex=3600)
        except Exception as e:
            logger.error(f"Ошибка при отправке изображений пользователю {userid}: {e}")
            await log_error_to_db(
                userid=int(userid) if userid is not None else 0,
                err_text=f"Ошибка при отправке изображений: {e}",
                err_module="replicate_webhook.py/replicate_webhook_generate"
            )
        finally:
            # снимаем флаг in_progress
            await delete_user_field(key=in_progress_key, field="v")
    else:
        await set_user_data(key=id, field="images", value=images)
        logger.info(f"Сохранено изображений: {new_image} (Всего: {len(images)}/{num_image}) {int(userid) if userid is not None else 0}")

    return {"status": "received"}



