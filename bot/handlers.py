from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message, ChatMemberUpdated
from aiogram.enums import ChatType

from .utils import save_user_and_group

router = Router()


@router.message(CommandStart())
async def start_handler(message: Message):
    await message.answer("Привет! Я бот Goatx.")


@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}))
async def group_handler(message: Message):
    await save_user_and_group(message)
