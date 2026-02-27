# Архитектура

## Обзор системы

**oarx-docs-mcp** -- MCP-сервер (Model Context Protocol), обеспечивающий семантический поиск
по документации Autodesk ObjectARX 2026. Система принимает документацию из двух источников,
индексирует её в векторную базу ChromaDB и предоставляет три инструмента поиска через
протокол MCP (транспорт stdio).

```
┌──────────────────────┐   ┌──────────────────────────────┐
│  CHM файлы (SDK)     │   │  Autodesk CloudHelp (веб)    │
│  8 руководств        │   │  14 руководств               │
│  arxref, arxmgd ...  │   │  AutoLISP, ActiveX, DXF ...  │
└──────────┬───────────┘   └──────────────┬────────────────┘
           │  7z extract                  │  httpx scraper
           ▼                              ▼
┌──────────────────────────────────────────────────────────┐
│                  HTML файлы (data/extracted/)             │
└──────────────────────────┬───────────────────────────────┘
                           │  BeautifulSoup + lxml
                           │  Парсинг → Разбивка на чанки
                           │  sentence-transformers
                           ▼
              ┌────────────────────────────┐
              │    ChromaDB (векторная БД) │
              │    cosine similarity       │
              │    HNSW индекс             │
              │    ~89 715 чанков          │
              └────────────┬───────────────┘
                           │  runtime query
                           ▼
              ┌────────────────────────────┐
              │    MCP Сервер (stdio)      │
              │    3 инструмента           │
              └────────────┬───────────────┘
                           │  stdio transport
                           ▼
              ┌────────────────────────────┐
              │  Claude Code / Desktop     │
              └────────────────────────────┘
```

---

## Описание модулей

Исходный код расположен в `src/oarx_docs_mcp/` и состоит из четырёх основных модулей:

### `config.py` -- Конфигурация

Центральный модуль конфигурации. Содержит:

| Компонент | Описание |
|-----------|----------|
| `Settings` | Датакласс с настройками приложения, конфигурируемыми через переменные окружения |
| `GUIDES` | Словарь 8 руководств из CHM файлов SDK |
| `WEB_GUIDES` | Словарь 14 руководств с Autodesk CloudHelp |
| `ALL_GUIDES` | Объединённый словарь (`{**GUIDES, **WEB_GUIDES}`) |
| `TOC_URL` | URL оглавления Autodesk CloudHelp (`toctree.json`) |
| `CLOUDHELP_BASE` | Базовый URL `https://help.autodesk.com` |
| `_default_7z_path()` | Поиск исполняемого файла 7z: переменная окружения, PATH, стандартный путь Windows |

### `scraper.py` -- Веб-скрапер

Загрузчик документации с Autodesk CloudHelp. Функции:

| Функция | Описание |
|---------|----------|
| `fetch_toc()` | Загружает и парсит JSON-оглавление с Autodesk CloudHelp |
| `extract_guide_urls(toc)` | Извлекает URL страниц из TOC, группирует по руководствам |
| `download_guide(...)` | Последовательно скачивает HTML файлы руководства, пропускает существующие |
| `run_scraper()` | Основной пайплайн: TOC -> извлечение URL -> загрузка всех веб-руководств |

### `indexer.py` -- Индексатор

Пайплайн преобразования HTML в векторную базу. Функции:

| Функция | Описание |
|---------|----------|
| `extract_chm(chm_path, output_dir, seven_zip_path)` | Извлекает CHM файл в HTML через `7z x` |
| `parse_html_file(path)` | Парсит HTML: извлекает заголовок, текст, удаляет script/style/nav |
| `chunk_text(text, chunk_size, overlap)` | Разбивает текст на перекрывающиеся чанки по символам |
| `index_guide(guide_dir, guide_name, collection, ...)` | Индексирует все HTML файлы руководства в ChromaDB (батчи по 500) |
| `run_indexer()` | Основной пайплайн: извлечение CHM + индексация CHM и веб-руководств |

### `server.py` -- MCP-сервер

Точка входа для MCP-протокола. Использует `FastMCP` из библиотеки `mcp`. Определяет три инструмента:

| Инструмент | Описание |
|------------|----------|
| `list_guides()` | Возвращает список всех 22 руководств с описаниями |
| `search_docs(query, guide?, limit?)` | Семантический поиск по всей документации (cosine similarity) |
| `lookup_class(class_name, guide?)` | Поиск класса/функции по имени (фильтр `$contains` по метаданным `title`) |

> **Примечание:** При отсутствии точного совпадения `lookup_class` автоматически
> выполняет fallback на `search_docs` -- семантический поиск по имени класса.

---

## Поток данных

### Два источника документации

```mermaid
graph LR
    subgraph "Источник 1: CHM (SDK)"
        CHM[CHM файлы] -->|7z extract| HTML1[HTML файлы]
    end
    subgraph "Источник 2: Web (CloudHelp)"
        TOC[toctree.json] -->|httpx| HTML2[HTML файлы]
    end
    HTML1 --> PARSE[BeautifulSoup парсинг]
    HTML2 --> PARSE
    PARSE --> CHUNK[Разбивка на чанки]
    CHUNK --> EMB[Эмбеддинги: all-MiniLM-L6-v2]
    EMB --> DB[(ChromaDB)]
```

### Этапы индексации

1. **Извлечение CHM** -- Каждый `.chm` файл распаковывается утилитой `7z` в директорию `data/extracted/<guide_name>/`
2. **Загрузка веб-документации** -- Скрапер скачивает HTML со страниц Autodesk CloudHelp в `data/extracted/<guide_name>/`
3. **Парсинг HTML** -- BeautifulSoup + lxml удаляют теги `<script>`, `<style>`, `<nav>` и извлекают чистый текст
4. **Разбивка на чанки** -- Текст каждого HTML файла разбивается на фрагменты по 800 символов с перекрытием 200 символов. Разрез происходит по ближайшему пробелу
5. **Генерация эмбеддингов** -- Модель `all-MiniLM-L6-v2` генерирует 384-мерный вектор для каждого чанка
6. **Сохранение в ChromaDB** -- Чанки записываются батчами по 500 с метаданными (`guide`, `title`, `source_file`)

### Поток запроса (runtime)

1. Claude Code/Desktop отправляет вызов инструмента по stdio
2. MCP-сервер получает запрос и обращается к ChromaDB
3. ChromaDB генерирует эмбеддинг запроса той же моделью `all-MiniLM-L6-v2`
4. Выполняется поиск ближайших соседей (HNSW) по cosine similarity
5. Результаты возвращаются в виде JSON через stdio

---

## Векторная база данных

### ChromaDB

| Параметр | Значение |
|----------|----------|
| Тип хранения | Persistent (на диске) |
| Путь хранения | `data/chromadb/` (по умолчанию `/app/data/chromadb` в контейнере) |
| Имя коллекции | `oarx_docs` |
| Метрика расстояния | Cosine similarity |
| Алгоритм индекса | HNSW (Hierarchical Navigable Small Worlds) |
| Количество чанков | ~89 715 |
| Размер на диске | ~200-500 МБ |

### Метаданные чанка

Каждый чанк в коллекции имеет следующие метаданные:

```python
{
    "guide": "arxref",           # имя руководства (ключ из ALL_GUIDES)
    "title": "AcDbLine Class",   # заголовок HTML-страницы
    "source_file": "AcDbLine.htm" # имя исходного файла
}
```

### Формат идентификатора

```
{guide_name}:{file_stem}:{chunk_index}
```

Пример: `arxref:AcDbLine:0`, `arxref:AcDbLine:1`, `AutoCAD-AutoLISP:GUID-AAA:0`

---

## Модель эмбеддингов

| Параметр | Значение |
|----------|----------|
| Модель | `all-MiniLM-L6-v2` (sentence-transformers) |
| Размерность вектора | 384 |
| Время запроса | ~6.9 мс (CPU) |
| Лицензия | Apache 2.0 |
| Размер модели | ~23 МБ |

Модель используется как при индексации (генерация эмбеддингов чанков), так и при
поиске (генерация эмбеддинга запроса). ChromaDB автоматически вызывает модель
через `SentenceTransformerEmbeddingFunction`.

> **Примечание:** Модель может быть заменена на другую из семейства sentence-transformers
> через переменную окружения `OARX_EMBEDDING_MODEL`. При смене модели необходимо
> выполнить полную переиндексацию.

---

## MCP транспорт

| Параметр | Значение |
|----------|----------|
| Протокол | MCP (Model Context Protocol) |
| Транспорт | stdio (стандартный ввод/вывод) |
| Библиотека | `mcp[cli]` >= 1.2.1 (FastMCP) |
| Имя сервера | `oarx-docs` |
| Количество инструментов | 3 |

### Инструменты

| Инструмент | Параметры | Описание |
|------------|-----------|----------|
| `list_guides` | -- | Список всех 22 руководств с описаниями |
| `search_docs` | `query` (str), `guide?` (str), `limit?` (int, default=10, max=50) | Семантический поиск |
| `lookup_class` | `class_name` (str), `guide?` (str) | Поиск по имени класса/функции |

---

## 22 руководства

### CHM-руководства (из ObjectARX SDK)

8 руководств, извлекаемых из CHM файлов:

| Ключ | Описание | Источник |
|------|----------|----------|
| `arxref` | ObjectARX C++ Reference | `arxref.chm` (~16 МБ) |
| `arxmgd` | Managed .NET Reference | `arxmgd.chm` (~10 МБ) |
| `arxdev` | ObjectARX Developer's Guide | `arxdev.chm` (~2 МБ) |
| `arxmgd_dev` | Managed .NET Developer's Guide | `arxmgd_dev.chm` (~1 МБ) |
| `arxiop` | Interoperability Guide | `arxiop.chm` |
| `arxmgr` | Migration Guide | `arxmgr.chm` |
| `arxdoc` | Documentation Index | `arxdoc.chm` |
| `readarx` | Readme | `readarx.chm` |

### Веб-руководства (с Autodesk CloudHelp)

14 руководств, загружаемых скрапером с `help.autodesk.com`:

| Ключ | Описание |
|------|----------|
| `AutoCAD-Customization` | Customization Guide |
| `AutoCAD-DXF` | DXF Reference |
| `AutoCAD-AutoLISP` | AutoLISP Developer's Guide |
| `AutoCAD-AutoLISP-Reference` | AutoLISP Functions Reference |
| `AutoCAD-AutoLISP-Tutorials` | AutoLISP Tutorials |
| `AutoCAD-ActiveX` | ActiveX Developer's Guide |
| `AutoCAD-ActiveX-Reference` | ActiveX/VBA Reference |
| `AutoCAD-ActiveX-SSO` | ActiveX/VBA Shared Reference |
| `AutoCAD-ActiveX-ATO` | ActiveX Automation Objects |
| `AutoCAD-ActiveX-CAO` | ActiveX Common Automation Objects |
| `AutoCAD-ActiveX-CSP` | CAD Standards Plug-ins Guide |
| `AutoCAD-JavaScript` | JavaScript Developer's Guide |
| `AutoCAD-JavaScript-Reference` | JavaScript API Reference |
| `AutoCAD-Core-Console` | AutoCAD Core Console |

---

## Контейнерная архитектура

Проект использует Podman (или Docker) с двумя сервисами, определёнными в `compose.yaml`.

### Образ контейнера

```
Базовый образ:  python:3.13-trixie (Debian Trixie)
Зависимости:    p7zip-full, uv (из ghcr.io/astral-sh/uv)
Точка входа:    uv run python -m oarx_docs_mcp
```

### Сервисы

```mermaid
graph TB
    subgraph "compose.yaml"
        subgraph "Профиль: indexer"
            IDX[indexer]
        end
        subgraph "Профиль: default"
            SRV[server]
        end
    end
    CHM["/docs (CHM файлы, ro)"] --> IDX
    DATA1["./data (rw)"] <--> IDX
    DATA2["./data (ro)"] --> SRV
    SRV -->|stdio| CLIENT[Claude Code / Desktop]
```

| Сервис | Профиль | Команда | Тома | Назначение |
|--------|---------|---------|------|------------|
| `indexer` | `indexer` | `uv run python -m oarx_docs_mcp.indexer` | `./data` (rw), `/docs` (ro) | Однократная индексация |
| `server` | default | `uv run python -m oarx_docs_mcp` | `./data` (ro) | MCP-сервер (stdin_open: true) |

### Запуск индексатора

```bash
podman-compose --profile indexer run --rm indexer
```

### Запуск сервера

```bash
podman-compose up server
```

> **Примечание:** Сервис `indexer` запускается однократно для построения индекса.
> После этого достаточно запускать только сервис `server`. Индексатор и сервер не должны
> работать одновременно -- индексатор пересоздаёт коллекцию ChromaDB с нуля.

---

## Структура проекта

```
mcp/oarx-docs-mcp/
├── pyproject.toml            # Конфигурация проекта, зависимости, ruff, mypy
├── Containerfile             # Образ: python:3.13-trixie + p7zip-full + uv
├── compose.yaml              # Два сервиса: indexer (профиль) + server
├── .python-version           # 3.13
├── src/
│   └── oarx_docs_mcp/
│       ├── __init__.py       # Описание пакета
│       ├── __main__.py       # Точка входа: python -m oarx_docs_mcp
│       ├── config.py         # Настройки, словари руководств, пути
│       ├── scraper.py        # Загрузка веб-документации с CloudHelp
│       ├── indexer.py        # CHM извлечение + HTML → ChromaDB
│       └── server.py         # MCP-сервер (3 инструмента)
├── data/
│   ├── extracted/            # Извлечённые HTML файлы
│   └── chromadb/             # Векторная база ChromaDB
├── tests/
│   ├── test_config.py        # Тесты конфигурации
│   ├── test_scraper.py       # Тесты скрапера
│   ├── test_indexer.py       # Тесты индексатора
│   └── test_server.py        # Тесты MCP-инструментов
└── docs/
    ├── plans/                # Проектная документация
    └── ru/                   # Документация на русском языке
```

---

## Зависимости

### Основные

| Пакет | Версия | Назначение |
|-------|--------|------------|
| `mcp[cli]` | >= 1.2.1, < 2.0 | MCP-сервер (FastMCP, stdio транспорт) |
| `chromadb` | >= 1.5, < 2.0 | Векторная база данных |
| `sentence-transformers` | >= 5.0, < 6.0 | Локальные эмбеддинги |
| `beautifulsoup4` | >= 4.12 | Парсинг HTML |
| `lxml` | >= 5.0 | Быстрый HTML-парсер (бэкенд для BS4) |
| `httpx` | >= 0.27 | HTTP-клиент для скрапера |

### Для разработки

| Пакет | Версия | Назначение |
|-------|--------|------------|
| `pytest` | >= 8.0 | Тестирование |
| `pytest-asyncio` | >= 0.23 | Тестирование async-функций |
| `ruff` | >= 0.9 | Линтинг и форматирование |
| `mypy` | >= 1.14 | Статическая проверка типов |
