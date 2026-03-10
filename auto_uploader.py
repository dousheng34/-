"""
📤 AUTO UPLOADER MODULE
Загружает готовое видео на YouTube через API v3
Поддерживает: расписание, плейлисты, превью, теги, монетизация
"""

import os
import time
import pickle
import logging
import http.client
import httplib2
from pathlib import Path
from typing import Optional, List, Dict
from datetime import datetime

import googleapiclient.discovery
import googleapiclient.errors
from googleapiclient.http import MediaFileUpload
from google.auth.transport.requests import Request
import google_auth_oauthlib.flow

logger = logging.getLogger("AutoUploader")

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]

RETRIABLE_STATUS_CODES = [500, 502, 503, 504]
RETRIABLE_EXCEPTIONS = (
    httplib2.HttpLib2Error, IOError,
    http.client.NotConnected, http.client.IncompleteRead,
    http.client.ImproperConnectionState, http.client.CannotSendRequest,
    http.client.CannotSendHeader, http.client.ResponseNotReady,
    http.client.BadStatusLine,
)
MAX_RETRIES = 10
CHUNK_SIZE = 50 * 1024 * 1024  # 50 MB


class AutoUploader:
    """YouTube Auto Uploader"""

    def __init__(
        self,
        client_secrets: str = "client_secret.json",
        token_file: str = "token.pickle",
    ):
        self.client_secrets = client_secrets
        self.token_file = token_file
        self.service = None
        self._authenticate()

    def _authenticate(self):
        """OAuth2 авторизация"""
        creds = None
        if Path(self.token_file).exists():
            with open(self.token_file, "rb") as f:
                creds = pickle.load(f)

        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                logger.info("Токен обновлён")
            except Exception as e:
                logger.warning(f"Не удалось обновить токен: {e}")
                creds = None

        if not creds or not creds.valid:
            if not Path(self.client_secrets).exists():
                raise FileNotFoundError(
                    f"Файл {self.client_secrets} не найден!\n"
                    "Скачай OAuth 2.0 credentials из Google Console."
                )
            flow = google_auth_oauthlib.flow.InstalledAppFlow.from_client_secrets_file(
                self.client_secrets, SCOPES
            )
            creds = flow.run_local_server(port=0, prompt="consent")
            with open(self.token_file, "wb") as f:
                pickle.dump(creds, f)
            logger.info("Авторизация успешна, токен сохранён")

        self.service = googleapiclient.discovery.build(
            "youtube", "v3",
            credentials=creds,
            cache_discovery=False
        )
        logger.info("✅ YouTube API подключён")

    def upload(
        self,
        video_path: str,
        title: str,
        description: str = "",
        tags: Optional[List[str]] = None,
        category_id: str = "22",
        privacy: str = "private",
        publish_at: Optional[str] = None,
        thumbnail_path: Optional[str] = None,
        playlist_id: Optional[str] = None,
        made_for_kids: bool = False,
        language: str = "ru",
        notify_subscribers: bool = True,
        on_progress=None,
    ) -> Optional[str]:
        """
        Загружает видео на YouTube.
        Возвращает video_id при успехе.
        on_progress(bytes_uploaded, total_bytes) — колбэк прогресса.
        """
        if not Path(video_path).exists():
            logger.error(f"Файл не найден: {video_path}")
            return None

        file_size = Path(video_path).stat().st_size

        # Формируем тело запроса
        body = {
            "snippet": {
                "title":                title[:100],
                "description":          description[:5000],
                "tags":                 (tags or [])[:500],
                "categoryId":           str(category_id),
                "defaultLanguage":      language,
                "defaultAudioLanguage": language,
            },
            "status": {
                "privacyStatus":             privacy if not publish_at else "private",
                "selfDeclaredMadeForKids":   made_for_kids,
                "embeddable":                True,
                "publicStatsViewable":       True,
                "madeForKids":               made_for_kids,
            },
            "notifySubscribers": notify_subscribers,
        }

        # Планирование публикации
        if publish_at:
            try:
                dt = datetime.fromisoformat(publish_at.replace("Z", "+00:00"))
                body["status"]["publishAt"] = dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")
                body["status"]["privacyStatus"] = "private"
                logger.info(f"Запланировано на: {body['status']['publishAt']}")
            except ValueError as e:
                logger.warning(f"Неверный формат даты publish_at: {e}")

        media = MediaFileUpload(
            video_path,
            mimetype="video/*",
            resumable=True,
            chunksize=CHUNK_SIZE,
        )

        insert_req = self.service.videos().insert(
            part=",".join(body.keys()),
            body=body,
            media_body=media,
        )

        # ── Загрузка с retry ──
        video_id = None
        retry = 0

        logger.info(f"⬆️  Загрузка: {title} ({file_size/1024/1024:.1f} MB)")

        while video_id is None:
            try:
                status, response = insert_req.next_chunk()
                if status:
                    done = int(status.resumable_progress)
                    pct = done / file_size * 100
                    if on_progress:
                        on_progress(done, file_size)
                    logger.debug(f"  {pct:.1f}% ({done/1024/1024:.1f} MB / {file_size/1024/1024:.1f} MB)")
                if response:
                    video_id = response.get("id")

            except googleapiclient.errors.HttpError as e:
                if e.resp.status in RETRIABLE_STATUS_CODES:
                    retry += 1
                    if retry > MAX_RETRIES:
                        logger.error("Превышен лимит повторов")
                        return None
                    wait = min(2 ** retry, 64)
                    logger.warning(f"HTTP {e.resp.status} — retry {retry}/{MAX_RETRIES} через {wait}с")
                    time.sleep(wait)
                else:
                    logger.error(f"YouTube API: {e.resp.status} {e.content[:200]}")
                    return None
            except RETRIABLE_EXCEPTIONS as e:
                retry += 1
                if retry > MAX_RETRIES:
                    return None
                wait = min(2 ** retry, 64)
                logger.warning(f"Сеть: {e} — retry {retry}/{MAX_RETRIES} через {wait}с")
                time.sleep(wait)
            except Exception as e:
                logger.error(f"Неожиданная ошибка: {e}")
                return None

        if not video_id:
            return None

        logger.info(f"✅ Видео загружено: https://youtu.be/{video_id}")

        # ── Превью ──
        if thumbnail_path and Path(thumbnail_path).exists():
            self._set_thumbnail(video_id, thumbnail_path)

        # ── Плейлист ──
        if playlist_id:
            self._add_to_playlist(video_id, playlist_id)

        return video_id

    def _set_thumbnail(self, video_id: str, thumbnail_path: str):
        """Устанавливает превью для видео"""
        try:
            self.service.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(thumbnail_path, mimetype="image/jpeg")
            ).execute()
            logger.info(f"🖼️  Превью установлено: {video_id}")
        except googleapiclient.errors.HttpError as e:
            if e.resp.status == 403:
                logger.warning("Превью: аккаунт не верифицирован (нужен верифицированный номер телефона)")
            else:
                logger.error(f"Превью ошибка: {e}")
        except Exception as e:
            logger.error(f"Превью: {e}")

    def _add_to_playlist(self, video_id: str, playlist_id: str):
        """Добавляет видео в плейлист"""
        try:
            self.service.playlistItems().insert(
                part="snippet",
                body={
                    "snippet": {
                        "playlistId": playlist_id,
                        "resourceId": {
                            "kind": "youtube#video",
                            "videoId": video_id,
                        }
                    }
                }
            ).execute()
            logger.info(f"📋 Добавлено в плейлист {playlist_id}")
        except Exception as e:
            logger.warning(f"Плейлист: {e}")

    def get_channel_info(self) -> Dict:
        """Получает инфо о канале"""
        try:
            resp = self.service.channels().list(
                part="snippet,statistics",
                mine=True
            ).execute()
            if resp.get("items"):
                ch = resp["items"][0]
                stats = ch.get("statistics", {})
                return {
                    "id":          ch["id"],
                    "name":        ch["snippet"]["title"],
                    "subscribers": int(stats.get("subscriberCount", 0)),
                    "views":       int(stats.get("viewCount", 0)),
                    "videos":      int(stats.get("videoCount", 0)),
                }
        except Exception as e:
            logger.error(f"get_channel_info: {e}")
        return {}

    def get_video_stats(self, video_id: str) -> Dict:
        """Получает статистику конкретного видео"""
        try:
            resp = self.service.videos().list(
                part="statistics,snippet",
                id=video_id
            ).execute()
            if resp.get("items"):
                item = resp["items"][0]
                stats = item.get("statistics", {})
                return {
                    "video_id":  video_id,
                    "title":     item["snippet"]["title"],
                    "views":     int(stats.get("viewCount", 0)),
                    "likes":     int(stats.get("likeCount", 0)),
                    "comments":  int(stats.get("commentCount", 0)),
                    "url":       f"https://youtu.be/{video_id}",
                }
        except Exception as e:
            logger.error(f"get_video_stats: {e}")
        return {}

    def bulk_get_stats(self, video_ids: List[str]) -> List[Dict]:
        """Статистика нескольких видео за один запрос"""
        if not video_ids:
            return []
        try:
            ids_str = ",".join(video_ids[:50])
            resp = self.service.videos().list(
                part="statistics,snippet",
                id=ids_str
            ).execute()
            results = []
            for item in resp.get("items", []):
                stats = item.get("statistics", {})
                results.append({
                    "video_id": item["id"],
                    "title":    item["snippet"]["title"],
                    "views":    int(stats.get("viewCount", 0)),
                    "likes":    int(stats.get("likeCount", 0)),
                    "comments": int(stats.get("commentCount", 0)),
                    "url":      f"https://youtu.be/{item['id']}",
                })
            return results
        except Exception as e:
            logger.error(f"bulk_get_stats: {e}")
            return []

    def create_playlist(self, title: str, description: str = "", privacy: str = "public") -> Optional[str]:
        """Создаёт новый плейлист"""
        try:
            resp = self.service.playlists().insert(
                part="snippet,status",
                body={
                    "snippet": {"title": title, "description": description},
                    "status": {"privacyStatus": privacy},
                }
            ).execute()
            pid = resp.get("id")
            logger.info(f"📋 Плейлист создан: {title} ({pid})")
            return pid
        except Exception as e:
            logger.error(f"create_playlist: {e}")
            return None
