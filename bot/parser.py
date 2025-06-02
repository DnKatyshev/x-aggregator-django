import os
import re
import tempfile

from aiogram import Bot, types
from asgiref.sync import sync_to_async
from django.conf import settings
from django.core.files import File as DjangoFile

from AppealsApp.models import Appeal, File
from FinanceApp.models import Orders

from .models import MessageTemplate, TelegramGroup
from .utils import detect_file_type
from TraderApp.integrations.payup import PayUp
from aiogram.enums import ChatType

payup = PayUp()

bot = Bot(token=settings.BOT_TOKEN)


@sync_to_async
def get_templates(chat_id):
    group = TelegramGroup.objects.filter(chat_id=chat_id).first()
    if group is None:
        return
    return list(group.templates.filter(group=group))


@sync_to_async
def get_group(chat_id):
    return TelegramGroup.objects.filter(chat_id=chat_id).first()


@sync_to_async
def get_admin_group():
    return TelegramGroup.objects.filter(is_support=True).first()


@sync_to_async
def get_order(invid):
    return Orders.objects.filter(invid=invid).last()


@sync_to_async
def existing_appeal_check(order):
    return Appeal.objects.filter(order=order, status=Appeal.Status.PENDING).exists()


@sync_to_async
def create_appeal(order, amount, merchant_user, file_instance):
    appeal = Appeal.objects.create(
        order=order,
        sum=amount,
        user=merchant_user,
    )
    appeal.files.set([file_instance.code])
    return appeal


def extract_keywords(text):
    """Extract keywords from the message or template text"""
    if not text:
        return set()
    words = re.findall(r"\b\w+\b", text.lower())
    return set(words)


def calculate_match_score(message_keywords, template_keywords):
    """Calculate how many keywords match between message and template"""
    common_keywords = message_keywords & template_keywords
    return len(common_keywords)


async def recognize_pattern(message: types.Message) -> MessageTemplate:
    message_text = message.text or message.caption or ""
    chat_id = message.chat.id
    templates = await get_templates(chat_id)
    print(message_text)
    message_keywords = extract_keywords(message_text)

    best_match = None
    best_match_score = 0

    for template in templates:
        template_keywords = extract_keywords(template.template_content)
        match_score = calculate_match_score(message_keywords, template_keywords)

        if match_score > best_match_score:
            best_match = template
            best_match_score = match_score

    return best_match


def find_amount(text):
    pattern = r"(?i)(?:Сумма|Amount|sum)[^\d]*(\d+(?:,\d{3})*(?:\.\d+)?)(?:\s?[A-Za-z]{3})?"
    matches = re.findall(pattern, text)
    amounts = [float(match.replace(",", "").replace(" ", "")) for match in matches]
    return amounts


def get_invid(text: str, pattern):
    if pattern.start_exp:
        start = text.find(pattern.start_exp)
    else:
        start = 0

    if pattern.end_exp:
        end = text.find(pattern.end_exp, start)
    else:
        end = None

    if end is not None:
        invid = text[(start + len(pattern.start_exp)) : end].strip()
    else:
        invid = text[(start + len(pattern.start_exp)) :].strip()
    return invid


async def support_group_fallback(message, user=None, to_send=False):
    group = await get_admin_group()

    message_text = message.text or message.caption or ""
    pending_appeals_codes = (
        await sync_to_async(lambda: list(Appeal.objects.filter(user=user).values_list("order__invid", flat=True)))() if user else []
    )
    if any(str(code) in message_text for code in pending_appeals_codes) or to_send:
        await bot.forward_message(
            chat_id=group.chat_id,
            from_chat_id=message.chat.id,
            message_id=message.message_id,
        )


def status_change_msg(chat_id, status, order_id):
    bot.send_message(
        chat_id=chat_id,
        text=f"статус вашей апеляции по ордеру {order_id} теперь - {status}",
    )


async def parse_message(message: types.Message):
    message_text = message.text or message.caption or ""
    is_channel_post = message.chat.type in (ChatType.CHANNEL,)
    if message_text.startswith("/status"):
        args = message.text.split()
        if len(args) < 2:
            await message.answer("ℹ️ Используйте так: /status <order_id>")
            return
        invid = args[1].strip()
        return await process_order_status(message, invid)

    pattern = await recognize_pattern(message)
    group = await get_group(message.chat.id)
    if group == await get_admin_group():
        return

    if group.provider and group.provider.callback_appeal:
        if "payup" in group.provider.callback_appeal:
            cancel_appeal = await sync_to_async(payup.cancel_appeal)(message_text)
            if cancel_appeal:
                if is_channel_post:
                    return await message.reply("мы обновили статус по данной заявке")
                else:
                    return await bot.send_message(chat_id=message.chat.id, text="не смогли найти данную заявку")

    amounts = find_amount(message_text)
    amount = str(int(amounts[0])) if amounts else ""
    if pattern is None or len(amount) == 0 or group is None:
        print("pattern or amount or group couldnt be parsed")
        print(pattern, len(amount), group)
        if pattern:
            return await support_group_fallback(message, group.merchant.user_account, True)
        return await support_group_fallback(message)
    merchant_user = await sync_to_async(lambda: group.merchant.user_account)()
    try:
        invid = get_invid(message_text, pattern)
    except Exception:
        print("parsing problem")
        return await support_group_fallback(message, merchant_user, True)

    if invid is None:
        print("invid is none, so parsing is not success")
        return await support_group_fallback(message, merchant_user, True)
    order = await get_order(invid)
    if order is None:
        print("no such order")
        return await support_group_fallback(message, merchant_user, True)

    if order.status != "canceled":
        print("status not cancelled")
        if is_channel_post:
            return await message.reply(f"данный ордер имеет статус - {order.status}")
        else:
            return await bot.send_message(chat_id=message.chat.id, text=f"данный ордер имеет статус - {order.status}")

    image_path = None
    if message.photo:
        photo = message.photo[-1]  # highest resolution
        file = await bot.get_file(photo.file_id)
        temp_file = tempfile.NamedTemporaryFile(delete=False)
        await bot.download_file(file.file_path, destination=temp_file.name)
        image_path = temp_file.name

        # Use sync_to_async for file operations
        @sync_to_async
        def save_file():
            with open(temp_file.name, "rb") as f:
                django_file = DjangoFile(f, name=os.path.basename(temp_file.name))
                file_instance = File(
                    file=django_file, type=detect_file_type(temp_file.name), side=File.Side.MERCHANT, user=merchant_user, order=order
                )
                file_instance.save()
            return file_instance

    file_instance = await save_file()
    temp_file.close()
    os.unlink(temp_file.name)

    if await existing_appeal_check(order):
        print("appeal already exists")
        if is_channel_post:
            return await message.reply("апеляция по этому ордеру уже существует")
        else: 
            return await bot.send_message(chat_id=message.chat.id, text="апеляция по этому ордеру уже существует")

    try:
        await create_appeal(order, amount, merchant_user, file_instance)
        if image_path:
            os.unlink(image_path)
        print("appeal successfully created")
        if is_channel_post:
            return await message.reply(f"аппеляция по ордеру {invid} создана")
        else:
            return await bot.send_message(chat_id=message.chat.id, text=f"аппеляция по ордеру {invid} создана")
    except Exception as e:
        print(f"error with appeal creation {e!s}")
        return await support_group_fallback(message, merchant_user, True)


# proces status command


async def process_order_status(message: types.Message, invid):
    is_channel_post = message.chat.type in (ChatType.CHANNEL,)
    group = await get_group(message.chat.id)
    if group is None:
        return
    order = await get_order(invid)
    if order is None:
        print("no such order")
        return await support_group_fallback(message, group.merchant.user_account, True)
    appeal = await sync_to_async(Appeal.objects.filter(order=order).last)()
    if appeal is None:
        print("Такая апеляция не найдена", invid)
        if is_channel_post:
            return await message.reply(f"Апеляция по ордеру {invid} не найдена")
        else:
            return await bot.send_message(
                chat_id=message.chat.id,
                text=f"Апеляция по ордеру {invid} не найдена",
            )
    if is_channel_post:
        return await message.reply(f"статус по ордеру - {appeal.status}")
    else:
        return await bot.send_message(chat_id=group.chat_id, text=f"статус по ордеру - {appeal.status}")
