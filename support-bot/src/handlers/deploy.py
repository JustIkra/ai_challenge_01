"""Deploy command handlers for Telegram bot."""

import logging
from pathlib import Path

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.enums import ChatType

from src.config import get_config
from src.deploy import SSHClient, DeployCommands, DeployHistory

logger = logging.getLogger(__name__)
router = Router()


def _get_deploy_components():
    """Get deploy components (lazy initialization)."""
    config = get_config()
    ssh = SSHClient(config.ssh_host, timeout=config.deploy_timeout)
    commands = DeployCommands(ssh, config.project_path, config.git_repo_url)
    history = DeployHistory(Path(__file__).parent.parent.parent / "deploy_history.json")
    return config, commands, history


def _is_admin(user_id: int) -> bool:
    """Check if user is admin."""
    config = get_config()
    return user_id == config.admin_user_id


def _admin_only(func):
    """Decorator to restrict command to admin only."""
    from functools import wraps

    @wraps(func)
    async def wrapper(message: Message | CallbackQuery, *args, **kwargs):
        user_id = message.from_user.id if message.from_user else 0
        if not _is_admin(user_id):
            if isinstance(message, Message):
                await message.answer("⛔ Access denied. Admin only.")
            return
        # Only pass message, filter out aiogram's internal kwargs
        return await func(message)
    return wrapper


def _confirmation_keyboard(action: str, data: str = "") -> InlineKeyboardMarkup:
    """Create confirmation keyboard."""
    callback_data = f"{action}:{data}" if data else action
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"confirm_{callback_data}"),
            InlineKeyboardButton(text="❌ Отмена", callback_data=f"cancel_{action}"),
        ]
    ])


# =============================================================================
# /init command
# =============================================================================

@router.message(Command("init"))
@_admin_only
async def cmd_init(message: Message) -> None:
    """Handle /init command - initialize server."""
    if message.chat.type != ChatType.PRIVATE:
        return

    config = get_config()
    if not config.ssh_host:
        await message.answer("❌ SSH_HOST not configured")
        return

    await message.answer(
        "🔧 **Инициализировать сервер?**\n\n"
        f"• SSH: `{config.ssh_host}`\n"
        f"• Path: `{config.project_path}`\n"
        f"• Repo: `{config.git_repo_url}`\n\n"
        "Это выполнит:\n"
        "• Создание директории\n"
        "• git clone",
        reply_markup=_confirmation_keyboard("init"),
        parse_mode="Markdown",
    )


@router.callback_query(F.data == "confirm_init")
async def confirm_init(callback: CallbackQuery) -> None:
    """Handle init confirmation."""
    if not _is_admin(callback.from_user.id):
        return

    await callback.message.edit_text("⏳ Initializing server...")

    config, commands, history = _get_deploy_components()
    result = await commands.init_server()

    await callback.message.edit_text(result.message, parse_mode="Markdown")

    history.add(
        branch=config.default_branch,
        status="success" if result.success else "failed",
        user_id=callback.from_user.id,
        action="init",
        commit_sha=result.commit_sha,
    )


# =============================================================================
# /deploy command
# =============================================================================

@router.message(Command("deploy"))
@_admin_only
async def cmd_deploy(message: Message) -> None:
    """Handle /deploy [branch] command."""
    if message.chat.type != ChatType.PRIVATE:
        return

    config = get_config()
    if not config.ssh_host:
        await message.answer("❌ SSH_HOST not configured")
        return

    # Parse branch from command args
    parts = message.text.split()
    branch = parts[1] if len(parts) > 1 else config.default_branch

    await message.answer(
        f"🚀 **Deploy branch `{branch}`?**\n\n"
        "Это выполнит:\n"
        "• git fetch & pull\n"
        "• docker-compose up -d --build",
        reply_markup=_confirmation_keyboard("deploy", branch),
        parse_mode="Markdown",
    )


@router.callback_query(F.data.startswith("confirm_deploy:"))
async def confirm_deploy(callback: CallbackQuery) -> None:
    """Handle deploy confirmation."""
    if not _is_admin(callback.from_user.id):
        return

    branch = callback.data.split(":", 1)[1]
    await callback.message.edit_text(f"⏳ Deploying `{branch}`...", parse_mode="Markdown")

    config, commands, history = _get_deploy_components()
    result = await commands.deploy(branch)

    await callback.message.edit_text(result.message, parse_mode="Markdown")

    history.add(
        branch=branch,
        status="success" if result.success else "failed",
        user_id=callback.from_user.id,
        action="deploy",
        commit_sha=result.commit_sha,
    )


# =============================================================================
# /status command
# =============================================================================

@router.message(Command("dstatus"))
@_admin_only
async def cmd_dstatus(message: Message) -> None:
    """Handle /dstatus command - show container status."""
    if message.chat.type != ChatType.PRIVATE:
        return

    config = get_config()
    if not config.ssh_host:
        await message.answer("❌ SSH_HOST not configured")
        return

    await message.answer("⏳ Getting status...")

    _, commands, _ = _get_deploy_components()
    status = await commands.status()

    await message.answer(status, parse_mode="Markdown")


# =============================================================================
# /logs command
# =============================================================================

@router.message(Command("dlogs"))
@_admin_only
async def cmd_dlogs(message: Message) -> None:
    """Handle /dlogs [service] [N] command - show service logs."""
    if message.chat.type != ChatType.PRIVATE:
        return

    config = get_config()
    if not config.ssh_host:
        await message.answer("❌ SSH_HOST not configured")
        return

    # Parse args: /dlogs service 50
    parts = message.text.split()
    if len(parts) < 2:
        await message.answer(
            "Usage: `/dlogs <service> [lines]`\n"
            "Example: `/dlogs backend 50`",
            parse_mode="Markdown",
        )
        return

    service = parts[1]
    lines = int(parts[2]) if len(parts) > 2 else 50

    await message.answer(f"⏳ Getting logs for `{service}`...", parse_mode="Markdown")

    _, commands, _ = _get_deploy_components()
    logs = await commands.logs(service, lines)

    await message.answer(logs, parse_mode="Markdown")


# =============================================================================
# /restart command
# =============================================================================

@router.message(Command("drestart"))
@_admin_only
async def cmd_drestart(message: Message) -> None:
    """Handle /drestart [service] command - restart service."""
    if message.chat.type != ChatType.PRIVATE:
        return

    config = get_config()
    if not config.ssh_host:
        await message.answer("❌ SSH_HOST not configured")
        return

    # Parse service name
    parts = message.text.split()
    if len(parts) < 2:
        await message.answer(
            "Usage: `/drestart <service>`\n"
            "Example: `/drestart backend`",
            parse_mode="Markdown",
        )
        return

    service = parts[1]

    await message.answer(f"⏳ Restarting `{service}`...", parse_mode="Markdown")

    _, commands, _ = _get_deploy_components()
    result = await commands.restart(service)

    await message.answer(result, parse_mode="Markdown")


# =============================================================================
# /rollback command
# =============================================================================

@router.message(Command("rollback"))
@_admin_only
async def cmd_rollback(message: Message) -> None:
    """Handle /rollback command - rollback to previous commit."""
    if message.chat.type != ChatType.PRIVATE:
        return

    config = get_config()
    if not config.ssh_host:
        await message.answer("❌ SSH_HOST not configured")
        return

    await message.answer(
        "⚠️ **Откатить на предыдущий коммит?**\n\n"
        "Это выполнит:\n"
        "• git reset --hard HEAD~1\n"
        "• docker-compose up -d --build",
        reply_markup=_confirmation_keyboard("rollback"),
        parse_mode="Markdown",
    )


@router.callback_query(F.data == "confirm_rollback")
async def confirm_rollback(callback: CallbackQuery) -> None:
    """Handle rollback confirmation."""
    if not _is_admin(callback.from_user.id):
        return

    await callback.message.edit_text("⏳ Rolling back...")

    config, commands, history = _get_deploy_components()

    # Get current branch before rollback
    current_branch = await commands.get_current_branch() or config.default_branch

    result = await commands.rollback()

    await callback.message.edit_text(result.message, parse_mode="Markdown")

    history.add(
        branch=current_branch,
        status="success" if result.success else "failed",
        user_id=callback.from_user.id,
        action="rollback",
        commit_sha=result.commit_sha,
    )


# =============================================================================
# /dhistory command
# =============================================================================

@router.message(Command("dhistory"))
@_admin_only
async def cmd_dhistory(message: Message) -> None:
    """Handle /dhistory command - show deploy history."""
    if message.chat.type != ChatType.PRIVATE:
        return

    _, _, history = _get_deploy_components()
    history_text = history.format_recent(10)

    await message.answer(history_text)


# =============================================================================
# Cancel callbacks
# =============================================================================

@router.callback_query(F.data.startswith("cancel_"))
async def handle_cancel(callback: CallbackQuery) -> None:
    """Handle cancel button."""
    action = callback.data.replace("cancel_", "")
    await callback.message.edit_text(f"❌ {action.capitalize()} cancelled")
