"""Discord : Jarvis installé sur VOTRE COMPTE (commandes partout) + bot (salons, MP, rapports).

Pourquoi pas un « selfbot » avec le jeton de votre compte ? Les conditions d'utilisation de Discord
interdisent l'automatisation des comptes utilisateurs (risque de bannissement définitif). La méthode
officielle est l'application installée sur le profil (« user-installed app ») : Jarvis vous suit dans
tous vos MP, groupes et serveurs, avec /jarvis et le clic droit sur un message.
"""
from __future__ import annotations

import asyncio

import httpx

from .base import INCOMING_FIELDS, Field, Integration, ToolDef

API = "https://discord.com/api/v10"
BOT_PERMISSIONS = 1024 | 2048 | 16384 | 65536 | (1 << 31)   # voir, écrire, liens, historique, commandes


class DiscordIntegration(Integration):
    type = "discord"
    label = "Discord"
    icon = "discord"
    description = ("Jarvis sur votre compte Discord (/jarvis dans tous vos MP et serveurs) "
                   "+ bot : messages, salons, réponses auto, rapports.")
    doc = ("1) discord.com/developers → New Application → onglet Bot : copiez le jeton (Reset Token). "
           "2) Laissez « Public Bot » DÉSACTIVÉ pour que vous seul puissiez l'installer. "
           "3) Enregistrez ici puis cliquez sur « Ajouter à mon compte Discord » : les commandes /jarvis, "
           "« Demander à Jarvis » et « Répondre avec Jarvis » (clic droit sur un message → Applications) "
           "apparaissent partout. Vous (propriétaire de l'application) avez accès aux outils de Jarvis. "
           "Pour les réponses automatiques du bot, activez aussi « Message Content Intent » dans l'onglet Bot.")
    can_notify = True
    has_listener = True
    fields = [
        Field("bot_token", "Jeton de l'application (onglet Bot)", "password", required=True),
        Field("user_app", "Jarvis sur mon compte : commandes /jarvis et clic droit partout", "bool", default=True),
        Field("default_channel_id", "ID du salon par défaut (rapports, notifications)"),
        Field("webhook_url", "URL de webhook (optionnel, alternative pour les rapports)", "password"),
        *INCOMING_FIELDS,
    ]
    tools = [
        ToolDef("send_message", "Envoie un message dans un salon Discord (via le bot).", "send_message",
                {"text": {"type": "string"},
                 "channel_id": {"type": "string", "description": "ID du salon (défaut : salon configuré)"}},
                ["text"], sensitive=True),
        ToolDef("send_dm", "Envoie un message privé à un utilisateur Discord (via le bot).", "send_dm",
                {"user_id": {"type": "string"}, "text": {"type": "string"}}, ["user_id", "text"], sensitive=True),
        ToolDef("read_channel", "Lit les derniers messages d'un salon Discord où le bot est présent.", "read_channel",
                {"channel_id": {"type": "string"}, "limit": {"type": "integer"}}),
    ]

    def __init__(self, instance, manager):
        super().__init__(instance, manager)
        self._client = None
        self._task: asyncio.Task | None = None
        self.app_id: str = ""
        self.owner_id: str = ""

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bot {self.c('bot_token')}", "User-Agent": "JarvisBot (local, 1.0)"}

    async def _api(self, method: str, path: str, **kw):
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.request(method, API + path, headers=self._headers(), **kw)
        if r.status_code >= 400:
            raise RuntimeError(f"Discord {r.status_code} : {r.text[:300]}")
        return r.json() if r.content else {}

    # -- droits ----------------------------------------------------------------------------
    def allowed(self, sender: str) -> bool:
        return (self.owner_id and sender == self.owner_id) or super().allowed(sender)

    def trusted(self, sender: str) -> bool:
        return (self.owner_id and sender == self.owner_id) or super().trusted(sender)

    # -- outils ----------------------------------------------------------------------------
    async def send_message(self, text: str, channel_id: str | None = None) -> str:
        cid = channel_id or self.c("default_channel_id")
        if not cid:
            return "Aucun salon indiqué ni configuré."
        for chunk in _chunks(text, 1900):
            await self._api("POST", f"/channels/{cid}/messages", json={"content": chunk})
        return f"Message envoyé dans le salon {cid}."

    async def send_dm(self, user_id: str, text: str) -> str:
        ch = await self._api("POST", "/users/@me/channels", json={"recipient_id": str(user_id)})
        for chunk in _chunks(text, 1900):
            await self._api("POST", f"/channels/{ch['id']}/messages", json={"content": chunk})
        return f"Message privé envoyé à {user_id}."

    async def read_channel(self, channel_id: str | None = None, limit: int = 10) -> str:
        cid = channel_id or self.c("default_channel_id")
        if not cid:
            return "Aucun salon indiqué ni configuré."
        msgs = await self._api("GET", f"/channels/{cid}/messages", params={"limit": min(int(limit or 10), 50)})
        return "\n".join(f"{m['author']['username']} ({m['timestamp'][:16]}) : {m['content']}"
                         for m in reversed(msgs)) or "Salon vide."

    async def notify(self, text: str) -> None:
        if self.c("webhook_url"):
            async with httpx.AsyncClient(timeout=20) as client:
                for chunk in _chunks(text, 1900):
                    r = await client.post(self.c("webhook_url"), json={"content": chunk, "username": "Jarvis"})
                    r.raise_for_status()
        elif self.c("default_channel_id"):
            await self.send_message(text)
        elif self.owner_id:
            await self.send_dm(self.owner_id, text)          # par défaut : en MP au propriétaire
        else:
            raise RuntimeError("Aucun salon, webhook ou propriétaire connu pour envoyer le rapport")

    # -- application installée sur le compte -------------------------------------------------
    async def _load_application(self) -> None:
        app = await self._api("GET", "/applications/@me")
        self.app_id = str(app["id"])
        team = app.get("team") or {}
        self.owner_id = str(team.get("owner_user_id") or (app.get("owner") or {}).get("id") or "")
        self.links = {
            "Ajouter à mon compte Discord": f"https://discord.com/oauth2/authorize?client_id={self.app_id}"
                                            "&integration_type=1&scope=applications.commands",
            "Inviter le bot sur un serveur": f"https://discord.com/oauth2/authorize?client_id={self.app_id}"
                                             f"&integration_type=0&scope=bot+applications.commands"
                                             f"&permissions={BOT_PERMISSIONS}",
        }
        if self.c("user_app", True):
            types = app.get("integration_types_config") or {}
            if "1" not in types:            # active l'installation sur un compte utilisateur
                types = {**types, "1": {"oauth2_install_params": {"scopes": ["applications.commands"],
                                                                   "permissions": "0"}}}
                try:
                    await self._api("PATCH", "/applications/@me", json={"integration_types_config": types})
                    self.log("Installation sur compte utilisateur activée pour l'application")
                except Exception as e:
                    self.log(f"Activez « User Install » dans le portail Discord (onglet Installation) : {e}", "warning")

    async def ask_from_app(self, user, text: str, where: str) -> str:
        uid = str(user.id)
        if not self.allowed(uid):
            return "⛔ Vous n'êtes pas autorisé à utiliser ce Jarvis."
        from ..assistant import assistant
        try:
            result = await assistant.ask(
                text, source="discord", conversation_id=f"{self.id}:app:{uid}",
                allow_tools=bool(self.trusted(uid)),
                extra_context=f"Demande envoyée par {user.name} depuis {where} (commande Discord).")
        except Exception as e:
            self.log(f"Commande Discord : {e}", "error")
            return f"⚠️ Erreur : {e}"
        self.log(f"Commande Discord de {user.name}")
        return result["reply"]

    async def test(self) -> str:
        me = await self._api("GET", "/users/@me")
        await self._load_application()
        msg = f"Connecté : application {me['username']} (id {me['id']})."
        if self.owner_id:
            msg += f" Propriétaire reconnu (id {self.owner_id}) : accès complet aux outils."
        if self.c("user_app", True):
            msg += " Utilisez le bouton « Ajouter à mon compte Discord »."
        return msg

    # -- connexion (gateway) -------------------------------------------------------------------
    async def start(self) -> None:
        try:
            await self._load_application()
        except Exception as e:
            self.status = f"erreur : {e}"
            self.log(f"Application Discord : {e}", "error")
            return
        if not self.c("auto_reply") and not self.c("user_app", True):
            self.status = "actif (envoi uniquement)"
            return
        try:
            import discord
            from .discord_app import build_tree
        except ImportError:
            self.status = "actif (installez discord.py pour les commandes et réponses auto)"
            return
        intents = discord.Intents.default()
        if self.c("auto_reply"):
            intents.message_content = True          # intent privilégié : à activer dans le portail
        client = discord.Client(intents=intents)
        tree = build_tree(client, self) if self.c("user_app", True) else None
        integ = self

        @client.event
        async def on_ready():
            if tree is not None:
                try:
                    synced = await tree.sync()
                    integ.log(f"{len(synced)} commande(s) Discord synchronisée(s)")
                except Exception as e:
                    integ.log(f"Synchronisation des commandes : {e}", "error")
            integ.status = f"connecté ({client.user})" + (" · /jarvis actif" if tree else "")
            integ.log(f"Connecté à Discord : {client.user}")

        @client.event
        async def on_message(message):
            if not integ.c("auto_reply") or message.author == client.user or message.author.bot:
                return
            is_dm = isinstance(message.channel, discord.DMChannel)
            if not is_dm and client.user not in message.mentions:
                return
            text = message.content.replace(f"<@{client.user.id}>", "").strip()
            async with message.channel.typing():
                reply = await integ.handle_incoming(str(message.author.id), text, message.author.name)
            if reply:
                for chunk in _chunks(reply, 1900):
                    await message.channel.send(chunk)

        self._client = client
        self._task = asyncio.create_task(self._run(client))
        self.status = "connexion…"

    async def _run(self, client) -> None:
        try:
            await client.start(self.c("bot_token"))
        except Exception as e:
            msg = str(e)
            if "privileged intent" in msg.lower() or "PrivilegedIntentsRequired" in type(e).__name__:
                msg = "activez « Message Content Intent » dans le portail Discord (onglet Bot)"
            self.status = f"erreur : {msg}"
            self.log(f"Gateway Discord : {msg}", "error")

    async def stop(self) -> None:
        if self._client:
            await self._client.close()
        if self._task:
            self._task.cancel()
        self.status = "arrêté"


def _chunks(text: str, size: int):
    for i in range(0, max(len(text), 1), size):
        yield text[i:i + size]
