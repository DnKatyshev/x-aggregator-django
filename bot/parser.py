import logging
import os
import re
import tempfile
import uuid
from aiogram import Bot, types
from asgiref.sync import sync_to_async
from django.conf import settings
from django.core.files import File as DjangoFile

from AppealsApp.models import Appeal, File
from FinanceApp.models import Orders
from TraderApp.integrations.payup import PayUp

from .models import MessageTemplate, TelegramGroup
from .utils import detect_file_type

logger = logging.getLogger()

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
    return TelegramGroup.objects.filter(is_support=True).select_related("merchant__user_account", "provider__user_account").first()


@sync_to_async
def get_order(invid):
    try:
        return Orders.objects.filter(invid=invid).last() or Orders.objects.filter(id=invid).last()
    except:
        return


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
    appeal.files.set([file_instance]) if file_instance else None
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
    logger.info(message_text)
    message_keywords = extract_keywords(message_text)

    best_match = None
    best_match_score = 0

    for template in templates:
        template_keywords = extract_keywords(template.template_content)
        match_score = calculate_match_score(message_keywords, template_keywords)

        if match_score > best_match_score:
            best_match = template
            best_match_score = match_score
    if best_match is None:
        best_match = templates[0] if len(templates) > 0 else None
    return best_match


def find_amount(text):
    pattern = r"(?i)(?:Сумма|Amount|sum)[^\d]*(\d+(?:,\d{3})*(?:\.\d+)?)(?:\s?[A-Za-z]{3})?"
    matches = re.findall(pattern, text)
    amounts = [float(match.replace(",", "").replace(" ", "")) for match in matches]
    return amounts


def get_data(text: str, start_exp=None, end_exp=None):
    if start_exp is None and end_exp is None:
        return text.strip()

    start = text.find(start_exp) if start_exp else 0
    if start_exp:
        start += len(start_exp)

    end = text.find(end_exp, start) if end_exp else None

    return text[start:end].strip() if end is not None else text[start:].strip()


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


async def process_merchant_logic(message, order, amounts, merchant_user, invid):
    # if order.status != "canceled":
    #     logger.info("status not cancelled")
    #     return await message.reply(f"данный ордер имеет статус - {order.status}")
    amount = str(int(amounts[0])) if amounts else order.incoming_amount
    image_path = None
    file_instance = None
    temp_file = None
    original_name = None
    if message.photo:
        # Handle photo
        photo = message.photo[-1]
        file = await bot.get_file(photo.file_id)
        temp_file = tempfile.NamedTemporaryFile(delete=False)
        await bot.download_file(file.file_path, destination=temp_file.name)
        image_path = temp_file.name
        original_name = f"{photo.file_id}.jpg"
    elif message.video:
        # Handle video
        video = message.video
        file = await bot.get_file(video.file_id)
        temp_file = tempfile.NamedTemporaryFile(delete=False)
        await bot.download_file(file.file_path, destination=temp_file.name)
        video_path = temp_file.name
        original_name = video.file_name if video.file_name else f"{video.file_id}.mp4"
    elif message.document:
        # Handle document (e.g., PDF)
        document = message.document
        file = await bot.get_file(document.file_id)
        temp_file = tempfile.NamedTemporaryFile(delete=False)
        await bot.download_file(file.file_path, destination=temp_file.name)
        document_path = temp_file.name
        original_name = document.file_name

    if temp_file:

        @sync_to_async
        def save_file(file_path, file_type, original_name=None):
            filename = original_name or f"{uuid.uuid4().hex}.{file_type}"
            with open(file_path, "rb") as f:
                django_file = DjangoFile(f, name=filename)
                file_instance = File(file=django_file, type=file_type, side=File.Side.MERCHANT, user=merchant_user, order=order)
                file_instance.save()
            return file_instance

        file_type = detect_file_type(original_name)
        file_instance = await save_file(temp_file.name, file_type, original_name)
        temp_file.close()
        os.unlink(temp_file.name)
    if await existing_appeal_check(order):
        logger.info("appeal already exists")
        return await message.reply("апеляция по этому ордеру уже существует")
    try:
        await create_appeal(order, amount, merchant_user, file_instance)
        if image_path:
            os.unlink(image_path)
        elif video_path:
            os.unlink(video_path)
        elif document_path:
            os.unlink(document_path)
        logger.info("appeal successfully created")
        return await message.reply(f"апелляция по ордеру {invid} создана")
    except Exception as e:
        logger.info(f"error with appeal creation {e!s}")
        return await support_group_fallback(message, merchant_user, True)


async def process_provider_logic(message, order, group, provider, pattern):
    message_text = message.text or message.caption or ""
    if provider and provider.callback_appeal:
        if "payup" in group.provider.callback_appeal:
            cancel_appeal = await sync_to_async(payup.cancel_appeal)(message_text)
            if cancel_appeal:
                return await message.reply("мы обновили статус по данной заявке")
    status = get_data(message_text, pattern.start_status_exp, pattern.end_status_exp)
    appeal = await sync_to_async(order.appeals.last)()
    if appeal is None:
        logger.info("trader processing is not possible, cause appeal is not found")
        return
    if "успех" in status:
        appeal.status = Orders.Status.COMPLETED
        await sync_to_async(appeal.save)()


async def parse_message(message: types.Message):
    message_text = message.text or message.caption or ""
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

    amounts = find_amount(message_text)
    merchant_user = await sync_to_async(lambda: group.merchant.user_account)() if group.merchant_id else None
    provider = await sync_to_async(lambda: group.provider)()
    if pattern is None or group is None:
        logger.info("pattern or amount or group couldnt be parsed")
        logger.info(pattern, len(amounts), group)
        if pattern:
            return await support_group_fallback(message, merchant_user, True)
        return await support_group_fallback(message)
    try:
        logger.info(message_text, pattern.start_exp, pattern.end_exp)
        invid = get_data(message_text, pattern.start_exp, pattern.end_exp)
    except Exception as e:
        logger.info(f"parsing problem {e}")
        return await support_group_fallback(message, merchant_user, True)
    if invid is None:
        logger.info("invid is none, so parsing is not success")
        return await support_group_fallback(message, merchant_user, True)
    order = await get_order(invid)
    if order is None:
        logger.info("no such order")
        return await support_group_fallback(message, merchant_user, True)
    if merchant_user:
        await process_merchant_logic(message, order, amounts, merchant_user, invid)
    if provider:
        await process_provider_logic(message, order, group, provider, pattern)


# proces status command
async def process_order_status(message: types.Message, invid):
    group = await get_group(message.chat.id)
    if group is None:
        return
    order = await get_order(invid)
    if order is None:
        logger.info("no such order")
        return await support_group_fallback(message, group.merchant.user_account, True)
    appeal = await sync_to_async(Appeal.objects.filter(order=order).last)()
    if appeal is None:
        logger.info("Такая апеляция не найдена", invid)
        return await message.reply(f"Апеляция по ордеру {invid} не найдена")
    return await message.reply(f"статус по ордеру - {appeal.status}")
