# Video Transcriber

Автоматическая транскрибация видео через [OpenAI Whisper](https://github.com/openai/whisper). Скачивает видео с YouTube или обрабатывает локальные файлы, конвертирует в аудио и генерирует текстовые транскрипты.

## Возможности

- Транскрибация YouTube видео по ссылке
- Транскрибация локальных видео/аудио файлов
- Пакетная обработка (несколько видео за раз)
- Автоматическая конвертация видео в MP3 через ffmpeg
- Кэширование результатов (повторная обработка пропускается)

## Требования

- Python 3.11+
- ffmpeg

### Установка ffmpeg

```bash
# macOS
brew install ffmpeg

# Linux (Ubuntu/Debian)
sudo apt install ffmpeg

# Windows
choco install ffmpeg
```

## Установка

```bash
git clone <url>
cd translate_audio

python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows

pip install -r requirements.txt
```

## Использование

### YouTube видео

1. Открой `youtube_transcribe.py`
2. Добавь ссылки в список `youtube_urls`:

```python
youtube_urls = [
    "https://www.youtube.com/watch?v=VIDEO_ID_1",
    "https://www.youtube.com/watch?v=VIDEO_ID_2",
]
```

3. Запусти:

```bash
python youtube_transcribe.py
```

Результаты сохраняются в `youtube_transcripts/` — по одному `.txt` файлу на каждое видео.

### Локальные видео

1. Положи видео файлы в папку `video/`
2. Открой `main.py` и укажи пути:

```python
specific_files = [
    "video/my_video.mp4",
    "video/folder_with_videos",  # можно указать папку
]
```

3. Запусти:

```bash
python main.py
```

Результаты сохраняются в `transcripts/`.

## Структура проекта

```
translate_audio/
├── main.py                  # Транскрибация локальных видео
├── youtube_transcribe.py    # Транскрибация YouTube видео
├── requirements.txt
│
├── src/
│   ├── audio_transcribe.py      # Пайплайн транскрибации (Whisper)
│   ├── mp4_to_mp3_converter.py  # Конвертер видео -> MP3 (ffmpeg)
│   └── youtube_downloader.py    # Загрузчик YouTube (yt-dlp)
│
├── video/                   # Видео файлы (не в git)
├── audio/                   # Аудио файлы (не в git)
├── transcripts/             # Транскрипты с метаданными (не в git)
└── youtube_transcripts/     # YouTube транскрипты (не в git)
```

## Модели Whisper

Модель задаётся в переменной `MODEL_NAME` в скрипте:

| Модель | Скорость | Точность | RAM |
|--------|----------|----------|-----|
| `tiny` | Очень быстрая | Низкая | ~1 GB |
| `base` | Быстрая | Приемлемая | ~1 GB |
| `small` | Средняя | Хорошая | ~2 GB |
| `medium` | Медленная | Высокая | ~5 GB |
| `large-v3` | Очень медленная | Максимальная | ~10 GB |
| `turbo` | Быстрая | Высокая | ~6 GB |

По умолчанию используется `turbo` — оптимальный баланс скорости и качества.

## Поддерживаемые форматы

**Видео:** `.mp4`, `.mov`, `.avi`, `.mkv`, `.m4v`, `.webm`

**Аудио:** `.mp3`, `.ogg`, `.wav`, `.flac`, `.m4a`

## Лицензия

MIT
