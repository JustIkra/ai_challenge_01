"""SSH client wrapper for executing commands on remote server."""

import asyncio
import logging
from dataclasses import dataclass
from typing import Tuple, Optional

import asyncssh

logger = logging.getLogger(__name__)


@dataclass
class CommandResult:
    """Result of SSH command execution."""

    exit_code: int
    stdout: str
    stderr: str

    @property
    def success(self) -> bool:
        """Check if command was successful."""
        return self.exit_code == 0


class SSHClient:
    """Async SSH client for remote command execution."""

    def __init__(self, host: str, timeout: int = 600):
        """
        Initialize SSH client.

        Args:
            host: SSH host alias from ~/.ssh/config
            timeout: Command timeout in seconds (default: 10 minutes)
        """
        self.host = host
        self.timeout = timeout

    async def run(
        self,
        command: str,
        cwd: Optional[str] = None,
    ) -> CommandResult:
        """
        Execute command via SSH.

        Args:
            command: Shell command to execute
            cwd: Working directory (optional)

        Returns:
            CommandResult with exit_code, stdout, stderr
        """
        if cwd:
            command = f"cd {cwd} && {command}"

        logger.info("SSH [%s]: %s", self.host, command[:100])

        try:
            async with asyncssh.connect(self.host) as conn:
                result = await asyncio.wait_for(
                    conn.run(command, check=False),
                    timeout=self.timeout,
                )
                return CommandResult(
                    exit_code=result.exit_status or 0,
                    stdout=result.stdout or "",
                    stderr=result.stderr or "",
                )
        except asyncio.TimeoutError:
            logger.error("SSH command timed out after %d seconds", self.timeout)
            return CommandResult(
                exit_code=-1,
                stdout="",
                stderr=f"Command timed out after {self.timeout} seconds",
            )
        except asyncssh.Error as e:
            logger.error("SSH error: %s", e)
            return CommandResult(
                exit_code=-1,
                stdout="",
                stderr=f"SSH connection error: {e}",
            )
        except Exception as e:
            logger.exception("Unexpected error during SSH command")
            return CommandResult(
                exit_code=-1,
                stdout="",
                stderr=f"Unexpected error: {e}",
            )

    async def test_connection(self) -> bool:
        """Test SSH connection."""
        result = await self.run("echo 'OK'")
        return result.success and "OK" in result.stdout
