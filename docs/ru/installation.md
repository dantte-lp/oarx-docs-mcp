# Установка

## Системные требования

| Компонент | Требование | Примечание |
|-----------|------------|------------|
| Python | >= 3.13 | Рекомендуется использовать [uv](https://docs.astral.sh/uv/) для управления версиями |
| uv | Последняя версия | Менеджер пакетов и виртуальных окружений |
| 7-Zip | Windows: [7-Zip](https://7-zip.org/), Linux: `p7zip-full` | Необходим для извлечения CHM файлов |
| ObjectARX 2026 SDK | Опционально | Содержит CHM файлы; веб-документация доступна без SDK |
| Podman / Docker | Опционально | Для контейнерной установки |
| Дисковое пространство | ~500 МБ -- 1 ГБ | Для извлечённых HTML и базы ChromaDB |

> **Примечание:** ObjectARX SDK необходим только для CHM-руководств (C++ Reference, .NET Reference и др.).
> 14 веб-руководств (AutoLISP, ActiveX, DXF, JavaScript и др.) загружаются скрапером
> напрямую с Autodesk CloudHelp и не требуют SDK.

---

## Быстрый старт (нативная установка)

### 1. Клонирование и установка зависимостей

```bash
cd mcp/oarx-docs-mcp
uv sync
```

Для установки dev-зависимостей (тесты, линтинг):

```bash
uv sync --all-extras
```

### 2. Загрузка веб-документации

Скрапер загружает 14 руководств с Autodesk CloudHelp:

```bash
uv run python -m oarx_docs_mcp.scraper
```

Скрапер:
- Загружает оглавление (`toctree.json`) с `help.autodesk.com`
- Извлекает URL страниц для каждого веб-руководства
- Последовательно скачивает HTML файлы в `data/extracted/<guide_name>/`
- Пропускает уже загруженные файлы (безопасно перезапускать)

### 3. Подготовка CHM файлов (опционально)

Если у вас установлен ObjectARX 2026 SDK, укажите путь к директории с CHM файлами:

```bash
# Windows
set OARX_CHM_DIR=D:\Downloads\objectarx\CDROM1\docs

# Linux / macOS
export OARX_CHM_DIR=/path/to/objectarx/docs
```

### 4. Запуск индексатора

```bash
uv run python -m oarx_docs_mcp.indexer
```

Индексатор:
- Извлекает CHM файлы через 7z (если `OARX_CHM_DIR` указан и файлы присутствуют)
- Парсит все HTML файлы (CHM + веб)
- Разбивает текст на чанки (800 символов, перекрытие 200)
- Генерирует эмбеддинги моделью `all-MiniLM-L6-v2`
- Сохраняет в ChromaDB (`data/chromadb/`)

> **Важно:** Первая индексация занимает ~10-30 минут в зависимости от CPU,
> так как модель генерирует эмбеддинги для ~89 000 чанков.
> При первом запуске модель `all-MiniLM-L6-v2` (~23 МБ) будет автоматически загружена.

### 5. Настройка Claude Code

После успешной индексации настройте MCP-сервер в Claude Code:

```bash
claude mcp add oarx-docs -- uv run --directory /path/to/mcp/oarx-docs-mcp python -m oarx_docs_mcp
```

Или добавьте вручную в `~/.claude.json`:

```json
{
  "mcpServers": {
    "oarx-docs": {
      "command": "uv",
      "args": [
        "run",
        "--directory", "/path/to/mcp/oarx-docs-mcp",
        "python", "-m", "oarx_docs_mcp"
      ],
      "env": {
        "OARX_DATA_DIR": "/path/to/mcp/oarx-docs-mcp/data"
      }
    }
  }
}
```

---

## Контейнерная установка

### 1. Сборка образа

```bash
cd mcp/oarx-docs-mcp
podman-compose build
```

### 2. Запуск индексатора

Отредактируйте `compose.yaml`, указав путь к CHM файлам SDK (если имеются):

```yaml
services:
  indexer:
    volumes:
      - ./data:/app/data
      - type: bind
        source: /path/to/objectarx/docs    # <-- ваш путь к CHM файлам
        target: /docs
        read_only: true
```

Запустите индексатор:

```bash
podman-compose --profile indexer run --rm indexer
```

### 3. Запуск сервера

```bash
podman-compose up server
```

> **Примечание:** Для контейнерной установки веб-скрапер нужно запустить
> предварительно на хосте или внутри контейнера indexer (добавив этап скрапинга
> перед индексацией).

---

## Интеграция с Claude Code

Добавьте в файл `~/.claude.json` (или в конфигурацию проекта `.claude.json`):

```json
{
  "mcpServers": {
    "oarx-docs": {
      "command": "uv",
      "args": [
        "run",
        "--directory", "/absolute/path/to/mcp/oarx-docs-mcp",
        "python", "-m", "oarx_docs_mcp"
      ],
      "env": {
        "OARX_DATA_DIR": "/absolute/path/to/mcp/oarx-docs-mcp/data"
      }
    }
  }
}
```

<details>
<summary>Пример конфигурации для Windows</summary>

```json
{
  "mcpServers": {
    "oarx-docs": {
      "command": "uv",
      "args": [
        "run",
        "--directory", "C:\\Users\\user\\CAD-2\\mcp\\oarx-docs-mcp",
        "python", "-m", "oarx_docs_mcp"
      ],
      "env": {
        "OARX_DATA_DIR": "C:\\Users\\user\\CAD-2\\mcp\\oarx-docs-mcp\\data"
      }
    }
  }
}
```

</details>

<details>
<summary>Пример конфигурации для контейнера</summary>

```json
{
  "mcpServers": {
    "oarx-docs": {
      "command": "podman",
      "args": [
        "compose", "-f", "/path/to/compose.yaml",
        "run", "--rm", "-T", "server"
      ]
    }
  }
}
```

</details>

---

## Интеграция с Claude Desktop

Конфигурация аналогична Claude Code. Добавьте в файл настроек Claude Desktop
(`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "oarx-docs": {
      "command": "uv",
      "args": [
        "run",
        "--directory", "/absolute/path/to/mcp/oarx-docs-mcp",
        "python", "-m", "oarx_docs_mcp"
      ],
      "env": {
        "OARX_DATA_DIR": "/absolute/path/to/mcp/oarx-docs-mcp/data"
      }
    }
  }
}
```

Расположение файла конфигурации Claude Desktop:

| ОС | Путь |
|----|------|
| Windows | `%APPDATA%\Claude\claude_desktop_config.json` |
| macOS | `~/Library/Application Support/Claude/claude_desktop_config.json` |
| Linux | `~/.config/Claude/claude_desktop_config.json` |

---

## Переменные окружения

| Переменная | Значение по умолчанию | Описание |
|------------|----------------------|----------|
| `OARX_CHM_DIR` | `/docs` | Путь к директории с CHM файлами ObjectARX SDK |
| `OARX_DATA_DIR` | `/app/data` | Корневая директория данных (ChromaDB + извлечённые HTML) |
| `OARX_EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Имя модели sentence-transformers для генерации эмбеддингов |
| `OARX_CHUNK_SIZE` | `800` | Размер чанка в символах |
| `OARX_CHUNK_OVERLAP` | `200` | Размер перекрытия между чанками в символах |
| `OARX_7Z_PATH` | автоопределение | Путь к исполняемому файлу 7z |

> **Примечание:** Значения по умолчанию (`/docs`, `/app/data`) ориентированы на контейнерную среду.
> При нативной установке обязательно задайте `OARX_DATA_DIR`, указав на директорию `data/`
> проекта, или используйте аргумент `--directory` при запуске через `uv run`.

---

## Решение типичных проблем

### 7z не найден

```
FileNotFoundError: 7z not found
```

**Решение:**

- **Windows:** Установите [7-Zip](https://7-zip.org/) или задайте `OARX_7Z_PATH`:
  ```bash
  set OARX_7Z_PATH=C:\Program Files\7-Zip\7z.exe
  ```
- **Linux:** Установите `p7zip-full`:
  ```bash
  sudo apt-get install p7zip-full
  ```

### Коллекция ChromaDB не найдена

```
ValueError: Collection oarx_docs does not exist
```

**Решение:** Запустите индексатор для создания коллекции:

```bash
uv run python -m oarx_docs_mcp.indexer
```

Убедитесь, что `OARX_DATA_DIR` указывает на ту же директорию при индексации и при запуске сервера.

### Модель не загружается

```
OSError: Can't load tokenizer for 'sentence-transformers/all-MiniLM-L6-v2'
```

**Решение:** Проверьте наличие интернет-соединения. Модель загружается автоматически при первом
запуске. Для офлайн-использования предварительно загрузите модель:

```python
from sentence_transformers import SentenceTransformer
model = SentenceTransformer("all-MiniLM-L6-v2")
```

### Индексатор пропускает CHM файлы

```
Skipping arxref: /docs/arxref.chm not found
```

**Решение:** Убедитесь, что `OARX_CHM_DIR` указывает на корректную директорию с CHM файлами.
CHM файлы не обязательны -- если вас интересуют только веб-руководства (AutoLISP, ActiveX, DXF и др.),
достаточно запустить скрапер и затем индексатор.

### Скрапер не находит URL

```
Skipping AutoCAD-AutoLISP: no URLs found in TOC
```

**Решение:** Проверьте доступность `https://help.autodesk.com`. Autodesk может изменить
структуру TOC. Убедитесь, что URL оглавления (`TOC_URL` в `config.py`) актуален.

### Нехватка памяти при индексации

**Решение:** Индексация ~89 000 чанков требует значительного объёма RAM для генерации
эмбеддингов. Рекомендуется не менее 4 ГБ свободной оперативной памяти.
Если памяти недостаточно, можно индексировать руководства по отдельности,
закомментировав ненужные в словарях `GUIDES` / `WEB_GUIDES`.

### Порт stdio занят или сервер не отвечает

**Решение:** MCP-сервер использует транспорт stdio (стандартный ввод/вывод), а не TCP-порт.
Убедитесь, что:
- Процесс запущен с `stdin_open: true` (в compose.yaml)
- Путь к `uv` указан корректно в конфигурации Claude
- `--directory` указывает на абсолютный путь к проекту
