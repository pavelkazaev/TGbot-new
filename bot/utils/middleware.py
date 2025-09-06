import asyncio
from aiogram.dispatcher.middlewares.base import BaseMiddleware


class AlbumMiddleware(BaseMiddleware):
    def __init__(self):
        self.album_data = {}  # Хранит сообщения медиагрупп
        self.tasks = {}       # Хранит задачи для отложенной обработки

    async def process_album(self, media_group_id, handler, event, data):
        """Обрабатывает собранный альбом после таймаута"""
        album = self.album_data.pop(media_group_id, [])
        if album:
            data["album"] = album
            await handler(event, data)

    async def __call__(self, handler, event, data):
        # Если это одиночное фото (нет media_group_id), передаем сразу в обработчик
        if not event.media_group_id:
            return await handler(event, data)
        
        # Это сообщение из медиагруппы
        media_group_id = event.media_group_id
        if media_group_id not in self.album_data:
            self.album_data[media_group_id] = []
        
        # Добавляем сообщение в альбом
        self.album_data[media_group_id].append(event)
        
        # Отменяем предыдущую задачу для этой медиагруппы, если она есть
        if media_group_id in self.tasks:
            self.tasks[media_group_id].cancel()
        
        # Планируем новую задачу для обработки альбома после задержки
        self.tasks[media_group_id] = asyncio.create_task(
            self.delayed_process(media_group_id, handler, event, data)
        )
        return

    async def delayed_process(self, media_group_id, handler, event, data):
        """Ждет 1 секунду и обрабатывает альбом"""
        await asyncio.sleep(1)  # Ждем 1 секунду для сбора всех сообщений
        await self.process_album(media_group_id, handler, event, data)
        self.tasks.pop(media_group_id, None)  # Удаляем задачу после выполнения