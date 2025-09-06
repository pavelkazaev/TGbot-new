import replicate
import asyncio
import aiohttp
from typing import Optional, Dict, List
from config import REPLICATE_TOKEN, TRAINING_STEPS
from bot.utils.files import log_error_to_db

class ReplicateModelManager:
    def __init__(self):
        self.client = replicate.Client(api_token=REPLICATE_TOKEN)
         
    async def create_model(
        self,
        name: str,
        owner: str = "budka",
        visibility: str = "private",
        hardware: str = "gpu-l40s"
    ) -> Optional[dict]:
        """Создание модели с обработкой ошибок (асинхронно)"""
        try:
            loop = asyncio.get_running_loop()
            result = await loop.run_in_executor(
                None,
                lambda: self.client.models.create(
                    owner=owner,
                    name=name,
                    visibility=visibility,
                    hardware=hardware
                )
            )
            return f"{owner}/{name}"
        except replicate.exceptions.ReplicateException as e:
            print(f"Ошибка создания модели: {str(e)}")
            await log_error_to_db(0, f"Ошибка создания модели: {str(e)}", "replicate_flux_lora_api.py/create_model")
            return None
        except Exception as e:
            await log_error_to_db(0, f"Неожиданная ошибка создания модели: {str(e)}", "replicate_flux_lora_api.py/create_model")
            return None

    async def train_model(
        self,
        input_images: str,
        destination: str,
        token_string: str,
        steps: int = TRAINING_STEPS,

    ) -> Optional[str]:
        """Запуск обучения согласно документации FLUX (асинхронно).
        Если указан webhook_completed, Replicate API отправит POST-запрос на указанный URL по завершении обучения."""
        try:
            loop = asyncio.get_running_loop()
            training = await loop.run_in_executor(
                None,
                lambda: self.client.trainings.create(
                    version="ostris/flux-dev-lora-trainer:c6e78d2501e8088876e99ef21e4460d0dc121af7a4b786b9a4c2d75c620e300d",  # Актуальная версия из документации
                    input={
                        "steps": steps,
                        "hardware": "gpu-h100-2x",
                        "lora_rank": 16,
                        "optimizer": "adamw8bit",
                        "batch_size": 1,
                        "resolution": "512,768,1024",
                        "autocaption": False,
                        "input_images": input_images,
                        "token_string": token_string,
                        "trigger_word": "TOK",
                        "learning_rate": 0.0004,
                        "wandb_project": "flux_train_replicate",
                        "caption_prefix": "photo",
                        "wandb_save_interval": 100,
                        "caption_dropout_rate": 0,
                        "cache_latents_to_disk": False,
                        "wandb_sample_interval": 100,
                        "gradient_checkpointing": False,
                        "use_face_detection_instead": True                                   
                    },
                    destination=destination,
                    webhook="https://clickpick.pro/webhook/training",
                    webhook_events_filter=["completed"]
                )
            )
            print(f"Training ID: {training.id}")
            return training.id
        except replicate.exceptions.ModelError as e:
            print(f"Ошибка обучения: {str(e)}")
            return None

    async def get_training_status(self, training_id: str) -> Dict:
        """Получение статуса с обработкой 404 (асинхронно)"""
        try:
            loop = asyncio.get_running_loop()
            training = await loop.run_in_executor(None, lambda: self.client.trainings.get(training_id))
            return {
                "status": training.status,
                "version": training.output.get("version") if training.output else None,
                "error": training.error
            }
        except replicate.exceptions.NotFoundError:
            return {"error": "Training not found"}
        except Exception as e:
            return {"error": str(e)}


    def generate_images(self, model_version: str, prompt: str, generations_id: str, token_string: str = None, aspect_ratio: str = "1:1") -> None:
        # Запускаем фоновую задачу — без ожидания
        if token_string is not None:
            prompt = f"photo {token_string}, "+prompt
        
        asyncio.create_task(self._fire_and_forget(model_version, prompt, generations_id, aspect_ratio))

    async def _fire_and_forget(self, model_version: str, prompt: str, generations_id: str, aspect_ratio: str = "1:1"):
        url = "https://api.replicate.com/v1/predictions"
        headers = {
            "Authorization": f"Bearer {REPLICATE_TOKEN}",
            "Content-Type": "application/json"
        }
        payload = {
            "version": model_version,
            "input": {
                "prompt": prompt,
                "num_outputs": 1,
                "model": "dev",
                "go_fast": False,
                "lora_scale": 1,
                "megapixels": "1",
                "num_outputs": 1,
                "aspect_ratio": aspect_ratio,
                "guidance_scale": 4.5,
                "output_quality": 80,
                "prompt_strength": 0.8,
                "extra_lora_scale": 1,
                "num_inference_steps": 28,
                "disable_safety_checker": True,
            },
            "webhook": f"https://clickpick.pro/webhook/generate?id={generations_id}",
            "webhook_events_filter": ["completed"]
        }

        timeout = aiohttp.ClientTimeout(total=30)  # Увеличиваем таймаут с 10 до 30 секунд

        print(f"[INFO] Отправляем запрос на генерацию: model_version={model_version}, generations_id={generations_id}, aspect_ratio={aspect_ratio}")

        async with aiohttp.ClientSession(timeout=timeout) as session:
            try:
                async with session.post(url, headers=headers, json=payload) as resp:
                    if resp.status in (200, 201):
                        response_data = await resp.json()
                        prediction_id = response_data.get("id")
                        print(f"[SUCCESS] Запрос на генерацию отправлен успешно: prediction_id={prediction_id}, generations_id={generations_id}")
                    else:
                        error_text = await resp.text()
                        print(f"[ERROR] Ошибка при отправке запроса на генерацию: {resp.status} — {error_text}")
                        print(f"[ERROR] generations_id={generations_id}, model_version={model_version}")
                        # Логируем ошибку в базу
                        try:
                            from bot.database.redis.redis_storage import get_user_data
                            userid = await get_user_data(key=model_version, field="userid")
                            await log_error_to_db(
                                userid=int(userid) if userid is not None else 0,
                                err_text=f"Ошибка при отправке запроса на генерацию: {resp.status} — {error_text}",
                                err_module="replicate_flux_lora_api.py/_fire_and_forget"
                            )
                        except Exception as log_e:
                            print(f"[ERROR] Не удалось залогировать ошибку: {log_e}")
            except Exception as e:
                print(f"[EXCEPTION] Ошибка при отправке запроса на генерацию: {e}")
                print(f"[EXCEPTION] generations_id={generations_id}, model_version={model_version}")
                # Логируем ошибку в базу
                try:
                    from bot.database.redis.redis_storage import get_user_data
                    userid = await get_user_data(key=model_version, field="userid")
                    await log_error_to_db(
                        userid=int(userid) if userid is not None else 0,
                        err_text=f"Исключение при отправке запроса на генерацию: {e}",
                        err_module="replicate_flux_lora_api.py/_fire_and_forget"
                    )
                except Exception as log_e:
                    print(f"[ERROR] Не удалось залогировать ошибку: {log_e}")



# Пример использования (асинхронный)
# if __name__ == "__main__":
#     async def main():
#         manager = ReplicateModelManager()
# #         # 1. Создание модели (пропустить если уже создана)
#         model = await manager.create_model(
#             name="test_1000_steps",
#             hardware="gpu-l40s"
#         )
# #         print(model)
#         # 2. Запуск обучения
#         training_id = await manager.train_model(
#             input_images="https://clickpick.pro/dataset/758707587.zip",  # Обязательно заменить!
#             destination="budka/test_1000_steps",   # Куда сохранить
#             steps=2000               # Минимум 400 шагов
#         )
#         print(training_id)
#         # print(training_id)
# #         # if not training_id:
# #         #     import sys
# #         #     sys.exit("Ошибка запуска обучения")
# #         # 3. Ожидание завершения
# #         version = await manager.wait_for_training("56f8btz6fdrmc0cp5xwtttpkhr")
# #         if not version:
# #             import sys
# #             sys.exit("Обучение завершилось с ошибкой")
# #         print(f"Обученная версия: {version}")
# #         # 4. Генерация изображений
#         results = await manager.generate_images(
#             model_version="6dd803d23248f4cb8f463eeb25063717ad630a3c2d28ec04d3861e6012e17619",
#             prompt="portrait of a person",  # Без trigger_word
#             trigger_word="TOK",             # Добавится автоматически
#             num_outputs=1
#         )
# #         print("Результаты:", results)

    # asyncio.run(main())
