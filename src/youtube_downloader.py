#!/usr/bin/env python3
"""
YouTube Downloader
Скачивает аудио с YouTube через yt-dlp
"""

import os
import logging
from pathlib import Path
from typing import List, Optional
import yt_dlp
from tqdm import tqdm


# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('youtube_downloader.log')
    ]
)
logger = logging.getLogger(__name__)


class YouTubeDownloader:
    """Класс для скачивания видео с YouTube"""
    
    def __init__(self, output_folder: str = "video", download_audio_only: bool = False):
        """
        Инициализация загрузчика
        
        Args:
            output_folder: Папка для сохранения файлов
            download_audio_only: Если True, скачивает только аудио в MP3. 
                                 Если False, скачивает видео в MP4 (рекомендуется для пайплайна)
        """
        self.output_folder = Path(output_folder)
        self.output_folder.mkdir(exist_ok=True)
        self.download_audio_only = download_audio_only
        
        # Настройки yt-dlp
        if download_audio_only:
            # Скачиваем только аудио в MP3
            self.ydl_opts = {
                'format': 'bestaudio/best',
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }],
                'outtmpl': str(self.output_folder / '%(title)s [%(id)s].%(ext)s'),  # Добавляем ID видео
                'quiet': True,
                'no_warnings': True,
                'ignoreerrors': False,
                'noplaylist': True,
            }
        else:
            # Скачиваем видео в MP4 (для совместимости с существующим пайплайном)
            self.ydl_opts = {
                'format': 'best[ext=mp4]/best',  # Предпочитаем MP4
                'outtmpl': str(self.output_folder / '%(title)s [%(id)s].%(ext)s'),  # Добавляем ID видео
                'quiet': True,
                'no_warnings': True,
                'ignoreerrors': False,
                'noplaylist': True,
            }
    
    def download(self, url: str) -> Optional[Path]:
        """
        Скачивает видео/аудио с YouTube
        
        Args:
            url: URL YouTube видео
            
        Returns:
            Path к скачанному файлу или None при ошибке
        """
        try:
            logger.info(f"Скачиваем: {url}")
            
            with yt_dlp.YoutubeDL(self.ydl_opts) as ydl:
                # Получаем информацию о видео
                info = ydl.extract_info(url, download=False)
                title = info.get('title', 'unknown')
                video_id = info.get('id', 'unknown')
                
                # Скачиваем
                ydl.download([url])
                
                # Определяем расширение в зависимости от режима
                extension = '.mp3' if self.download_audio_only else '.mp4'
                
                # Формируем путь к скачанному файлу (с ID видео для уникальности)
                downloaded_file = self.output_folder / f"{title} [{video_id}]{extension}"
                
                if downloaded_file.exists():
                    logger.info(f"✅ Скачано: {downloaded_file}")
                    return downloaded_file
                else:
                    # Иногда yt-dlp может изменить название или расширение
                    # Ищем последний созданный файл с нужным расширением
                    pattern = f"*{extension}"
                    files = sorted(self.output_folder.glob(pattern), key=lambda x: x.stat().st_mtime, reverse=True)
                    if files:
                        logger.info(f"✅ Скачано: {files[0]}")
                        return files[0]
                    else:
                        logger.error(f"❌ Файл не найден после скачивания: {url}")
                        return None
                        
        except yt_dlp.utils.DownloadError as e:
            logger.error(f"❌ Ошибка скачивания {url}: {e}")
            return None
        except Exception as e:
            logger.error(f"❌ Неожиданная ошибка при скачивании {url}: {e}")
            return None
    
    def download_multiple(self, urls: List[str], show_progress: bool = True) -> List[Path]:
        """
        Скачивает видео/аудио из нескольких YouTube видео
        
        Args:
            urls: Список YouTube URLs
            show_progress: Показывать ли прогресс-бар
            
        Returns:
            Список путей к успешно скачанным файлам
        """
        downloaded_files = []
        
        if not urls:
            logger.warning("Список URLs пустой")
            return downloaded_files
        
        logger.info(f"Начинаем скачивание {len(urls)} видео")
        
        # Скачиваем с прогресс-баром
        iterator = tqdm(urls, desc="Скачивание YouTube видео") if show_progress else urls
        
        for url in iterator:
            file = self.download(url)
            if file:
                downloaded_files.append(file)
        
        successful = len(downloaded_files)
        failed = len(urls) - successful
        
        logger.info(f"Завершено: {successful} успешно, {failed} ошибок")
        
        return downloaded_files
    
    def is_valid_youtube_url(self, url: str) -> bool:
        """
        Проверяет, является ли строка валидным YouTube URL
        
        Args:
            url: Проверяемый URL
            
        Returns:
            True если валидный YouTube URL
        """
        youtube_domains = ['youtube.com', 'youtu.be', 'm.youtube.com']
        return any(domain in url for domain in youtube_domains)


def main():
    """Пример использования"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Скачивание аудио с YouTube')
    parser.add_argument('urls', nargs='+', help='YouTube URLs для скачивания')
    parser.add_argument('--output', default='audio', help='Папка для сохранения')
    
    args = parser.parse_args()
    
    # Фильтруем валидные YouTube URLs
    downloader = YouTubeDownloader(output_folder=args.output)
    valid_urls = [url for url in args.urls if downloader.is_valid_youtube_url(url)]
    
    if not valid_urls:
        print("❌ Не найдено валидных YouTube URLs")
        return
    
    # Скачиваем
    downloaded = downloader.download_multiple(valid_urls)
    
    print(f"\n📁 Скачано файлов: {len(downloaded)}")
    for file in downloaded:
        print(f"  - {file}")


if __name__ == "__main__":
    main()
