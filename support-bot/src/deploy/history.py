"""Deploy history management."""

import json
import logging
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import List, Optional

logger = logging.getLogger(__name__)


@dataclass
class DeployRecord:
    """Single deploy record."""

    timestamp: str
    branch: str
    commit_sha: Optional[str]
    status: str  # "success" or "failed"
    user_id: int
    action: str  # "init", "deploy", "rollback"

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "DeployRecord":
        """Create from dictionary."""
        return cls(**data)


class DeployHistory:
    """Manage deploy history in a JSON file."""

    def __init__(self, history_file: Path | str):
        """
        Initialize deploy history.

        Args:
            history_file: Path to history JSON file
        """
        self.history_file = Path(history_file)
        self._ensure_file()

    def _ensure_file(self) -> None:
        """Ensure history file exists."""
        if not self.history_file.exists():
            self.history_file.write_text("[]", encoding="utf-8")

    def _load(self) -> List[DeployRecord]:
        """Load history from file."""
        try:
            data = json.loads(self.history_file.read_text(encoding="utf-8"))
            return [DeployRecord.from_dict(record) for record in data]
        except (json.JSONDecodeError, KeyError) as e:
            logger.error("Failed to load history: %s", e)
            return []

    def _save(self, records: List[DeployRecord]) -> None:
        """Save history to file."""
        data = [record.to_dict() for record in records]
        self.history_file.write_text(
            json.dumps(data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def add(
        self,
        branch: str,
        status: str,
        user_id: int,
        action: str = "deploy",
        commit_sha: Optional[str] = None,
    ) -> DeployRecord:
        """
        Add new deploy record.

        Args:
            branch: Git branch
            status: "success" or "failed"
            user_id: Telegram user ID
            action: "init", "deploy", or "rollback"
            commit_sha: Git commit SHA

        Returns:
            Created DeployRecord
        """
        record = DeployRecord(
            timestamp=datetime.now().isoformat(),
            branch=branch,
            commit_sha=commit_sha,
            status=status,
            user_id=user_id,
            action=action,
        )

        records = self._load()
        records.append(record)

        # Keep only last 100 records
        if len(records) > 100:
            records = records[-100:]

        self._save(records)
        logger.info("Added deploy record: %s", record)
        return record

    def get_recent(self, limit: int = 10) -> List[DeployRecord]:
        """
        Get recent deploy records.

        Args:
            limit: Maximum number of records

        Returns:
            List of DeployRecord, newest first
        """
        records = self._load()
        return list(reversed(records[-limit:]))

    def get_last_successful(self) -> Optional[DeployRecord]:
        """Get last successful deploy."""
        records = self._load()
        for record in reversed(records):
            if record.status == "success" and record.action == "deploy":
                return record
        return None

    def format_recent(self, limit: int = 5) -> str:
        """
        Format recent deploys as readable string.

        Args:
            limit: Number of records to show

        Returns:
            Formatted string
        """
        records = self.get_recent(limit)
        if not records:
            return "No deploy history."

        lines = ["📜 Recent deploys:"]
        for r in records:
            emoji = "✅" if r.status == "success" else "❌"
            dt = datetime.fromisoformat(r.timestamp)
            time_str = dt.strftime("%m/%d %H:%M")
            sha = r.commit_sha[:7] if r.commit_sha else "?"
            lines.append(f"{emoji} {time_str} | {r.action} {r.branch} ({sha})")

        return "\n".join(lines)
