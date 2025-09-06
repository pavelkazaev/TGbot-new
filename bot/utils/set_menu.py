from aiogram.types import BotCommand, BotCommandScopeChat

from bot_settings import bot


async def set_menu(userid: int):
        try:
            personal_cmds = [
                BotCommand(command="menu", description="Открыть главное меню 💥"),

            ]
            await bot.set_my_commands(
                commands=personal_cmds,
                scope=BotCommandScopeChat(chat_id=int(userid))     
            )
        except:
            pass