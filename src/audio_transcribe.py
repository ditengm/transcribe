#!/usr/bin/env python3
"""
Audio Transcribe Pipeline
Конвертирует видео из папки video/ в MP3 и делает транскрибацию через Whisper
"""

import os
import sys
import logging
import whisper
from pathlib import Path
from typing import List, Dict, Optional, Union
from abc import ABC, abstractmethod
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm
import json
from datetime import datetime

# Импортируем наш конвертер
from src.mp4_to_mp3_converter import MP4ToMP3Converter


# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('transcribe.log')
    ]
)
logger = logging.getLogger(__name__)


class BaseTranscriber(ABC):
    """Абстрактный базовый класс для транскрибаторов."""
    
    @abstractmethod
    def transcribe(self, audio_file: str) -> Dict:
        """
        Транскрибирует аудио файл.
        
        Args:
            audio_file: Путь к аудио файлу.
            
        Returns:
            Словарь с результатом транскрибации.
        """
        pass
        
    @property
    @abstractmethod
    def model_name(self) -> str:
        """Возвращает имя используемой модели."""
        pass


class WhisperTranscriber(BaseTranscriber):
    """Транскрибатор на основе OpenAI Whisper."""
    
    def __init__(self, model_name: str = "large-v3"):
        self._model_name = model_name
        logger.info(f"Загружаем модель Whisper: {self._model_name}")
        try:
            self.model = whisper.load_model(self._model_name)
            logger.info("✅ Модель Whisper загружена")
        except Exception as e:
            logger.error(f"❌ Ошибка загрузки модели Whisper: {e}")
            raise
            
    def transcribe(self, audio_file: str) -> Dict:
        """Транскрибирует аудио с помощью Whisper."""
        result = self.model.transcribe(
            audio_file,
            language="ru",
            task="transcribe",
            verbose=False
        )
        return result
        
    @property
    def model_name(self) -> str:
        return self._model_name


class AudioTranscriptionPipeline:
    """Полный пайплайн для конвертации видео и транскрибации"""
    
    def __init__(
        self,
        transcriber: BaseTranscriber,
        video_folder: str = "video",
        audio_folder: str = "audio", 
        transcripts_folder: str = "transcripts",
        audio_bitrate: str = "192k"
    ):
        """
        Инициализация пайплайна
        
        Args:
            transcriber: Экземпляр транскрибатора (например, WhisperTranscriber)
            video_folder: Папка с видео файлами
            audio_folder: Папка для аудио файлов
            transcripts_folder: Папка для транскриптов
            audio_bitrate: Битрейт для MP3
        """
        self.transcriber = transcriber
        self.video_folder = Path(video_folder)
        self.audio_folder = Path(audio_folder)
        self.transcripts_folder = Path(transcripts_folder)
        self.audio_bitrate = audio_bitrate
        
        # Создаем необходимые папки
        self.audio_folder.mkdir(exist_ok=True)
        self.transcripts_folder.mkdir(exist_ok=True)
        
        # Инициализируем конвертер
        self.converter = MP4ToMP3Converter(default_bitrate=audio_bitrate)

    def find_video_files(self) -> List[Path]:
        """Находит все видео/аудио файлы в папке video/"""
        if not self.video_folder.exists():
            logger.error(f"Папка не найдена: {self.video_folder}")
            return []
        
        # Поддерживаемые форматы (видео + аудио)
        video_extensions = ['.mp4', '.mov', '.avi', '.mkv', '.m4v', '.webm', '.ogg', '.mp3', '.wav', '.flac', '.m4a']
        video_files = []
        
        for ext in video_extensions:
            video_files.extend(self.video_folder.glob(f"*{ext}"))
            video_files.extend(self.video_folder.glob(f"*{ext.upper()}"))
        
        logger.info(f"Найдено {len(video_files)} медиа файлов")
        return sorted(video_files)
    
    def convert_video_to_audio(self, video_file: Path) -> Optional[Path]:
        """
        Конвертирует видео/аудио файл в MP3
        
        Args:
            video_file: Путь к медиа файлу
            
        Returns:
            Путь к созданному MP3 файлу или None при ошибке
        """
        audio_file = self.audio_folder / f"{video_file.stem}.mp3"
        
        # Если это уже аудио формат (ogg, mp3, wav и т.д.), проверяем нужна ли конвертация
        audio_formats = ['.ogg', '.mp3', '.wav', '.flac', '.m4a']
        if video_file.suffix.lower() in audio_formats:
            # Если это уже MP3 с таким же именем, просто возвращаем его
            if video_file.suffix.lower() == '.mp3' and video_file == audio_file:
                logger.info(f"Файл уже в формате MP3: {video_file}")
                return video_file
            # Иначе конвертируем в MP3 в папку audio
        
        # Проверяем, существует ли уже аудио файл
        if audio_file.exists():
            # Проверяем размер файла - если меньше 1КБ, считаем битым и пересоздаем
            if audio_file.stat().st_size < 1024:
                logger.warning(f"⚠️ Найден поврежденный аудио файл (слишком маленький), пересоздаем: {audio_file}")
                try:
                    audio_file.unlink()
                except Exception as e:
                    logger.error(f"Не удалось удалить битый файл {audio_file}: {e}")
            else:
                logger.info(f"Аудио файл уже существует: {audio_file}")
                return audio_file
        
        # Конвертируем
        success = self.converter.convert_single_file(
            video_file,
            audio_file,
            bitrate=self.audio_bitrate,
            overwrite=False
        )
        
        return audio_file if success else None
    
    def transcribe_audio(self, audio_file: Path, source_video_path: Optional[Path] = None) -> Dict:
        """
        Транскрибирует аудио файл с помощью Whisper
        
        Args:
            audio_file: Путь к аудио файлу
            source_video_path: Путь к исходному видео файлу (для определения папки)
            
        Returns:
            Результат транскрибации в формате словаря
        """
        # Определяем папку для сохранения транскрипта
        if source_video_path and source_video_path.parent != self.video_folder:
            # Если видео из подпапки, сохраняем в подпапку с тем же именем
            folder_name = source_video_path.parent.name
            output_dir = self.transcripts_folder / folder_name
        else:
            # Иначе создаем папку по имени файла
            output_dir = self.transcripts_folder / audio_file.stem
        
        output_dir.mkdir(parents=True, exist_ok=True)
        
        text_file = output_dir / f"{audio_file.stem}.txt"
        
        # Проверяем, существует ли уже транскрипт
        if text_file.exists():
            logger.info(f"Транскрипт уже существует: {text_file}")
            with open(text_file, 'r', encoding='utf-8') as f:
                text = f.read()
                return {
                    "file": str(audio_file),
                    "text": text,
                    "status": "cached"
                }
        
        try:
            logger.info(f"Транскрибируем: {audio_file} с помощью {self.transcriber.model_name}")
            
            # Транскрибация с помощью переданного транскрибатора
            result = self.transcriber.transcribe(str(audio_file))
            
            # Сохраняем только текст (без JSON)
            with open(text_file, 'w', encoding='utf-8') as f:
                f.write(result["text"])
            
            logger.info(f"✅ Транскрипт сохранен: {text_file}")
            
            # Возвращаем упрощенный результат
            return {
                "file": str(audio_file),
                "model": self.transcriber.model_name,
                "language": result.get("language", "ru"),
                "text": result["text"],
                "status": "success"
            }
            
        except Exception as e:
            logger.error(f"❌ Ошибка транскрибации {audio_file}: {e}")
            return {"error": str(e), "file": str(audio_file)}
    
    def process_single_video(self, video_file: Path) -> Dict:
        """
        Обрабатывает одно видео: конвертация + транскрибация
        
        Args:
            video_file: Путь к видео файлу
            
        Returns:
            Результат обработки
        """
        logger.info(f"Обрабатываем: {video_file}")
        
        # Шаг 1: Конвертация в MP3
        audio_file = self.convert_video_to_audio(video_file)
        if not audio_file:
            return {
                "video_file": str(video_file),
                "status": "error",
                "error": "Ошибка конвертации в MP3"
            }
        
        # Шаг 2: Транскрибация (передаем исходный путь для определения папки)
        transcript_result = self.transcribe_audio(audio_file, source_video_path=video_file)
        
        return {
            "video_file": str(video_file),
            "audio_file": str(audio_file),
            "status": "success" if "error" not in transcript_result else "error",
            "transcript": transcript_result
        }
    
    def process_specific_videos(self, video_files: List[Union[str, Path]], max_workers: int = 1) -> Dict:
        """
        Обрабатывает указанные видео/аудио файлы или папки с медиа файлами
        
        Args:
            video_files: Список путей к медиа файлам или папкам для обработки
            max_workers: Количество потоков (осторожно с Whisper - он требует много памяти)
            
        Returns:
            Общий результат обработки
        """
        # Преобразуем в Path объекты и проверяем существование
        valid_files = []
        # Поддерживаемые форматы (видео + аудио)
        media_extensions = ['.mp4', '.mov', '.avi', '.mkv', '.m4v', '.webm', '.ogg', '.mp3', '.wav', '.flac', '.m4a']
        
        for video_file in video_files:
            video_path = Path(video_file)
            if not video_path.exists():
                logger.error(f"Путь не найден: {video_path}")
                continue
            
            if video_path.is_file():
                # Это файл - проверяем расширение
                if video_path.suffix.lower() in media_extensions:
                    valid_files.append(video_path)
                else:
                    logger.warning(f"Пропускаем файл с неподдерживаемым расширением: {video_path}")
            elif video_path.is_dir():
                # Это папка - ищем все медиа файлы внутри
                logger.info(f"Найдена папка, ищем медиа файлы в: {video_path}")
                found_in_dir = 0
                for ext in media_extensions:
                    for media_file in video_path.glob(f"*{ext}"):
                        if media_file.is_file():
                            valid_files.append(media_file)
                            found_in_dir += 1
                    for media_file in video_path.glob(f"*{ext.upper()}"):
                        if media_file.is_file():
                            valid_files.append(media_file)
                            found_in_dir += 1
                logger.info(f"Найдено {found_in_dir} медиа файлов в папке {video_path}")
            else:
                logger.error(f"Неизвестный тип пути: {video_path}")
        
        # Убираем дубликаты, сохраняя порядок
        seen = set()
        unique_files = []
        for file_path in valid_files:
            abs_path = file_path.resolve()
            if abs_path not in seen:
                seen.add(abs_path)
                unique_files.append(file_path)
        
        valid_files = unique_files
        
        if not valid_files:
            return {"status": "no_valid_files", "results": []}
        
        logger.info(f"Обрабатываем {len(valid_files)} указанных файлов")
        
        results = []
        
        # Обрабатываем файлы (лучше по одному для Whisper)
        if max_workers == 1:
            # Последовательная обработка
            for video_file in tqdm(valid_files, desc="Обработка указанных видео"):
                result = self.process_single_video(video_file)
                results.append(result)
        else:
            # Параллельная обработка (осторожно с памятью!)
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                future_to_video = {
                    executor.submit(self.process_single_video, video_file): video_file
                    for video_file in valid_files
                }
                
                for future in tqdm(as_completed(future_to_video), total=len(valid_files), desc="Обработка указанных видео"):
                    video_file = future_to_video[future]
                    try:
                        result = future.result()
                        results.append(result)
                    except Exception as e:
                        logger.error(f"Ошибка при обработке {video_file}: {e}")
                        results.append({
                            "video_file": str(video_file),
                            "status": "error",
                            "error": str(e)
                        })
        
        # Статистика
        successful = sum(1 for r in results if r["status"] == "success")
        total = len(results)
        
        summary = {
            "status": "completed",
            "total_files": total,
            "successful": successful,
            "failed": total - successful,
            "results": results
        }
        
        logger.info(f"Обработка завершена: {successful}/{total} файлов успешно")
        return summary

    def process_all_videos(self, max_workers: int = 2) -> Dict:
        """
        Обрабатывает все видео в папке
        
        Args:
            max_workers: Количество потоков (осторожно с Whisper - он требует много памяти)
            
        Returns:
            Общий результат обработки
        """
        video_files = self.find_video_files()
        
        if not video_files:
            return {"status": "no_files", "results": []}
        
        return self.process_specific_videos(video_files, max_workers)
    
    def get_all_transcripts_text(self) -> str:
        """Объединяет все транскрипты в один текст"""
        all_text = []
        
        # Ищем все .txt файлы рекурсивно, исключая сам файл all_transcripts.txt
        txt_files = [f for f in self.transcripts_folder.glob("**/*.txt") if f.is_file()]
        
        for txt_file in sorted(txt_files):
            if txt_file.name == "all_transcripts.txt":
                continue # Пропускаем сам файл, чтобы не добавить его в себя же
                
            with open(txt_file, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                if content:
                    # Используем имя родительской папки как заголовок
                    title = txt_file.parent.name
                    all_text.append(f"=== {title} ===\n{content}\n")
        
        combined_text = "\n".join(all_text)
        
        # Сохраняем объединенный файл
        combined_file = self.transcripts_folder / "all_transcripts.txt"
        with open(combined_file, 'w', encoding='utf-8') as f:
            f.write(combined_text)
        
        return combined_text


def main():
    """Главная функция"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Конвертация видео в MP3 и транскрибация')
    parser.add_argument('files', nargs='*', help='Список конкретных видео файлов для обработки')
    parser.add_argument('--video-folder', default='video', help='Папка с видео файлами')
    parser.add_argument('--audio-folder', default='audio', help='Папка для аудио файлов')
    parser.add_argument('--transcripts-folder', default='transcripts', help='Папка для транскриптов')
    parser.add_argument('--model', default='large-v3', help='Размер модели Whisper (large-v3, medium, etc.)')
    parser.add_argument('--bitrate', default='192k', help='Битрейт для MP3')
    parser.add_argument('--workers', type=int, default=1, help='Количество потоков (рекомендуется 1 для Whisper)')
    parser.add_argument('--language', default='ru', help='Язык для транскрибации')
    parser.add_argument('--combine', action='store_true', help='Объединить все транскрипты в один файл')
    parser.add_argument('--all', action='store_true', help='Обработать все видео в папке (игнорирует список файлов)')
    
    args = parser.parse_args()
    
    try:
        # Инициализируем транскрибатор
        transcriber = WhisperTranscriber(model_name=args.model)

        # Создаем пайплайн
        pipeline = AudioTranscriptionPipeline(
            transcriber=transcriber,
            video_folder=args.video_folder,
            audio_folder=args.audio_folder,
            transcripts_folder=args.transcripts_folder,
            audio_bitrate=args.bitrate
        )
        
        # Определяем что обрабатывать
        if args.all or not args.files:
            # Обрабатываем все видео в папке
            results = pipeline.process_all_videos(max_workers=args.workers)
        else:
            # Обрабатываем указанные файлы
            results = pipeline.process_specific_videos(args.files, max_workers=args.workers)
        
        # Выводим результаты
        print(f"\n🎯 Результаты обработки:")
        print(f"Всего файлов: {results['total_files']}")
        print(f"Успешно: {results['successful']}")
        print(f"Ошибок: {results['failed']}")
        
        if results['failed'] > 0:
            print("\n❌ Файлы с ошибками:")
            for result in results['results']:
                if result['status'] == 'error':
                    print(f"  {result['video_file']}: {result.get('error', 'Неизвестная ошибка')}")
        
        # Объединяем транскрипты если нужно
        if args.combine:
            combined_text = pipeline.get_all_transcripts_text()
            print(f"\n📄 Объединенный транскрипт сохранен в: {pipeline.transcripts_folder}/all_transcripts.txt")
        
        print(f"\n📁 Файлы сохранены в:")
        print(f"  Аудио: {pipeline.audio_folder}")
        print(f"  Транскрипты: {pipeline.transcripts_folder}")
        
    except KeyboardInterrupt:
        print("\n⏹️ Обработка прервана пользователем")
        sys.exit(1)
    except Exception as e:
        logger.error(f"❌ Критическая ошибка: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
