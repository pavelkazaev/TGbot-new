import asyncpg
from bot.database.postgresql.config import host, user, password, db_name

# Глобальная переменная для пула соединений
db_pool = None

# Создание пула подключений один раз
async def connect():
    global db_pool
    if db_pool is None:
        db_pool = await asyncpg.create_pool(
            host=host,
            user=user,
            password=password,
            database=db_name,
            ssl=False,
            max_size=100,
        )
    return db_pool
