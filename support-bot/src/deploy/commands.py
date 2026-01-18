"""Deploy commands implementation for remote server management."""

import logging
from dataclasses import dataclass
from typing import Optional

from src.deploy.ssh_client import SSHClient

logger = logging.getLogger(__name__)


@dataclass
class DeployResult:
    """Result of deploy operation."""

    success: bool
    message: str
    commit_sha: Optional[str] = None


class DeployCommands:
    """Commands for deploying and managing application on remote server."""

    def __init__(self, ssh: SSHClient, project_path: str, repo_url: str):
        """
        Initialize deploy commands.

        Args:
            ssh: SSH client instance
            project_path: Path to project on remote server
            repo_url: Git repository URL
        """
        self.ssh = ssh
        self.project_path = project_path
        self.repo_url = repo_url

    async def init_server(self) -> DeployResult:
        """
        Initialize server: clone repo and setup directory.

        Returns:
            DeployResult with status and message
        """
        # Check if directory already exists
        result = await self.ssh.run(f"test -d {self.project_path}")
        if result.success:
            return DeployResult(
                success=False,
                message="❌ Directory already exists. Use /deploy instead.",
            )

        # Create parent directory
        parent_dir = "/".join(self.project_path.rsplit("/", 1)[:-1]) or "~"
        result = await self.ssh.run(f"mkdir -p {parent_dir}")
        if not result.success:
            return DeployResult(
                success=False,
                message=f"❌ Failed to create directory:\n{result.stderr}",
            )

        # Clone repository
        result = await self.ssh.run(f"git clone {self.repo_url} {self.project_path}")
        if not result.success:
            return DeployResult(
                success=False,
                message=f"❌ Clone failed:\n{result.stderr}",
            )

        # Get current commit SHA
        sha_result = await self.ssh.run("git rev-parse --short HEAD", cwd=self.project_path)
        commit_sha = sha_result.stdout.strip() if sha_result.success else None

        return DeployResult(
            success=True,
            message="✅ Initialized. Edit .env on server, then /deploy",
            commit_sha=commit_sha,
        )

    async def deploy(self, branch: str = "main") -> DeployResult:
        """
        Deploy: git pull + docker-compose up --build.

        Args:
            branch: Git branch to deploy

        Returns:
            DeployResult with status and message
        """
        commands = [
            "git fetch origin",
            f"git checkout {branch}",
            f"git pull origin {branch}",
            "docker-compose up -d --build",
        ]

        for cmd in commands:
            result = await self.ssh.run(cmd, cwd=self.project_path)
            if not result.success:
                return DeployResult(
                    success=False,
                    message=f"❌ Failed at: `{cmd}`\n```\n{result.stderr}\n```",
                )

        # Get current commit SHA
        sha_result = await self.ssh.run("git rev-parse --short HEAD", cwd=self.project_path)
        commit_sha = sha_result.stdout.strip() if sha_result.success else None

        return DeployResult(
            success=True,
            message=f"✅ Deployed branch `{branch}` ({commit_sha})",
            commit_sha=commit_sha,
        )

    async def status(self) -> str:
        """
        Get container status.

        Returns:
            Formatted status string
        """
        result = await self.ssh.run("docker-compose ps", cwd=self.project_path)
        if result.success:
            return f"```\n{result.stdout}\n```"
        return f"❌ Failed to get status:\n{result.stderr}"

    async def logs(self, service: str, lines: int = 50) -> str:
        """
        Get service logs.

        Args:
            service: Service name
            lines: Number of lines to retrieve

        Returns:
            Formatted logs string
        """
        result = await self.ssh.run(
            f"docker-compose logs --tail={lines} {service}",
            cwd=self.project_path,
        )

        output = result.stdout if result.success else result.stderr

        # Handle empty output
        if not output or not output.strip():
            if result.success:
                return f"📭 No logs for `{service}` (container may not be running)"
            return f"❌ Failed to get logs:\n{result.stderr or 'Unknown error'}"

        # Truncate to Telegram limit (4096 chars, keep some margin)
        max_len = 4000
        if len(output) > max_len:
            output = "...(truncated)\n" + output[-max_len:]

        return f"```\n{output}\n```"

    async def restart(self, service: str) -> str:
        """
        Restart a service.

        Args:
            service: Service name

        Returns:
            Result message
        """
        result = await self.ssh.run(
            f"docker-compose restart {service}",
            cwd=self.project_path,
        )
        if result.success:
            return f"✅ Restarted `{service}`"
        return f"❌ Failed to restart:\n{result.stderr}"

    async def rollback(self) -> DeployResult:
        """
        Rollback to previous commit and rebuild.

        Returns:
            DeployResult with status and message
        """
        commands = [
            "git reset --hard HEAD~1",
            "docker-compose up -d --build",
        ]

        for cmd in commands:
            result = await self.ssh.run(cmd, cwd=self.project_path)
            if not result.success:
                return DeployResult(
                    success=False,
                    message=f"❌ Failed at: `{cmd}`\n```\n{result.stderr}\n```",
                )

        # Get current commit SHA
        sha_result = await self.ssh.run("git rev-parse --short HEAD", cwd=self.project_path)
        commit_sha = sha_result.stdout.strip() if sha_result.success else "unknown"

        return DeployResult(
            success=True,
            message=f"✅ Rolled back to `{commit_sha}`",
            commit_sha=commit_sha,
        )

    async def get_current_commit(self) -> Optional[str]:
        """Get current commit SHA."""
        result = await self.ssh.run("git rev-parse --short HEAD", cwd=self.project_path)
        return result.stdout.strip() if result.success else None

    async def get_current_branch(self) -> Optional[str]:
        """Get current branch name."""
        result = await self.ssh.run("git rev-parse --abbrev-ref HEAD", cwd=self.project_path)
        return result.stdout.strip() if result.success else None
