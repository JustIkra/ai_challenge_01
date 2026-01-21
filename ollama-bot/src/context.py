"""Dialog context management with automatic truncation."""

from .config import settings


class DialogContext:
    """Manages conversation history for a user with token limit enforcement."""

    # Rough estimate: 1 token ~ 4 characters (for English)
    CHARS_PER_TOKEN = 4

    def __init__(self) -> None:
        self._contexts: dict[int, list[dict[str, str]]] = {}

    def _estimate_tokens(self, messages: list[dict[str, str]]) -> int:
        """Estimate token count from messages."""
        total_chars = sum(len(m.get("content", "")) for m in messages)
        return total_chars // self.CHARS_PER_TOKEN

    def _truncate_if_needed(self, user_id: int) -> None:
        """Remove oldest messages if context exceeds limit."""
        messages = self._contexts.get(user_id, [])
        if not messages:
            return

        max_tokens = settings.context_size
        while self._estimate_tokens(messages) > max_tokens and len(messages) > 1:
            # Remove oldest user/assistant pair (keep at least one exchange)
            messages.pop(0)
            if messages and messages[0]["role"] == "assistant":
                messages.pop(0)

        self._contexts[user_id] = messages

    def add_message(self, user_id: int, role: str, content: str) -> None:
        """Add a message to user's context.

        Args:
            user_id: Telegram user ID
            role: 'user' or 'assistant'
            content: Message content
        """
        if user_id not in self._contexts:
            self._contexts[user_id] = []

        self._contexts[user_id].append({"role": role, "content": content})
        self._truncate_if_needed(user_id)

    def get_messages(self, user_id: int) -> list[dict[str, str]]:
        """Get all messages for a user including system prompt.

        Args:
            user_id: Telegram user ID

        Returns:
            List of messages with system prompt prepended
        """
        user_messages = self._contexts.get(user_id, [])
        return [{"role": "system", "content": settings.system_prompt}] + user_messages

    def clear(self, user_id: int) -> None:
        """Clear context for a user.

        Args:
            user_id: Telegram user ID
        """
        self._contexts.pop(user_id, None)


# Global context manager
dialog_context = DialogContext()
