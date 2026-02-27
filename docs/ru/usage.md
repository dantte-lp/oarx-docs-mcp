# Использование

## Обзор

После установки и индексации MCP-сервер предоставляет три инструмента для работы
с документацией ObjectARX 2026. Инструменты доступны через Claude Code и Claude Desktop
по протоколу MCP (транспорт stdio).

---

## Справочник MCP-инструментов

### `list_guides` -- Список руководств

Возвращает список всех 22 доступных руководств с описаниями.

**Параметры:** нет

**Пример вызова в Claude:**

```
Какие руководства ObjectARX доступны для поиска?
```

**Пример ответа (JSON):**

```json
{
  "guides": [
    {"name": "arxref", "description": "ObjectARX C++ Reference"},
    {"name": "arxmgd", "description": "Managed .NET Reference"},
    {"name": "arxdev", "description": "ObjectARX Developer's Guide"},
    {"name": "AutoCAD-AutoLISP", "description": "AutoLISP Developer's Guide"},
    {"name": "AutoCAD-DXF", "description": "DXF Reference"},
    ...
  ]
}
```

---

### `search_docs` -- Семантический поиск

Выполняет семантический поиск по всей документации ObjectARX 2026 с использованием
cosine similarity в ChromaDB.

**Параметры:**

| Параметр | Тип | Обязательный | По умолчанию | Описание |
|----------|-----|-------------|-------------|----------|
| `query` | `str` | Да | -- | Поисковый запрос (естественный язык или имя API) |
| `guide` | `str` | Нет | `None` | Фильтр по руководству (например, `"arxref"`, `"AutoCAD-AutoLISP"`) |
| `limit` | `int` | Нет | `10` | Максимальное количество результатов (не более 50) |

**Пример вызова в Claude:**

```
Как создать линию в ObjectARX C++?
```

```
Найди документацию по функции acedCommand
```

```
Поиск по документации AutoLISP: работа с selection sets
```

**Пример ответа (JSON):**

```json
{
  "query": "create a line entity",
  "results": [
    {
      "title": "AcDbLine Class",
      "guide": "arxref",
      "source_file": "AcDbLine.htm",
      "text": "AcDbLine represents a line entity in the database. A line is defined by its start point and end point...",
      "score": 0.8523
    },
    {
      "title": "Creating Entities",
      "guide": "arxdev",
      "source_file": "creating_entities.htm",
      "text": "To create a new line entity, use the AcDbLine constructor with start and end points...",
      "score": 0.7891
    }
  ]
}
```

> **Примечание:** Поле `score` представляет собой значение `1 - distance`, где `distance` --
> cosine distance от ChromaDB. Значение ближе к 1.0 означает более точное совпадение.

---

### `lookup_class` -- Поиск по имени класса

Ищет класс или функцию по точному или частичному совпадению имени в метаданных `title`.
При отсутствии результатов автоматически выполняет fallback на семантический поиск (`search_docs`).

**Параметры:**

| Параметр | Тип | Обязательный | По умолчанию | Описание |
|----------|-----|-------------|-------------|----------|
| `class_name` | `str` | Да | -- | Точное или частичное имя класса/функции |
| `guide` | `str` | Нет | `None` | Фильтр по руководству |

**Пример вызова в Claude:**

```
Покажи документацию класса AcDbLine
```

```
Найди все методы AcDbDatabase
```

```
Документация по AcEdCommandStack в .NET
```

**Пример ответа (JSON):**

```json
{
  "class_name": "AcDbLine",
  "chunks": [
    {
      "title": "AcDbLine Class",
      "guide": "arxref",
      "source_file": "AcDbLine.htm",
      "text": "AcDbLine class reference. Inherits from AcDbCurve..."
    },
    {
      "title": "AcDbLine Class",
      "guide": "arxref",
      "source_file": "AcDbLine.htm",
      "text": "AcDbLine::startPoint() returns the start point of the line..."
    }
  ]
}
```

> **Примечание:** `lookup_class` использует фильтр `$contains` по полю `title` в метаданных
> ChromaDB, что позволяет находить частичные совпадения (например, `"AcDb"` найдёт
> `AcDbLine`, `AcDbCircle`, `AcDbArc` и т.д.). Максимум возвращается 50 чанков.

---

## Примеры запросов для типичных задач

### Работа с сущностями (Entities)

| Задача | Рекомендуемый запрос |
|--------|---------------------|
| Создание линии | `search_docs("how to create a line entity in ObjectARX")` |
| Работа с окружностями | `lookup_class("AcDbCircle")` |
| Модификация полилинии | `search_docs("modify polyline vertices", guide="arxdev")` |
| Все 3D-сущности | `search_docs("3D solid entities")` |

### Работа с базой данных

| Задача | Рекомендуемый запрос |
|--------|---------------------|
| Открытие базы данных | `search_docs("open database for write ObjectARX")` |
| Итерация по блокам | `search_docs("iterate block table records")` |
| Транзакции в .NET | `search_docs("transaction manager", guide="arxmgd")` |
| Словари (dictionaries) | `lookup_class("AcDbDictionary")` |

### Пользовательский интерфейс

| Задача | Рекомендуемый запрос |
|--------|---------------------|
| Пользовательский ввод | `search_docs("prompt user for point selection")` |
| Регистрация команд | `search_docs("register custom command", guide="arxdev")` |
| Диалоги в .NET | `search_docs("dialog box .NET", guide="arxmgd_dev")` |

### AutoLISP

| Задача | Рекомендуемый запрос |
|--------|---------------------|
| Функция defun | `search_docs("defun function definition", guide="AutoCAD-AutoLISP")` |
| Selection sets | `search_docs("ssget selection set", guide="AutoCAD-AutoLISP-Reference")` |
| Работа с файлами | `search_docs("file operations read write", guide="AutoCAD-AutoLISP")` |

### DXF и обмен данными

| Задача | Рекомендуемый запрос |
|--------|---------------------|
| Формат DXF | `search_docs("DXF file format structure", guide="AutoCAD-DXF")` |
| Коды групп | `search_docs("group codes entities", guide="AutoCAD-DXF")` |
| ActiveX автоматизация | `search_docs("create line ActiveX", guide="AutoCAD-ActiveX")` |

### JavaScript API

| Задача | Рекомендуемый запрос |
|--------|---------------------|
| Начало работы | `search_docs("getting started", guide="AutoCAD-JavaScript")` |
| API Reference | `search_docs("document object model", guide="AutoCAD-JavaScript-Reference")` |

---

## Фильтрация по имени руководства

Параметр `guide` позволяет ограничить поиск конкретным руководством.
Используйте ключи из словарей `GUIDES` и `WEB_GUIDES`:

### CHM-руководства

| Ключ | Содержание | Рекомендуется для |
|------|------------|-------------------|
| `arxref` | ObjectARX C++ Reference | Поиск C++ классов, методов, перечислений |
| `arxmgd` | Managed .NET Reference | Поиск .NET классов и API |
| `arxdev` | ObjectARX Developer's Guide | Руководства, примеры, концепции C++ |
| `arxmgd_dev` | Managed .NET Developer's Guide | Руководства и примеры .NET |
| `arxiop` | Interoperability Guide | Взаимодействие C++ / .NET |
| `arxmgr` | Migration Guide | Миграция между версиями ObjectARX |
| `arxdoc` | Documentation Index | Общий индекс документации |
| `readarx` | Readme | Информация о версии SDK |

### Веб-руководства

| Ключ | Содержание | Рекомендуется для |
|------|------------|-------------------|
| `AutoCAD-Customization` | Customization Guide | Настройка интерфейса AutoCAD |
| `AutoCAD-DXF` | DXF Reference | Формат DXF, коды групп |
| `AutoCAD-AutoLISP` | AutoLISP Developer's Guide | Программирование на AutoLISP |
| `AutoCAD-AutoLISP-Reference` | AutoLISP Functions Reference | Справочник функций AutoLISP |
| `AutoCAD-AutoLISP-Tutorials` | AutoLISP Tutorials | Учебные материалы AutoLISP |
| `AutoCAD-ActiveX` | ActiveX Developer's Guide | Автоматизация через ActiveX/VBA |
| `AutoCAD-ActiveX-Reference` | ActiveX/VBA Reference | Справочник ActiveX/VBA API |
| `AutoCAD-ActiveX-SSO` | ActiveX/VBA Shared Reference | Общие объекты ActiveX |
| `AutoCAD-ActiveX-ATO` | ActiveX Automation Objects | Объекты автоматизации |
| `AutoCAD-ActiveX-CAO` | Common Automation Objects | Общие объекты автоматизации |
| `AutoCAD-ActiveX-CSP` | CAD Standards Plug-ins | Плагины стандартов CAD |
| `AutoCAD-JavaScript` | JavaScript Developer's Guide | JavaScript API AutoCAD |
| `AutoCAD-JavaScript-Reference` | JavaScript API Reference | Справочник JavaScript API |
| `AutoCAD-Core-Console` | AutoCAD Core Console | Работа с ядром AutoCAD |

<details>
<summary>Стратегия выбора руководства</summary>

- **Не знаете, где искать?** -- Не указывайте `guide`, поиск пройдёт по всем 22 руководствам
- **C++ разработка** -- Используйте `arxref` (справочник) + `arxdev` (руководство)
- **.NET разработка** -- Используйте `arxmgd` (справочник) + `arxmgd_dev` (руководство)
- **AutoLISP** -- Используйте `AutoCAD-AutoLISP` (руководство) + `AutoCAD-AutoLISP-Reference` (справочник)
- **Обмен данными** -- Используйте `AutoCAD-DXF` + `AutoCAD-ActiveX`

</details>

---

## Процесс переиндексации

Переиндексация необходима при:
- Первоначальной настройке
- Смене модели эмбеддингов (`OARX_EMBEDDING_MODEL`)
- Изменении размера чанков (`OARX_CHUNK_SIZE`, `OARX_CHUNK_OVERLAP`)
- Обновлении документации (новая версия SDK или обновление веб-документации)

### Порядок действий

#### 1. Загрузка веб-документации (скрапер)

```bash
uv run python -m oarx_docs_mcp.scraper
```

Скрапер:
- Скачивает оглавление (`toctree.json`) с Autodesk CloudHelp
- Загружает HTML страницы для всех 14 веб-руководств
- Пропускает уже загруженные файлы (идемпотентная операция)
- Сохраняет файлы в `data/extracted/<guide_name>/`

#### 2. Запуск индексатора

```bash
uv run python -m oarx_docs_mcp.indexer
```

Индексатор:
- **Удаляет** существующую коллекцию `oarx_docs` в ChromaDB
- Создаёт новую коллекцию с метрикой `cosine`
- Извлекает CHM файлы (если `OARX_CHM_DIR` указан)
- Обрабатывает все HTML файлы (CHM + веб)
- Генерирует эмбеддинги и сохраняет чанки батчами по 500

> **Важно:** Индексатор **пересоздаёт** коллекцию с нуля при каждом запуске.
> Остановите MCP-сервер перед переиндексацией. После завершения перезапустите сервер.

#### 3. Перезапуск MCP-сервера

После переиндексации перезапустите Claude Code или Claude Desktop для подключения к
обновлённой базе.

### Контейнерная переиндексация

```bash
# 1. Остановите сервер
podman-compose down

# 2. Запустите индексатор
podman-compose --profile indexer run --rm indexer

# 3. Запустите сервер
podman-compose up -d server
```

---

## Разработка

### Структура тестов

```
tests/
├── __init__.py
├── test_config.py      # Тесты датакласса Settings
├── test_scraper.py     # Тесты скрапера (fetch_toc, extract_guide_urls, download_guide)
├── test_indexer.py     # Тесты индексатора (extract_chm, parse_html_file, chunk_text, index_guide)
└── test_server.py      # Тесты MCP-инструментов (list_guides, search_docs, lookup_class)
```

### Запуск тестов

```bash
# Все тесты
uv run pytest

# С подробным выводом
uv run pytest -v

# Конкретный файл
uv run pytest tests/test_server.py

# Конкретный тест
uv run pytest tests/test_indexer.py::test_chunk_text_splits_long
```

> **Примечание:** Тесты используют `unittest.mock` для имитации ChromaDB и HTTP-запросов.
> Реальная база ChromaDB и интернет-соединение не требуются для запуска тестов.
> Асинхронные тесты (MCP-инструменты) поддерживаются через `pytest-asyncio`
> с настройкой `asyncio_mode = "auto"`.

### Линтинг (ruff)

```bash
# Проверка
uv run ruff check src/ tests/

# Автоисправление
uv run ruff check --fix src/ tests/

# Форматирование
uv run ruff format src/ tests/
```

Конфигурация ruff (`pyproject.toml`):

```toml
[tool.ruff]
target-version = "py313"
line-length = 120
src = ["src", "tests"]

[tool.ruff.lint]
select = ["E", "F", "W", "I", "UP", "B", "SIM", "TCH", "RUF"]
```

<details>
<summary>Описание правил ruff</summary>

| Код | Набор правил | Описание |
|-----|-------------|----------|
| `E` | pycodestyle errors | Ошибки стиля PEP 8 |
| `F` | Pyflakes | Логические ошибки (неиспользуемые импорты и др.) |
| `W` | pycodestyle warnings | Предупреждения стиля |
| `I` | isort | Порядок импортов |
| `UP` | pyupgrade | Обновление синтаксиса до Python 3.13 |
| `B` | flake8-bugbear | Потенциальные баги |
| `SIM` | flake8-simplify | Упрощение кода |
| `TCH` | flake8-type-checking | Оптимизация TYPE_CHECKING импортов |
| `RUF` | Ruff-specific | Специфические правила Ruff |

</details>

### Проверка типов (mypy)

```bash
uv run mypy
```

Конфигурация mypy (`pyproject.toml`):

```toml
[tool.mypy]
python_version = "3.13"
strict = true
packages = ["oarx_docs_mcp"]
mypy_path = "src"
```

> **Примечание:** Режим `strict = true` включает все строгие проверки mypy:
> `--disallow-any-generics`, `--disallow-untyped-defs`, `--warn-return-any` и др.

### Полный цикл проверки

```bash
# Линтинг + форматирование + типы + тесты
uv run ruff check src/ tests/ && \
uv run ruff format --check src/ tests/ && \
uv run mypy && \
uv run pytest -v
```

---

## Примеры интеграции с Claude

### Типичный рабочий процесс

1. **Вопрос о классе:** "Расскажи про класс AcDbPolyline" -- Claude вызовет `lookup_class("AcDbPolyline")`
2. **Концептуальный вопрос:** "Как работают транзакции в ObjectARX .NET?" -- Claude вызовет `search_docs("transactions", guide="arxmgd_dev")`
3. **Генерация кода:** "Напиши код для создания окружности в ObjectARX C++" -- Claude вызовет `search_docs("create circle entity")` и `lookup_class("AcDbCircle")`, затем сгенерирует код на основе документации

### Эффективные приёмы

- **Используйте английские термины в запросах** -- документация на английском языке, поэтому семантический поиск работает лучше с английскими терминами
- **Указывайте руководство** -- если вы знаете, в каком руководстве искать, указание `guide` значительно повышает релевантность результатов
- **Комбинируйте инструменты** -- для полного понимания API сначала используйте `lookup_class` для получения справочной информации, затем `search_docs` для поиска примеров использования
- **Проверяйте score** -- результаты с `score > 0.7` обычно высокорелевантны; результаты с `score < 0.4` могут быть нерелевантны
