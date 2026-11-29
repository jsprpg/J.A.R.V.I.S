"""Compte Google connecté par fenêtre de connexion : Gmail + Google Agenda."""
from __future__ import annotations

import asyncio
import base64
from datetime import timedelta
from email.message import EmailMessage
from email.utils import parseaddr

from .base import ToolDef
from .base import Field
from .oauth_common import OAUTH_FIELDS, UNTRUSTED, OAuthIntegration, day_range, html_to_text, parse_when

GMAIL = "https://gmail.googleapis.com/gmail/v1/users/me"
CAL = "https://www.googleapis.com/calendar/v3/calendars/primary"


def _b64decode(data: str) -> str:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", errors="replace")


def _body(payload: dict) -> str:
    plain, html = "", ""
    stack = [payload]
    while stack:
        part = stack.pop()
        stack.extend(part.get("parts", []) or [])
        data = (part.get("body") or {}).get("data")
        if not data:
            continue
        if part.get("mimeType") == "text/plain" and not plain:
            plain = _b64decode(data)
        elif part.get("mimeType") == "text/html" and not html:
            html = _b64decode(data)
    return (plain.strip() or html_to_text(html))[:4000]


class GoogleIntegration(OAuthIntegration):
    type = "google"
    oauth = "google"
    label = "Compte Google (Gmail + Agenda)"
    icon = "google"
    description = "Connexion par fenêtre Google : lire et envoyer vos e-mails Gmail, consulter et remplir votre agenda."
    doc = "Cliquez sur « Se connecter avec Google » : une fenêtre s'ouvre, connectez-vous et acceptez les accès."
    fields = [
        *OAUTH_FIELDS,
        Field("bulk_rate", "Analyses en masse : requêtes Gmail par seconde", "number", default=40,
              help="Quota Gmail : 50 lectures/s max par utilisateur. Baissez si vous voyez des erreurs 429."),
        Field("bulk_max", "Analyses en masse : nombre maximum d'e-mails", "number", default=20000),
    ]
    tools = [
        ToolDef("mailbox_stats", "Compteurs EXACTS et instantanés de la boîte Gmail : nombre total d'e-mails, "
                "de conversations, de non lus, et par dossier (boîte de réception, envoyés, spam, corbeille, "
                "catégories, libellés). À utiliser pour « combien de mails j'ai ».", "mailbox_stats"),
        ToolDef("analyze", "Analyse en masse de milliers d'e-mails Gmail (jusqu'à 20 000) : statistiques "
                "(expéditeurs, volumes, newsletters...) et réponse à une question sur l'ensemble. À utiliser dès "
                "qu'une demande porte sur beaucoup d'e-mails (« tous mes mails », « depuis un an »...). "
                "Lancé en tâche de fond si c'est long.", "analyze",
                {"query": {"type": "string", "description": "Filtre Gmail pour cibler (ex. in:inbox, newer_than:1y, "
                                                            "from:amazon, category:promotions). Défaut : tous (hors spam et corbeille)"},
                 "max_messages": {"type": "integer", "description": "Nombre max d'e-mails (défaut 10000)"},
                 "question": {"type": "string", "description": "Question à laquelle répondre à partir de ces "
                                                               "e-mails (optionnel : sinon statistiques seules)"}}),
        ToolDef("list_unread", "Liste les e-mails Gmail non lus (expéditeur, sujet, extrait).", "list_unread",
                {"limit": {"type": "integer", "description": "Nombre max (défaut 5)"}}),
        ToolDef("search", "Recherche dans Gmail (syntaxe Gmail : from:paul, subject:facture, newer_than:7d...).",
                "search", {"query": {"type": "string"}, "limit": {"type": "integer"}}, ["query"]),
        ToolDef("read", "Lit le contenu complet d'un e-mail Gmail (id).", "read", {"id": {"type": "string"}}, ["id"]),
        ToolDef("mark_read", "Marque un e-mail Gmail comme lu.", "mark_read", {"id": {"type": "string"}}, ["id"]),
        ToolDef("send", "Envoie un e-mail depuis Gmail.", "send",
                {"to": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"}},
                ["to", "subject", "body"], sensitive=True),
        ToolDef("agenda", "Événements de l'agenda Google (par défaut aujourd'hui).", "agenda",
                {"start": {"type": "string", "description": "Date de début AAAA-MM-JJ (défaut aujourd'hui)"},
                 "days": {"type": "integer", "description": "Nombre de jours (défaut 1)"}}),
        ToolDef("add_event", "Ajoute un événement à l'agenda Google.", "add_event",
                {"title": {"type": "string"},
                 "start": {"type": "string", "description": "Début, ex. 2026-11-29T14:00"},
                 "end": {"type": "string", "description": "Fin (défaut : début + 1 h)"},
                 "location": {"type": "string"}, "description": {"type": "string"}},
                ["title", "start"], sensitive=True),
    ]

    async def _summaries(self, query: str, limit: int) -> str:
        data = await self.request("GET", f"{GMAIL}/messages",
                                  params={"q": query, "maxResults": max(1, min(int(limit or 5), 20))})
        msgs = data.get("messages", [])
        if not msgs:
            return "Aucun e-mail trouvé."
        lines = []
        for m in msgs:
            full = await self.request("GET", f"{GMAIL}/messages/{m['id']}", params=[
                ("format", "metadata"), ("metadataHeaders", "From"), ("metadataHeaders", "Subject"),
                ("metadataHeaders", "Date")])
            h = {x["name"]: x["value"] for x in full.get("payload", {}).get("headers", [])}
            lines.append(f"[id {m['id']}] De : {h.get('From', '?')} | Sujet : {h.get('Subject', '(sans sujet)')} | "
                         f"{h.get('Date', '')}\n{full.get('snippet', '')}")
        return UNTRUSTED + "\n\n".join(lines)

    async def list_unread(self, limit: int = 5) -> str:
        return await self._summaries("is:unread in:inbox", limit)

    async def search(self, query: str, limit: int = 5) -> str:
        return await self._summaries(query, limit)

    async def read(self, id: str) -> str:
        m = await self.request("GET", f"{GMAIL}/messages/{id}", params={"format": "full"})
        h = {x["name"]: x["value"] for x in m.get("payload", {}).get("headers", [])}
        return (UNTRUSTED + f"De : {h.get('From')}\nÀ : {h.get('To')}\nSujet : {h.get('Subject')}\n"
                f"Date : {h.get('Date')}\n\n{_body(m.get('payload', {}))}")

    async def mark_read(self, id: str) -> str:
        await self.request("POST", f"{GMAIL}/messages/{id}/modify", json={"removeLabelIds": ["UNREAD"]})
        return "E-mail marqué comme lu."

    async def _send(self, to: str, subject: str, body: str) -> None:
        msg = EmailMessage()
        msg["To"] = to
        msg["From"] = self.account
        msg["Subject"] = subject
        msg.set_content(body)
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
        await self.request("POST", f"{GMAIL}/messages/send", json={"raw": raw})

    async def send(self, to: str, subject: str, body: str) -> str:
        if not self.c("allow_send", True):
            return "L'envoi d'e-mails est désactivé pour ce compte."
        if "@" not in parseaddr(to)[1]:
            return f"Adresse invalide : {to}"
        await self._send(to, subject, body)
        return f"E-mail envoyé à {to} depuis {self.account}."

    async def agenda(self, start: str | None = None, days: int = 1) -> str:
        begin, end = day_range(start, days)
        data = await self.request("GET", f"{CAL}/events", params={
            "timeMin": begin.isoformat(), "timeMax": end.isoformat(), "singleEvents": "true",
            "orderBy": "startTime", "maxResults": 50})
        items = data.get("items", [])
        if not items:
            return "Aucun événement sur cette période."
        out = []
        for ev in items:
            s = ev.get("start", {})
            when = s.get("dateTime", s.get("date", ""))
            when = parse_when(when).strftime("%a %d/%m %H:%M") if "T" in when else f"{when} (journée)"
            loc = f" — {ev['location']}" if ev.get("location") else ""
            out.append(f"{when} : {ev.get('summary', '(sans titre)')}{loc}")
        return "\n".join(out)

    async def add_event(self, title: str, start: str, end: str | None = None, location: str = "",
                        description: str = "") -> str:
        if not self.c("allow_calendar_write", True):
            return "La création d'événements est désactivée pour ce compte."
        s = parse_when(start)
        e = parse_when(end) if end else s + timedelta(hours=1)
        ev = await self.request("POST", f"{CAL}/events", json={
            "summary": title, "location": location, "description": description,
            "start": {"dateTime": s.isoformat()}, "end": {"dateTime": e.isoformat()}})
        return f"Événement « {title} » ajouté le {s.strftime('%d/%m à %H:%M')}. {ev.get('htmlLink', '')}"

    async def mailbox_stats(self) -> str:
        profile = await self.request("GET", f"{GMAIL}/profile")
        labels = (await self.request("GET", f"{GMAIL}/labels")).get("labels", [])
        names = {"INBOX": "Boîte de réception", "SENT": "Envoyés", "DRAFT": "Brouillons", "SPAM": "Spam",
                 "TRASH": "Corbeille", "STARRED": "Suivis", "IMPORTANT": "Importants", "UNREAD": "Non lus",
                 "CATEGORY_PERSONAL": "Principale", "CATEGORY_SOCIAL": "Réseaux sociaux",
                 "CATEGORY_PROMOTIONS": "Promotions", "CATEGORY_UPDATES": "Notifications",
                 "CATEGORY_FORUMS": "Forums"}
        details = await asyncio.gather(*(self.request("GET", f"{GMAIL}/labels/{lb['id']}") for lb in labels[:60]),
                                       return_exceptions=True)
        system, user = [], []
        inbox, unread_all = (None, None), None
        for d in details:
            if isinstance(d, Exception) or not d:
                continue
            total, unread = d.get("messagesTotal", 0), d.get("messagesUnread", 0)
            if d.get("type") == "system":
                if d["id"] == "INBOX":
                    inbox = (total, unread)
                elif d["id"] == "UNREAD":
                    unread_all = total
                elif d["id"] in names:
                    system.append((names[d["id"]], total, unread))
            elif total:
                user.append((d.get("name", "?"), total, unread))
        out = [f"Compte {profile.get('emailAddress')}.",
               f"TOTAL tous dossiers confondus : {profile.get('messagesTotal', '?')} e-mails "
               f"({profile.get('threadsTotal', '?')} conversations).",
               f"BOÎTE DE RÉCEPTION : {inbox[0]} e-mails, dont {inbox[1]} non lus." if inbox[0] is not None else "",
               f"NON LUS tous dossiers : {unread_all}." if unread_all is not None else "",
               "Détail par dossier :"]
        out = [x for x in out if x]
        out += [f"- {n} : {t} e-mails" + (f" dont {u} non lus" if u else "") for n, t, u in system]
        if user:
            out.append("Libellés personnels : " + ", ".join(
                f"{n} ({t})" for n, t, _ in sorted(user, key=lambda x: -x[1])[:15]))
        return "\n".join(out)

    async def analyze(self, query: str = "", max_messages: int = 10000, question: str = "") -> str:
        from ..jobs import jobs
        from .gmail_bulk import GmailBulk, answer, stats
        limit = max(1, min(int(max_messages or 10000), int(self.c("bulk_max", 20000))))
        query = (query or "").strip()
        if query.lower() in ("in:any", "in:all", "all", "tous", "*", "in:anywhere", "everything"):
            query = ""                                        # filtres approximatifs du modèle → tous les e-mails
        label = query or "tous les e-mails"
        account = self.account or self.id
        bulk = GmailBulk(self, GMAIL, rate=float(self.c("bulk_rate", 40)))

        async def work(job) -> str:
            rows = await bulk.fetch(account, query, limit, job)
            if not rows:
                return (f"Aucun e-mail ne correspond au filtre Gmail « {label} ». Vérifie la syntaxe du filtre "
                        "(ex. from:amazon, newer_than:1y, in:inbox, is:unread).")
            job.update(0.8, f"{len(rows)} e-mails lus — calcul des statistiques")
            out = f"Analyse de « {label} » ({len(rows)} e-mails" + (
                f", {bulk.retries} requêtes relancées" if bulk.retries else "") + ")\n" + stats(rows)
            if question and rows:
                out += "\n\nRéponse à « " + question + " » :\n" + await answer(rows, question, job)
            return out

        job = jobs.start("gmail_analyze", f"Analyse Gmail : {question or label} ({limit} max)", work)
        if await jobs.wait(job, 25):                       # rapide (cache, petit volume) : réponse directe
            return UNTRUSTED + (job.result or job.detail)
        return (f"Analyse lancée en tâche de fond (tâche {job.id}) : {job.detail}. "
                f"Elle continue même si on change de sujet ; demande-moi « où en est l'analyse » "
                f"ou consulte le panel (tableau de bord).")

    # -- rapport des e-mails (voir jarvis_server/maildigest.py) -----------------------------------
    GMAIL_HINTS = {"IMPORTANT": "Gmail l'a marqué important", "STARRED": "suivi (étoile)",
                   "CATEGORY_PERSONAL": "onglet Principale", "CATEGORY_SOCIAL": "onglet Réseaux sociaux",
                   "CATEGORY_UPDATES": "onglet Notifications", "CATEGORY_FORUMS": "onglet Forums"}

    async def digest_fetch(self, start: int, end: int, known: set[str]) -> list[dict]:
        """E-mails reçus entre start et end (horodatages Unix), spam compris, hors envoyés/brouillons/corbeille."""
        q = f"after:{start} before:{end} -in:sent -in:drafts -in:trash -in:chats"
        ids: list[str] = []
        token = None
        while len(ids) < 2000:
            params = {"q": q, "maxResults": 500, "includeSpamTrash": "true", "fields": "messages/id,nextPageToken"}
            if token:
                params["pageToken"] = token
            data = await self.request("GET", f"{GMAIL}/messages", params=params)
            ids += [m["id"] for m in data.get("messages", [])]
            token = data.get("nextPageToken")
            if not token:
                break
        sem = asyncio.Semaphore(6)

        async def one(mid: str) -> dict | None:
            async with sem:
                m = await self.request("GET", f"{GMAIL}/messages/{mid}", params={"format": "full"})
            if not m:
                return None
            labels = m.get("labelIds", [])
            h = {x["name"].lower(): x["value"] for x in (m.get("payload") or {}).get("headers", [])}
            ts = int(m.get("internalDate", 0)) // 1000
            if not start <= ts < end:
                return None
            return {"id": m["id"], "ts": ts, "sender": h.get("from", ""), "reply_to": h.get("reply-to", ""),
                    "to": h.get("to", ""), "subject": h.get("subject", ""), "snippet": m.get("snippet", ""),
                    "body": _body(m.get("payload", {}))[:1500], "msgid": h.get("message-id", ""),
                    "thread_id": m.get("threadId", ""), "junk": "SPAM" in labels,
                    "junk_reason": "Classé comme spam par Gmail", "promo": "CATEGORY_PROMOTIONS" in labels,
                    "newsletter": "list-unsubscribe" in h,
                    "hints": [v for k, v in self.GMAIL_HINTS.items() if k in labels],
                    "link": f"https://mail.google.com/mail/u/{self.account}/#all/{m.get('threadId', m['id'])}"}

        results = await asyncio.gather(*(one(i) for i in ids if i not in known), return_exceptions=True)
        errors = [r for r in results if isinstance(r, Exception)]
        if errors and len(errors) == len(results):
            raise errors[0]
        return [r for r in results if isinstance(r, dict)]

    async def digest_draft(self, item: dict, text: str) -> str:
        msg = EmailMessage()
        msg["To"] = item.get("reply_to") or item["sender"]
        msg["From"] = self.account
        subject = item.get("subject") or ""
        msg["Subject"] = subject if subject.lower().startswith(("re:", "re :")) else f"Re: {subject}"
        if item.get("msgid"):
            msg["In-Reply-To"] = item["msgid"]
            msg["References"] = item["msgid"]
        msg.set_content(text)
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
        body = {"message": {"raw": raw, **({"threadId": item["thread_id"]} if item.get("thread_id") else {})}}
        await self.request("POST", f"{GMAIL}/drafts", json=body)
        return f"https://mail.google.com/mail/u/{self.account}/#drafts"

    async def notify(self, text: str) -> None:
        subject = text.splitlines()[0].lstrip("# ").strip()[:120] or "Rapport Jarvis"
        await self._send(self.c("notify_to") or self.account, subject, text)

    async def test(self) -> str:
        p = await self.request("GET", f"{GMAIL}/profile")
        self.status = f"connecté : {p.get('emailAddress')}"
        return f"Gmail connecté : {p.get('emailAddress')} ({p.get('messagesTotal', '?')} messages)."
