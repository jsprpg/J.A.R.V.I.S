"""Commandes Discord de Jarvis, installables sur VOTRE COMPTE (« user-installed app »).

Une fois l'application ajoutée à votre profil Discord, ces commandes fonctionnent partout où vous êtes :
messages privés, groupes, et n'importe quel serveur, même ceux où le bot n'est pas présent.

  /jarvis question:<texte> [prive]      pose une question à Jarvis (avec ses outils si vous êtes le propriétaire)
  clic droit > Applications > « Demander à Jarvis »     explique un message et suggère une réponse (visible par vous seul)
  clic droit > Applications > « Répondre avec Jarvis »  Jarvis répond publiquement au message

(Ce module n'utilise pas « from __future__ import annotations » : discord.py lit les annotations des callbacks.)
"""
import discord
from discord import app_commands

INSTALLS = app_commands.AppInstallationType(guild=True, user=True)
CONTEXTS = app_commands.AppCommandContext(guild=True, dm_channel=True, private_channel=True)


def chunks(text: str, size: int = 1900):
    text = text or "…"
    for i in range(0, len(text), size):
        yield text[i:i + size]


def where(interaction: discord.Interaction) -> str:
    if interaction.guild is not None:
        return f"serveur « {interaction.guild.name} »"
    if interaction.guild_id:
        return "un serveur Discord"
    return "une conversation privée Discord"


async def send(interaction: discord.Interaction, text: str, ephemeral: bool) -> None:
    for part in chunks(text):
        await interaction.followup.send(part, ephemeral=ephemeral)


def build_tree(client: discord.Client, integ) -> app_commands.CommandTree:
    tree = app_commands.CommandTree(client)

    @app_commands.describe(question="Votre demande à Jarvis",
                           prive="Réponse visible uniquement par vous (oui par défaut)")
    async def jarvis_command(interaction: discord.Interaction, question: str, prive: bool = True):
        await interaction.response.defer(ephemeral=prive, thinking=True)
        reply = await integ.ask_from_app(interaction.user, question, where(interaction))
        await send(interaction, reply, prive)

    tree.add_command(app_commands.Command(
        name="jarvis", description="Poser une question à Jarvis", callback=jarvis_command,
        allowed_installs=INSTALLS, allowed_contexts=CONTEXTS))

    async def explain_message(interaction: discord.Interaction, message: discord.Message):
        await interaction.response.defer(ephemeral=True, thinking=True)
        prompt = (f"Voici un message Discord de {message.author.display_name} :\n« {message.content or '(sans texte)'} »\n"
                  "Explique-le brièvement si besoin, puis propose une réponse que je pourrais envoyer.")
        reply = await integ.ask_from_app(interaction.user, prompt, where(interaction))
        await send(interaction, reply, True)

    tree.add_command(app_commands.ContextMenu(
        name="Demander à Jarvis", callback=explain_message,
        allowed_installs=INSTALLS, allowed_contexts=CONTEXTS))

    async def answer_message(interaction: discord.Interaction, message: discord.Message):
        await interaction.response.defer(ephemeral=False, thinking=True)
        prompt = (f"Réponds directement, de façon naturelle et concise, à ce message Discord de "
                  f"{message.author.display_name} : « {message.content or '(sans texte)'} ». "
                  "Donne uniquement le texte de la réponse.")
        reply = await integ.ask_from_app(interaction.user, prompt, where(interaction))
        await send(interaction, reply, False)

    tree.add_command(app_commands.ContextMenu(
        name="Répondre avec Jarvis", callback=answer_message,
        allowed_installs=INSTALLS, allowed_contexts=CONTEXTS))

    return tree
