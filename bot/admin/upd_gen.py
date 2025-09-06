import logging
from aiogram import Router
from aiogram.types import Message
from aiogram.filters import Command, CommandObject
from bot.database.postgresql.update import update_balance_id
from bot.database.postgresql.select import check_user_exists_gen, get_user_generations  # Импортируем новую функцию
from config import ADMIN

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)  # Правильно настроить имя логгера
router = Router()

@router.message(Command("updgen"))
async def upd_generation(msg: Message, command: CommandObject):
    # Проверяем, что отправитель — администратор
    if msg.from_user.id not in ADMIN:
        await msg.reply("Недостаточно прав")
        return

    # Извлекаем аргументы команды и убираем лишние пробелы
    args = (command.args or "").strip().split()
    
    # Проверяем количество аргументов
    if len(args) < 2:
        await msg.answer(
            "Пожалуйста, укажите id и количество генераций после команды, например:\n"
            "/updgen id количество"
        )
        return

    # Извлекаем id пользователя и количество генераций
    user_id = int(args[0])
    try:
        arg = int(args[1])  # Пробуем преобразовать второй аргумент в int
    except ValueError:
        await msg.answer("Количество генераций должно быть целым числом.")
        return

    # Проверяем, существует ли пользователь в базе данных
    if not await check_user_exists_gen(user_id):
        await msg.answer(f"Пользователь с id {user_id} не найден.")
        return
    
    current_generations = await get_user_generations(user_id)  # Получаем текущее количество генераций пользователя
    logger.info(arg)
    logger.info(current_generations)
    if arg < 0 and current_generations + arg < 0:  # Проверяем, не пытается ли админ отнять больше, чем есть
        await msg.answer(f"У пользователя <code>{user_id}</code> недостаточно генераций для вычитания.")
        return

    logger.info(f"Обновляем генерации пользователя {user_id}. Новое значение: {current_generations + arg}")
    
    await update_balance_id(user_id, arg)

    await msg.answer(f"✅ Пользователю <code>{user_id}</code> обновлено количество генераций на {arg}. Текущее количество: {current_generations + arg}")