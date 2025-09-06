from bot.database.postgresql.db import connect
import asyncpg

async def delete_user_data(userid: int) -> None:
    """
    Удаляет данные пользователя только из определенных таблиц при сбросе
    Исключает финансовые данные и рекламные/реферальные данные
    """
    # Список таблиц, из которых нужно удалить данные пользователя
    tables_to_clear = [
        "generation", 
        "model",
        "ttclid",
        "error_log"
    ]
    
    deleted_tables = []  # Список таблиц, из которых были удалены данные
    
    pool = await connect()
    async with pool.acquire() as con:
        for table_name in tables_to_clear:
            try:
                # Проверяем, существует ли таблица и есть ли в ней колонка userid
                table_exists = await con.fetchval(
                    """
                    SELECT EXISTS (
                        SELECT 1 FROM information_schema.columns 
                        WHERE table_schema = 'public' 
                        AND table_name = $1 
                        AND column_name = 'userid'
                    )
                    """,
                    table_name
                )
                
                if table_exists:
                    # Получаем количество записей перед удалением
                    count_before = await con.fetchval(
                        f'SELECT COUNT(*) FROM "{table_name}" WHERE userid = $1',
                        userid
                    )
                    
                    await con.execute(
                        f'DELETE FROM "{table_name}" WHERE userid = $1',
                        userid
                    )
                    
                    if count_before and count_before > 0:
                        deleted_tables.append(f"{table_name}({count_before})")
                        print(f"✅ Удалены {count_before} записей из таблицы {table_name} для пользователя {userid}")
                    else:
                        print(f"📝 В таблице {table_name} не найдено записей для пользователя {userid}")
                else:
                    print(f"Таблица {table_name} не содержит колонку userid, пропускаем")
                    
            except Exception as e:
                print(f"Ошибка при удалении из таблицы {table_name}: {e}")
                continue
    
    # Возвращаем информацию о том, из каких таблиц были удалены данные
    if deleted_tables:
        print(f"✅ Удалены данные из таблиц: {', '.join(deleted_tables)}")
    else:
        print(f"✅ Сброс данных пользователя {userid} выполнен (данные не найдены для удаления)")

async def delete_user_photo(userid: int, photo_number: int) -> bool:
    """Удаляет конкретное фото пользователя по номеру"""
    pool = await connect()
    async with pool.acquire() as con:
        result = await con.execute(
            'DELETE FROM user_photos WHERE userid = $1 AND photo_number = $2',
            userid, photo_number
        )
        # Возвращаем True, если была удалена хотя бы одна запись
        return result.split()[-1] != '0'

async def delete_all_user_photos(userid: int) -> int:
    """Удаляет все фотографии пользователя. Возвращает количество удаленных фото"""
    pool = await connect()
    async with pool.acquire() as con:
        result = await con.execute(
            'DELETE FROM user_photos WHERE userid = $1',
            userid
        )
        # Извлекаем количество удаленных записей из результата
        return int(result.split()[-1])