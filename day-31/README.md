# Day 31: Voice Agent (Speech -> LLM -> Text)

Голосовой агент с push-to-talk. Распознаёт речь через Whisper, отправляет в Ollama, вставляет ответ в активное окно.

## Требования

- Python 3.10+
- Ollama запущен на http://localhost:11434
- macOS (для Cmd+V вставки)

## Установка

```bash
cd day-31
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Разрешения macOS

1. System Settings -> Privacy & Security -> Microphone -> Terminal (разрешить)
2. System Settings -> Privacy & Security -> Accessibility -> Terminal (разрешить)

## Запуск

```bash
python voice_agent.py
```

## Использование

1. Зажми **пробел** и говори
2. Отпусти — агент распознает речь и отправит в LLM
3. Ответ автоматически вставится в активное окно

## Тестовые запросы

- "Посчитай 15 умножить на 7"
- "Дай определение рекурсии"
- "Расскажи короткий анекдот"
