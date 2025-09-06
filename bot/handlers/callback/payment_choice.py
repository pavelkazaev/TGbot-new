from aiogram import Router, F
from aiogram.types import CallbackQuery
from datetime import datetime
import logging

from bot.keyboards.inline import link_for_buy
from bot.payments.yookassa import create_payment
from bot.payments.lavatop import create_lavatop_payment
from bot.utils.fake_payment import fake_payment_data
from bot.utils.tiktok_event import send_tiktok_initiate_checkout
from bot.database.postgresql.select import get_ttclid
from bot.database.postgresql.insert import insert_pay_stat
from bot.utils.files import log_error_to_db
from bot.payments.event import handle_buy_new_model

logger = logging.getLogger(__name__)

from config import (
    FIRST_PRICE, SECOND_PRICE, THIRD_PRICE, NEW_MODEL_PRICE,
    FIRST_BUY_PHOTO_PRICE, SECOND_BUY_PHOTO_PRICE, THIRD_BUY_PHOTO_PRICE, FOURTH_BUY_PHOTO_PRICE, LAVATOP_OFFER_IDS,
    LAVATOP_PRICE_ACCESS_MANUALS, LAVATOP_PRICE_DOZHIM_FIRST, LAVATOP_PRICE_DOZHIM_SECOND,
    LAVATOP_PRICE_BUY_GENERAIONS_10, LAVATOP_PRICE_BUY_GENERAIONS_30, LAVATOP_PRICE_BUY_GENERAIONS_100, LAVATOP_PRICE_BUY_GENERAIONS_500, LAVATOP_PRICE_NEW_MODEL,
    ADMIN
)

LAVATOP_PRICES_USD = {
    "ACCESS_MANUALS": LAVATOP_PRICE_ACCESS_MANUALS,
    "ACCESS_DOZHIM_FIRST": LAVATOP_PRICE_DOZHIM_FIRST,
    "ACCESS_DOZHIM_SECOND": LAVATOP_PRICE_DOZHIM_SECOND,
    "BUY_GENERAIONS_10": LAVATOP_PRICE_BUY_GENERAIONS_10,
    "BUY_GENERAIONS_30": LAVATOP_PRICE_BUY_GENERAIONS_30,
    "BUY_GENERAIONS_100": LAVATOP_PRICE_BUY_GENERAIONS_100,
    "BUY_GENERAIONS_500": LAVATOP_PRICE_BUY_GENERAIONS_500,
    "NEW_MODEL": LAVATOP_PRICE_NEW_MODEL,
}

router = Router()


@router.callback_query(F.data.startswith("payment_yookassa_"))
async def create_yookassa_payment(callback: CallbackQuery):
    """Обработка выбора оплаты через Yookassa"""
    print("Yookassa callback triggered:", callback.data)
    amount = int((callback.data.split("_"))[-1])
    
    # Обработка покупки генераций
    if amount in [FIRST_BUY_PHOTO_PRICE, SECOND_BUY_PHOTO_PRICE, THIRD_BUY_PHOTO_PRICE, FOURTH_BUY_PHOTO_PRICE]:
        count_generations = 0
        type_purchase = ""
        
        if amount == FIRST_BUY_PHOTO_PRICE:
            count_generations = 10
            type_purchase = "BUY_GENERAIONS_10"
        elif amount == SECOND_BUY_PHOTO_PRICE:
            count_generations = 30
            type_purchase = "BUY_GENERAIONS_30"
        elif amount == THIRD_BUY_PHOTO_PRICE:
            count_generations = 100
            type_purchase = "BUY_GENERAIONS_100"
        elif amount == FOURTH_BUY_PHOTO_PRICE:
            count_generations = 500
            type_purchase = "BUY_GENERAIONS_500"
            
        metadata = {
            "userid": callback.from_user.id,
            "type_purchase": type_purchase,
            "count_generation": count_generations,
            "price": amount
        }
        
        try:
            payment = await create_payment(amount, metadata)
            print(f"Yookassa payment response: {payment}")
            
            # Проверяем наличие confirmation в ответе
            if 'confirmation' not in payment:
                logger.error(f"No confirmation in Yookassa response: {payment}")
                await log_error_to_db(callback.from_user.id, f"No confirmation in Yookassa response: {payment}", "payment_choice.py/create_yookassa_payment")
                await callback.message.answer(
                    text="❌ Ошибка создания платежа через ЮKassa. Попробуйте другой способ оплаты."
                )
                await callback.answer()
                return
            
            payment_url = payment['confirmation']['confirmation_url']
            
            if not payment_url:
                logger.error(f"No confirmation_url in Yookassa response: {payment}")
                await log_error_to_db(callback.from_user.id, f"No confirmation_url in Yookassa response: {payment}", "payment_choice.py/create_yookassa_payment")
                await callback.message.answer(
                    text="❌ Ошибка создания платежа через ЮKassa. Попробуйте другой способ оплаты."
                )
                await callback.answer()
                return

            # Записываем данные о формировании платежки
            await insert_pay_stat(callback.from_user.id, "yookassa", datetime.now(), "Оплата генераций")
        except Exception as e:
            logger.error(f"Ошибка создания платежа через ЮKassa: {e}")
            await log_error_to_db(callback.from_user.id, f"Ошибка создания платежа через ЮKassa: {e}", "payment_choice.py/create_yookassa_payment")
            await callback.message.answer(
                text="❌ Ошибка создания платежа через ЮKassa. Попробуйте другой способ оплаты."
            )
            await callback.answer()
            return

        await callback.message.answer(
            #text=f"💳 <b>К оплате: {amount}₽</b>\n\nКоличество генераций: {count_generations}\n\n👇 Нажми кнопку ниже, чтобы оплатить через Yookassa 👇",
            text=f"<i>Счёт сформирован.</i> Нажми кнопку ниже, чтобы оплатить 👇",
            reply_markup=link_for_buy(payment_url)
        )
        ttclid = await get_ttclid(callback.from_user.id)
        if ttclid is not None:
            await send_tiktok_initiate_checkout(ttclid=ttclid, amount=FIRST_PRICE, telegram_user_id=callback.from_user.id)
        await callback.answer()
        return
    
    if amount == FIRST_PRICE or amount == 1:
        metadata = {
            "userid": callback.from_user.id,
            "type_purchase": "ACCESS_MANUALS"
        }
        if amount == 1:
            await fake_payment_data(metadata)
            return
        
        payment = await create_payment(amount, metadata)
        payment_url = payment['confirmation']['confirmation_url']

        # Записываем данные о формировании платежки
        await insert_pay_stat(callback.from_user.id, "yookassa", datetime.now(), "Оплата доступа")

        await callback.message.answer(
            text=f"<i>Счёт сформирован.</i> Нажми кнопку ниже, чтобы оплатить 👇",
            reply_markup=link_for_buy(payment_url)
        )
        ttclid = await get_ttclid(callback.from_user.id)
        if ttclid is not None:
            await send_tiktok_initiate_checkout(ttclid=ttclid, amount=FIRST_PRICE, telegram_user_id=callback.from_user.id)
        await callback.answer()
        return

    if amount == SECOND_PRICE:
        metadata = {
            "userid": callback.from_user.id,
            "type_purchase": "ACCESS_DOZHIM_FIRST"
        }
        payment = await create_payment(amount, metadata)
        payment_url = payment['confirmation']['confirmation_url']

        # Записываем данные о формировании платежки
        await insert_pay_stat(callback.from_user.id, "yookassa", datetime.now(), "Оплата доступа")

        await callback.message.answer(
            #text=f"💳 <b>К оплате: {amount}₽</b>\n\n👇 Нажми кнопку ниже, чтобы оплатить через Yookassa 👇",
            text=f"<i>Счёт сформирован.</i> Нажми кнопку ниже, чтобы оплатить 👇",
            reply_markup=link_for_buy(payment_url)
        )
        ttclid = await get_ttclid(callback.from_user.id)
        if ttclid is not None:
            await send_tiktok_initiate_checkout(ttclid=ttclid, amount=SECOND_PRICE, telegram_user_id=callback.from_user.id)
        await callback.answer()
        return

    if amount == THIRD_PRICE:
        metadata = {
            "userid": callback.from_user.id,
            "type_purchase": "ACCESS_DOZHIM_SECOND"
        }
        payment = await create_payment(amount, metadata)
        payment_url = payment['confirmation']['confirmation_url']

        # Записываем данные о формировании платежки
        await insert_pay_stat(callback.from_user.id, "yookassa", datetime.now(), "Оплата доступа")

        await callback.message.answer(
            #text=f"💳 <b>К оплате: {amount}₽</b>\n\n👇 Нажми кнопку ниже, чтобы оплатить через Yookassa 👇",
            text=f"<i>Счёт сформирован.</i> Нажми кнопку ниже, чтобы оплатить 👇",
            reply_markup=link_for_buy(payment_url)
        )
        ttclid = await get_ttclid(callback.from_user.id)
        if ttclid is not None:
            await send_tiktok_initiate_checkout(ttclid=ttclid, amount=THIRD_PRICE, telegram_user_id=callback.from_user.id)
        await callback.answer()
        return

    if amount == NEW_MODEL_PRICE:
        # Проверяем, является ли пользователь администратором
        if callback.from_user.id in ADMIN:
            # Администратор может создать модель бесплатно
            await callback.message.answer("🎉 Администратор! Модель создается бесплатно.")
            
            # Создаем фейковый payment_id для администратора
            fake_payment_id = f"admin_free_{callback.from_user.id}_{int(datetime.now().timestamp())}"
            
            # Обрабатываем покупку новой модели как обычно
            await handle_buy_new_model(callback.from_user.id, fake_payment_id, "admin_free")
            
            logger.info(f"Администратор {callback.from_user.id} создал модель бесплатно через Yookassa")
            
            await callback.answer()
            return
        
        # Обычные пользователи платят
        metadata = {
            "userid": callback.from_user.id,
            "type_purchase": "NEW_MODEL"    
        }

        payment = await create_payment(amount, metadata)
        payment_url = payment['confirmation']['confirmation_url']

        # Записываем данные о формировании платежки
        await insert_pay_stat(callback.from_user.id, "yookassa", datetime.now(), "Оплата новой модели")

        await callback.message.answer(
            #text=f"💳 <b>К оплате: {amount}₽</b>\n\n👇 Нажми кнопку ниже, чтобы оплатить через Yookassa 👇",
            text=f"<i>Счёт сформирован.</i> Нажми кнопку ниже, чтобы оплатить 👇",
            reply_markup=link_for_buy(payment_url)
        )
        await callback.answer()
        return


@router.callback_query(F.data.startswith("payment_lavatop_"))
async def create_lavatop_payment_handler(callback: CallbackQuery):
    """Обработка выбора оплаты через Lavatop"""
    print("Lavatop callback triggered:", callback.data)
    amount = int((callback.data.split("_"))[-1])
    
    # Обработка покупки генераций
    if amount in [FIRST_BUY_PHOTO_PRICE, SECOND_BUY_PHOTO_PRICE, THIRD_BUY_PHOTO_PRICE, FOURTH_BUY_PHOTO_PRICE]:
        count_generations = 0
        type_purchase = ""
        
        if amount == FIRST_BUY_PHOTO_PRICE:
            count_generations = 10
            type_purchase = "BUY_GENERAIONS_10"
        elif amount == SECOND_BUY_PHOTO_PRICE:
            count_generations = 30
            type_purchase = "BUY_GENERAIONS_30"
        elif amount == THIRD_BUY_PHOTO_PRICE:
            count_generations = 100
            type_purchase = "BUY_GENERAIONS_100"
        elif amount == FOURTH_BUY_PHOTO_PRICE:
            count_generations = 500
            type_purchase = "BUY_GENERAIONS_500"
            
        metadata = {
            "userid": callback.from_user.id,
            "type_purchase": type_purchase,
            "count_generation": count_generations,
            "price": amount
        }
        
        try:
            payment = await create_lavatop_payment(amount, metadata)
            print(f"Lavatop payment response: {payment}")
            payment_url = payment.get('paymentUrl')  # Lavatop возвращает URL в поле 'paymentUrl'
            
            if not payment_url:
                print(f"No URL in Lavatop response: {payment}")
                await callback.message.answer(
                    text="❌ Ошибка создания платежа через Lavatop. Попробуйте другой способ оплаты."
                )
                await callback.answer()
                return

            # Записываем данные о формировании платежки
            await insert_pay_stat(callback.from_user.id, "lavatop", datetime.now(), "Оплата генераций")

            amount_usd = LAVATOP_PRICES_USD.get(type_purchase, amount)
            await callback.message.answer(
                #text=f"💳 <b>К оплате: {amount_usd}$</b>\n\nКоличество генераций: {count_generations}\n\n👇 Нажми кнопку ниже, чтобы оплатить через Lavatop 👇",
                text=f"<i>Счёт сформирован.</i> Нажми кнопку ниже, чтобы оплатить 👇",
                reply_markup=link_for_buy(payment_url)
            )
            await callback.answer()
            return
        except Exception as e:
            await log_error_to_db(callback.from_user.id, f"Ошибка создания платежа через Lavatop: {e}", "payment_choice.py")
            await callback.message.answer(
                text="❌ Временно недоступен способ оплаты через Lavatop. Попробуйте другой способ оплаты или обратитесь в поддержку."
            )
            await callback.answer()
            return
    
    if amount == FIRST_PRICE or amount == 1:
        metadata = {
            "userid": callback.from_user.id,
            "type_purchase": "ACCESS_MANUALS"
        }
        if amount == 1:
            await fake_payment_data(metadata)
            return
        
        try:
            payment = await create_lavatop_payment(amount, metadata)
            payment_url = payment.get('paymentUrl')  # Lavatop возвращает URL в поле 'paymentUrl'
            
            if not payment_url:
                await callback.message.answer(
                    text="❌ Ошибка создания платежа через Lavatop. Попробуйте другой способ оплаты."
                )
                await callback.answer()
                return

            # Записываем данные о формировании платежки
            await insert_pay_stat(callback.from_user.id, "lavatop", datetime.now(), "Оплата доступа")

            amount_usd = LAVATOP_PRICES_USD.get(metadata["type_purchase"], amount)
            await callback.message.answer(
                #text=f"💳 <b>К оплате: {amount_usd}$</b>\n\n👇 Нажми кнопку ниже, чтобы оплатить через Lavatop 👇",
                text=f"<i>Счёт сформирован.</i> Нажми кнопку ниже, чтобы оплатить 👇",
                reply_markup=link_for_buy(payment_url)
            )
            ttclid = await get_ttclid(callback.from_user.id)
            if ttclid is not None:
                await send_tiktok_initiate_checkout(ttclid=ttclid, amount=FIRST_PRICE, telegram_user_id=callback.from_user.id)
            await callback.answer()
            return
        except Exception as e:
            await log_error_to_db(callback.from_user.id, f"Ошибка создания платежа через Lavatop: {e}", "payment_choice.py")
            await callback.message.answer(
                text="❌ Временно недоступен способ оплаты через Lavatop. Попробуйте другой способ оплаты или обратитесь в поддержку."
            )
            await callback.answer()
            return

    if amount == SECOND_PRICE:
        metadata = {
            "userid": callback.from_user.id,
            "type_purchase": "ACCESS_DOZHIM_FIRST"
        }
        try:
            payment = await create_lavatop_payment(amount, metadata)
            payment_url = payment.get('paymentUrl')
            
            if not payment_url:
                await callback.message.answer(
                    text="❌ Ошибка создания платежа через Lavatop. Попробуйте другой способ оплаты."
                )
                await callback.answer()
                return

            # Записываем данные о формировании платежки
            await insert_pay_stat(callback.from_user.id, "lavatop", datetime.now(), "Оплата доступа")

            amount_usd = LAVATOP_PRICES_USD.get(metadata["type_purchase"], amount)
            await callback.message.answer(
                #text=f"💳 <b>К оплате: {amount_usd}$</b>\n\n👇 Нажми кнопку ниже, чтобы оплатить через Lavatop 👇",
                text=f"<i>Счёт сформирован.</i> Нажми кнопку ниже, чтобы оплатить 👇",
                reply_markup=link_for_buy(payment_url)
            )
            ttclid = await get_ttclid(callback.from_user.id)
            if ttclid is not None:
                await send_tiktok_initiate_checkout(ttclid=ttclid, amount=SECOND_PRICE, telegram_user_id=callback.from_user.id)
            await callback.answer()
            return
        except Exception as e:
            await log_error_to_db(callback.from_user.id, f"Ошибка создания платежа через Lavatop: {e}", "payment_choice.py")
            await callback.message.answer(
                text="❌ Временно недоступен способ оплаты через Lavatop. Попробуйте другой способ оплаты или обратитесь в поддержку."
            )
            await callback.answer()
            return

    if amount == THIRD_PRICE:
        metadata = {
            "userid": callback.from_user.id,
            "type_purchase": "ACCESS_DOZHIM_SECOND"
        }
        try:
            payment = await create_lavatop_payment(amount, metadata)
            payment_url = payment.get('paymentUrl')
            
            if not payment_url:
                await callback.message.answer(
                    text="❌ Ошибка создания платежа через Lavatop. Попробуйте другой способ оплаты."
                )
                await callback.answer()
                return

            # Записываем данные о формировании платежки
            await insert_pay_stat(callback.from_user.id, "lavatop", datetime.now(), "Оплата доступа")

            amount_usd = LAVATOP_PRICES_USD.get(metadata["type_purchase"], amount)
            await callback.message.answer(
                #text=f"💳 <b>К оплате: {amount_usd}$</b>\n\n👇 Нажми кнопку ниже, чтобы оплатить через Lavatop 👇",
                text=f"<i>Счёт сформирован.</i> Нажми кнопку ниже, чтобы оплатить 👇",
                reply_markup=link_for_buy(payment_url)
            )
            ttclid = await get_ttclid(callback.from_user.id)
            if ttclid is not None:
                await send_tiktok_initiate_checkout(ttclid=ttclid, amount=THIRD_PRICE, telegram_user_id=callback.from_user.id)
            await callback.answer()
            return
        except Exception as e:
            await log_error_to_db(callback.from_user.id, f"Ошибка создания платежа через Lavatop: {e}", "payment_choice.py")
            await callback.message.answer(
                text="❌ Временно недоступен способ оплаты через Lavatop. Попробуйте другой способ оплаты или обратитесь в поддержку."
            )
            await callback.answer()
            return

    if amount == NEW_MODEL_PRICE:
        # Проверяем, является ли пользователь администратором
        if callback.from_user.id in ADMIN:
            # Администратор может создать модель бесплатно
            await callback.message.answer("🎉 Администратор! Модель создается бесплатно.")
            
            # Создаем фейковый payment_id для администратора
            fake_payment_id = f"admin_free_{callback.from_user.id}_{int(datetime.now().timestamp())}"
            
            # Обрабатываем покупку новой модели как обычно
            await handle_buy_new_model(callback.from_user.id, fake_payment_id, "admin_free")
            
            logger.info(f"Администратор {callback.from_user.id} создал модель бесплатно через Lavatop")
            
            await callback.answer()
            return
        
        # Обычные пользователи платят
        metadata = {
            "userid": callback.from_user.id,
            "type_purchase": "NEW_MODEL"    
        }

        try:
            payment = await create_lavatop_payment(amount, metadata)
            payment_url = payment.get('paymentUrl')
            
            if not payment_url:
                await callback.message.answer(
                    text="❌ Ошибка создания платежа через Lavatop. Попробуйте другой способ оплаты."
                )
                await callback.answer()
                return

            # Записываем данные о формировании платежки
            await insert_pay_stat(callback.from_user.id, "lavatop", datetime.now(), "Оплата новой модели")

            amount_usd = LAVATOP_PRICES_USD.get(metadata["type_purchase"], amount)
            await callback.message.answer(
                #text=f"💳 <b>К оплате: {amount_usd}$</b>\n\n👇 Нажми кнопку ниже, чтобы оплатить через Lavatop 👇",
                text=f"<i>Счёт сформирован.</i> Нажми кнопку ниже, чтобы оплатить 👇",
                reply_markup=link_for_buy(payment_url)
            )
            await callback.answer()
            return
        except Exception as e:
            await log_error_to_db(callback.from_user.id, f"Ошибка создания платежа через Lavatop: {e}", "payment_choice.py")
            await callback.message.answer(
                text="❌ Временно недоступен способ оплаты через Lavatop. Попробуйте другой способ оплаты или обратитесь в поддержку."
            )
            await callback.answer()
            return 