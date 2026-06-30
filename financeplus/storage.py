from __future__ import annotations

import io
import json
import mimetypes
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import requests

from .utils import merge_state, safe_filename


STATE_FILE = "financeplus_data.json"


class StorageError(RuntimeError):
    pass


class BaseStorage(ABC):
    provider_name = "base"

    @abstractmethod
    def read_text(self, path: str) -> str | None:
        raise NotImplementedError

    @abstractmethod
    def write_text(self, path: str, text: str, content_type: str = "text/plain") -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def write_bytes(self, path: str, data: bytes, content_type: str | None = None) -> dict[str, Any]:
        raise NotImplementedError

    def load_state(self) -> dict[str, list[dict[str, Any]]]:
        raw = self.read_text(STATE_FILE)
        if not raw:
            return merge_state(None)
        try:
            return merge_state(json.loads(raw))
        except Exception as exc:
            raise StorageError(f"Archivio dati non leggibile: {exc}") from exc

    def save_state(self, state: dict[str, Any]) -> dict[str, Any]:
        return self.write_text(STATE_FILE, json.dumps(state, ensure_ascii=False, indent=2), "application/json")


class LocalStorage(BaseStorage):
    provider_name = "local"

    def __init__(self, base_dir: str | Path = ".financeplus_data") -> None:
        self.base = Path(base_dir)
        self.base.mkdir(parents=True, exist_ok=True)

    def _path(self, path: str) -> Path:
        clean = Path(path)
        if clean.is_absolute() or ".." in clean.parts:
            raise StorageError("Percorso non consentito.")
        final = self.base / clean
        final.parent.mkdir(parents=True, exist_ok=True)
        return final

    def read_text(self, path: str) -> str | None:
        p = self._path(path)
        if not p.exists():
            return None
        return p.read_text(encoding="utf-8")

    def write_text(self, path: str, text: str, content_type: str = "text/plain") -> dict[str, Any]:
        p = self._path(path)
        p.write_text(text, encoding="utf-8")
        return {"provider": self.provider_name, "path": str(p), "url": str(p)}

    def write_bytes(self, path: str, data: bytes, content_type: str | None = None) -> dict[str, Any]:
        p = self._path(path)
        p.write_bytes(data)
        return {"provider": self.provider_name, "path": str(p), "url": str(p)}


class GoogleDriveStorage(BaseStorage):
    provider_name = "google_drive"

    def __init__(self, service_account_json: str | dict[str, Any], root_folder_id: str) -> None:
        if not root_folder_id:
            raise StorageError("Manca google_drive.root_folder_id nei secrets.")
        try:
            from google.oauth2 import service_account
            from googleapiclient.discovery import build
        except Exception as exc:
            raise StorageError("Dipendenze Google Drive mancanti. Verificare requirements.txt.") from exc

        info = service_account_json
        if isinstance(service_account_json, str):
            info = json.loads(service_account_json)

        scopes = ["https://www.googleapis.com/auth/drive"]
        credentials = service_account.Credentials.from_service_account_info(info, scopes=scopes)
        self.service = build("drive", "v3", credentials=credentials, cache_discovery=False)
        self.root_folder_id = root_folder_id

    def _find_child(self, parent_id: str, name: str, folder: bool | None = None) -> dict[str, Any] | None:
        safe_name = name.replace("'", "\\'")
        q = f"'{parent_id}' in parents and name = '{safe_name}' and trashed = false"
        if folder is True:
            q += " and mimeType = 'application/vnd.google-apps.folder'"
        if folder is False:
            q += " and mimeType != 'application/vnd.google-apps.folder'"
        res = self.service.files().list(
            q=q,
            spaces="drive",
            fields="files(id,name,mimeType,webViewLink,webContentLink)",
            pageSize=10,
        ).execute()
        files = res.get("files", [])
        return files[0] if files else None

    def _ensure_folder_path(self, parts: list[str]) -> str:
        parent = self.root_folder_id
        for part in parts:
            part = safe_filename(part)
            found = self._find_child(parent, part, folder=True)
            if found:
                parent = found["id"]
                continue
            meta = {"name": part, "mimeType": "application/vnd.google-apps.folder", "parents": [parent]}
            created = self.service.files().create(body=meta, fields="id").execute()
            parent = created["id"]
        return parent

    def _split_path(self, path: str) -> tuple[list[str], str]:
        p = Path(path)
        if p.is_absolute() or ".." in p.parts:
            raise StorageError("Percorso non consentito.")
        parts = list(p.parts)
        return parts[:-1], parts[-1]

    def read_text(self, path: str) -> str | None:
        try:
            from googleapiclient.http import MediaIoBaseDownload
        except Exception as exc:
            raise StorageError("Dipendenze Google Drive mancanti.") from exc
        folders, name = self._split_path(path)
        parent = self._ensure_folder_path(folders) if folders else self.root_folder_id
        found = self._find_child(parent, name, folder=False)
        if not found:
            return None
        request = self.service.files().get_media(fileId=found["id"])
        fh = io.BytesIO()
        downloader = MediaIoBaseDownload(fh, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()
        return fh.getvalue().decode("utf-8")

    def write_text(self, path: str, text: str, content_type: str = "text/plain") -> dict[str, Any]:
        return self.write_bytes(path, text.encode("utf-8"), content_type)

    def write_bytes(self, path: str, data: bytes, content_type: str | None = None) -> dict[str, Any]:
        try:
            from googleapiclient.http import MediaIoBaseUpload
        except Exception as exc:
            raise StorageError("Dipendenze Google Drive mancanti.") from exc
        folders, name = self._split_path(path)
        parent = self._ensure_folder_path(folders) if folders else self.root_folder_id
        content_type = content_type or mimetypes.guess_type(name)[0] or "application/octet-stream"
        media = MediaIoBaseUpload(io.BytesIO(data), mimetype=content_type, resumable=False)
        existing = self._find_child(parent, name, folder=False)
        if existing:
            result = self.service.files().update(
                fileId=existing["id"],
                media_body=media,
                fields="id,name,webViewLink,webContentLink",
            ).execute()
        else:
            meta = {"name": name, "parents": [parent]}
            result = self.service.files().create(
                body=meta,
                media_body=media,
                fields="id,name,webViewLink,webContentLink",
            ).execute()
        return {
            "provider": self.provider_name,
            "file_id": result.get("id"),
            "path": path,
            "url": result.get("webViewLink") or result.get("webContentLink") or "",
        }


class PCloudStorage(BaseStorage):
    provider_name = "pcloud"

    def __init__(self, access_token: str, root_folder_id: int = 0, api_base: str = "https://api.pcloud.com") -> None:
        if not access_token:
            raise StorageError("Manca pcloud.access_token nei secrets.")
        self.access_token = access_token
        self.root_folder_id = int(root_folder_id or 0)
        self.api_base = api_base.rstrip("/")

    def _call(self, method: str, params: dict[str, Any] | None = None, files: dict[str, Any] | None = None) -> dict[str, Any]:
        params = dict(params or {})
        params["access_token"] = self.access_token
        url = f"{self.api_base}/{method}"
        if files:
            res = requests.post(url, data=params, files=files, timeout=60)
        else:
            res = requests.get(url, params=params, timeout=60)
        res.raise_for_status()
        data = res.json()
        if int(data.get("result", 0)) != 0:
            raise StorageError(f"Errore pCloud {method}: {data}")
        return data

    def _list_folder(self, folderid: int) -> list[dict[str, Any]]:
        data = self._call("listfolder", {"folderid": folderid})
        return data.get("metadata", {}).get("contents", [])

    def _find_child(self, folderid: int, name: str, isfolder: bool | None = None) -> dict[str, Any] | None:
        for item in self._list_folder(folderid):
            if item.get("name") == name and (isfolder is None or bool(item.get("isfolder")) is isfolder):
                return item
        return None

    def _ensure_folder_path(self, parts: list[str]) -> int:
        folderid = self.root_folder_id
        for part in parts:
            part = safe_filename(part)
            found = self._find_child(folderid, part, isfolder=True)
            if found:
                folderid = int(found["folderid"])
                continue
            data = self._call("createfolder", {"folderid": folderid, "name": part})
            folderid = int(data["metadata"]["folderid"])
        return folderid

    def _split_path(self, path: str) -> tuple[list[str], str]:
        p = Path(path)
        if p.is_absolute() or ".." in p.parts:
            raise StorageError("Percorso non consentito.")
        parts = list(p.parts)
        return parts[:-1], parts[-1]

    def _download_file_text(self, fileid: int) -> str:
        # pCloud getfilelink returns temporary download hosts + path.
        data = self._call("getfilelink", {"fileid": fileid})
        hosts = data.get("hosts") or []
        link_path = data.get("path")
        if not hosts or not link_path:
            raise StorageError("pCloud non ha restituito un link download valido.")
        url = "https://" + hosts[0] + link_path
        res = requests.get(url, timeout=60)
        res.raise_for_status()
        return res.text

    def read_text(self, path: str) -> str | None:
        folders, name = self._split_path(path)
        folderid = self._ensure_folder_path(folders) if folders else self.root_folder_id
        found = self._find_child(folderid, name, isfolder=False)
        if not found:
            return None
        return self._download_file_text(int(found["fileid"]))

    def write_text(self, path: str, text: str, content_type: str = "text/plain") -> dict[str, Any]:
        return self.write_bytes(path, text.encode("utf-8"), content_type)

    def write_bytes(self, path: str, data: bytes, content_type: str | None = None) -> dict[str, Any]:
        folders, name = self._split_path(path)
        folderid = self._ensure_folder_path(folders) if folders else self.root_folder_id
        existing = self._find_child(folderid, name, isfolder=False)
        if existing:
            self._call("deletefile", {"fileid": int(existing["fileid"])})
        files = {"file": (name, io.BytesIO(data), content_type or mimetypes.guess_type(name)[0] or "application/octet-stream")}
        result = self._call("uploadfile", {"folderid": folderid, "filename": name}, files=files)
        meta = (result.get("metadata") or [{}])[0]
        fileid = int(meta.get("fileid", 0))
        url = ""
        try:
            link = self._call("getfilelink", {"fileid": fileid})
            if link.get("hosts") and link.get("path"):
                url = "https://" + link["hosts"][0] + link["path"]
        except Exception:
            url = ""
        return {"provider": self.provider_name, "file_id": fileid, "path": path, "url": url}


def get_storage_from_streamlit(st_module: Any) -> BaseStorage:
    secrets = st_module.secrets
    provider = "local"
    try:
        provider = secrets.get("storage", {}).get("provider", "local")
    except Exception:
        provider = "local"

    provider = str(provider).lower().strip()

    if provider == "google_drive":
        cfg = secrets.get("google_drive", {})
        return GoogleDriveStorage(
            service_account_json=cfg.get("service_account_json", ""),
            root_folder_id=cfg.get("root_folder_id", ""),
        )

    if provider == "pcloud":
        cfg = secrets.get("pcloud", {})
        return PCloudStorage(
            access_token=cfg.get("access_token", ""),
            root_folder_id=int(cfg.get("root_folder_id", 0)),
            api_base=cfg.get("api_base", "https://api.pcloud.com"),
        )

    return LocalStorage()
