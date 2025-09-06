from aiogram import Router, F
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.filters import Command
from aiogram.exceptions import TelegramForbiddenError

from bot.admin.admin_utils import extract_user_ids_from_text
from bot.database.postgresql.select import get_user_tables_info, get_userid_by_username, check_model_exists
from bot.database.postgresql.db import connect
from bot.database.postgresql.insert import insert_advertisement
from bot.database.postgresql.delete import delete_user_data
from bot.utils.message_utils import send_message_with_retry
from bot_settings import bot
from config import ADMIN

import logging
from datetime import datetime

logger = logging.getLogger(__name__)
router = Router()

# Словарь для хранения временных данных
temp_data = {}


class AdminActionStates(StatesGroup):
    waiting_for_user_id = State()


@router.callback_query(lambda c: c.data.startswith("admin_checkuser_") and not c.data.startswith("admin_checkuser_confirm"))
async def handle_checkuser_callback(callback: CallbackQuery):
    """Обработчик callback для команды checkuser"""
    logger.info(f"[admin_callbacks] handle_checkuser_callback вызван с callback.data: {callback.data}")
    await callback.answer()
    
    if callback.from_user.id not in ADMIN:
        await callback.message.answer("❌ У вас нет доступа к админ-командам")
        return
    
    data = callback.data.split("_")
    logger.info(f"[admin_callbacks] checkuser data: {data}, length: {len(data)}")
    if len(data) < 4:
        logger.info(f"[admin_callbacks] checkuser недостаточно данных в callback")
        return
    
    # Для admin_checkuser_user_123456 формат
    if len(data) >= 4 and data[2] == "user":
        # Формат: admin_checkuser_user_123456
        try:
            userid = int(data[3])
            logger.info(f"[admin_callbacks] checkuser новый формат, userid: {userid}")
            await process_checkuser(callback.message, userid)
        except ValueError:
            logger.error(f"[admin_callbacks] checkuser ValueError при парсинге userid из {data[3]}")
            await callback.message.answer("❌ Неверный ID пользователя")
    elif data[2] == "manual":
        # Запрашиваем ручной ввод ID
        logger.info(f"[admin_callbacks] checkuser ручной ввод")
        await callback.message.answer(
            "✏️ <b>Ручной ввод ID</b>\n\nВведите ID или текст содержащий ID:"
        )
    else:
        # Старый формат: admin_checkuser_123456
        try:
            userid = int(data[2])
            logger.info(f"[admin_callbacks] checkuser старый формат, userid: {userid}")
            await process_checkuser(callback.message, userid)
        except ValueError:
            logger.error(f"[admin_callbacks] checkuser ValueError при парсинге userid из {data[2]}")
            await callback.message.answer("❌ Неверный ID пользователя")


@router.callback_query(lambda c: c.data.startswith("admin_resetuser_") and c.data != "admin_resetuser" and not c.data.startswith("admin_resetuser_confirm"))
async def handle_resetuser_callback(callback: CallbackQuery):
    """Обработчик callback для команды resetuser"""
    await callback.answer()
    
    if callback.from_user.id not in ADMIN:
        await callback.message.answer("❌ У вас нет доступа к админ-командам")
        return
    
    data = callback.data.split("_")
    if len(data) < 4:
        return
    
    # Для admin_resetuser_user_123456 формат
    if len(data) >= 4 and data[2] == "user":
        # Формат: admin_resetuser_user_123456
        try:
            userid = int(data[3])
            # Сразу выполняем сброс без подтверждения
            await process_resetuser(callback.message, userid)
        except ValueError:
            await callback.message.answer("❌ Неверный ID пользователя")
    elif data[2] == "manual":
        # Запрашиваем ручной ввод ID
        await callback.message.answer(
            "✏️ <b>Ручной ввод ID</b>\n\nВведите ID или текст содержащий ID:\n\n"
            "⚠️ ВНИМАНИЕ: Это действие удалит все данные пользователя!"
        )
    else:
        # Старый формат: admin_resetuser_123456
        try:
            userid = int(data[2])
            # Показываем подтверждение вместо прямого сброса
            text = f"✅ <b>Подтверждение сброса</b>\n\n⚠️ ВНИМАНИЕ: Это действие удалит все данные пользователя!\n\nПользователь: {userid}\n\nПодтвердите сброс:"
            from bot.keyboards.admin_keyboard import admin_confirm_keyboard
            await callback.message.edit_text(
                text,
                reply_markup=admin_confirm_keyboard("resetuser", userid)
            )
        except ValueError:
            await callback.message.answer("❌ Неверный ID пользователя")


@router.callback_query(lambda c: c.data.startswith("admin_add_advs_") and not c.data.startswith("admin_add_advs_confirm"))
async def handle_add_advs_callback(callback: CallbackQuery):
    """Обработчик callback для команды add_advs"""
    logger.info(f"[admin_callbacks] handle_add_advs_callback вызван с callback.data: {callback.data}")
    await callback.answer()
    
    if callback.from_user.id not in ADMIN:
        await callback.message.answer("❌ У вас нет доступа к админ-командам")
        return
    
    data = callback.data.split("_")
    if len(data) < 4:
        return
    
    # Для admin_add_advs_user_123456 формат
    if len(data) >= 5 and data[3] == "user":
        # Формат: admin_add_advs_user_123456
        try:
            userid = int(data[4])
            logger.info(f"[admin_callbacks] Вызываем process_add_advs с userid: {userid}")
            await process_add_advs(callback.message, userid)
        except ValueError:
            logger.error(f"[admin_callbacks] ValueError при парсинге userid из {data[4]}")
            await callback.message.answer("❌ Неверный ID пользователя")
    elif data[2] == "manual":
        # Запрашиваем ручной ввод ID
        await callback.message.answer(
            "✏️ <b>Ручной ввод ID</b>\n\nВведите ID или текст содержащий ID:"
        )
    else:
        # Старый формат: admin_add_advs_123456
        try:
            userid = int(data[2])
            logger.info(f"[admin_callbacks] Вызываем process_add_advs с userid: {userid}")
            await process_add_advs(callback.message, userid)
        except ValueError:
            logger.error(f"[admin_callbacks] ValueError при парсинге userid из {data[2]}")
            await callback.message.answer("❌ Неверный ID пользователя")


async def process_checkuser(message: Message, userid: int):
    """Обрабатывает команду checkuser для конкретного пользователя"""
    try:
        # Получаем информацию о таблицах
        tables_info = await get_user_tables_info(userid)
        
        if not tables_info:
            await message.answer(f"📊 Пользователь с ID {userid} не найден ни в одной таблице\n\nЭто означает, что пользователь еще не регистрировался в боте.")
            return
        
        # Формируем отчет с русскими названиями
        report = f"📊 Данные пользователя {userid}:\n\n"
        for table_name_ru, info in tables_info.items():
            if isinstance(info, int):
                report += f"• {table_name_ru}: {info} записей\n"
            else:
                report += f"• {table_name_ru}: {info}\n"
        
        await message.answer(report)
        
    except Exception as e:
        logger.error(f"Ошибка при проверке пользователя {userid}: {e}")
        await message.answer(f"❌ Ошибка при проверке пользователя {userid}: {e}")


async def process_resetuser(message: Message, userid: int):
    """Обрабатывает команду resetuser для конкретного пользователя"""
    try:
        logger.info(f"Начинаем сброс пользователя {userid}")
        
        # Удаляем все данные пользователя
        logger.info(f"Удаляем данные пользователя {userid}")
        await delete_user_data(userid)
        logger.info(f"Данные пользователя {userid} удалены")
        
        # Выдаем бесплатный доступ
        logger.info(f"Выдаем бесплатный доступ пользователю {userid}")
        await insert_advertisement(userid, datetime.now())
        logger.info(f"Бесплатный доступ выдан пользователю {userid}")
        
        # Создаем новую запись с 70 генерациями
        logger.info(f"Создаем запись с 70 генерациями для пользователя {userid}")
        pool = await connect()
        async with pool.acquire() as con:
            await con.execute(
                'INSERT INTO generation (userid, balance) VALUES ($1, $2)',
                userid, 70
            )
        logger.info(f"70 генераций начислены пользователю {userid}")
        
        # Отправляем уведомление пользователю
        notification_text = """Извините за неудобства 🙏 Вам нужно пройти повторное обучение модели.

1️⃣ Введите в боте команду 
/start
2️⃣ Пройдите регистрацию заново и загрузите фото
3️⃣ Когда появится шаг оплаты — просто нажмите кнопку «Оплата в рублях»
4️⃣ Оплата пропустится, и начнётся обучение модели.

Спасибо, что остаетесь с нами ❤️"""
        
        try:
            await bot.send_message(
                chat_id=userid,
                text=notification_text,
                disable_web_page_preview=True
            )
            logger.info(f"Уведомление отправлено пользователю {userid}")
        except Exception as e:
            logger.error(f"Не удалось отправить уведомление пользователю {userid}: {e}")
        
        await message.answer(f"✅ Сброс пользователя с ID {userid} выполнен успешно!\n\n💰 Пользователь получил 70 генераций\n📱 Уведомление отправлено")
        
        logger.info(f"Сброс пользователя {userid} завершен успешно")
        
    except Exception as e:
        logger.error(f"Ошибка при сбросе пользователя {userid}: {e}")
        await message.answer(f"❌ Ошибка при сбросе пользователя {userid}: {e}")


async def process_add_advs(message: Message, userid: int):
    """Обрабатывает команду add_advs для конкретного пользователя"""
    logger.info(f"[process_add_advs] Начинаем обработку для пользователя {userid}")
    try:
        logger.info(f"[process_add_advs] Вставляем запись в advertisement для пользователя {userid}")
        await insert_advertisement(userid, datetime.now())
        logger.info(f"[process_add_advs] Запись вставлена успешно")
        
        await message.answer(f"✅ Бесплатный доступ выдан пользователю с ID {userid}")
        
    except Exception as e:
        logger.error(f"Ошибка при выдаче бесплатного доступа пользователю {userid}: {e}")
        await message.answer(f"❌ Ошибка при выдаче бесплатного доступа пользователю {userid}: {e}")


@router.message(Command("checkuser"))
async def checkuser_command(msg: Message, state: FSMContext):
    """Команда /checkuser - запрашивает ID пользователя"""
    if msg.from_user.id not in ADMIN:
        return
    
    await state.set_state(AdminActionStates.waiting_for_user_id)
    temp_data = {}
    temp_data[msg.from_user.id] = {"action": "checkuser"}
    
    await msg.answer("🔍 <b>Проверить пользователя</b>\n\nВведите ID пользователя:")


@router.message(Command("resetuser"))
async def resetuser_command(msg: Message, state: FSMContext):
    """Команда /resetuser - запрашивает ID пользователя"""
    if msg.from_user.id not in ADMIN:
        return
    
    await state.set_state(AdminActionStates.waiting_for_user_id)
    temp_data = {}
    temp_data[msg.from_user.id] = {"action": "resetuser"}
    
    await msg.answer("🔄 <b>Сбросить пользователя</b>\n\n⚠️ ВНИМАНИЕ: Это действие удалит все данные пользователя!\n\nВведите ID пользователя:")


@router.message(Command("add_advs"))
async def add_advs_command(msg: Message, state: FSMContext):
    """Команда /add_advs - запрашивает ID пользователя"""
    if msg.from_user.id not in ADMIN:
        return
    
    await state.set_state(AdminActionStates.waiting_for_user_id)
    temp_data = {}
    temp_data[msg.from_user.id] = {"action": "add_advs"}
    
    await msg.answer("🎁 <b>Выдать бесплатный доступ</b>\n\nВведите ID пользователя:")


@router.message(F.reply_to_message)
async def handle_manual_input(msg: Message):
    """Обрабатывает ручной ввод ID пользователя"""
    if msg.from_user.id not in ADMIN:
        return
    
    reply_text = msg.reply_to_message.text.lower()
    
    # Определяем какое действие нужно выполнить
    action = None
    if "проверить данные" in reply_text:
        action = "checkuser"
    elif "сбросить" in reply_text:
        action = "resetuser"
    elif "бесплатный доступ" in reply_text:
        action = "add_advs"
    
    if not action:
        return
    
    # Извлекаем ID из текста
    user_ids = await extract_user_ids_from_text(msg.text)
    
    if not user_ids:
        await msg.answer("❌ Не удалось найти ID пользователя в тексте")
        return
    
    if len(user_ids) > 1:
        await msg.answer(f"⚠️ Найдено несколько ID: {user_ids}\nИспользуется первый: {user_ids[0]}")
    
    userid = user_ids[0]
    
    # Выполняем действие
    if action == "checkuser":
        await process_checkuser(msg, userid)
    elif action == "resetuser":
        await process_resetuser(msg, userid)
    elif action == "add_advs":
        await process_add_advs(msg, userid)


# Обработчик для ввода ID пользователя в состоянии FSM
@router.message(AdminActionStates.waiting_for_user_id)
async def handle_user_id_input(msg: Message, state: FSMContext):
    """Обрабатывает ввод ID пользователя в состоянии FSM"""
    if msg.from_user.id not in ADMIN:
        return
    
    try:
        user_id = int(msg.text.strip())
        user_data = temp_data.get(msg.from_user.id, {})
        action = user_data.get("action")
        
        if not action:
            await msg.answer("❌ Ошибка: действие не найдено")
            await state.clear()
            return
        
        # Выполняем действие в зависимости от типа
        if action == "checkuser":
            await process_checkuser(msg, user_id)
        elif action == "resetuser":
            await process_resetuser(msg, user_id)
        elif action == "add_advs":
            await process_add_advs(msg, user_id)
        else:
            await msg.answer(f"❌ Неизвестное действие: {action}")
        
        await state.clear()
        
    except ValueError:
        await msg.answer("❌ Ошибка: ID должен быть числом")
    except Exception as e:
        logger.error(f"Ошибка в handle_user_id_input: {e}")
        await msg.answer(f"❌ Ошибка: {e}")
        await state.clear()


# Обработчик для прямого ввода ID (только для текста с ID)
@router.message(lambda msg: msg.text and msg.text.strip() and not msg.text.startswith('/') and any(char.isdigit() for char in msg.text))
async def handle_direct_user_id(msg: Message, state: FSMContext):
    """Обрабатывает прямой ввод ID пользователя"""
    # Проверяем, что пользователь является админом
    if msg.from_user.id not in ADMIN:
        logger.info(f"[handle_direct_user_id] Пропускаем, так как пользователь {msg.from_user.id} не является админом")
        return
    
    # Проверяем, что нет активного состояния FSM
    current_state = await state.get_state()
    if current_state is not None:
        # Если админ в режиме творца, пропускаем обработку ID
        if current_state == "GodModeState:waiting_for_prompt":
            logger.info(f"[handle_direct_user_id] Админ {msg.from_user.id} в режиме творца, пропускаем обработку ID")
            return
        else:
            logger.info(f"[handle_direct_user_id] Пропускаем, так как активно состояние FSM: {current_state}")
            return
    
    # Проверяем, что это не команда и не callback
    if msg.text.startswith('/') or msg.text.startswith('admin_'):
        return
    
    # Проверяем, что это не кнопка админки
    admin_buttons = [
        "🔧 Админка", "👤 Проверить пользователя", "🔄 Сбросить пользователя", 
        "🎁 Выдать бесплатный доступ", "➕ Обновить генерации", "🔗 Создать рекламную ссылку",
        "📢 Рассылка", "💰 Создать счет для доната", "Стили", "Режим творца",
        "Генерации", "Поддержка", "Настройки", "Модели", "Пригласить друга 🎁",
        "Бесплатные генерации 🎁"
    ]
    if msg.text in admin_buttons:
        return
    
    try:
        # Извлекаем ID из текста через регулярные выражения
        import re
        
        # Паттерны для поиска ID
        patterns = [
            r'user_id:\s*(\d+)',  # user_id: 123456789
            r'id:\s*(\d+)',       # id: 123456789
            r'@(\w+)',            # @username
            r'\b(\d{8,})\b',      # числа от 8 цифр (ID пользователей Telegram)
            r'(\d{8,})',          # любые числа от 8 цифр (включая начало текста)
        ]
        
        user_ids = []
        
        # Отладочная информация
        logger.info(f"Обрабатываем текст: '{msg.text}'")
        
        for pattern in patterns:
            matches = re.findall(pattern, msg.text, re.IGNORECASE)
            logger.info(f"Паттерн {pattern}: найдено {len(matches)} совпадений: {matches}")
            
            for match in matches:
                if pattern == r'@(\w+)':
                    # Для username ищем в базе
                    username = match
                    userid = await get_userid_by_username(username)
                    if userid:
                        user_ids.append(userid)
                        logger.info(f"Найден username @{username} -> ID {userid}")
                else:
                    # Для числовых ID
                    user_ids.append(int(match))
                    logger.info(f"Найден ID: {match}")
        
        # Убираем дубликаты
        user_ids = list(set(user_ids))
        logger.info(f"Итоговые ID: {user_ids}")
        
        if not user_ids:
            # Не показываем ошибку для обычных сообщений
            logger.info("ID не найдены в тексте")
            return
        
        if len(user_ids) > 1:
            await msg.answer(f"⚠️ Найдено несколько ID: {user_ids}\nИспользуется первый: {user_ids[0]}")
        
        user_id = user_ids[0]
        
        # Показываем информацию о пользователе
        await process_checkuser(msg, user_id)
        
    except Exception as e:
        logger.error(f"Ошибка при обработке прямого ввода ID: {e}")
        await msg.answer(f"❌ Ошибка: {e}")


# @router.callback_query(lambda c: c.data.startswith("admin_resetuser_confirm"))
# async def handle_resetuser_confirm(callback: CallbackQuery):
#     """Обработчик подтверждения сброса пользователя"""
#     await callback.answer()
#     
#     if callback.from_user.id not in ADMIN:
#         await callback.message.answer("❌ У вас нет доступа к админ-командам")
#         return
#     
#     try:
#         # Добавляем отладочную информацию
#         logger.info(f"Callback data: {callback.data}")
#         parts = callback.data.split("_")
#         logger.info(f"Parts: {parts}")
#         logger.info(f"Parts length: {len(parts)}")
#         logger.info(f"Parts[-2]: {parts[-2] if len(parts) >= 2 else 'N/A'}")
#         logger.info(f"Parts[-1]: {parts[-1] if len(parts) >= 1 else 'N/A'}")
#         
#         # Формат: admin_resetuser_confirm_{user_id}_{data} где data может быть пустым
#         userid = int(parts[-2])  # Берем предпоследний элемент
#         logger.info(f"Parsed userid: {userid}")
#         
#         await process_resetuser(callback.message, userid)
#         
#     except Exception as e:
#         logger.error(f"Ошибка при подтверждении сброса пользователя: {e}")
#         logger.error(f"Callback data: {callback.data}")
#         logger.error(f"Parts: {parts if 'parts' in locals() else 'N/A'}")
#         await callback.message.answer(f"❌ Ошибка при сбросе пользователя: {e}")


# Удален дублирующийся обработчик - теперь используется в bot/handlers/callback/admin_callbacks.py


# Удален catch-all обработчик, который мешал работе других обработчиков
