from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.filters import CommandStart
from aiogram.types import ChatMemberUpdated, Message

from .parser import parse_message
from .utils import save_user_and_group

router = Router()


@router.message(CommandStart())
async def start_handler(message: Message):
    await message.answer("Привет! Я бот Goatx.")


@router.my_chat_member()
async def on_bot_added_to_group(event: ChatMemberUpdated):
    print(123, event.new_chat_member.status)
    if event.new_chat_member.status == "member" or event.new_chat_member.status == "administrator":
        print("Bot added to group!")
        await save_user_and_group(event)


@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP, ChatType.CHANNEL}))
async def group_handler(message: Message):
    await parse_message(message)


@router.channel_post()
async def handle_channel_post(message: Message):
    await parse_message(message)
