#!/usr/bin/env python3
"""
YouTube Транскрибация
Скачивает видео с YouTube и делает транскрипцию через Whisper
"""

from src.audio_transcribe import AudioTranscriptionPipeline, WhisperTranscriber
from src.youtube_downloader import YouTubeDownloader
from pathlib import Path
import shutil

# ============================================================
# НАСТРОЙКИ
# ============================================================

VIDEO_FOLDER = "video"
AUDIO_FOLDER = "audio"
YOUTUBE_TRANSCRIPTS_FOLDER = "youtube_transcripts"  # Папка для YouTube транскрипций
MODEL_NAME = "turbo"  # Модель Whisper: tiny, base, small, medium, large-v3, turbo

# ============================================================
# YOUTUBE URLs - ДОБАВЬ СВОИ ССЫЛКИ СЮДА
# ============================================================

youtube_urls = [
    # "https://www.youtube.com/watch?v=YOUR_VIDEO_ID",
]


# ============================================================
# ВЫПОЛНЕНИЕ
# ============================================================

def main():
    if not youtube_urls:
        print("⚠️ Список youtube_urls пуст!")
        print("\nДобавь YouTube URLs в файл youtube_transcribe.py:")
        print('youtube_urls = [')
        print('    "https://www.youtube.com/watch?v=YOUR_VIDEO_ID",')
        print(']')
        return
    
    print("=" * 60)
    print("🎬 YouTube → Транскрибация")
    print("=" * 60)
    
    # Инициализация
    print(f"\n⚙️ Инициализация (модель: {MODEL_NAME})...")
    transcriber = WhisperTranscriber(model_name=MODEL_NAME)
    
    pipeline = AudioTranscriptionPipeline(
        transcriber=transcriber,
        video_folder=VIDEO_FOLDER,
        audio_folder=AUDIO_FOLDER
    )
    
    # Скачивание
    print(f"\n📥 Скачиваем {len(youtube_urls)} видео с YouTube...")
    downloader = YouTubeDownloader(output_folder=VIDEO_FOLDER, download_audio_only=False)
    downloaded_files = downloader.download_multiple(youtube_urls)
    
    if not downloaded_files:
        print("\n❌ Не удалось скачать ни одного файла")
        print("\nВозможные причины:")
        print("  - Проверь интернет соединение")
        print("  - Проверь правильность URLs")
        print("  - Видео может быть недоступно (приватное, удалено, geo-block)")
        print("  - Проверь что установлен ffmpeg: brew install ffmpeg")
        return
    
    print(f"\n✅ Скачано {len(downloaded_files)} файлов")
    
    # Транскрибация
    print(f"\n🎙️ Транскрибация...")
    results = pipeline.process_specific_videos(downloaded_files)
    
    # Результаты
    print("\n" + "=" * 60)
    print("📊 РЕЗУЛЬТАТЫ")
    print("=" * 60)
    print(f"Всего файлов: {results['total_files']}")
    print(f"Успешно: {results['successful']}")
    print(f"Ошибок: {results['failed']}")
    
    if results['failed'] > 0:
        print("\n❌ Файлы с ошибками:")
        for result in results['results']:
            if result['status'] == 'error':
                print(f"  - {result['video_file']}: {result.get('error', 'Неизвестная ошибка')}")
    
    # Копируем транскрипты в отдельную папку для YouTube
    print(f"\n📁 Сохраняем транскрипты в {YOUTUBE_TRANSCRIPTS_FOLDER}/...")
    youtube_transcripts_path = Path(YOUTUBE_TRANSCRIPTS_FOLDER)
    youtube_transcripts_path.mkdir(exist_ok=True)
    
    copied_count = 0
    for result in results['results']:
        if result['status'] == 'success':
            # Получаем имя файла
            video_file = Path(result['video_file'])
            video_stem = video_file.stem
            
            # Определяем путь к исходному транскрипту
            # Если видео из подпапки, транскрипт тоже в подпапке
            if video_file.parent != Path(VIDEO_FOLDER):
                folder_name = video_file.parent.name
                source_txt = Path("transcripts") / folder_name / f"{video_stem}.txt"
            else:
                source_txt = Path("transcripts") / video_stem / f"{video_stem}.txt"
            
            if source_txt.exists():
                # Копируем в папку youtube_transcripts с тем же именем
                dest_txt = youtube_transcripts_path / f"{video_stem}.txt"
                shutil.copy2(source_txt, dest_txt)
                copied_count += 1
                print(f"  ✅ {video_stem}.txt")
    
    print(f"\n✅ Скопировано {copied_count} транскриптов")
    
    print("\n" + "=" * 60)
    print("✅ ГОТОВО!")
    print("=" * 60)
    print(f"\n📁 Результаты сохранены:")
    print(f"  Видео: {VIDEO_FOLDER}/")
    print(f"  Аудио: {AUDIO_FOLDER}/")
    print(f"  📌 YouTube транскрипты: {YOUTUBE_TRANSCRIPTS_FOLDER}/  👈 Твои транскрипты здесь!")
    print(f"  Полные данные (JSON): transcripts/")


if __name__ == "__main__":
    main()
