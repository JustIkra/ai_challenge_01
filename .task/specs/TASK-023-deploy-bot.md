# TASK-023: Telegram Deploy Bot

## Overview

Расширение существующего `support-bot` функциональностью управления деплоем на удалённый прод-сервер через SSH. Бот позволяет делать git pull, docker-compose up/down, просмотр логов и откат — всё через Telegram.

## Context

- **Существующий бот**: `support-bot` на aiogram 3.x
- **Хостинг бота**: Локально (домашняя машина)
- **Целевой сервер**: Один сервер (SSH alias: `Beget_01`)
- **Пользователь**: Единственный (только владелец по user_id)

## Architecture

```
┌─────────────────┐         SSH          ┌──────────────────┐
│  Локальная      │ ─────────────────▶   │  Прод-сервер     │
│  машина         │                      │  (Beget_01)      │
│                 │                      │                  │
│  ┌───────────┐  │                      │  ~/projects/demo │
│  │support-bot│  │                      │  ├── .env        │
│  │+ deploy   │  │                      │  ├── docker-     │
│  │  handlers │  │                      │  │   compose.yml │
│  └───────────┘  │                      │  └── ...         │
└─────────────────┘                      └──────────────────┘
       │
       │ Telegram API
       ▼
┌─────────────────┐
│    Telegram     │
│    @bot         │
└─────────────────┘
```

## Functional Requirements

### Commands

| Command | Description | Confirmation |
|---------|-------------|--------------|
| `/init` | Инициализация сервера: git clone, создание .env | Да (кнопка) |
| `/deploy [branch]` | git pull + docker-compose up -d --build | Да (кнопка) |
| `/status` | docker-compose ps, показать состояние контейнеров | Нет |
| `/logs [service] [N]` | Последние N строк логов сервиса (default: 50) | Нет |
| `/restart [service]` | docker-compose restart service | Нет |
| `/rollback` | git reset --hard HEAD~1 + rebuild | Да (кнопка) |

### Access Control

- Deploy-команды доступны только админу (проверка по `ADMIN_USER_ID`)
- Support-команды остаются публичными (если были)

### Async Operations

Долгие операции (deploy, build, init) выполняются асинхронно:
1. Бот сразу отвечает "⏳ Запущено..."
2. По завершении отправляет результат
3. Timeout: 10 минут

### Output Format

- Логи: последние N строк с обрезкой до 4096 символов (Telegram limit)
- Статус: таблица с состоянием контейнеров
- Ошибки: показать stderr, без автоматического recovery

### Deploy History

- Локальный файл `deploy_history.json`
- Записи: timestamp, branch, commit SHA, status (success/failed), user_id

## Technical Implementation

### SSH Connection

```python
# Использует ssh-agent (passphrase вводится при старте терминала)
SSH_HOST = "Beget_01"  # alias из ~/.ssh/config
```

### Config (environment variables)

```env
# Deploy bot settings
SSH_HOST=Beget_01
PROJECT_PATH=~/projects/demo
ADMIN_USER_ID=123456789
DEPLOY_TIMEOUT=600  # 10 minutes
GIT_REPO_URL=https://github.com/user/ai_challenges.git
DEFAULT_BRANCH=main
```

### File Structure (additions to support-bot)

```
support-bot/
├── src/
│   ├── deploy/
│   │   ├── __init__.py
│   │   ├── ssh_client.py      # SSH connection wrapper
│   │   ├── commands.py        # Deploy command implementations
│   │   └── history.py         # Deploy history management
│   ├── handlers/
│   │   ├── commands.py        # existing
│   │   ├── messages.py        # existing
│   │   └── deploy.py          # NEW: deploy command handlers
│   └── config.py              # add deploy settings
├── deploy_history.json        # created at runtime
└── requirements.txt           # add asyncssh or paramiko
```

### SSH Client

```python
import asyncio
import asyncssh

class SSHClient:
    def __init__(self, host: str, timeout: int = 600):
        self.host = host
        self.timeout = timeout

    async def run(self, command: str, cwd: str | None = None) -> tuple[int, str, str]:
        """Execute command via SSH, return (exit_code, stdout, stderr)"""
        if cwd:
            command = f"cd {cwd} && {command}"

        async with asyncssh.connect(self.host) as conn:
            result = await asyncio.wait_for(
                conn.run(command),
                timeout=self.timeout
            )
            return result.exit_status, result.stdout, result.stderr
```

### Deploy Commands Implementation

```python
class DeployCommands:
    def __init__(self, ssh: SSHClient, project_path: str, repo_url: str):
        self.ssh = ssh
        self.project_path = project_path
        self.repo_url = repo_url

    async def init_server(self) -> str:
        """Clone repo and setup .env"""
        # Check if already exists
        code, out, err = await self.ssh.run(f"test -d {self.project_path}")
        if code == 0:
            return "❌ Directory already exists. Use /deploy instead."

        # Create directory and clone
        await self.ssh.run(f"mkdir -p {self.project_path}")
        code, out, err = await self.ssh.run(
            f"git clone {self.repo_url} {self.project_path}"
        )
        if code != 0:
            return f"❌ Clone failed:\n{err}"

        # Copy .env template
        # (assumes .env.example exists in repo)
        return "✅ Initialized. Edit .env on server, then /deploy"

    async def deploy(self, branch: str = "main") -> str:
        """Pull and rebuild"""
        commands = [
            f"git fetch origin",
            f"git checkout {branch}",
            f"git pull origin {branch}",
            "docker-compose up -d --build"
        ]

        for cmd in commands:
            code, out, err = await self.ssh.run(cmd, cwd=self.project_path)
            if code != 0:
                return f"❌ Failed at: {cmd}\n{err}"

        return f"✅ Deployed branch '{branch}'"

    async def status(self) -> str:
        """Get container status"""
        code, out, err = await self.ssh.run(
            "docker-compose ps",
            cwd=self.project_path
        )
        return f"```\n{out}\n```" if code == 0 else f"❌ {err}"

    async def logs(self, service: str, lines: int = 50) -> str:
        """Get service logs"""
        code, out, err = await self.ssh.run(
            f"docker-compose logs --tail={lines} {service}",
            cwd=self.project_path
        )
        output = out if code == 0 else err
        # Truncate to Telegram limit
        if len(output) > 4000:
            output = output[-4000:]
        return f"```\n{output}\n```"

    async def restart(self, service: str) -> str:
        """Restart service"""
        code, out, err = await self.ssh.run(
            f"docker-compose restart {service}",
            cwd=self.project_path
        )
        return f"✅ Restarted {service}" if code == 0 else f"❌ {err}"

    async def rollback(self) -> str:
        """Rollback to previous commit and rebuild"""
        commands = [
            "git reset --hard HEAD~1",
            "docker-compose up -d --build"
        ]

        for cmd in commands:
            code, out, err = await self.ssh.run(cmd, cwd=self.project_path)
            if code != 0:
                return f"❌ Failed at: {cmd}\n{err}"

        # Get current commit
        code, out, _ = await self.ssh.run("git rev-parse --short HEAD", cwd=self.project_path)
        return f"✅ Rolled back to {out.strip()}"
```

### Handler with Confirmation

```python
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command

router = Router()

def admin_only(user_id: int) -> bool:
    return user_id == config.admin_user_id

@router.message(Command("deploy"))
async def deploy_cmd(message: Message):
    if not admin_only(message.from_user.id):
        return

    branch = message.text.split()[1] if len(message.text.split()) > 1 else "main"

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"deploy_confirm:{branch}"),
            InlineKeyboardButton(text="❌ Отмена", callback_data="deploy_cancel")
        ]
    ])

    await message.answer(
        f"🚀 Deploy branch `{branch}`?\n\nЭто выполнит:\n"
        "• git pull\n• docker-compose up -d --build",
        reply_markup=keyboard
    )

@router.callback_query(F.data.startswith("deploy_confirm:"))
async def deploy_confirm(callback: CallbackQuery):
    if not admin_only(callback.from_user.id):
        return

    branch = callback.data.split(":")[1]
    await callback.message.edit_text(f"⏳ Deploying {branch}...")

    result = await deploy_commands.deploy(branch)
    await callback.message.edit_text(result)

    # Save to history
    history.add(branch, "success" if "✅" in result else "failed")

@router.callback_query(F.data == "deploy_cancel")
async def deploy_cancel(callback: CallbackQuery):
    await callback.message.edit_text("❌ Deploy cancelled")
```

## Test Scenario

### Prerequisites
1. SSH alias `Beget_01` настроен в `~/.ssh/config`
2. ssh-agent запущен с добавленным ключом
3. Docker и docker-compose установлены на сервере
4. Репозиторий ai_challenges публичный

### Test Steps

1. **Init server**
   ```
   /init
   → Бот: "Инициализировать сервер?" [Подтвердить] [Отмена]
   → [Подтвердить]
   → Бот: "✅ Initialized. Edit .env on server, then /deploy"
   ```

2. **First deploy**
   ```
   /deploy main
   → Бот: "🚀 Deploy branch main?" [Подтвердить] [Отмена]
   → [Подтвердить]
   → Бот: "⏳ Deploying main..."
   → (через 2-5 мин)
   → Бот: "✅ Deployed branch 'main'"
   ```

3. **Check status**
   ```
   /status
   → Бот: ```
   NAME           STATUS    PORTS
   backend        running   0.0.0.0:8000->8000/tcp
   frontend       running   0.0.0.0:5173->5173/tcp
   ...
   ```

4. **View logs**
   ```
   /logs backend 20
   → Бот: [последние 20 строк логов backend]
   ```

5. **Make commit locally, push, deploy**
   ```
   # local: git commit && git push
   /deploy
   → (confirms and deploys)
   ```

6. **Rollback**
   ```
   /rollback
   → Бот: "⚠️ Откатить на предыдущий коммит?" [Подтвердить] [Отмена]
   → [Подтвердить]
   → Бот: "✅ Rolled back to abc1234"
   ```

7. **Restart service**
   ```
   /restart backend
   → Бот: "✅ Restarted backend"
   ```

## Dependencies

Add to `support-bot/requirements.txt`:
```
asyncssh>=2.14.0
```

## Acceptance Criteria

- [x] `/init` создаёт директорию и клонирует репо
- [x] `/deploy [branch]` выполняет git pull + docker-compose up --build
- [x] `/status` показывает состояние контейнеров (команда `/dstatus`)
- [x] `/logs [service] [N]` показывает последние N строк логов (команда `/dlogs`)
- [x] `/restart [service]` перезапускает сервис (команда `/drestart`)
- [x] `/rollback` откатывает на предыдущий коммит
- [x] Все опасные команды требуют подтверждения кнопкой
- [x] Только admin может использовать deploy-команды
- [x] История деплоев сохраняется в файл
- [x] Timeout 10 минут для долгих операций
- [x] Асинхронное выполнение (бот не блокируется)

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| SSH connection drop during deploy | Сообщить об ошибке, предложить /status для проверки |
| Wrong branch deployed | Подтверждение кнопкой перед deploy |
| Disk space on server | Периодически docker system prune (вручную) |
| .env secrets in git | .env.example в репо, реальный .env создаётся на сервере |
| Bot token compromise | ADMIN_USER_ID проверка, бот не отвечает посторонним |

## Out of Scope

- Автоматический deploy при push (CI/CD webhook)
- Мониторинг и алерты
- Rollback на произвольный коммит (только HEAD~1)
- Отмена запущенного deploy
- Health check после deploy
- Множественные серверы

## Notes

- Бот работает локально, подключается к серверу по SSH
- ssh-agent должен быть запущен до старта бота
- Репозиторий публичный — git clone по HTTPS без авторизации
- .env файл будет скопирован с текущего проекта (с реальными ключами)
