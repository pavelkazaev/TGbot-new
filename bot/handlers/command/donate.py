from aiogram import Router, F
from aiogram.types import Message, LabeledPrice, PreCheckoutQuery
from aiogram.filters import Command
from aiogram.exceptions import TelegramNetworkError, TelegramForbiddenError
from bot_settings import bot
from bot.utils.files import log_error_to_db


router = Router()


# 1) Хэндлер на /donate <count>
@router.message(Command("donate"))
async def donate(msg: Message, command: Command):
    # безопасно обрабатываем отсутствие аргумента
    args = (command.args or "").strip()
    if not args.isdigit() or int(args) <= 0:
        await msg.reply("Использование: /donate <положительное число>")
        return

    count = int(args)
    title = "Поддержать автора ⭐"
    description = f"Пожертвовать {count} звёзд"
    payload = f"donate:{msg.from_user.id}:{count}"
    prices = [LabeledPrice(label=f"{count} ⭐", amount=count)]

    try:
        await bot.send_invoice(
            chat_id=msg.chat.id,
            title=title,
            description=description,
            payload=payload,
            currency="XTR",
            prices=prices,
            request_timeout=60  # увеличенный таймаут для надёжности
        )
    except TelegramForbiddenError:
        # Пользователь заблокировал бота, ничего не делаем
        return
    except TelegramNetworkError as e:
        await msg.reply("Сетевая ошибка при отправке счёта, попробуйте позже.")
        await log_error_to_db(msg.from_user.id, f"Сетевая ошибка при отправке счёта: {e}", "donate.py/donate")
        return

# 2) PreCheckout — отвечаем что всё ок (только для наших инвойсов)
@router.pre_checkout_query(F.invoice_payload.startswith("donate:"))
async def pre_checkout(query: PreCheckoutQuery):
    await query.answer(ok=True)

# 3) Успешный платёж — благодарим пользователя
@router.message(F.successful_payment)
async def successful_payment(msg: Message):
    amount = msg.successful_payment.total_amount  # в звездах (XTR)
    await msg.reply(f"Спасибо за вашу поддержку – получено {amount} ⭐!")