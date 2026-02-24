#!/usr/bin/env python3
"""
Транскрибация локальных видео/аудио файлов через Whisper
"""

from src.audio_transcribe import AudioTranscriptionPipeline, WhisperTranscriber

# Настройки
VIDEO_FOLDER = "video"
MODEL_NAME = "turbo"  # Модель Whisper: tiny, base, small, medium, large-v3, turbo


def main():
    # --- Инициализация ---
    transcriber = WhisperTranscriber(model_name=MODEL_NAME)
    pipeline = AudioTranscriptionPipeline(
        transcriber=transcriber,
        video_folder=VIDEO_FOLDER
    )

    # --- Укажи свои файлы ---
    specific_files = [
        # "video/my_video.mp4",
        # "video/folder_with_videos",
    ]

    # Или обработать все видео в папке:
    # results = pipeline.process_all_videos()

    if not specific_files:
        print("Добавь пути к видео в список specific_files в main.py")
        return

    results = pipeline.process_specific_videos(specific_files)

    # Показываем результаты
    print("\n" + "=" * 60)
    print("РЕЗУЛЬТАТЫ")
    print("=" * 60)
    print(f"Обработано файлов: {results['total_files']}")
    print(f"Успешно: {results['successful']}")
    print(f"Ошибок: {results['failed']}")

    if results['successful'] > 0:
        for result in results['results']:
            if result['status'] == 'success':
                transcript_text = result['transcript'].get('text', '')
                video_name = result['video_file']

                print(f"\n{'=' * 60}")
                print(f"Транскрипт: {video_name}")
                print(f"{'=' * 60}")
                print(transcript_text)
                print(f"{'=' * 60}\n")


if __name__ == "__main__":
    main()
