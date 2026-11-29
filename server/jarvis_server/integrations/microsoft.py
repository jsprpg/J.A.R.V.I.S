"""Compte Microsoft connecté par fenêtre de connexion : Outlook (mail) + calendrier, via Microsoft Graph."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from email.utils import parseaddr

from .base import ToolDef
from .oauth_common import UNTRUSTED, OAuthIntegration, day_range, parse_when, to_utc_naive_iso

GRAPH = "https://graph.microsoft.com/v1.0"
SELECT = "id,from,subject,receivedDateTime,bodyPreview"


def _sender(m: dict) -> str:
    a = (m.get("from") or {}).get("emailAddress") or {}
    return f"{a.get('name', '')} <{a.get('address', '')}>".strip()


def _utc_to_local(value: str) -> datetime:
    dt = datetime.fromisoformat(value[:19])
    return dt.replace(tzinfo=timezone.utc).astimezone()


class MicrosoftIntegration(OAuthIntegration):
    type = "microsoft"
    oauth = "microsoft"
    label = "Compte Microsoft (Outlook + Calendrier)"
    icon = "microsoft"
    description = "Connexion par fenêtre Microsoft : Outlook.com, Hotmail ou Microsoft 365 — mails et calendrier."
    doc = "Cliquez sur « Se connecter avec Microsoft » : une fenêtre s'ouvre, connectez-vous et acceptez les accès."
    api_base = GRAPH
    tools = [
        ToolDef("list_unread", "Liste les e-mails Outlook non lus (expéditeur, sujet, extrait).", "list_unread",
                {"limit": {"type": "integer", "description": "Nombre max (défaut 5)"}}),
        ToolDef("search", "Recherche dans les e-mails Outlook.", "search",
                {"query": {"type": "string"}, "limit": {"type": "integer"}}, ["query"]),
        ToolDef("read", "Lit le contenu complet d'un e-mail Outlook (id).", "read", {"id": {"type": "string"}}, ["id"]),
        ToolDef("mark_read", "Marque un e-mail Outlook comme lu.", "mark_read", {"id": {"type": "string"}}, ["id"]),
        ToolDef("send", "Envoie un e-mail depuis Outlook.", "send",
                {"to": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"}},
                ["to", "subject", "body"], sensitive=True),
        ToolDef("agenda", "Événements du calendrier Outlook (par défaut aujourd'hui).", "agenda",
                {"start": {"type": "string", "description": "Date de début AAAA-MM-JJ (défaut aujourd'hui)"},
                 "days": {"type": "integer", "description": "Nombre de jours (défaut 1)"}}),
        ToolDef("add_event", "Ajoute un événement au calendrier Outlook.", "add_event",
                {"title": {"type": "string"},
                 "start": {"type": "string", "description": "Début, ex. 2026-11-29T14:00"},
                 "end": {"type": "string", "description": "Fin (défaut : début + 1 h)"},
                 "location": {"type": "string"}, "description": {"type": "string"}},
                ["title", "start"], sensitive=True),
    ]

    @staticmethod
    def _lines(items: list[dict]) -> str:
        if not items:
            return "Aucun e-mail trouvé."
        return UNTRUSTED + "\n\n".join(
            f"[id {m['id']}] De : {_sender(m)} | Sujet : {m.get('subject') or '(sans sujet)'} | "
            f"{m.get('receivedDateTime', '')[:16]}\n{m.get('bodyPreview', '')}" for m in items)

    async def list_unread(self, limit: int = 5) -> str:
        data = await self.request("GET", "/me/mailFolders/inbox/messages", params={
            "$filter": "isRead eq false", "$top": max(1, min(int(limit or 5), 20)), "$select": SELECT})
        return self._lines(data.get("value", []))

    async def search(self, query: str, limit: int = 5) -> str:
        data = await self.request("GET", "/me/messages", params={
            "$search": f'"{query.replace(chr(34), "")}"', "$top": max(1, min(int(limit or 5), 20)),
            "$select": SELECT})
        return self._lines(data.get("value", []))

    async def read(self, id: str) -> str:
        m = await self.request("GET", f"/me/messages/{id}",
                               params={"$select": "subject,from,toRecipients,receivedDateTime,body"},
                               headers={"Prefer": 'outlook.body-content-type="text"'})
        to = ", ".join(r["emailAddress"]["address"] for r in m.get("toRecipients", []))
        return (UNTRUSTED + f"De : {_sender(m)}\nÀ : {to}\nSujet : {m.get('subject')}\n"
                f"Date : {m.get('receivedDateTime')}\n\n{(m.get('body') or {}).get('content', '')[:4000]}")

    async def mark_read(self, id: str) -> str:
        await self.request("PATCH", f"/me/messages/{id}", json={"isRead": True})
        return "E-mail marqué comme lu."

    async def _send(self, to: str, subject: str, body: str) -> None:
        await self.request("POST", "/me/sendMail", json={"message": {
            "subject": subject, "body": {"contentType": "Text", "content": body},
            "toRecipients": [{"emailAddress": {"address": to}}]}, "saveToSentItems": True})

    async def send(self, to: str, subject: str, body: str) -> str:
        if not self.c("allow_send", True):
            return "L'envoi d'e-mails est désactivé pour ce compte."
        if "@" not in parseaddr(to)[1]:
            return f"Adresse invalide : {to}"
        await self._send(to, subject, body)
        return f"E-mail envoyé à {to} depuis {self.account}."

    async def agenda(self, start: str | None = None, days: int = 1) -> str:
        begin, end = day_range(start, days)
        data = await self.request("GET", "/me/calendarView", params={
            "startDateTime": to_utc_naive_iso(begin) + "Z", "endDateTime": to_utc_naive_iso(end) + "Z",
            "$select": "subject,start,end,location,isAllDay", "$orderby": "start/dateTime", "$top": 50})
        items = data.get("value", [])
        if not items:
            return "Aucun événement sur cette période."
        out = []
        for ev in items:
            when = "(journée)" if ev.get("isAllDay") else _utc_to_local(ev["start"]["dateTime"]).strftime("%a %d/%m %H:%M")
            loc = (ev.get("location") or {}).get("displayName")
            out.append(f"{when} : {ev.get('subject') or '(sans titre)'}{f' — {loc}' if loc else ''}")
        return "\n".join(out)

    async def add_event(self, title: str, start: str, end: str | None = None, location: str = "",
                        description: str = "") -> str:
        if not self.c("allow_calendar_write", True):
            return "La création d'événements est désactivée pour ce compte."
        s = parse_when(start)
        e = parse_when(end) if end else s + timedelta(hours=1)
        await self.request("POST", "/me/events", json={
            "subject": title, "body": {"contentType": "Text", "content": description},
            "start": {"dateTime": to_utc_naive_iso(s), "timeZone": "UTC"},
            "end": {"dateTime": to_utc_naive_iso(e), "timeZone": "UTC"},
            "location": {"displayName": location}})
        return f"Événement « {title} » ajouté le {s.strftime('%d/%m à %H:%M')}."

    # -- rapport des e-mails (voir jarvis_server/maildigest.py) -----------------------------------
    async def digest_fetch(self, start: int, end: int, known: set[str]) -> list[dict]:
        folders = {}
        for wk in ("junkemail", "sentitems", "drafts", "deleteditems"):
            try:
                folders[wk] = (await self.request("GET", f"/me/mailFolders/{wk}", params={"$select": "id"}))["id"]
            except Exception:
                pass
        iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
        url, params = "/me/messages", {
            "$filter": f"receivedDateTime ge {iso(start)} and receivedDateTime lt {iso(end)}",
            "$select": "id,from,replyTo,toRecipients,subject,receivedDateTime,bodyPreview,body,parentFolderId,"
                       "inferenceClassification,importance,conversationId,internetMessageId,webLink",
            "$orderby": "receivedDateTime desc", "$top": 50}
        skip = {folders.get("sentitems"), folders.get("drafts"), folders.get("deleteditems")} - {None}
        out: list[dict] = []
        while url and len(out) < 2000:
            data = await self.request("GET", url, params=params, headers={"Prefer": 'outlook.body-content-type="text"'})
            for m in data.get("value", []):
                if m["id"] in known or m.get("parentFolderId") in skip:
                    continue
                hints = []
                if m.get("importance") == "high":
                    hints.append("marqué « importance haute » par l'expéditeur")
                if m.get("inferenceClassification") == "focused":
                    hints.append("boîte Prioritaire d'Outlook")
                elif m.get("inferenceClassification") == "other":
                    hints.append("onglet Autres d'Outlook")
                reply_to = m.get("replyTo") or []
                out.append({
                    "id": m["id"], "ts": int(_utc_to_local(m["receivedDateTime"]).timestamp()), "sender": _sender(m),
                    "reply_to": reply_to[0]["emailAddress"]["address"] if reply_to else "",
                    "to": ", ".join(r["emailAddress"]["address"] for r in m.get("toRecipients", [])),
                    "subject": m.get("subject") or "", "snippet": m.get("bodyPreview", ""),
                    "body": ((m.get("body") or {}).get("content") or "")[:1500],
                    "msgid": m.get("internetMessageId", ""), "thread_id": m.get("conversationId", ""),
                    "junk": m.get("parentFolderId") == folders.get("junkemail"),
                    "junk_reason": "Classé en courrier indésirable par Outlook", "promo": False,
                    "newsletter": False, "hints": hints, "link": m.get("webLink", "")})
            url, params = data.get("@odata.nextLink"), None
        return out

    async def digest_draft(self, item: dict, text: str) -> str:
        draft = await self.request("POST", f"/me/messages/{item['id']}/createReply", json={"comment": text})
        return draft.get("webLink") or "https://outlook.live.com/mail/0/drafts"

    async def notify(self, text: str) -> None:
        subject = text.splitlines()[0].lstrip("# ").strip()[:120] or "Rapport Jarvis"
        await self._send(self.c("notify_to") or self.account, subject, text)

    async def test(self) -> str:
        me = await self.request("GET", "/me")
        mail = me.get("mail") or me.get("userPrincipalName")
        self.status = f"connecté : {mail}"
        return f"Compte Microsoft connecté : {me.get('displayName', '')} <{mail}>."
