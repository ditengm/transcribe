#!/usr/bin/env python3
"""
MP4 to MP3 Converter
Конвертирует видео файлы MP4 в аудио файлы MP3 с помощью ffmpeg-python
"""

import ffmpeg
import os
import sys
import argparse
import logging
from pathlib import Path
from typing import Optional, List, Union
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm


# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('converter.log')
    ]
)
logger = logging.getLogger(__name__)


class MP4ToMP3Converter:
    """Класс для конвертации медиа файлов (видео/аудио) в MP3"""
    
    def __init__(self, default_bitrate: str = '192k', default_sample_rate: str = '44100'):
        """
        Инициализация конвертера
        
        Args:
            default_bitrate: Битрейт по умолчанию (192k, 320k, etc.)
            default_sample_rate: Частота дискретизации по умолчанию
        """
        self.default_bitrate = default_bitrate
        self.default_sample_rate = default_sample_rate
        
    def convert_single_file(
        self, 
        input_file: Union[str, Path], 
        output_file: Optional[Union[str, Path]] = None,
        bitrate: Optional[str] = None,
        sample_rate: Optional[str] = None,
        overwrite: bool = True
    ) -> bool:
        """
        Конвертирует медиа файл (видео/аудио) в MP3
        
        Args:
            input_file: Путь к входному MP4 файлу
            output_file: Путь к выходному MP3 файлу (опционально)
            bitrate: Битрейт аудио (по умолчанию self.default_bitrate)
            sample_rate: Частота дискретизации (по умолчанию self.default_sample_rate)
            overwrite: Перезаписывать существующие файлы
            
        Returns:
            True если конвертация успешна, False в случае ошибки
        """
        input_path = Path(input_file)
        
        # Проверяем существование входного файла
        if not input_path.exists():
            logger.error(f"Файл не найден: {input_path}")
            return False
            
        # Проверяем расширение (поддержка видео и аудио форматов)
        supported_formats = ['.mp4', '.mov', '.avi', '.mkv', '.m4v', '.webm', '.ogg', '.mp3', '.wav', '.flac', '.m4a']
        if input_path.suffix.lower() not in supported_formats:
            logger.error(f"Неподдерживаемый формат файла: {input_path}")
            return False
        
        # Определяем выходной файл
        if output_file is None:
            output_path = input_path.with_suffix('.mp3')
        else:
            output_path = Path(output_file)
            
        # Проверяем существование выходного файла
        if output_path.exists() and not overwrite:
            logger.warning(f"Файл уже существует (пропуск): {output_path}")
            return False
            
        # Настройки по умолчанию
        bitrate = bitrate or self.default_bitrate
        sample_rate = sample_rate or self.default_sample_rate
        
        try:
            logger.info(f"Начинаем конвертацию: {input_path} → {output_path}")
            
            # Конвертация с помощью ffmpeg-python
            stream = ffmpeg.input(str(input_path))
            stream = ffmpeg.output(
                stream,
                str(output_path),
                acodec='mp3',
                audio_bitrate=bitrate,
                ar=sample_rate,
                map='0:a:0'  # Берем только первый аудио трек (избегает ошибки с множеством дорожек)
            )
            
            if overwrite:
                stream = ffmpeg.overwrite_output(stream)
                
            ffmpeg.run(stream, quiet=True, capture_stdout=True)
            
            logger.info(f"✅ Конвертация завершена: {output_path}")
            return True
            
        except ffmpeg.Error as e:
            error_msg = e.stderr.decode() if e.stderr else str(e)
            logger.error(f"❌ Ошибка ffmpeg: {error_msg}")
            return False
        except Exception as e:
            logger.error(f"❌ Неожиданная ошибка: {e}")
            return False
    
    def convert_batch(
        self,
        input_files: List[Union[str, Path]],
        output_folder: Optional[Union[str, Path]] = None,
        bitrate: Optional[str] = None,
        sample_rate: Optional[str] = None,
        overwrite: bool = True,
        max_workers: int = 4
    ) -> dict:
        """
        Пакетная конвертация файлов
        
        Args:
            input_files: Список путей к MP4 файлам
            output_folder: Папка для выходных файлов (опционально)
            bitrate: Битрейт аудио
            sample_rate: Частота дискретизации
            overwrite: Перезаписывать существующие файлы
            max_workers: Максимальное количество потоков
            
        Returns:
            Словарь с результатами {файл: успех/неудача}
        """
        results = {}
        
        # Подготавливаем задачи
        tasks = []
        for input_file in input_files:
            input_path = Path(input_file)
            
            if output_folder:
                output_path = Path(output_folder) / f"{input_path.stem}.mp3"
            else:
                output_path = input_path.with_suffix('.mp3')
                
            tasks.append((input_path, output_path))
        
        # Выполняем конвертацию в потоках
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Создаем задачи
            future_to_file = {
                executor.submit(
                    self.convert_single_file,
                    input_path,
                    output_path,
                    bitrate,
                    sample_rate,
                    overwrite
                ): input_path
                for input_path, output_path in tasks
            }
            
            # Отслеживаем прогресс
            with tqdm(total=len(tasks), desc="Конвертация файлов") as pbar:
                for future in as_completed(future_to_file):
                    input_path = future_to_file[future]
                    try:
                        success = future.result()
                        results[str(input_path)] = success
                    except Exception as e:
                        logger.error(f"Ошибка при обработке {input_path}: {e}")
                        results[str(input_path)] = False
                    
                    pbar.update(1)
        
        return results
    
    def convert_folder(
        self,
        folder_path: Union[str, Path],
        output_folder: Optional[Union[str, Path]] = None,
        recursive: bool = False,
        **kwargs
    ) -> dict:
        """
        Конвертирует все MP4 файлы в папке
        
        Args:
            folder_path: Путь к папке с MP4 файлами
            output_folder: Папка для выходных файлов
            recursive: Искать файлы рекурсивно
            **kwargs: Дополнительные параметры для convert_batch
            
        Returns:
            Словарь с результатами конвертации
        """
        folder = Path(folder_path)
        
        if not folder.exists() or not folder.is_dir():
            logger.error(f"Папка не найдена: {folder}")
            return {}
        
        # Ищем MP4 файлы
        pattern = '**/*.mp4' if recursive else '*.mp4'
        mp4_files = list(folder.glob(pattern))
        
        if not mp4_files:
            logger.warning(f"MP4 файлы не найдены в: {folder}")
            return {}
        
        logger.info(f"Найдено {len(mp4_files)} MP4 файлов")
        
        return self.convert_batch(mp4_files, output_folder, **kwargs)
    
    def get_audio_info(self, input_file: Union[str, Path]) -> dict:
        """
        Получает информацию об аудио треке в файле
        
        Args:
            input_file: Путь к медиа файлу
            
        Returns:
            Словарь с информацией об аудио
        """
        try:
            probe = ffmpeg.probe(str(input_file))
            audio_streams = [s for s in probe['streams'] if s['codec_type'] == 'audio']
            
            if not audio_streams:
                return {"error": "Аудио трек не найден"}
            
            audio_info = audio_streams[0]  # Берем первый аудио трек
            
            return {
                "codec": audio_info.get('codec_name'),
                "bitrate": audio_info.get('bit_rate'),
                "sample_rate": audio_info.get('sample_rate'),
                "channels": audio_info.get('channels'),
                "duration": float(audio_info.get('duration', 0))
            }
            
        except Exception as e:
            return {"error": str(e)}


def main():
    """Главная функция для CLI интерфейса"""
    parser = argparse.ArgumentParser(description='Конвертер MP4 в MP3')
    
    # Основные аргументы
    parser.add_argument('input', help='Путь к MP4 файлу или папке')
    parser.add_argument('-o', '--output', help='Путь к выходному файлу/папке')
    parser.add_argument('-b', '--bitrate', default='192k', help='Битрейт аудио (по умолчанию: 192k)')
    parser.add_argument('-r', '--sample-rate', default='44100', help='Частота дискретизации (по умолчанию: 44100)')
    
    # Опции
    parser.add_argument('--recursive', action='store_true', help='Рекурсивный поиск в папках')
    parser.add_argument('--overwrite', action='store_true', help='Перезаписывать существующие файлы')
    parser.add_argument('--workers', type=int, default=4, help='Количество потоков (по умолчанию: 4)')
    parser.add_argument('--info', action='store_true', help='Показать информацию об аудио')
    
    # Уровень логирования
    parser.add_argument('--verbose', '-v', action='store_true', help='Подробный вывод')
    parser.add_argument('--quiet', '-q', action='store_true', help='Тихий режим')
    
    args = parser.parse_args()
    
    # Настройка логирования
    if args.quiet:
        logging.getLogger().setLevel(logging.ERROR)
    elif args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Создаем конвертер
    converter = MP4ToMP3Converter(
        default_bitrate=args.bitrate,
        default_sample_rate=args.sample_rate
    )
    
    input_path = Path(args.input)
    
    # Показать информацию о файле
    if args.info:
        if input_path.is_file():
            info = converter.get_audio_info(input_path)
            print("Информация об аудио:")
            for key, value in info.items():
                print(f"  {key}: {value}")
        else:
            print("Опция --info работает только с файлами")
        return
    
    # Конвертация
    if input_path.is_file():
        # Один файл
        success = converter.convert_single_file(
            input_path,
            args.output,
            args.bitrate,
            args.sample_rate,
            args.overwrite
        )
        sys.exit(0 if success else 1)
        
    elif input_path.is_dir():
        # Папка
        results = converter.convert_folder(
            input_path,
            args.output,
            args.recursive,
            bitrate=args.bitrate,
            sample_rate=args.sample_rate,
            overwrite=args.overwrite,
            max_workers=args.workers
        )
        
        # Выводим статистику
        successful = sum(1 for r in results.values() if r)
        total = len(results)
        
        print(f"\nРезультаты конвертации:")
        print(f"Успешно: {successful}/{total}")
        
        if successful < total:
            print("Неудачные файлы:")
            for file_path, success in results.items():
                if not success:
                    print(f"  ❌ {file_path}")
        
        sys.exit(0 if successful == total else 1)
        
    else:
        logger.error(f"Указанный путь не найден: {input_path}")
        sys.exit(1)


if __name__ == "__main__":
    main()
