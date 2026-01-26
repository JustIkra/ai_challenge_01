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
from .data_analyzer import data_analyzer
from .ollama_client import ollama_client

logger = logging.getLogger(__name__)

router = Router()

# Track active generation tasks per user
_active_tasks: dict[int, asyncio.Task] = {}
_cancel_events: dict[int, asyncio.Event] = {}

# Store uploaded data context per user
_user_data_context: dict[int, str] = {}

# Data analysis system prompt
DATA_ANALYST_PROMPT = """You are a data analyst assistant. Analyze the provided data and answer questions concisely.

When analyzing data:
- Focus on key insights and patterns
- Highlight anomalies and issues
- Provide specific numbers and percentages
- Keep answers short (2-4 sentences)
- If asked about errors, prioritize most frequent ones
- If asked about trends, identify the most significant patterns

Data context is provided below. Answer questions based ONLY on this data."""


def inject_data_context(
    messages: list[dict[str, str]], data_ctx: str
) -> list[dict[str, str]]:
    """Inject data context into messages for analysis."""
    # Create a new messages list with data context
    result = []

    # Add system message with data analyst prompt and data
    result.append({
        "role": "system",
        "content": f"{DATA_ANALYST_PROMPT}\n\n{data_ctx}",
    })

    # Add user messages (skip original system message if present)
    for msg in messages:
        if msg["role"] != "system":
            result.append(msg)

    return result


@router.message(Command("start"))
async def cmd_start(message: Message) -> None:
    """Handle /start command."""
    await message.answer(
        "Hello! I'm a local LLM data analyst powered by Qwen 2.5.\n\n"
        "Send me a file (CSV, JSON, or log) and ask questions about it!\n\n"
        "Examples:\n"
        "- 'What errors occur most frequently?'\n"
        "- 'Show me the top 5 endpoints by response time'\n"
        "- 'Where do users drop off?'\n\n"
        "Commands:\n"
        "/clear - Clear conversation and uploaded data\n"
        "/data - Show currently loaded data info"
    )


@router.message(Command("clear"))
async def cmd_clear(message: Message) -> None:
    """Handle /clear command - clears dialog history and uploaded data."""
    user_id = message.from_user.id
    dialog_context.clear(user_id)
    _user_data_context.pop(user_id, None)
    await message.answer("Conversation history and uploaded data cleared.")


@router.message(Command("data"))
async def cmd_data(message: Message) -> None:
    """Handle /data command - show currently loaded data info."""
    user_id = message.from_user.id
    data_ctx = _user_data_context.get(user_id)

    if not data_ctx:
        await message.answer(
            "No data loaded.\n\n"
            "Send me a CSV, JSON, or log file to analyze!"
        )
        return

    # Show first 500 chars of data context
    preview = data_ctx[:500]
    if len(data_ctx) > 500:
        preview += "\n... (truncated)"

    await message.answer(f"Currently loaded data:\n\n{preview}")


@router.callback_query(F.data == "cancel_generation")
async def cancel_generation(callback: CallbackQuery) -> None:
    """Handle cancel button press."""
    user_id = callback.from_user.id

    if user_id in _cancel_events:
        _cancel_events[user_id].set()
        await callback.answer("Cancelling...")
    else:
        await callback.answer("Nothing to cancel")


@router.message(F.voice | F.photo | F.video | F.sticker)
async def ignore_media(message: Message) -> None:
    """Ignore media messages silently."""
    pass


@router.message(F.document)
async def handle_document(message: Message) -> None:
    """Handle document uploads - analyze data files."""
    user_id = message.from_user.id
    doc = message.document

    # Check file size (max 5MB)
    if doc.file_size > 5 * 1024 * 1024:
        await message.answer("File too large. Maximum size is 5MB.")
        return

    # Check file type
    filename = doc.file_name or "unknown"
    allowed_extensions = (".csv", ".json", ".log", ".txt")

    if not any(filename.lower().endswith(ext) for ext in allowed_extensions):
        await message.answer(
            f"Unsupported file type: {filename}\n\n"
            f"Supported formats: {', '.join(allowed_extensions)}"
        )
        return

    # Download file
    status_msg = await message.answer(f"Analyzing {filename}...")

    try:
        file = await message.bot.get_file(doc.file_id)
        file_data = await message.bot.download_file(file.file_path)
        content = file_data.read()

        # Analyze data
        summary = data_analyzer.analyze(content, filename)
        data_context = data_analyzer.format_for_llm(summary, filename)

        # Store for user
        _user_data_context[user_id] = data_context

        # Clear previous conversation context for fresh analysis
        dialog_context.clear(user_id)

        await status_msg.delete()
        await message.answer(
            f"Data loaded: {filename}\n"
            f"Records: {summary.row_count}\n"
            f"Type: {summary.file_type}\n\n"
            f"Now ask me questions about this data!\n"
            f"Examples:\n"
            f"- 'What errors occur most frequently?'\n"
            f"- 'Summarize the main issues'\n"
            f"- 'Which endpoint has the most failures?'"
        )

    except Exception as e:
        logger.error(f"Error processing document: {e}")
        await status_msg.delete()
        await message.answer(f"Error processing file: {e}")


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

            # Inject data context if available
            data_ctx = _user_data_context.get(user_id)
            if data_ctx:
                messages = inject_data_context(messages, data_ctx)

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
