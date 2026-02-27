# Конфигурация

## Обзор

Конфигурация проекта сосредоточена в модуле `src/oarx_docs_mcp/config.py`.
Все настройки задаются через переменные окружения с разумными значениями по умолчанию,
ориентированными на контейнерную среду.

---

## Датакласс Settings

Центральный класс конфигурации. Все поля конфигурируются через переменные окружения.

```python
@dataclass
class Settings:
    """Application settings, configurable via environment variables."""

    chm_dir: Path           # Путь к CHM файлам SDK
    data_dir: Path          # Корневая директория данных
    embedding_model: str    # Имя модели эмбеддингов
    chunk_size: int         # Размер чанка (символы)
    chunk_overlap: int      # Перекрытие чанков (символы)
    seven_zip_path: str     # Путь к 7z

    @property
    def chromadb_dir(self) -> Path: ...   # data_dir / "chromadb"

    @property
    def extract_dir(self) -> Path: ...    # data_dir / "extracted"
```

### Поля

| Поле | Тип | Переменная окружения | Значение по умолчанию | Описание |
|------|-----|---------------------|----------------------|----------|
| `chm_dir` | `Path` | `OARX_CHM_DIR` | `/docs` | Директория с CHM файлами ObjectARX SDK |
| `data_dir` | `Path` | `OARX_DATA_DIR` | `/app/data` | Корневая директория для всех данных |
| `embedding_model` | `str` | `OARX_EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Модель sentence-transformers |
| `chunk_size` | `int` | `OARX_CHUNK_SIZE` | `800` | Максимальный размер чанка в символах |
| `chunk_overlap` | `int` | `OARX_CHUNK_OVERLAP` | `200` | Количество символов перекрытия между соседними чанками |
| `seven_zip_path` | `str` | `OARX_7Z_PATH` | автоопределение | Путь к исполняемому файлу `7z` |

### Вычисляемые свойства

| Свойство | Формула | Пример (по умолчанию) |
|----------|---------|----------------------|
| `chromadb_dir` | `data_dir / "chromadb"` | `/app/data/chromadb` |
| `extract_dir` | `data_dir / "extracted"` | `/app/data/extracted` |

### Автоопределение пути к 7z

Функция `_default_7z_path()` выполняет поиск `7z` в следующем порядке:

1. Переменная окружения `OARX_7Z_PATH` (если задана)
2. Системный `PATH` (через `shutil.which("7z")`)
3. Стандартный путь Windows: `C:\Program Files\7-Zip\7z.exe`
4. Fallback: строка `"7z"` (ожидается наличие в PATH)

### Пример использования

```python
from oarx_docs_mcp.config import Settings

# С настройками по умолчанию (контейнер)
settings = Settings()
print(settings.chromadb_dir)  # /app/data/chromadb

# С пользовательскими значениями
import os
os.environ["OARX_DATA_DIR"] = "./data"
os.environ["OARX_CHM_DIR"] = "D:\\objectarx\\docs"
settings = Settings()
print(settings.chromadb_dir)  # data/chromadb
print(settings.chm_dir)      # D:\objectarx\docs
```

---

## Словари руководств

### GUIDES -- CHM-руководства

8 руководств, содержащихся в CHM файлах ObjectARX SDK:

```python
GUIDES: dict[str, str] = {
    "arxref":     "ObjectARX C++ Reference",
    "arxmgd":     "Managed .NET Reference",
    "arxdev":     "ObjectARX Developer's Guide",
    "arxmgd_dev": "Managed .NET Developer's Guide",
    "arxiop":     "Interoperability Guide",
    "arxmgr":     "Migration Guide",
    "arxdoc":     "Documentation Index",
    "readarx":    "Readme",
}
```

Ключ словаря соответствует имени CHM файла без расширения (например, `arxref` -> `arxref.chm`).

### WEB_GUIDES -- Веб-руководства

14 руководств, доступных на Autodesk CloudHelp:

```python
WEB_GUIDES: dict[str, str] = {
    "AutoCAD-Customization":        "Customization Guide",
    "AutoCAD-DXF":                  "DXF Reference",
    "AutoCAD-AutoLISP":             "AutoLISP Developer's Guide",
    "AutoCAD-AutoLISP-Reference":   "AutoLISP Functions Reference",
    "AutoCAD-AutoLISP-Tutorials":   "AutoLISP Tutorials",
    "AutoCAD-ActiveX":              "ActiveX Developer's Guide",
    "AutoCAD-ActiveX-Reference":    "ActiveX/VBA Reference",
    "AutoCAD-ActiveX-SSO":          "ActiveX/VBA Shared Reference",
    "AutoCAD-ActiveX-ATO":          "ActiveX Automation Objects",
    "AutoCAD-ActiveX-CAO":          "ActiveX Common Automation Objects",
    "AutoCAD-ActiveX-CSP":          "CAD Standards Plug-ins Guide",
    "AutoCAD-JavaScript":           "JavaScript Developer's Guide",
    "AutoCAD-JavaScript-Reference": "JavaScript API Reference",
    "AutoCAD-Core-Console":         "AutoCAD Core Console",
}
```

Ключ словаря используется как имя директории в `data/extracted/` и как сегмент URL
на Autodesk CloudHelp (`/cloudhelp/2026/ENU/<ключ>/`).

### ALL_GUIDES -- Объединённый словарь

```python
ALL_GUIDES: dict[str, str] = {**GUIDES, **WEB_GUIDES}
```

Содержит все 22 руководства. Используется в инструменте `list_guides` для отображения
полного списка доступных руководств.

---

## Веб-константы

| Константа | Значение | Описание |
|-----------|----------|----------|
| `TOC_URL` | `https://help.autodesk.com/view/OARX/2026/ENU/data/toctree.json` | URL оглавления Autodesk CloudHelp |
| `CLOUDHELP_BASE` | `https://help.autodesk.com` | Базовый URL для формирования абсолютных ссылок |

---

## Настройка модели эмбеддингов

### Модель по умолчанию

| Параметр | Значение |
|----------|----------|
| Имя | `all-MiniLM-L6-v2` |
| Библиотека | `sentence-transformers` |
| Размерность вектора | 384 |
| Размер модели | ~23 МБ |
| Время запроса (CPU) | ~6.9 мс |

### Смена модели

Для смены модели задайте переменную окружения:

```bash
export OARX_EMBEDDING_MODEL=all-mpnet-base-v2
```

> **Важно:** При смене модели эмбеддингов необходимо выполнить полную переиндексацию.
> Эмбеддинги, сгенерированные разными моделями, несовместимы друг с другом.
> Индексатор автоматически пересоздаёт коллекцию ChromaDB при каждом запуске.

### Альтернативные модели

<details>
<summary>Популярные модели sentence-transformers</summary>

| Модель | Размерность | Размер | Качество | Скорость |
|--------|-------------|--------|----------|----------|
| `all-MiniLM-L6-v2` | 384 | 23 МБ | Хорошее | Быстрая |
| `all-MiniLM-L12-v2` | 384 | 34 МБ | Лучше | Средняя |
| `all-mpnet-base-v2` | 768 | 420 МБ | Лучшее | Медленная |
| `paraphrase-multilingual-MiniLM-L12-v2` | 384 | 471 МБ | Хорошее (многоязычное) | Средняя |

Модель `all-MiniLM-L6-v2` выбрана как оптимальный баланс между качеством поиска,
скоростью и размером. Для документации на английском языке она обеспечивает
отличные результаты.

</details>

---

## Настройка размера чанков

### Параметры по умолчанию

| Параметр | Значение | Переменная окружения |
|----------|----------|---------------------|
| Размер чанка | 800 символов | `OARX_CHUNK_SIZE` |
| Перекрытие | 200 символов | `OARX_CHUNK_OVERLAP` |

### Алгоритм разбивки

Функция `chunk_text()` в `indexer.py`:

1. Если текст короче `chunk_size` -- возвращается как единственный чанк
2. Иначе текст разбивается с шагом `chunk_size - chunk_overlap`
3. Разрез выполняется по ближайшему пробелу слева (чтобы не разрывать слова)
4. Пустые чанки отфильтровываются

### Рекомендации

| Сценарий | chunk_size | chunk_overlap | Пояснение |
|----------|-----------|---------------|-----------|
| Справочник API (короткие статьи) | 500-800 | 100-200 | Чанки содержат один метод/свойство |
| Руководства (длинные тексты) | 800-1200 | 200-300 | Больше контекста в каждом чанке |
| Максимальная точность | 400-600 | 100-150 | Мелкие чанки, но больший объём БД |

> **Примечание:** При изменении размера чанков необходима переиндексация.

---

## Пути хранения ChromaDB

### Структура директории данных

```
data/                          # OARX_DATA_DIR
├── chromadb/                  # Векторная база ChromaDB
│   ├── chroma.sqlite3         # Метаданные и маппинги
│   └── ...                    # Файлы HNSW-индекса
└── extracted/                 # Извлечённые HTML файлы
    ├── arxref/                # CHM: ObjectARX C++ Reference
    ├── arxmgd/                # CHM: Managed .NET Reference
    ├── arxdev/                # CHM: ObjectARX Developer's Guide
    ├── arxmgd_dev/            # CHM: Managed .NET Developer's Guide
    ├── arxiop/                # CHM: Interoperability Guide
    ├── arxmgr/                # CHM: Migration Guide
    ├── arxdoc/                # CHM: Documentation Index
    ├── readarx/               # CHM: Readme
    ├── AutoCAD-AutoLISP/      # Web: AutoLISP Developer's Guide
    ├── AutoCAD-AutoLISP-Reference/  # Web: AutoLISP Functions Reference
    ├── AutoCAD-DXF/           # Web: DXF Reference
    ├── AutoCAD-ActiveX/       # Web: ActiveX Developer's Guide
    └── ...                    # Остальные веб-руководства
```

### Коллекция ChromaDB

| Параметр | Значение |
|----------|----------|
| Имя коллекции | `oarx_docs` |
| Метрика | `cosine` (задаётся через `hnsw:space`) |
| Тип клиента | `PersistentClient` |

```python
# Создание (в indexer.py)
client = chromadb.PersistentClient(path=str(settings.chromadb_dir))
collection = client.create_collection(
    name="oarx_docs",
    metadata={"hnsw:space": "cosine"},
    embedding_function=embedding_fn,
)

# Использование (в server.py)
client = chromadb.PersistentClient(path=str(settings.chromadb_dir))
collection = client.get_collection("oarx_docs", embedding_function=embedding_fn)
```

---

## Монтирование томов в контейнере

### compose.yaml

```yaml
services:
  indexer:
    volumes:
      - ./data:/app/data                  # Данные (ChromaDB + extracted)
      - type: bind
        source: /path/to/objectarx/docs   # CHM файлы SDK (только чтение)
        target: /docs
        read_only: true
    environment:
      - OARX_CHM_DIR=/docs
      - OARX_DATA_DIR=/app/data

  server:
    volumes:
      - ./data:/app/data:ro               # Данные (только чтение)
    environment:
      - OARX_DATA_DIR=/app/data
    stdin_open: true                       # Для stdio транспорта MCP
```

### Схема томов

```
Хост                              Контейнер
─────────────────────────────     ────────────────────
./data/                      ──►  /app/data/          (OARX_DATA_DIR)
  ├── chromadb/              ──►    ├── chromadb/
  └── extracted/             ──►    └── extracted/

/path/to/objectarx/docs/     ──►  /docs/              (OARX_CHM_DIR, ro)
  ├── arxref.chm
  ├── arxmgd.chm
  └── ...
```

| Том | Контейнер | Режим | Сервис |
|-----|-----------|-------|--------|
| `./data` | `/app/data` | rw | indexer |
| `./data` | `/app/data` | ro | server |
| CHM директория SDK | `/docs` | ro | indexer |

> **Важно:** Сервис `server` монтирует директорию данных в режиме только для чтения (`ro`),
> так как он не модифицирует базу ChromaDB. Сервис `indexer` требует запись (`rw`)
> для создания индекса.

---

## Полная таблица конфигурации

| Переменная | Тип | По умолчанию | Используется в | Описание |
|------------|-----|-------------|----------------|----------|
| `OARX_CHM_DIR` | Path | `/docs` | indexer | Директория с CHM файлами |
| `OARX_DATA_DIR` | Path | `/app/data` | indexer, server | Корневая директория данных |
| `OARX_EMBEDDING_MODEL` | str | `all-MiniLM-L6-v2` | indexer, server | Модель эмбеддингов |
| `OARX_CHUNK_SIZE` | int | `800` | indexer | Размер чанка (символы) |
| `OARX_CHUNK_OVERLAP` | int | `200` | indexer | Перекрытие чанков (символы) |
| `OARX_7Z_PATH` | str | автоопределение | indexer | Путь к `7z` |

> **Примечание:** Переменные `OARX_EMBEDDING_MODEL` и `OARX_DATA_DIR` должны совпадать
> между индексатором и сервером. Если модель или путь к данным изменены после
> индексации, сервер не сможет корректно работать с базой.
