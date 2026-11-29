"""Boîtes mail via IMAP (lecture) et SMTP (envoi). Compatible Gmail, Outlook, OVH, Proton Bridge..."""
from __future__ import annotations

import asyncio
import email
import imaplib
import smtplib
import ssl
from email.header import decode_header, make_header
from email.message import EmailMessage
from email.utils import parseaddr

from .base import Field, Integration, ToolDef


def _dh(value: str | None) -> str:
    if not value:
        return ""
    try:
        return str(make_header(decode_header(value)))
    except Exception:
        return value


def _body(msg: email.message.Message, limit: int = 4000) -> str:
    parts = msg.walk() if msg.is_multipart() else [msg]
    html = ""
    for part in parts:
        ctype = part.get_content_type()
        if part.get("Content-Disposition", "").startswith("attachment"):
            continue
        try:
            payload = part.get_payload(decode=True) or b""
            text = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
        except Exception:
            continue
        if ctype == "text/plain":
            return text.strip()[:limit]
        if ctype == "text/html" and not html:
            html = text
    if html:
        import re
        text = re.sub(r"<(script|style).*?</\1>", " ", html, flags=re.S | re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        return re.sub(r"\s+", " ", text).strip()[:limit]
    return ""


class EmailIntegration(Integration):
    type = "email"
    label = "Boîte mail (IMAP/SMTP)"
    icon = "mail"
    description = "Lire les e-mails non lus, rechercher, résumer et envoyer des e-mails."
    doc = ("Gmail : imap.gmail.com / smtp.gmail.com (465, SSL) avec un mot de passe d'application. "
           "Outlook : outlook.office365.com / smtp.office365.com (587, STARTTLS).")
    can_notify = True
    fields = [
        Field("address", "Adresse e-mail", required=True),
        Field("username", "Identifiant (si différent de l'adresse)"),
        Field("password", "Mot de passe / mot de passe d'application", "password", required=True),
        Field("imap_host", "Serveur IMAP", required=True, default="imap.gmail.com"),
        Field("imap_port", "Port IMAP", "number", default=993),
        Field("smtp_host", "Serveur SMTP", required=True, default="smtp.gmail.com"),
        Field("smtp_port", "Port SMTP", "number", default=465),
        Field("smtp_security", "Sécurité SMTP", "select", default="ssl", options=["ssl", "starttls", "none"]),
        Field("notify_to", "Destinataire des rapports", help="Par défaut : l'adresse elle-même."),
        Field("allow_send", "Autoriser Jarvis à envoyer des e-mails", "bool", default=True),
    ]
    tools = [
        ToolDef("list_unread", "Liste les e-mails non lus les plus récents (expéditeur, sujet, date, extrait).",
                "list_unread", {"limit": {"type": "integer", "description": "Nombre max (défaut 5)"}}),
        ToolDef("search", "Recherche des e-mails contenant un texte (sujet, expéditeur ou contenu).",
                "search", {"query": {"type": "string"}, "limit": {"type": "integer"}}, ["query"]),
        ToolDef("read", "Lit le contenu complet d'un e-mail à partir de son identifiant (uid).",
                "read", {"uid": {"type": "string"}}, ["uid"]),
        ToolDef("send", "Envoie un e-mail.", "send",
                {"to": {"type": "string", "description": "Adresse du destinataire"},
                 "subject": {"type": "string"}, "body": {"type": "string"}},
                ["to", "subject", "body"], sensitive=True),
    ]

    # -- IMAP -----------------------------------------------------------------------
    def _imap(self) -> imaplib.IMAP4:
        host, port = self.c("imap_host"), int(self.c("imap_port", 993))
        conn = imaplib.IMAP4_SSL(host, port, timeout=30) if port == 993 else imaplib.IMAP4(host, port, timeout=30)
        if port != 993:
            try:
                conn.starttls(ssl.create_default_context())
            except Exception:
                pass
        conn.login(self.c("username") or self.c("address"), self.c("password"))
        return conn

    def _fetch(self, criteria: list[str], limit: int, peek: bool = True) -> list[dict]:
        conn = self._imap()
        try:
            conn.select("INBOX", readonly=True)
            typ, data = conn.uid("search", None, *criteria)
            uids = (data[0] or b"").split()[-limit:][::-1]
            out = []
            for uid in uids:
                typ, msg_data = conn.uid("fetch", uid, "(BODY.PEEK[])" if peek else "(RFC822)")
                if not msg_data or not isinstance(msg_data[0], tuple):
                    continue
                msg = email.message_from_bytes(msg_data[0][1])
                out.append({
                    "uid": uid.decode(),
                    "from": _dh(msg.get("From")),
                    "subject": _dh(msg.get("Subject")),
                    "date": msg.get("Date", ""),
                    "body": _body(msg),
                })
            return out
        finally:
            try:
                conn.logout()
            except Exception:
                pass

    @staticmethod
    def _summarize(items: list[dict], full: bool = False) -> str:
        if not items:
            return "Aucun e-mail trouvé."
        lines = []
        for m in items:
            body = m["body"] if full else m["body"][:300]
            lines.append(f"[uid {m['uid']}] De : {m['from']} | Sujet : {m['subject']} | {m['date']}\n{body}")
        return "\n\n".join(lines)

    async def list_unread(self, limit: int = 5) -> str:
        items = await asyncio.to_thread(self._fetch, ["UNSEEN"], int(limit or 5))
        return self._summarize(items)

    async def search(self, query: str, limit: int = 5) -> str:
        q = query.replace('"', "")
        items = await asyncio.to_thread(self._fetch, ["CHARSET", "UTF-8", "TEXT", f'"{q}"'], int(limit or 5))
        return self._summarize(items)

    async def read(self, uid: str) -> str:
        items = await asyncio.to_thread(self._fetch, ["UID", str(uid)], 1)
        return self._summarize(items, full=True)

    # -- SMTP -----------------------------------------------------------------------
    def _send(self, to: str, subject: str, body: str) -> None:
        msg = EmailMessage()
        msg["From"] = self.c("address")
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(body)
        host, port, sec = self.c("smtp_host"), int(self.c("smtp_port", 465)), self.c("smtp_security", "ssl")
        ctx = ssl.create_default_context()
        if sec == "ssl":
            server = smtplib.SMTP_SSL(host, port, context=ctx, timeout=30)
        else:
            server = smtplib.SMTP(host, port, timeout=30)
            if sec == "starttls":
                server.starttls(context=ctx)
        try:
            server.login(self.c("username") or self.c("address"), self.c("password"))
            server.send_message(msg)
        finally:
            server.quit()

    async def send(self, to: str, subject: str, body: str) -> str:
        if not self.c("allow_send", True):
            return "L'envoi d'e-mails est désactivé pour ce compte."
        if "@" not in parseaddr(to)[1]:
            return f"Adresse invalide : {to}"
        await asyncio.to_thread(self._send, to, subject, body)
        return f"E-mail envoyé à {to}."

    # -- rapport des e-mails (voir jarvis_server/maildigest.py) -----------------------------------
    @staticmethod
    def _special_folder(conn: imaplib.IMAP4, flag: str) -> str | None:
        import re
        typ, data = conn.list()
        for line in data or []:
            text = line.decode(errors="replace") if isinstance(line, bytes) else str(line)
            if flag in text:
                m = re.search(r'"([^"]+)"\s*$', text) or re.search(r"(\S+)\s*$", text)
                if m:
                    return m.group(1)
        return None

    def _digest_fetch(self, start: int, end: int, known: set[str]) -> list[dict]:
        from datetime import datetime
        from email.utils import parsedate_to_datetime
        months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        d = datetime.fromtimestamp(start)
        since = f"{d.day:02d}-{months[d.month - 1]}-{d.year}"
        skipped = self.__dict__.setdefault("_digest_skip", set())     # e-mails du jour hors période
        conn = self._imap()
        out = []
        try:
            junk = self._special_folder(conn, "\\Junk")
            for folder in ["INBOX"] + ([junk] if junk else []):
                typ, _ = conn.select(f'"{folder}"', readonly=True)
                if typ != "OK":
                    continue
                typ, data = conn.uid("search", None, "SINCE", since)
                for uid in (data[0] or b"").split()[-500:]:
                    key = f"{folder}:{uid.decode()}"
                    if key in known or key in skipped:
                        continue
                    typ, msg_data = conn.uid("fetch", uid, "(BODY.PEEK[])")
                    if not msg_data or not isinstance(msg_data[0], tuple):
                        continue
                    msg = email.message_from_bytes(msg_data[0][1])
                    try:
                        ts = int(parsedate_to_datetime(msg.get("Date")).timestamp())
                    except Exception:
                        ts = start
                    if not start <= ts < end:
                        skipped.add(key)
                        continue
                    body = _body(msg, 1500)
                    out.append({"id": key, "ts": ts, "sender": _dh(msg.get("From")), "reply_to": _dh(msg.get("Reply-To")),
                                "to": _dh(msg.get("To")), "subject": _dh(msg.get("Subject")), "snippet": body[:200],
                                "body": body, "msgid": msg.get("Message-ID", ""), "thread_id": "",
                                "junk": folder == junk, "junk_reason": "Rangé dans le dossier indésirables",
                                "promo": False, "newsletter": bool(msg.get("List-Unsubscribe")), "hints": [],
                                "link": ""})
        finally:
            try:
                conn.logout()
            except Exception:
                pass
        return out

    async def digest_fetch(self, start: int, end: int, known: set[str]) -> list[dict]:
        return await asyncio.to_thread(self._digest_fetch, start, end, known)

    def _digest_draft(self, item: dict, text: str) -> None:
        import time
        msg = EmailMessage()
        msg["From"] = self.c("address")
        msg["To"] = item.get("reply_to") or item["sender"]
        subject = item.get("subject") or ""
        msg["Subject"] = subject if subject.lower().startswith("re:") else f"Re: {subject}"
        if item.get("msgid"):
            msg["In-Reply-To"] = item["msgid"]
            msg["References"] = item["msgid"]
        msg.set_content(text)
        conn = self._imap()
        try:
            folder = self._special_folder(conn, "\\Drafts") or "Drafts"
            typ, data = conn.append(f'"{folder}"', "\\Draft", imaplib.Time2Internaldate(time.time()), msg.as_bytes())
            if typ != "OK":
                raise RuntimeError(f"le serveur a refusé le brouillon ({data})")
        finally:
            try:
                conn.logout()
            except Exception:
                pass

    async def digest_draft(self, item: dict, text: str) -> str:
        await asyncio.to_thread(self._digest_draft, item, text)
        return ""

    async def notify(self, text: str) -> None:
        subject = text.splitlines()[0].lstrip("# ").strip()[:120] or "Rapport Jarvis"
        await asyncio.to_thread(self._send, self.c("notify_to") or self.c("address"), subject, text)

    async def test(self) -> str:
        def _t():
            conn = self._imap()
            typ, data = conn.select("INBOX", readonly=True)
            count = int(data[0]) if data and data[0] else 0
            conn.logout()
            return count
        count = await asyncio.to_thread(_t)
        self.status = "actif"
        return f"Connexion IMAP réussie — {count} message(s) dans la boîte de réception."
