"""Communication avec le serveur Jarvis."""
from __future__ import annotations

from pathlib import Path

import httpx


class ServerError(RuntimeError):
    pass


class JarvisServer:
    def __init__(self, url: str, token: str):
        self.url = url.rstrip("/")
        self.token = token
        self.client = httpx.Client(timeout=httpx.Timeout(600, connect=8),
                                   headers={"Authorization": f"Bearer {token}"})

    def _check(self, r: httpx.Response) -> httpx.Response:
        if r.status_code == 401:
            raise ServerError("Jeton invalide : créez-en un dans le panel (Client PC).")
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except ValueError:
                detail = r.text
            raise ServerError(f"{detail}")
        return r

    def _req(self, method: str, path: str, **kw) -> httpx.Response:
        try:
            return self._check(self.client.request(method, self.url + path, **kw))
        except httpx.HTTPError as e:
            raise ServerError(f"Serveur injoignable ({self.url}) : {e}") from e

    def status(self) -> dict:
        return self._req("GET", "/api/status").json()

    def transcribe(self, wav: bytes) -> str:
        r = self._req("POST", "/api/stt", files={"audio": ("voice.wav", wav, "audio/wav")})
        return r.json().get("text", "").strip()

    def chat(self, message: str, conversation_id: str | None, files: list[str] | None = None,
             client_tools: list[dict] | None = None) -> dict:
        body = {"message": message, "conversation_id": conversation_id, "source": "client", "files": files or []}
        if client_tools:
            body["client_tools"] = client_tools
        return self._req("POST", "/api/chat", json=body).json()

    def chat_stream(self, message: str, conversation_id: str | None, files: list[str] | None = None,
                    client_tools: list[dict] | None = None):
        """Réponse en continu (serveur 1.7 et plus) : produit les évènements « sentence », « call », « done »,
        « error » au fil de l'écriture. NotImplementedError si le serveur est plus ancien."""
        import json
        body = {"message": message, "conversation_id": conversation_id, "source": "client", "files": files or []}
        if client_tools:
            body["client_tools"] = client_tools
        try:
            with self.client.stream("POST", self.url + "/api/chat/stream", json=body) as r:
                if r.status_code == 404:
                    raise NotImplementedError
                if r.status_code >= 400:
                    r.read()
                    self._check(r)
                for line in r.iter_lines():
                    if line.strip():
                        yield json.loads(line)
        except httpx.HTTPError as e:
            raise ServerError(f"Serveur injoignable ({self.url}) : {e}") from e

    def chat_result(self, session: str, call_id: str, result: str, images: list[str] | None = None) -> None:
        self._req("POST", "/api/chat/result", json={"session": session, "call_id": call_id, "result": result,
                                                   "images": images or []})

    def chat_continue(self, session: str, call_id: str, result: str, images: list[str] | None = None) -> dict:
        """Résultat d'un outil exécuté sur ce PC (Blender…) : renvoie l'appel suivant ou la réponse finale.
        images : rendus (JPEG base64) que Jarvis regarde pour vérifier son travail."""
        return self._req("POST", "/api/chat/continue",
                         json={"session": session, "call_id": call_id, "result": result,
                               "images": images or []}).json()

    def upload(self, path: str) -> dict:
        """Envoie un fichier au serveur, qui le lit en arrière-plan (documents, images, audio, vidéos)."""
        p = Path(path)
        with open(p, "rb") as f:
            r = self._req("POST", "/api/files", files={"file": (p.name, f, "application/octet-stream")},
                          timeout=httpx.Timeout(None, connect=8))
        return r.json()

    def file_status(self, fid: str) -> dict:
        return self._req("GET", f"/api/files/{fid}", params={"light": 1}).json()

    def file_info(self, fid: str, full: bool = False) -> dict:
        """Fiche complète d'un fichier lu : résumé, contenu extrait, présence de l'original."""
        return self._req("GET", f"/api/files/{fid}", params={"full": 1} if full else None).json()

    def download(self, fid: str, dest: Path) -> None:
        try:
            with self.client.stream("GET", f"{self.url}/api/files/{fid}/raw",
                                    timeout=httpx.Timeout(None, connect=8)) as r:
                if r.status_code >= 400:
                    r.read()
                    self._check(r)
                with open(dest, "wb") as f:
                    for chunk in r.iter_bytes(256 * 1024):
                        f.write(chunk)
        except httpx.HTTPError as e:
            raise ServerError(f"Téléchargement impossible : {e}") from e

    def client_latest(self) -> dict:
        """Logiciel PC proposé par le serveur (version, commit, empreinte) : sert à la mise à jour en un clic."""
        return self._req("GET", "/api/client/latest").json()

    def download_client(self, dest: Path, progress=None, size: int = 0) -> None:
        try:
            with self.client.stream("GET", f"{self.url}/download/client",
                                    timeout=httpx.Timeout(None, connect=8)) as r:
                if r.status_code >= 400:
                    r.read()
                    self._check(r)
                total = int(r.headers.get("content-length") or size or 0)
                done = 0
                with open(dest, "wb") as f:
                    for chunk in r.iter_bytes(1 << 20):
                        f.write(chunk)
                        done += len(chunk)
                        if progress and total:
                            progress(done / total)
        except httpx.HTTPError as e:
            raise ServerError(f"Téléchargement impossible : {e}") from e

    def tts(self, text: str) -> bytes:
        return self._req("POST", "/api/tts", json={"text": text}).content

    def close(self) -> None:
        self.client.close()
