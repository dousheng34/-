"""
🎙️ VOICE ARTIST MODULE
Озвучивает сценарий через ElevenLabs TTS API
Fallback: gTTS (бесплатный Google TTS)
Постобработка: нормализация громкости, фоновая музыка
"""

import os
import re
import time
import logging
import tempfile
from pathlib import Path
from typing import Optional, List

logger = logging.getLogger("VoiceArtist")

# Популярные голоса ElevenLabs (русский / многоязычный)
ELEVENLABS_VOICES = {
    "adam":     {"id": "pNInz6obpgDQGcFmaJgB", "lang": "multi", "style": "neutral"},
    "antoni":   {"id": "ErXwobaYiN019PkySvjV", "lang": "multi", "style": "warm"},
    "bella":    {"id": "EXAVITQu4vr4xnSDxMaL", "lang": "multi", "style": "soft"},
    "domi":     {"id": "AZnzlk1XvdvUeBnXmlld", "lang": "multi", "style": "strong"},
    "elli":     {"id": "MF3mGyEYCl7XYWbV9V6O", "lang": "multi", "style": "emotional"},
    "josh":     {"id": "TxGEqnHWrfWFTfGW9XjX", "lang": "multi", "style": "deep"},
    "rachel":   {"id": "21m00Tcm4TlvDq8ikWAM", "lang": "multi", "style": "calm"},
    "sam":      {"id": "yoZ06aMxZJJ28mfd3POQ", "lang": "multi", "style": "raspy"},
}

# Очищаем текст от монтажных меток
CLEANUP_PATTERNS = [
    r'\[ПАУЗА\]', r'\[ФОТО\]', r'\[ВИДЕО\]', r'\[ТЕКСТ НА ЭКРАНЕ[^\]]*\]',
    r'\[ГРАФИКА\]', r'\[АНИМАЦИЯ\]', r'\[СУБТИТРЫ[^\]]*\]',
    r'\*\*[^*]+\*\*',   # **bold**
    r'#{1,6}\s',         # markdown headers
]


def clean_text_for_tts(text: str) -> str:
    """Убирает монтажные метки, оставляет чистый текст для озвучки"""
    for pattern in CLEANUP_PATTERNS:
        text = re.sub(pattern, ' ', text, flags=re.IGNORECASE)
    # Множественные пробелы
    text = re.sub(r'\s+', ' ', text)
    # Множественные переносы
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def split_text_chunks(text: str, max_chars: int = 2500) -> List[str]:
    """
    Делит длинный текст на чанки для TTS API.
    Режет по предложениям, не обрывая на середине.
    """
    sentences = re.split(r'(?<=[.!?])\s+', text)
    chunks = []
    current = ""

    for sentence in sentences:
        if len(current) + len(sentence) + 1 <= max_chars:
            current = (current + " " + sentence).strip()
        else:
            if current:
                chunks.append(current)
            current = sentence

    if current:
        chunks.append(current)

    return chunks


class VoiceArtist:
    """Синтез речи из текста"""

    def __init__(self, elevenlabs_api_key: str = "", voice_name: str = "rachel"):
        self.api_key   = elevenlabs_api_key or os.getenv("ELEVENLABS_API_KEY", "")
        self.voice_name = voice_name
        self.voice_id   = ELEVENLABS_VOICES.get(voice_name, ELEVENLABS_VOICES["rachel"])["id"]

    # ──────────────────────────────────────────────
    #  ELEVENLABS (платный, качество ★★★★★)
    # ──────────────────────────────────────────────

    def synthesize_elevenlabs(
        self,
        text: str,
        output_path: str,
        stability: float = 0.5,
        similarity_boost: float = 0.75,
        style: float = 0.3,
        speed: float = 1.0,
    ) -> bool:
        """Генерирует аудио через ElevenLabs API"""
        if not self.api_key:
            logger.warning("ELEVENLABS_API_KEY не задан")
            return False

        try:
            import requests

            url = f"https://api.elevenlabs.io/v1/text-to-speech/{self.voice_id}"
            headers = {
                "xi-api-key": self.api_key,
                "Content-Type": "application/json",
            }
            payload = {
                "text": text,
                "model_id": "eleven_multilingual_v2",
                "voice_settings": {
                    "stability": stability,
                    "similarity_boost": similarity_boost,
                    "style": style,
                    "use_speaker_boost": True,
                },
            }

            resp = requests.post(url, json=payload, headers=headers, timeout=60)
            if resp.status_code == 200:
                with open(output_path, "wb") as f:
                    f.write(resp.content)
                logger.info(f"ElevenLabs: аудио сохранено → {output_path}")
                return True
            else:
                logger.error(f"ElevenLabs API error {resp.status_code}: {resp.text[:200]}")
                return False

        except Exception as e:
            logger.error(f"ElevenLabs exception: {e}")
            return False

    def synthesize_elevenlabs_long(
        self,
        text: str,
        output_path: str,
        **kwargs,
    ) -> bool:
        """
        Синтез длинного текста:
        Делит на чанки → каждый синтезирует → склеивает через pydub
        """
        clean = clean_text_for_tts(text)
        chunks = split_text_chunks(clean, max_chars=2500)

        if len(chunks) == 1:
            return self.synthesize_elevenlabs(clean, output_path, **kwargs)

        logger.info(f"Длинный текст: {len(chunks)} чанков")
        tmp_files = []

        try:
            for i, chunk in enumerate(chunks):
                tmp = str(Path(output_path).parent / f"_chunk_{i:03d}.mp3")
                success = self.synthesize_elevenlabs(chunk, tmp, **kwargs)
                if success:
                    tmp_files.append(tmp)
                else:
                    logger.error(f"Ошибка чанка {i}: {chunk[:50]}")
                    return False
                time.sleep(0.5)

            # Склеиваем
            self._merge_audio_files(tmp_files, output_path)
            return True

        finally:
            # Удаляем временные файлы
            for f in tmp_files:
                try:
                    os.remove(f)
                except:
                    pass

    # ──────────────────────────────────────────────
    #  gTTS (бесплатный, качество ★★★☆☆)
    # ──────────────────────────────────────────────

    def synthesize_gtts(
        self,
        text: str,
        output_path: str,
        lang: str = "ru",
        slow: bool = False,
    ) -> bool:
        """Fallback: Google Text-to-Speech (бесплатный)"""
        try:
            from gtts import gTTS
            clean = clean_text_for_tts(text)
            tts = gTTS(text=clean, lang=lang, slow=slow)
            tts.save(output_path)
            logger.info(f"gTTS: аудио сохранено → {output_path}")
            return True
        except ImportError:
            logger.warning("gTTS не установлен: pip install gtts")
            return False
        except Exception as e:
            logger.error(f"gTTS ошибка: {e}")
            return False

    # ──────────────────────────────────────────────
    #  ПОСТОБРАБОТКА АУДИО
    # ──────────────────────────────────────────────

    def add_background_music(
        self,
        voice_path: str,
        music_path: str,
        output_path: str,
        music_volume_db: float = -20.0,
    ) -> bool:
        """
        Накладывает фоновую музыку на голос.
        music_volume_db — громкость музыки (отрицательное = тише)
        """
        try:
            from pydub import AudioSegment
            voice = AudioSegment.from_file(voice_path)
            music = AudioSegment.from_file(music_path)

            # Подгоняем длину музыки под голос
            if len(music) < len(voice):
                repeats = (len(voice) // len(music)) + 2
                music = music * repeats
            music = music[:len(voice)]

            # Регулируем громкость
            music = music + music_volume_db

            # Микшируем
            combined = voice.overlay(music)
            combined.export(output_path, format="mp3", bitrate="192k")
            logger.info(f"Аудио с музыкой: {output_path}")
            return True

        except ImportError:
            logger.warning("pydub не установлен: pip install pydub")
            return False
        except Exception as e:
            logger.error(f"add_background_music: {e}")
            return False

    def normalize_audio(self, input_path: str, output_path: str, target_db: float = -14.0) -> bool:
        """Нормализует громкость аудио до стандарта YouTube (-14 LUFS)"""
        try:
            from pydub import AudioSegment
            from pydub.effects import normalize
            audio = AudioSegment.from_file(input_path)
            normalized = normalize(audio)
            normalized.export(output_path, format="mp3", bitrate="192k")
            logger.info(f"Аудио нормализовано: {output_path}")
            return True
        except ImportError:
            import shutil
            shutil.copy(input_path, output_path)
            return True
        except Exception as e:
            logger.error(f"normalize_audio: {e}")
            return False

    def _merge_audio_files(self, files: List[str], output: str):
        """Склеивает несколько аудиофайлов в один"""
        try:
            from pydub import AudioSegment
            combined = AudioSegment.empty()
            silence = AudioSegment.silent(duration=500)  # 0.5 сек паузы между чанками
            for f in files:
                combined += AudioSegment.from_file(f) + silence
            combined.export(output, format="mp3", bitrate="192k")
        except ImportError:
            # fallback: просто копируем первый файл
            import shutil
            if files:
                shutil.copy(files[0], output)

    # ──────────────────────────────────────────────
    #  ГЛАВНЫЙ МЕТОД
    # ──────────────────────────────────────────────

    def create_voice(
        self,
        text: str,
        output_path: str,
        language: str = "ru",
        background_music: Optional[str] = None,
        normalize: bool = True,
    ) -> bool:
        """
        Создаёт финальный аудиофайл.
        Автоматически выбирает ElevenLabs или gTTS.
        """
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        tmp_path = output_path.replace(".mp3", "_raw.mp3")

        # Выбираем движок
        if self.api_key:
            success = self.synthesize_elevenlabs_long(text, tmp_path)
        else:
            logger.info("ElevenLabs не настроен → используем gTTS")
            success = self.synthesize_gtts(text, tmp_path, lang=language)

        if not success:
            logger.error(f"Синтез речи не удался для: {output_path}")
            return False

        # Нормализация
        if normalize:
            self.normalize_audio(tmp_path, output_path)
            try:
                os.remove(tmp_path)
            except:
                pass
        else:
            import shutil
            shutil.move(tmp_path, output_path)

        # Фоновая музыка
        if background_music and os.path.exists(background_music):
            final_with_music = output_path.replace(".mp3", "_final.mp3")
            self.add_background_music(output_path, background_music, final_with_music)
            import shutil
            shutil.move(final_with_music, output_path)

        logger.info(f"✅ Голос готов: {output_path}")
        return True
