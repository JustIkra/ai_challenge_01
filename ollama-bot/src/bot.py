"""Telegram bot handlers."""

import asyncio
import logging

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from .config import settings
from .context import dialog_context
from .ollama_client import ollama_client

logger = logging.getLogger(__name__)

router = Router()

# Track active generation tasks per user
_active_tasks: dict[int, asyncio.Task] = {}
_cancel_events: dict[int, asyncio.Event] = {}


@router.message(Command("start"))
async def cmd_start(message: Message) -> None:
    """Handle /start command."""
    await message.answer(
        "Hello! I'm a local LLM assistant powered by Qwen 2.5.\n\n"
        "Just send me a message and I'll respond.\n\n"
        "Commands:\n"
        "/clear - Clear conversation history"
    )


@router.message(Command("clear"))
async def cmd_clear(message: Message) -> None:
    """Handle /clear command - clears dialog history."""
    user_id = message.from_user.id
    dialog_context.clear(user_id)
    await message.answer("Conversation history cleared.")


@router.callback_query(F.data == "cancel_generation")
async def cancel_generation(callback: CallbackQuery) -> None:
    """Handle cancel button press."""
    user_id = callback.from_user.id

    if user_id in _cancel_events:
        _cancel_events[user_id].set()
        await callback.answer("Cancelling...")
    else:
        await callback.answer("Nothing to cancel")


@router.message(F.voice | F.photo | F.video | F.document | F.sticker)
async def ignore_non_text(message: Message) -> None:
    """Ignore non-text messages silently."""
    pass


@router.message(F.text)
async def handle_message(message: Message) -> None:
    """Handle text messages - generate response from LLM."""
    user_id = message.from_user.id
    text = message.text.strip()

    # Check message length
    if len(text) > settings.max_input_length:
        await message.answer(
            f"Message too long. Please limit to {settings.max_input_length} characters."
        )
        return

    # Check if Ollama is available
    if not await ollama_client.check_health():
        await message.answer("Service temporarily unavailable. Please try again later.")
        return

    # Cancel any existing generation for this user
    if user_id in _active_tasks:
        _cancel_events.get(user_id, asyncio.Event()).set()
        try:
            _active_tasks[user_id].cancel()
        except Exception:
            pass

    # Create cancel button
    cancel_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Cancel", callback_data="cancel_generation")]
        ]
    )

    # Send typing indicator with cancel button
    status_msg = await message.answer("Generating response...", reply_markup=cancel_kb)

    # Add user message to context
    dialog_context.add_message(user_id, "user", text)

    # Create cancel event for this request
    cancel_event = asyncio.Event()
    _cancel_events[user_id] = cancel_event

    async def generate() -> str | None:
        try:
            messages = dialog_context.get_messages(user_id)
            response = await ollama_client.generate(messages, cancel_event)
            return response
        except asyncio.CancelledError:
            return None
        except Exception as e:
            logger.error(f"Generation error for user {user_id}: {e}")
            return None

    # Start generation task
    task = asyncio.create_task(generate())
    _active_tasks[user_id] = task

    try:
        # Show typing while generating
        while not task.done():
            await message.bot.send_chat_action(message.chat.id, "typing")
            await asyncio.sleep(3)

        response = await task

        # Delete status message
        await status_msg.delete()

        if response is None:
            if cancel_event.is_set():
                await message.answer("Generation cancelled.")
            else:
                await message.answer("Failed to generate response. Please try again.")
            return

        # Add assistant response to context
        dialog_context.add_message(user_id, "assistant", response)

        # Send response
        await message.answer(response)

    except Exception as e:
        logger.error(f"Error handling message: {e}")
        try:
            await status_msg.delete()
        except Exception:
            pass
        await message.answer("An error occurred. Please try again.")

    finally:
        # Cleanup
        _active_tasks.pop(user_id, None)
        _cancel_events.pop(user_id, None)


def create_bot() -> tuple[Bot, Dispatcher]:
    """Create and configure the bot and dispatcher."""
    bot = Bot(token=settings.telegram_bot_token)
    dp = Dispatcher()
    dp.include_router(router)
    return bot, dp
