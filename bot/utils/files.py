from pathlib import Path
import asyncio
import os
import zipfile
from datetime import datetime
from bot.database.postgresql.insert import insert_error_log

# Функция удаляет все файлы в переданной ей временной директории (temp_dir), а затем пытается удалить и саму директорию
async def cleanup_temp_files(temp_dir: Path):
    for file in temp_dir.glob("*"):
        try:
            if file.is_file():
                file.unlink()
        except Exception as e:
            print(f"Error deleting {file}: {e}")
    try:
        temp_dir.rmdir()
    except Exception:
        pass


# Подготавливает zip-архив с датасетом пользователя
async def prepare_dataset(
    files: list,
    user_id: int,
    temp_dir: Path
) -> str:
    zip_filename = f"{user_id}.zip"
    zip_path = temp_dir / zip_filename
    
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for file in files:
            zipf.write(file, file.name)
    
    return str(zip_path)


async def file_exists(filename: str) -> bool:
    dir_path = "/home/photo_dataset/"

    # Строим абсолютный путь
    full_path = os.fspath(Path(dir_path) / filename)

    # Проверка через отдельный поток, чтобы не блокировать event loop
    return await asyncio.to_thread(os.path.isfile, full_path)


async def log_error_to_db(userid: int, err_text: str, err_module: str):
    """
    Универсальная функция для логирования ошибок в базу данных error_log
    :param userid: TG ID пользователя
    :param err_text: Текст ошибки
    :param err_module: Модуль/файл/процедура, где произошла ошибка
    """
    await insert_error_log(userid, err_text, err_module, datetime.now())

