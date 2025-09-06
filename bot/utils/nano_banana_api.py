import asyncio
import aiohttp
import base64
from typing import List, Dict, Optional
from datetime import datetime

try:
    import replicate
    REPLICATE_AVAILABLE = True
except ImportError:
    REPLICATE_AVAILABLE = False
    print("WARNING: replicate package not installed. Install it with: pip install replicate")

from config import REPLICATE_TOKEN, NANO_BANANA_MODEL

class NanoBananaAPI:
    """Класс для работы с Nano Banana API"""
    
    def __init__(self):
        if not REPLICATE_AVAILABLE:
            raise ImportError("Пакет replicate не установлен. Установите его командой: pip install replicate")
        
        self.token = REPLICATE_TOKEN
        if not self.token:
            raise ValueError("REPLICATE_TOKEN не найден в конфигурации")
        
        try:
            self.client = replicate.Client(api_token=self.token)
        except Exception as e:
            raise RuntimeError(f"Ошибка инициализации Replicate клиента: {e}")
    
    # Убрано: используем ровно пользовательский промпт без автодополнений
    
    async def upload_image_to_external_service(self, image_data: bytes, mime_type: str, file_id: str = None, bot = None) -> Optional[str]:
        """Загружает изображение на внешний сервис и возвращает URL"""
        import logging
        logger = logging.getLogger(__name__)
        
        try:
            logger.info(f"Загружаем изображение размером {len(image_data)} байт")
            # (Отключено) Репликация через Replicate Files
            
            # Создаем клиент для последующих запросов
            import aiohttp
            from io import BytesIO
            
            # Внешние фотохостинги отключены по настройке. Используем Telegram URL → base64 как резерв
            # (Postimages, imgbb, freeimage.host — пропущены)
            
            # 4. Пробуем использовать Telegram Bot API для получения прямого URL
            if bot and file_id:
                try:
                    logger.info("Пробуем использовать Telegram Bot API для получения прямого URL")
                    
                    # Сначала получаем информацию о файле
                    file_info = await bot.get_file(file_id)
                    if file_info and file_info.file_path:
                        file_url = f"https://api.telegram.org/file/bot{bot.token}/{file_info.file_path}"
                        logger.info(f"Получен file_path: {file_info.file_path}")
                        
                        # Проверяем доступность файла
                        async with aiohttp.ClientSession() as session:
                            async with session.head(file_url) as response:
                                if response.status == 200:
                                    logger.info(f"Файл доступен через Telegram Bot API: {file_url[:50]}...")
                                    
                                    # Дополнительная проверка - пробуем скачать небольшой фрагмент файла
                                    try:
                                        async with session.get(file_url, headers={'Range': 'bytes=0-1023'}) as range_response:
                                            if range_response.status in [200, 206]:
                                                logger.info("Файл доступен для чтения через Telegram Bot API")
                                                return file_url
                                            else:
                                                logger.warning(f"Файл недоступен для чтения: {range_response.status}")
                                    except Exception as range_e:
                                        logger.warning(f"Ошибка при проверке доступности файла: {range_e}")
                                    
                                    return file_url
                                else:
                                    logger.error(f"Файл недоступен через Telegram Bot API: {response.status}")
                    else:
                        logger.error("Не удалось получить file_path от Telegram Bot API")
                except Exception as e:
                    logger.error(f"Ошибка при получении прямого URL через Telegram: {e}")
            
            # 5. Если все методы недоступны, используем base64 как последний fallback
            logger.warning("Все внешние сервисы недоступны, используем base64")
            logger.warning("API может не принять base64, но попробуем")
            
            try:
                b64_string = base64.b64encode(image_data).decode()
                data_url = f"data:{mime_type};base64,{b64_string[:50]}..."  # Показываем только начало
                logger.info(f"Создан base64 URL (обрезан): {data_url}")
                return data_url
            except Exception as fallback_e:
                logger.error(f"Ошибка при создании base64 fallback: {fallback_e}")
                return None
            
        except Exception as e:
            logger.error(f"Ошибка при загрузке изображения: {e}")
            
            # Fallback на base64 как последняя попытка
            logger.warning("Не удалось загрузить изображение на внешние сервисы")
            logger.warning("Используем base64 как последний fallback")
            
            try:
                b64_string = base64.b64encode(image_data).decode()
                data_url = f"data:{mime_type};base64,{b64_string[:50]}..."  # Показываем только начало
                logger.info(f"Создан base64 URL (обрезан): {data_url}")
                return data_url
            except Exception as fallback_e:
                logger.error(f"Ошибка при создании base64 fallback: {fallback_e}")
                return None
    
    async def download_image_as_url(self, file_id: str, bot) -> Optional[str]:
        """Скачивает изображение из Telegram и возвращает URL для API"""
        import logging
        logger = logging.getLogger(__name__)
        
        try:
            # Получаем файл из Telegram
            file = await bot.get_file(file_id)
            
            # Скачиваем файл
            async with aiohttp.ClientSession() as session:
                file_url = f"https://api.telegram.org/file/bot{bot.token}/{file.file_path}"
                async with session.get(file_url) as response:
                    if response.status == 200:
                        image_data = await response.read()
                        
                        # Определяем формат изображения по расширению файла
                        file_ext = file.file_path.split('.')[-1].lower()
                        if file_ext in ['jpg', 'jpeg']:
                            mime_type = 'image/jpeg'
                        elif file_ext == 'png':
                            mime_type = 'image/png'
                        elif file_ext == 'webp':
                            mime_type = 'image/webp'
                        else:
                            mime_type = 'image/jpeg'  # По умолчанию
                        
                        # Загружаем изображение на внешний сервис и получаем URL
                        url = await self.upload_image_to_external_service(image_data, mime_type, file_id, bot)
                        if url:
                            logger.info(f"Получен URL изображения: {url[:50]}...")
                            return url
                        else:
                            logger.error("Не удалось получить URL изображения")
                    else:
                        logger.error(f"Ошибка загрузки файла из Telegram: {response.status}")
            return None
        except Exception as e:
            logger.error(f"Ошибка при скачивании изображения: {e}")
            return None
    
    async def process_images(self, image_urls: List[str], prompt: str) -> Optional[Dict]:
        """Обрабатывает изображения через Nano Banana API"""
        
        import logging
        logger = logging.getLogger(__name__)
        
        try:
            # Начинаем обработку изображений
            
            # Проверяем, есть ли изображения
            if not image_urls or not image_urls[0]:
                logger.error("Пустое изображение для API")
                return None
            
            logger.info(f"Отправляем запрос к API с {len(image_urls)} изображениями, модель: {NANO_BANANA_MODEL}")
            logger.info(f"Промпт: {prompt}")
            logger.info(f"URL первого изображения: {image_urls[0][:50]}...")
            
            # Согласно документации Replicate для google/nano-banana, используем параметр image_input (массив)
            # Проверяем размер изображений, если они в base64
            for idx, img in enumerate(image_urls, start=1):
                if isinstance(img, str) and img.startswith('data:image'):
                    image_size = len(img)
                    logger.info(f"Изображение {idx}: base64 длина {image_size} символов")
                    if image_size > 1000000:  # Больше 1MB в base64
                        logger.error(f"Изображение {idx} слишком большое для API (больше 1MB)")
                        return None
                    elif image_size > 500000:  # Больше 500KB в base64
                        logger.warning(f"Изображение {idx} довольно большое, API может не принять его")
            
            # Используем промпт пользователя без изменений
            enhanced_prompt = prompt
            
            input_data = {
                "prompt": enhanced_prompt,
                "image_input": image_urls,  # Передаем все изображения
                "output_format": "jpg"
            }
            
            logger.info(f"Отправляем данные в API: {input_data}")
            
            # Используем Replicate Python client для трансформации изображения
            loop = asyncio.get_running_loop()
            logger.info(f"Отправляем запрос к Replicate API с моделью {NANO_BANANA_MODEL}")
            
            try:
                logger.info(f"Отправляем запрос к Replicate API...")
                result = await loop.run_in_executor(
                    None,
                    lambda: self.client.run(
                        NANO_BANANA_MODEL,
                        input=input_data
                    )
                )
                logger.info(f"Получен результат от Replicate API: {result}")
            except Exception as api_error:
                logger.error(f"Ошибка при вызове Replicate API: {api_error}")
                logger.error(f"Тип ошибки: {type(api_error)}")
                if hasattr(api_error, '__dict__'):
                    logger.error(f"Детали ошибки: {api_error.__dict__}")
                raise api_error
            
            if result:
                logger.info(f"Получен результат от API: {result}")
                logger.info(f"Тип результата: {type(result)}")
                logger.info(f"Атрибуты результата: {dir(result)}")
                
                # Проверяем, есть ли ошибка в результате
                if hasattr(result, 'error') and result.error:
                    logger.error(f"API вернул ошибку: {result.error}")
                    if hasattr(result, 'logs'):
                        logger.error(f"Логи API: {result.logs}")
                    return None
                
                # Если результат — словарь c ключом output
                if isinstance(result, dict) and 'output' in result:
                    output = result.get('output')
                    if isinstance(output, list) and len(output) > 0:
                        return {"status": "succeeded", "output": output}
                    if isinstance(output, str):
                        return {"status": "succeeded", "output": [output]}
                
                # Если вернулась сразу строка-URL
                if isinstance(result, str):
                    logger.info("Получен строковый URL результата")
                    return {
                        "status": "succeeded",
                        "output": [result]
                    }

                # Согласно документации Replicate, результат может иметь метод/атрибут .url
                if hasattr(result, 'url'):
                    try:
                        url_attr = getattr(result, 'url')
                        url = url_attr() if callable(url_attr) else url_attr
                        logger.info(f"Получен URL через result.url(): {url[:50]}...")
                        return {
                            "status": "succeeded",
                            "output": [url]
                        }
                    except Exception:
                        # Тихо переходим к другим вариантам разбора без лишних логов
                        pass
                
                # Fallback на старую логику для совместимости
                if hasattr(result, 'urls') and isinstance(result.urls, dict):
                    logger.info(f"Найден атрибут urls: {result.urls}")
                    
                    # Ищем URL для скачивания результата
                    if 'stream' in result.urls:
                        url = result.urls['stream']
                        logger.info(f"Используем stream URL: {url[:50]}...")
                        return {
                            "status": "succeeded",
                            "output": [url]
                        }
                    elif 'get' in result.urls:
                        url = result.urls['get']
                        logger.info(f"Используем get URL: {url[:50]}...")
                        return {
                            "status": "succeeded",
                            "output": [url]
                        }
                    else:
                        # Если нет stream или get, берем первый доступный URL
                        first_url = list(result.urls.values())[0]
                        logger.info(f"Используем первый доступный URL: {first_url[:50]}...")
                        return {
                            "status": "succeeded",
                            "output": [first_url]
                        }
                elif isinstance(result, list) and len(result) > 0:
                    # Если результат — список, собираем все возможные URL/строки
                    collected: List[str] = []
                    for idx, item in enumerate(result, start=1):
                        try:
                            if isinstance(item, str):
                                collected.append(item)
                                continue
                            if hasattr(item, 'url') and callable(getattr(item, 'url')):
                                collected.append(item.url())
                                continue
                            if hasattr(item, 'url') and isinstance(item.url, str):
                                collected.append(item.url)
                                continue
                            if hasattr(item, 'urls') and isinstance(item.urls, dict):
                                if 'stream' in item.urls:
                                    collected.append(item.urls['stream'])
                                elif 'get' in item.urls:
                                    collected.append(item.urls['get'])
                                else:
                                    collected.append(list(item.urls.values())[0])
                                continue
                            # Последний шанс — строковое представление
                            collected.append(str(item))
                        except Exception as list_e:
                            logger.warning(f"Не удалось разобрать элемент результата {idx}: {list_e}")
                    if collected:
                        return {"status": "succeeded", "output": collected}
                else:
                    # Возвращаем строковое представление без лишних логов
                    return {
                        "status": "succeeded",
                        "output": [str(result)]
                    }
            else:
                logger.error("API вернул пустой результат")
                logger.error(f"Тип результата: {type(result)}")
                if result is not None:
                    logger.error(f"Значение результата: {result}")
                return None
                        
        except Exception as e:
            logger.error(f"Ошибка при обработке изображений: {e}")
            logger.error(f"Тип ошибки: {type(e)}")
            
            # Добавляем детали ошибки
            if hasattr(e, '__dict__'):
                logger.error(f"Детали ошибки: {e.__dict__}")
            
            # Специальная обработка ошибок Replicate
            error_str = str(e).lower()
            if "quota exceeded" in error_str or "rate limit" in error_str:
                logger.error("Превышен лимит запросов к API")
            elif "invalid input" in error_str or "bad request" in error_str:
                logger.error("Неверный формат входных данных")
            elif "authentication" in error_str or "unauthorized" in error_str:
                logger.error("Ошибка аутентификации API")
            elif "timeout" in error_str or "timed out" in error_str:
                logger.error("Превышено время ожидания API")
            elif "model not found" in error_str:
                logger.error("Модель не найдена")
            elif "no image content found" in error_str:
                logger.error("API не может найти содержимое изображения в ответе")
                logger.error("Возможно, изображение слишком большое или в неподдерживаемом формате")
            elif "no image" in error_str or "image" in error_str:
                logger.error("Проблема с изображением")
            
            return None
    
    async def process_user_photos(self, user_photos: List[Dict], prompt: str, bot) -> Optional[List[str]]:
        """Обрабатывает фотографии пользователя"""
        import logging
        logger = logging.getLogger(__name__)
        
        try:
            # Проверяем входные данные
            if not user_photos or not isinstance(user_photos, list):
                logger.error(f"Неверный формат user_photos: {type(user_photos)}")
                return None
            
            if not prompt or not isinstance(prompt, str):
                logger.error(f"Неверный формат prompt: {type(prompt)}")
                return None
            
            if not bot:
                logger.error("Bot объект не передан")
                return None
            
            logger.info(f"Начинаем обработку {len(user_photos)} фотографий")
            logger.info(f"Промпт: {prompt}")
            
            # Создаем описание фото для промпта
            photo_descriptions = []
            for i, photo in enumerate(user_photos):
                photo_number = photo.get('photo_number', i + 1)
                photo_descriptions.append(f"фото номер {photo_number}")
            
            # Добавляем информацию о фото в промпт
            if len(photo_descriptions) > 1:
                enhanced_prompt = f"У вас есть {len(photo_descriptions)} фотографий: {', '.join(photo_descriptions)}. {prompt}"
            else:
                enhanced_prompt = f"У вас есть {photo_descriptions[0]}. {prompt}"
            
            logger.info(f"Улучшенный промпт: {enhanced_prompt}")
            
            # Начинаем обработку фотографий
            # Конвертируем все изображения в URL
            image_urls = []
            for i, photo in enumerate(user_photos):
                if not isinstance(photo, dict):
                    logger.error(f"Фото {i+1} не является словарем: {type(photo)}")
                    continue
                
                photo_number = photo.get('photo_number', i+1)
                file_id = photo.get('file_id')
                
                if not file_id:
                    logger.error(f"Фото {photo_number} не содержит file_id")
                    continue
                
                logger.info(f"Обрабатываем фото {photo_number}: file_id={file_id}")
                
                # Обрабатываем фото
                image_url = await self.download_image_as_url(file_id, bot)
                if image_url:
                    image_urls.append(image_url)
                    logger.info(f"Фото {photo_number} успешно загружено, получен URL: {image_url[:50]}...")
                else:
                    logger.error(f"Не удалось загрузить фото {photo_number}")

            
            if not image_urls:
                logger.error("Не удалось загрузить ни одного изображения")
                return None
            
            logger.info(f"Успешно загружено {len(image_urls)} изображений для обработки")
            
            # Обрабатываем изображения (группой)
            logger.info("Отправляем изображения на обработку через Nano Banana API (группой)")
            result = await self.process_images(image_urls, enhanced_prompt)
            
            if result and result.get("status") == "succeeded":
                output = result.get("output")
                if isinstance(output, list) and len(output) > 0:
                    logger.info(f"Получено {len(output)} результатов — отдаём только первый")
                    return [output[0]]
                if isinstance(output, str):
                    return [output]
                logger.error(f"Неожиданный формат output: {output}")
                logger.error(f"Тип output: {type(output)}")
            else:
                logger.error(f"Групповая обработка неуспешна или пустой результат: {result}")
                if result:
                    logger.error(f"Тип результата: {type(result)}")
                    logger.error(f"Ключи результата: {result.keys() if hasattr(result, 'keys') else 'N/A'}")
                
                # Политика изменилась: без поштучных фолбэков. Любая неудача — общий отказ
            
            return None
            
        except Exception as e:
            logger.error(f"Ошибка при обработке фотографий пользователя: {e}")
            logger.error(f"Тип ошибки: {type(e)}")
            if hasattr(e, '__dict__'):
                logger.error(f"Детали ошибки: {e.__dict__}")
            return None

# Создаем экземпляр API
nano_banana = NanoBananaAPI()
