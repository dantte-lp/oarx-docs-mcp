# Решение типичных проблем

Типичные проблемы и решения для oarx-docs-mcp.

---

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
