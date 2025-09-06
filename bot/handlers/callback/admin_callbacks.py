from aiogram import Router, F
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from config import ADMIN
from bot.keyboards.admin_keyboard import (
    admin_main_keyboard, 
    admin_updgen_amount_keyboard,
    admin_confirm_keyboard,
    admin_back_keyboard
)
from bot.database.postgresql.select import get_balance, check_model_exists
from bot.database.postgresql.update import update_generations
import logging

router = Router()

# Состояния для FSM
class AdminStates(StatesGroup):
    waiting_for_user_id = State()
    waiting_for_amount = State()
    waiting_for_broadcast_text = State()
    waiting_for_donate_amount = State()
    waiting_for_ad_link_name = State()

# Словарь для хранения временных данных
temp_data = {}

# Удален отладочный обработчик


@router.callback_query(F.data == "admin_main")
async def admin_main_menu(callback: CallbackQuery):
    """Главное меню админки"""
    if callback.from_user.id not in ADMIN:
        await callback.answer("❌ У вас нет доступа к админ-панели")
        return
    
    admin_menu_text = """
🔧 <b>Админ-панель</b>

Выберите действие:
"""
    
    await callback.message.edit_text(admin_menu_text, reply_markup=admin_main_keyboard())


@router.callback_query(F.data == "admin_checkuser")
async def admin_checkuser_menu(callback: CallbackQuery, state: FSMContext):
    """Меню проверки пользователя"""
    if callback.from_user.id not in ADMIN:
        await callback.answer("❌ У вас нет доступа к админ-панели")
        return
    
    await state.set_state(AdminStates.waiting_for_user_id)
    temp_data[callback.from_user.id] = {"action": "checkuser"}
    
    text = "👤 <b>Проверить пользователя</b>\n\nВведите ID пользователя:"
    
    await callback.message.edit_text(
        text,
        reply_markup=admin_back_keyboard()
    )


@router.callback_query(F.data == "admin_resetuser")
async def admin_resetuser_menu(callback: CallbackQuery, state: FSMContext):
    """Меню сброса пользователя"""
    if callback.from_user.id not in ADMIN:
        await callback.answer("❌ У вас нет доступа к админ-панели")
        return
    
    await state.set_state(AdminStates.waiting_for_user_id)
    temp_data[callback.from_user.id] = {"action": "resetuser"}
    
    text = "🔄 <b>Сбросить пользователя</b>\n\n⚠️ ВНИМАНИЕ: Это действие удалит все данные пользователя!\n\nВведите ID пользователя:"
    
    await callback.message.edit_text(
        text,
        reply_markup=admin_back_keyboard()
    )


@router.callback_query(F.data == "admin_add_advs")
async def admin_add_advs_menu(callback: CallbackQuery, state: FSMContext):
    """Меню выдачи бесплатного доступа"""
    if callback.from_user.id not in ADMIN:
        await callback.answer("❌ У вас нет доступа к админ-панели")
        return
    
    await state.set_state(AdminStates.waiting_for_user_id)
    temp_data[callback.from_user.id] = {"action": "add_advs"}
    
    text = "🎁 <b>Выдать бесплатный доступ</b>\n\nВведите ID пользователя:"
    
    await callback.message.edit_text(
        text,
        reply_markup=admin_back_keyboard()
    )


@router.callback_query(F.data == "admin_updgen")
async def admin_updgen_menu(callback: CallbackQuery, state: FSMContext):
    """Меню обновления генераций"""
    if callback.from_user.id not in ADMIN:
        await callback.answer("❌ У вас нет доступа к админ-панели")
        return
    
    await state.set_state(AdminStates.waiting_for_user_id)
    temp_data[callback.from_user.id] = {"action": "updgen"}
    
    text = "➕ <b>Обновить генерации</b>\n\nВведите ID пользователя:"
    
    await callback.message.edit_text(
        text,
        reply_markup=admin_back_keyboard()
    )


@router.callback_query(F.data.startswith("admin_updgen_user_"))
async def admin_updgen_user_selected(callback: CallbackQuery):
    """Пользователь выбран для обновления генераций"""
    if callback.from_user.id not in ADMIN:
        await callback.answer("❌ У вас нет доступа к админ-панели")
        return
    
    user_id = int(callback.data.split("_")[-1])
    
    try:
        current_balance = await get_balance(user_id)
        text = f"➕ <b>Обновить генерации</b>\n\nПользователь: {user_id}\nТекущий баланс: {current_balance} генераций\n\nВыберите количество генераций для добавления:"
        
        await callback.message.edit_text(
            text,
            reply_markup=admin_updgen_amount_keyboard(user_id)
        )
        
    except Exception as e:
        logging.error(f"Ошибка в admin_updgen_user_selected: {e}")
        await callback.message.edit_text(
            f"❌ Ошибка: {e}",
            reply_markup=admin_back_keyboard()
        )


@router.callback_query(F.data == "no_action")
async def no_action_handler(callback: CallbackQuery):
    """Обработчик для кнопок-разделителей"""
    await callback.answer()


@router.callback_query(F.data.startswith("admin_updgen_amount_"))
async def admin_updgen_amount_selected(callback: CallbackQuery):
    """Количество генераций выбрано"""
    if callback.from_user.id not in ADMIN:
        await callback.answer("❌ У вас нет доступа к админ-панели")
        return
    
    parts = callback.data.split("_")
    user_id = int(parts[-2])
    amount = int(parts[-1])
    
    try:
        current_balance = await get_balance(user_id)
        new_balance = current_balance + amount
        
        # Формируем правильный текст в зависимости от знака
        if amount > 0:
            action_text = f"Добавлено: +{amount}"
        else:
            action_text = f"Вычтено: {amount}"
        
        # Сразу обновляем баланс без подтверждения
        await update_generations(user_id, amount)
        
        # Формируем текст сообщения
        if amount > 0:
            message_text = f"✅ Генерации обновлены!\n\nПользователь: {user_id}\nТекущий баланс: {current_balance}\n{action_text}\nНовый баланс: {new_balance}\n📱 Уведомление отправлено"
        else:
            message_text = f"✅ Генерации обновлены!\n\nПользователь: {user_id}\nТекущий баланс: {current_balance}\n{action_text}\nНовый баланс: {new_balance}"
        
        await callback.message.edit_text(
            message_text,
            reply_markup=admin_back_keyboard()
        )
        
    except Exception as e:
        logging.error(f"Ошибка в admin_updgen_amount_selected: {e}")
        await callback.message.edit_text(
            f"❌ Ошибка: {e}",
            reply_markup=admin_back_keyboard()
        )












# Обработчики для ручного ввода
@router.callback_query(F.data.endswith("_manual"))
async def admin_manual_input(callback: CallbackQuery, state: FSMContext):
    """Запрос на ручной ввод"""
    if callback.from_user.id not in ADMIN:
        await callback.answer("❌ У вас нет доступа к админ-панели")
        return
    
    action = callback.data.split("_")[1]  # checkuser, resetuser, add_advs, updgen
    
    await state.set_state(AdminStates.waiting_for_user_id)
    temp_data[callback.from_user.id] = {"action": action}
    
    text = f"✏️ <b>Ручной ввод ID</b>\n\nВведите ID пользователя:"
    
    await callback.message.edit_text(
        text,
        reply_markup=admin_back_keyboard()
    )


@router.message(AdminStates.waiting_for_user_id)
async def admin_handle_user_id(msg: Message, state: FSMContext):
    """Обработка введенного ID пользователя"""
    if msg.from_user.id not in ADMIN:
        return
    
    try:
        # Сначала пытаемся извлечь ID из текста через регулярные выражения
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
        
        # Ищем ID в тексте
        for pattern in patterns:
            matches = re.findall(pattern, msg.text, re.IGNORECASE)
            for match in matches:
                if pattern == r'@(\w+)':
                    # Для username ищем в базе
                    username = match
                    from bot.database.postgresql.select import get_userid_by_username
                    userid = await get_userid_by_username(username)
                    if userid:
                        user_ids.append(userid)
                else:
                    # Для числовых ID
                    user_ids.append(int(match))
        
        # Если ID найден в тексте, используем его
        if user_ids:
            user_id = user_ids[0]
            logging.info(f"Админ {msg.from_user.id} ввел текст с ID пользователя: {user_id}")
        else:
            # Если ID не найден, пытаемся парсить как число
            user_id = int(msg.text.strip())
            logging.info(f"Админ {msg.from_user.id} ввел ID пользователя: {user_id}")
        
        user_data = temp_data.get(msg.from_user.id, {})
        action = user_data.get("action")
        logging.info(f"Действие для админа {msg.from_user.id}: {action}")
        
        if not action:
            await msg.answer("❌ Ошибка: действие не найдено")
            await state.clear()
            return
        
        # Для resetuser, checkuser и add_advs не проверяем существование пользователя
        # Эти действия должны работать с любым ID
        logging.info(f"Пользователь {user_id} будет обработан для действия {action}")
        
        if action == "updgen":
            # Для updgen проверяем существование пользователя
            from bot.database.postgresql.select import check_user_exists_anywhere
            user_exists = await check_user_exists_anywhere(user_id)
            if not user_exists:
                await msg.answer(f"❌ Пользователь {user_id} не найден в базе данных")
                await state.clear()
                return
            
            # Для updgen нужно выбрать количество
            current_balance = await get_balance(user_id)
            text = f"➕ <b>Обновить генерации</b>\n\nПользователь: {user_id}\nТекущий баланс: {current_balance} генераций\n\nВыберите количество генераций для добавления:"
            
            await msg.answer(
                text,
                reply_markup=admin_updgen_amount_keyboard(user_id)
            )
        elif action == "checkuser":
            # Для checkuser сразу выполняем действие без подтверждения
            from bot.admin.admin_callbacks import process_checkuser
            await process_checkuser(msg, user_id)
        elif action == "resetuser":
            # Для resetuser сразу выполняем действие без подтверждения
            from bot.admin.admin_callbacks import process_resetuser
            await process_resetuser(msg, user_id)
        elif action == "add_advs":
            # Для add_advs сразу выполняем действие без подтверждения
            from bot.admin.admin_callbacks import process_add_advs
            await process_add_advs(msg, user_id)
        
        await state.clear()
        
    except ValueError:
        await msg.answer("❌ Ошибка: ID должен быть числом")
    except Exception as e:
        logging.error(f"Ошибка в admin_handle_user_id: {e}")
        await msg.answer(f"❌ Ошибка: {e}")
        await state.clear()


@router.callback_query(F.data.startswith("admin_updgen_manual_"))
async def admin_updgen_manual_amount(callback: CallbackQuery, state: FSMContext):
    """Запрос на ручной ввод количества генераций"""
    if callback.from_user.id not in ADMIN:
        await callback.answer("❌ У вас нет доступа к админ-панели")
        return
    
    user_id = int(callback.data.split("_")[-1])
    
    await state.set_state(AdminStates.waiting_for_amount)
    temp_data[callback.from_user.id] = {"action": "updgen", "user_id": user_id}
    
    text = f"✏️ <b>Ручной ввод количества</b>\n\nВведите количество генераций для пользователя {user_id}:\n\n➕ Положительное число - добавить генерации\n➖ Отрицательное число - вычесть генерации\n\nНапример: +10, -5, 20, -15"
    
    await callback.message.edit_text(
        text,
        reply_markup=admin_back_keyboard()
    )


@router.message(AdminStates.waiting_for_amount)
async def admin_handle_amount(msg: Message, state: FSMContext):
    """Обработка введенного количества генераций"""
    if msg.from_user.id not in ADMIN:
        return
    
    try:
        amount = int(msg.text.strip())
        user_data = temp_data.get(msg.from_user.id, {})
        user_id = user_data.get("user_id")
        
        if not user_id:
            await msg.answer("❌ Ошибка: пользователь не найден")
            await state.clear()
            return
        
        # Убираем проверку на положительное значение, разрешаем отрицательные
        # if amount <= 0:
        #     await msg.answer("❌ Ошибка: количество должно быть больше 0")
        #     return
        
        current_balance = await get_balance(user_id)
        new_balance = current_balance + amount
        
        # Проверяем, не пытается ли админ отнять больше, чем есть
        if amount < 0 and new_balance < 0:
            await msg.answer(f"❌ Ошибка: у пользователя {user_id} недостаточно генераций для вычитания {abs(amount)}. Текущий баланс: {current_balance}")
            return
        
        # Сразу обновляем баланс без подтверждения
        await update_generations(user_id, amount)
        
        # Формируем текст сообщения
        if amount > 0:
            message_text = f"✅ Генерации обновлены!\n\nПользователь: {user_id}\nТекущий баланс: {current_balance}\nДобавлено: +{amount}\nНовый баланс: {new_balance}\n📱 Уведомление отправлено"
        else:
            message_text = f"✅ Генерации обновлены!\n\nПользователь: {user_id}\nТекущий баланс: {current_balance}\nВычтено: {amount}\nНовый баланс: {new_balance}"
        
        await msg.answer(message_text)
        
        await state.clear()
        
    except ValueError:
        await msg.answer("❌ Ошибка: количество должно быть числом")
    except Exception as e:
        logging.error(f"Ошибка в admin_handle_amount: {e}")
        await msg.answer(f"❌ Ошибка: {e}")
        await state.clear()


@router.callback_query(F.data == "admin_donate")
async def admin_donate_menu(callback: CallbackQuery, state: FSMContext):
    """Меню создания счета для доната"""
    if callback.from_user.id not in ADMIN:
        await callback.answer("❌ У вас нет доступа к админ-панели")
        return
    
    await state.set_state(AdminStates.waiting_for_donate_amount)
    
    text = "💰 <b>Создать счет для доната</b>\n\nВведите сумму для доната (в звездах):"
    
    await callback.message.edit_text(
        text,
        reply_markup=admin_back_keyboard()
    )


@router.message(AdminStates.waiting_for_donate_amount)
async def admin_handle_donate_amount(msg: Message, state: FSMContext):
    """Обработка введенной суммы для доната"""
    if msg.from_user.id not in ADMIN:
        return
    
    try:
        amount = int(msg.text.strip())
        
        if amount <= 0:
            await msg.answer("❌ Ошибка: сумма должна быть больше 0")
            return
        
        # Создаем счет для доната
        from aiogram.types import LabeledPrice
        from bot_settings import bot
        
        title = "Поддержать автора ⭐"
        description = f"Пожертвовать {amount} звёзд"
        payload = f"donate:{msg.from_user.id}:{amount}"
        prices = [LabeledPrice(label=f"{amount} ⭐", amount=amount)]
        
        try:
            await bot.send_invoice(
                chat_id=msg.chat.id,
                title=title,
                description=description,
                payload=payload,
                currency="XTR",
                prices=prices,
                request_timeout=60
            )
        except Exception as e:
            logging.error(f"Ошибка при создании счета для доната: {e}")
            await msg.answer(f"❌ Ошибка при создании счета: {e}")
        
        await state.clear()
        
    except ValueError:
        await msg.answer("❌ Ошибка: сумма должна быть числом")
    except Exception as e:
        logging.error(f"Ошибка в admin_handle_donate_amount: {e}")
        await msg.answer(f"❌ Ошибка: {e}")
        await state.clear()
