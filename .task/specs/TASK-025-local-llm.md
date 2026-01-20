# TASK-025: Запуск локальной LLM

## Обзор
День 25 AI Challenge — установка и запуск локальной LLM (Qwen 2.5) с доступом через CLI и API.

## Цель
Локальная LLM запущена и отвечает на запросы через CLI и REST API.

## Требования к результату
- **Формат:** Видео + Код
- **Результат:** Рабочий Docker-сетап с Ollama и Qwen 2.5-7B

---

## Технические решения

### Окружение
| Параметр | Значение |
|----------|----------|
| Платформа | macOS, Apple Silicon M3 |
| RAM | 16GB unified memory |
| Runtime | Docker (контейнер) |
| Персистентность | Volume mount (~/.ollama) |

### Модель
| Параметр | Значение |
|----------|----------|
| Семейство | Qwen 2.5 |
| Версия | qwen2.5:7b-instruct-q4_K_M |
| Размер | ~4GB (Q4 квантизация) |
| Тип | Instruct (Chat/QA) |

### Инфраструктура
| Параметр | Значение |
|----------|----------|
| Инструмент | Ollama |
| Деплой | Docker Compose (отдельная папка day-25/) |
| Интерфейс | CLI + REST API (OpenAI-совместимый) |
| Порт | 11434 |

---

## Структура проекта

```
day-25/
├── docker-compose.yml      # Ollama сервис
├── demo.py                 # Python демо-скрипт
├── requirements.txt        # Python зависимости
└── README.md               # Инструкции по запуску
```

---

## Docker Compose конфигурация

```yaml
services:
  ollama:
    image: ollama/ollama:latest
    container_name: ollama
    ports:
      - "11434:11434"
    volumes:
      - ollama_data:/root/.ollama
    restart: unless-stopped
    # Apple Silicon использует CPU, GPU acceleration через Metal автоматически

volumes:
  ollama_data:
```

---

## Демо-скрипт (demo.py)

### Функциональность
1. **Chat completion** — отправка сообщения и получение ответа
2. **Двуязычность** — примеры на русском и английском

### API endpoints
- `POST /api/chat` — Chat completion (native Ollama)
- `POST /v1/chat/completions` — OpenAI-совместимый endpoint

### Зависимости
- `requests` — HTTP клиент

---

## Команды использования

### CLI
```bash
# Запуск Ollama
docker-compose up -d

# Скачивание модели
docker exec -it ollama ollama pull qwen2.5:7b-instruct-q4_K_M

# Диалог в терминале
docker exec -it ollama ollama run qwen2.5:7b-instruct-q4_K_M

# Проверка доступных моделей
docker exec -it ollama ollama list
```

### API (curl)
```bash
# Chat completion
curl http://localhost:11434/api/chat -d '{
  "model": "qwen2.5:7b-instruct-q4_K_M",
  "messages": [{"role": "user", "content": "Привет! Расскажи о себе."}],
  "stream": false
}'
```

---

## Acceptance Criteria

- [x] Docker-контейнер с Ollama запускается
- [x] Модель Qwen 2.5-7B скачивается и загружается
- [x] CLI диалог работает (`ollama run`)
- [x] API endpoint отвечает на запросы
- [x] Python-скрипт демонстрирует chat completion
- [x] Модель отвечает на русском и английском
- [x] Volume сохраняет модели между перезапусками
- [x] README содержит инструкции по запуску

---

## Ограничения и трейдоффы

### Выбор 7B vs 14B
- **7B:** ~4GB RAM, быстрый отклик, достаточное качество для тестирования
- **14B:** ~8GB RAM, лучше качество, но медленнее и близко к лимиту 16GB

### Docker vs нативный Ollama
- **Docker:** Изоляция, повторяемость, но небольшой overhead
- **Нативный:** Максимальная производительность, но зависимость от хоста

### Квантизация Q4
- Потеря точности ~1-2% vs FP16
- Экономия памяти ~4x
- Для тестирования промптов — оптимальный выбор

---

## Примечания

- Apple Silicon (M3) использует Metal для ускорения через unified memory
- Ollama автоматически определяет и использует доступные ресурсы
- Первый запрос после загрузки модели медленнее (cold start)
- Для production рассмотреть vLLM или llama.cpp напрямую
