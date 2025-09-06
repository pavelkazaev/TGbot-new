import logging
import json
from datetime import datetime

from bot_settings import bot, dp

from bot.database.postgresql.insert import insert_purchase_access, insert_purchase_photo, insert_purchase_new_model
from bot.database.postgresql.update import update_balance
from bot.database.postgresql.select import fetch_referrer
from bot.database.postgresql.update import update_paid_and_generation
from bot.database.postgresql.select import get_ttclid
#from bot.service.tiktok_pixel import send_tiktok_conversion

from bot.service.model import model_start_training_access

from bot.message.models_msgs import input_model_name_message

async def notify_referrer_about_purchase(referrer_id: int, purchase_type: str = "покупку"):
    """
    Отправляет уведомление рефереру о покупке его реферала
    
    Args:
        referrer_id: ID реферера
        purchase_type: тип покупки для уведомления
    """
    try:
        await bot.send_message(
            chat_id=int(referrer_id),
            text=f"""🎉 Ваш друг совершил {purchase_type}!

💰 Вам начислено {BONUS_FOR_REF} бесплатных генераций за приглашение друга.

🎁 Продолжайте приглашать друзей и получайте бонусы за каждую покупку!""",
            disable_web_page_preview=True
        )
        logger.info(f"Уведомление о реферальном бонусе ({purchase_type}) отправлено пользователю {referrer_id}")
    except Exception as e:
        logger.error(f"Не удалось отправить уведомление о реферальном бонусе ({purchase_type}) пользователю {referrer_id}: {e}")

from bot.utils.states import ModelName
from bot.utils.files import log_error_to_db

from config import FIRST_PRICE, SECOND_PRICE, THIRD_PRICE, NEW_MODEL_PRICE
from config import FIRST_COUNT_PHOTO, SECOND_COUNT_PHOTO, THIRD_COUNT_PHOTO
from config import BONUS_FOR_REF

from bot.payments.lavatop import get_payment_metadata, clear_payment_metadata


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)


async def handle_payment_event(data: dict):
    """Обработка платежных событий с подробным логированием."""
    event_type = data.get("event")
    payment_data = data.get("object")
    
    if not payment_data:
        logger.error(f"Отсутствуют данные платежа в вебхуке: {data}")
        return
        
    metadata = payment_data.get("metadata", {})

    # Логируем всё, что пришло от ЮKassa
    logger.info(
        "%s - Вебхук получен: event_type=%s, payment_id=%s, metadata=%s",
        datetime.now().isoformat(),
        event_type,
        payment_data.get("id"),
        metadata,
    )

    if event_type == "payment.succeeded":
        payment_id = payment_data.get("id")
        type_purchase = metadata.get("type_purchase")
        userid = metadata.get("userid")
        
        if not payment_id or not type_purchase or not userid:
            logger.error(f"Отсутствуют обязательные поля в данных платежа: payment_id={payment_id}, type_purchase={type_purchase}, userid={userid}")
            return

        # Сохраняем детальную запись о том, что будет дальше обработано
        logger.info(
            "%s - Платёж успешно: userid=%s, type_purchase=%s, payment_id=%s",
            datetime.now().isoformat(),
            userid,
            type_purchase,
            payment_id,
        )

        if "ACCESS" in type_purchase:
            await handle_buy_access(type_purchase, userid, payment_id, "yookassa")
            return

        if type_purchase == "NEW_MODEL":
            await handle_buy_new_model(userid, payment_id, "yookassa")

        if type_purchase and type_purchase.startswith("BUY_GENERAIONS"):
            count_generations = metadata.get("count_generation")
            price = metadata.get("price")
            if count_generations and price:
                await handle_buy_generations(payment_id, userid, int(count_generations), int(price), "yookassa")

    # Если платёж был отменён или время жизни истекло
    if event_type == "payment.canceled":
        logger.info(
            "%s - Платёж отменён: payment_id=%s, metadata=%s",
            datetime.now().isoformat(),
            payment_data.get("id"),
            metadata,
        )
        pass


async def handle_buy_new_model(userid: int, payment_id: str, pay_system: str = "lavatop"):
    # Проверяем реферала и начисляем бонус
    referrer = await fetch_referrer(int(userid))
    if referrer:
        # Начисляем бонус рефереру за покупку новой модели
        await update_paid_and_generation(
            userid=int(referrer),
            paid=1,
            generation=BONUS_FOR_REF
        )
        await update_balance(
            userid=int(referrer),
            amount=BONUS_FOR_REF,
            plus=True
        )
        
        # Отправляем уведомление рефереру
        await notify_referrer_about_purchase(int(referrer), "покупку новой модели")

    await insert_purchase_new_model(
        userid=int(userid),
        payment_id=payment_id,
        amount=NEW_MODEL_PRICE,
        date=datetime.now(),
        pay_system=pay_system,
    )

    # 1️⃣ ставим состояние
    ctx = dp.fsm.get_context(           
        bot=bot,
        chat_id=int(userid),
        user_id=int(userid),
    )
    await ctx.set_state(ModelName.name)

    # 2️⃣ просим ввести имя
    await bot.send_message(
        chat_id=int(userid),
        text=input_model_name_message
    )
    return


async def handle_buy_access(type_purchase: str, userid: int, payment_id: str, pay_system: str = "lavatop"):
    """Логика покупки доступа с тремя ценовыми уровнями."""

    # Проверяем существование пользователя перед обработкой платежа
    from bot.database.postgresql.select import check_user_exists
    
    # Убеждаемся, что userid - это число
    userid_int = int(userid) if isinstance(userid, str) else userid
    
    user_exists = await check_user_exists(userid_int)
    if not user_exists:
        logger.error(f"Пользователь {userid_int} не найден в базе данных. Пропускаем обработку платежа.")
        await log_error_to_db(userid_int, f"Пользователь не найден в базе данных при обработке платежа", "event.py/handle_buy_access")
        
        # Уведомляем пользователя о техническом сбое
        try:
            await bot.send_message(
                chat_id=userid_int,
                text="""⚠️ Произошел технический сбой при обработке платежа

Ваш платеж получен, но возникла техническая проблема. 
Не волнуйтесь - мы уже работаем над решением!

📞 Напишите в поддержку: @clickpicksupport
Укажите ваш ID: """ + str(userid_int) + """

Мы решим вопрос в кратчайшие сроки! 🙏""",
                disable_web_page_preview=True
            )
        except Exception as e:
            logger.error(f"Не удалось отправить уведомление пользователю {userid_int} о техническом сбое: {e}")
        
        return

    referrer = await fetch_referrer(userid_int)
    if referrer:
        # Начисляем бонус рефереру
        await update_paid_and_generation(
            userid=int(referrer),
            paid=1,
            generation=BONUS_FOR_REF
        )
        await update_balance(
            userid=int(referrer),
            amount=BONUS_FOR_REF,
            plus=True
        )
        
        logger.info(
            "%s - Реферальный бонус начислен: referrer=%s, bonus=%s, за покупку userid=%s",
            datetime.now().isoformat(),
            int(referrer),
            BONUS_FOR_REF,
            userid_int,
        )
        
        # Отправляем уведомление рефереру
        await notify_referrer_about_purchase(int(referrer), "покупку доступа")


    # Покупка по первой цене
    if type_purchase == "ACCESS_MANUALS":
        amount = FIRST_PRICE
        count_photo = FIRST_COUNT_PHOTO

    # Покупка по первому дожиму
    elif type_purchase == "ACCESS_DOZHIM_FIRST":
        amount = SECOND_PRICE
        count_photo = SECOND_COUNT_PHOTO

    # Покупка по второму дожиму
    elif type_purchase == "ACCESS_DOZHIM_SECOND":
        amount = THIRD_PRICE
        count_photo = THIRD_COUNT_PHOTO

    else:
        logger.error(
            "%s - Неизвестный type_purchase в handle_buy_access: %s",
            datetime.now().isoformat(),
            type_purchase,
        )
        raise ValueError(f"Неизвестный type_purchase: {type_purchase}")

    # Обновляем баланс пользователя
    await update_balance(userid=userid_int, amount=count_photo, plus=True)
    logger.info(
        "%s - Баланс покупателя обновлен: userid=%s, plus=%s (за покупку %s)",
        datetime.now().isoformat(),
        userid_int,
        count_photo,
        type_purchase,
    )

    # Записываем факт покупки в БД
    await insert_purchase_access(
        userid=userid_int,
        payment_id=payment_id,
        amount=amount,
        date=datetime.now(),
        pay_system=pay_system,
    )
    logger.info(
        "%s - insert_purchase_access: userid=%s, payment_id=%s, amount=%s, pay_system=%s",
        datetime.now().isoformat(),
        userid_int,
        payment_id,
        amount,
        pay_system,
    )

    # Запускаем обучение
    await model_start_training_access(userid=userid_int)
    logger.info(
        "%s - model_start_training_access запущен для userid=%s",
        datetime.now().isoformat(),
        userid_int,
    )


async def handle_buy_generations(payment_id: str, userid: int, count_generations: int, price: int, pay_system: str = "yookassa"):
    # Проверяем существование пользователя перед обработкой платежа
    from bot.database.postgresql.select import check_user_exists
    
    # Убеждаемся, что userid - это число
    userid_int = int(userid) if isinstance(userid, str) else userid
    
    user_exists = await check_user_exists(userid_int)
    if not user_exists:
        logger.error(f"Пользователь {userid_int} не найден в базе данных. Пропускаем обработку платежа.")
        await log_error_to_db(userid_int, f"Пользователь не найден в базе данных при обработке платежа", "event.py/handle_buy_generations")
        
        # Уведомляем пользователя о техническом сбое
        try:
            await bot.send_message(
                chat_id=userid_int,
                text="""⚠️ Произошел технический сбой при обработке платежа

Ваш платеж получен, но возникла техническая проблема. 
Не волнуйтесь - мы уже работаем над решением!

📞 Напишите в поддержку: @clickpicksupport
Укажите ваш ID: """ + str(userid_int) + """

Мы решим вопрос в кратчайшие сроки! 🙏""",
                disable_web_page_preview=True
            )
        except Exception as e:
            logger.error(f"Не удалось отправить уведомление пользователю {userid_int} о техническом сбое: {e}")
        
        return

    # Проверяем реферала и начисляем бонус
    referrer = await fetch_referrer(userid_int)
    if referrer:
        # Начисляем бонус рефереру за покупку генераций
        await update_paid_and_generation(
            userid=int(referrer),
            paid=1,
            generation=BONUS_FOR_REF
        )
        await update_balance(
            userid=int(referrer),
            amount=BONUS_FOR_REF,
            plus=True
        )
        
        # Отправляем уведомление рефереру
        await notify_referrer_about_purchase(int(referrer), "покупку генераций")

    await insert_purchase_photo(
        userid=userid_int,
        payment_id=payment_id,
        amount=price,
        date=datetime.now(),
        pay_system=pay_system,
    )

    await update_balance(userid=userid_int, amount=count_generations, plus=True)
    logger.info(f"Баланс обновлен (генерации): userid={userid_int}, plus={count_generations}")

    logger.info(f"Вставляем запись purchase_photo: userid={userid_int}, payment_id={payment_id}, amount={price}, pay_system={pay_system}")

    try:
        await bot.send_message(
            chat_id=userid_int,
            text=f"✅ Оплата прошла успешно!\n\n🎁 Получено генераций: {count_generations}\n💰 Сумма: {price}₽\n\nТеперь можешь создавать фото!",
        )
    except Exception as e:
        logger.error(f"Ошибка отправки уведомления пользователю {userid_int}: {e}")
        await log_error_to_db(userid_int, f"Ошибка отправки уведомления: {e}", "event.py/handle_buy_generations")


# In-memory storage for processed payments
_processed_payments = set()

def clear_old_processed_payments():
    """Очищает старые записи обработанных платежей (вызывается периодически)"""
    global _processed_payments
    # Ограничиваем размер множества до 1000 записей
    if len(_processed_payments) > 1000:
        _processed_payments.clear()
        logger.info("Очищен кэш обработанных платежей")

async def handle_lavatop_payment_event(data: dict):
    """Обработка платежных событий Lavatop с подробным логированием."""
    # Очищаем старые записи обработанных платежей
    clear_old_processed_payments()
    
    event_type = data.get("eventType")
    contract_id = data.get("contractId")
    
    # Проверяем, не обрабатывали ли мы уже этот платеж
    if contract_id in _processed_payments:
        return
    
    # Сначала попробуем получить метаданные из локального хранилища
    stored_metadata = {}
    if contract_id:
        stored_metadata = get_payment_metadata(contract_id)
    if stored_metadata:
        metadata = stored_metadata
    else:
        # Извлекаем метаданные из разных возможных мест
        metadata = {}
        
        # 1. Попробуем из UTM параметров
        client_utm = data.get("clientUtm", {})
        if client_utm:
            for key, value in client_utm.items():
                if key.startswith("utm_"):
                    metadata[key[4:]] = value  # Убираем префикс "utm_"
        
        # 2. Попробуем из прямого поля metadata
        if not metadata.get("userid") or not metadata.get("type_purchase"):
            direct_metadata = data.get("metadata", {})
            if direct_metadata:
                metadata.update(direct_metadata)
        
        # 3. Попробуем из дополнительных полей
        if not metadata.get("userid"):
            metadata["userid"] = data.get("userid")
        if not metadata.get("type_purchase"):
            metadata["type_purchase"] = data.get("type_purchase")
        
        # 4. Попробуем извлечь из description поля - УЛУЧШЕННЫЙ ПАРСИНГ
        if not metadata.get("userid") or not metadata.get("type_purchase"):
            description = data.get("description", "")
            if description and "ClickPick AI" in description:
                # Парсим description: "ClickPick AI - TYPE_PURCHASE - User: USERID"
                parts = description.split(" - ")
                if len(parts) >= 3:
                    type_part = parts[1]
                    user_part = parts[2].replace("User: ", "")
                    if not metadata.get("type_purchase"):
                        metadata["type_purchase"] = type_part
                    if not metadata.get("userid"):
                        metadata["userid"] = user_part
                elif len(parts) == 2:
                    # Если формат "ClickPick AI - TYPE_PURCHASE"
                    type_part = parts[1]
                    if not metadata.get("type_purchase"):
                        metadata["type_purchase"] = type_part
        
        # 5. Попробуем извлечь из других полей webhook'а
        if not metadata.get("userid"):
            # Проверяем все возможные поля, где может быть userid
            for field in ["buyer", "customer", "user", "userId"]:
                if field in data:
                    field_data = data[field]
                    if isinstance(field_data, dict):
                        metadata["userid"] = field_data.get("id") or field_data.get("userid")
                    else:
                        metadata["userid"] = str(field_data)
                    if metadata.get("userid"):
                        break
        
        # 6. Попробуем извлечь из product информации
        if not metadata.get("type_purchase"):
            product = data.get("product", {})
            if isinstance(product, dict):
                product_name = product.get("name", "")
                if "ACCESS" in product_name:
                    metadata["type_purchase"] = "ACCESS_MANUALS"
                elif "NEW_MODEL" in product_name:
                    metadata["type_purchase"] = "NEW_MODEL"
                elif "GENERATIONS" in product_name:
                    metadata["type_purchase"] = "BUY_GENERAIONS"
        
        # 7. Попробуем определить тип покупки по offer_id (только для Lavatop)
        if not metadata.get("type_purchase"):
            offer_id = data.get("offerId", "")
            
            # Определяем тип по offer_id - используем актуальные UUID из конфигурации
            if "97531165-51e2-4bcf-bb98-a01a352cb63a" in offer_id:
                metadata["type_purchase"] = "ACCESS_MANUALS"
            elif "13b26105-2c7c-49cf-aa6e-b3f2c5cd8819" in offer_id:
                metadata["type_purchase"] = "NEW_MODEL"
            elif "982aae03-43eb-4136-8958-ddf5d1ef5a58" in offer_id:
                # UUID для покупки 10 генераций
                metadata["type_purchase"] = "BUY_GENERAIONS_10"
                metadata["count_generation"] = 10
                metadata["price"] = 300
            elif "324fb836-2386-4f32-9a10-8d94bbf64c15" in offer_id:
                # UUID для покупки 30 генераций
                metadata["type_purchase"] = "BUY_GENERAIONS_30"
                metadata["count_generation"] = 30
                metadata["price"] = 490
            elif "69f4b9c5-ee4d-4332-8e1e-46aa30b85aa9" in offer_id:
                # UUID для покупки 100 генераций
                metadata["type_purchase"] = "BUY_GENERAIONS_100"
                metadata["count_generation"] = 100
                metadata["price"] = 1290
            elif "866093cb-4a00-40e2-9880-a8d0c1f37c75" in offer_id:
                # UUID для покупки 500 генераций
                metadata["type_purchase"] = "BUY_GENERAIONS_500"
                metadata["count_generation"] = 500
                metadata["price"] = 4990
            elif "13b26105-2c7c-49cf-aa6e-b3f2c5cd8819" in offer_id:
                # Этот UUID используется для дожима (тот же что и NEW_MODEL)
                metadata["type_purchase"] = "ACCESS_DOZHIM_FIRST"

    if event_type == "payment.success":
        userid = metadata.get("userid")
        type_purchase = metadata.get("type_purchase")

        if not userid or not type_purchase:
            # Если метаданные все еще отсутствуют, но есть contract_id, сохраняем webhook для ручной обработки
            if contract_id:
                logger.warning(f"Платёж успешно, но метаданные отсутствуют. Contract ID: {contract_id}. Требуется ручная обработка.")
            return

        # Добавляем contract_id в список обработанных
        if contract_id:
            _processed_payments.add(contract_id)

        if "ACCESS" in type_purchase:
            await handle_buy_access(type_purchase, int(userid), str(contract_id), "lavatop")
            # Очищаем сохраненные метаданные после обработки
            if contract_id:
                clear_payment_metadata(contract_id)
            return

        if type_purchase == "NEW_MODEL":
            await handle_buy_new_model(int(userid), str(contract_id), "lavatop")
            # Очищаем сохраненные метаданные после обработки
            if contract_id:
                clear_payment_metadata(contract_id)

        # Обработка покупки генераций (новые типы)
        if type_purchase in ["BUY_GENERAIONS_10", "BUY_GENERAIONS_30", "BUY_GENERAIONS_100", "BUY_GENERAIONS_500"]:
            count_generations = metadata.get("count_generation")
            price = metadata.get("price")
            if count_generations and price:
                await handle_buy_generations(str(contract_id), int(userid), int(count_generations), int(price), "lavatop")
                # Очищаем сохраненные метаданные после обработки
                if contract_id:
                    clear_payment_metadata(contract_id)

        # Обработка старого типа (для обратной совместимости)
        if type_purchase == "BUY_GENERAIONS":
            count_generations = metadata.get("count_generation")
            price = metadata.get("price")
            if count_generations and price:
                await handle_buy_generations(str(contract_id), int(userid), int(count_generations), int(price), "lavatop")
                # Очищаем сохраненные метаданные после обработки
                if contract_id:
                    clear_payment_metadata(contract_id)

    # Если платёж был отменён или время жизни истекло
    if event_type == "payment.failed":
        # Очищаем сохраненные метаданные даже при неудачном платеже
        if contract_id:
            clear_payment_metadata(contract_id)
