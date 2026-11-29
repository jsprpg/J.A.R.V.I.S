"""Rapports journaliers : statistiques de tokens, activité, résumé IA, envoi automatique."""
from __future__ import annotations

import asyncio
from collections import Counter
from datetime import date, datetime, timedelta
from typing import Any

from .config import config
from .db import db
from .integrations import manager

SOURCE_LABELS = {
    "client": "Client PC (voix)", "panel": "Panel web", "api": "API", "report": "Rapports",
    "email": "E-mail", "discord": "Discord", "whatsapp": "WhatsApp", "instagram": "Instagram",
    "messenger": "Messenger", "telegram": "Telegram", "slack": "Slack", "webhook": "Webhook",
    "mail_report": "Rapport des e-mails", "analyse": "Analyses d'e-mails",
    "files": "Lecture de fichiers",
}


def _fmt(n: int | float | None) -> str:
    return f"{int(n or 0):,}".replace(",", " ")


def collect_stats(day: str) -> dict[str, Any]:
    usage = db.usage_for_day(day)
    msgs = db.messages_for_day(day)
    events = db.events(500, day)
    prev_day = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
    prev = db.usage_for_day(prev_day)
    user_msgs = [m for m in msgs if m["role"] == "user"]
    return {
        "day": day,
        "requests": usage["requests"],
        "prompt_tokens": usage["prompt_tokens"],
        "completion_tokens": usage["completion_tokens"],
        "total_tokens": usage["total_tokens"],
        "avg_ms": usage["avg_ms"],
        "previous_total_tokens": prev["total_tokens"],
        "by_source": usage["by_source"],
        "by_model": usage["by_model"],
        "by_hour": usage["by_hour"],
        "conversations": len({m["conversation_id"] for m in msgs}),
        "user_messages": len(user_msgs),
        "messages_by_source": dict(Counter(m["source"] for m in user_msgs)),
        "errors": sum(1 for e in events if e["level"] == "error"),
        "events": len(events),
        "cumulative_tokens": db.usage_totals()["total_tokens"],
    }


def render_markdown(stats: dict[str, Any], summary: str | None) -> str:
    d = datetime.fromisoformat(stats["day"])
    name = config.data.get("assistant_name", "Jarvis")
    delta = stats["total_tokens"] - stats["previous_total_tokens"]
    trend = (f"{'+' if delta >= 0 else ''}{_fmt(delta)} par rapport à la veille"
             if stats["previous_total_tokens"] else "pas de donnée la veille")
    lines = [
        f"# Rapport journalier {name} — {d.strftime('%d/%m/%Y')}",
        "",
        "## Consommation de tokens",
        f"- Total : **{_fmt(stats['total_tokens'])} tokens** ({trend})",
        f"- Entrée (prompt) : {_fmt(stats['prompt_tokens'])}",
        f"- Générés (réponse) : {_fmt(stats['completion_tokens'])}",
        f"- Requêtes au modèle : {_fmt(stats['requests'])} — temps moyen {stats['avg_ms'] / 1000:.1f} s",
        f"- Cumul depuis l'installation : {_fmt(stats['cumulative_tokens'])} tokens",
        "",
    ]
    if stats["by_source"]:
        lines += ["## Par source", "", "| Source | Requêtes | Tokens |", "|---|---:|---:|"]
        for s in stats["by_source"]:
            tot = (s["prompt_tokens"] or 0) + (s["completion_tokens"] or 0)
            lines.append(f"| {SOURCE_LABELS.get(s['source'], s['source'])} | {s['requests']} | {_fmt(tot)} |")
        lines.append("")
    if stats["by_model"]:
        lines += ["## Par modèle", "", "| Modèle | Requêtes | Tokens |", "|---|---:|---:|"]
        for m in stats["by_model"]:
            tot = (m["prompt_tokens"] or 0) + (m["completion_tokens"] or 0)
            lines.append(f"| {m['model']} | {m['requests']} | {_fmt(tot)} |")
        lines.append("")
    lines += [
        "## Activité",
        f"- Conversations : {stats['conversations']}",
        f"- Demandes reçues : {stats['user_messages']}",
    ]
    if stats["messages_by_source"]:
        lines.append("- Canaux : " + ", ".join(f"{SOURCE_LABELS.get(k, k)} ({v})"
                                               for k, v in stats["messages_by_source"].items()))
    if stats["by_hour"]:
        peak = max(stats["by_hour"], key=lambda h: h["tokens"] or 0)
        lines.append(f"- Heure la plus active : {peak['hour']:02d}h ({_fmt(peak['tokens'])} tokens)")
    lines.append(f"- Erreurs : {stats['errors']}")
    if summary:
        lines += ["", "## Résumé de la journée", "", summary]
    return "\n".join(lines) + "\n"


async def _summarize(day: str) -> str | None:
    msgs = db.messages_for_day(day)
    if not msgs:
        return None
    transcript, size = [], 0
    for m in msgs:
        line = f"[{m['ts'][11:16]} {m['source']}] {'Utilisateur' if m['role'] == 'user' else 'Jarvis'} : {m['content'][:400]}"
        size += len(line)
        if size > 12000:
            transcript.append("(… conversation tronquée)")
            break
        transcript.append(line)
    from .assistant import assistant
    prompt = ("Voici l'historique des échanges de la journée. Rédige un résumé clair en 5 à 10 puces : "
              "sujets abordés, demandes importantes, actions effectuées, éléments à suivre demain. "
              "Format markdown simple, en français.\n\n" + "\n".join(transcript))
    return await assistant.complete(prompt, source="report")


async def generate_report(day: str | None = None, llm_summary: bool | None = None, send: bool = False) -> dict[str, Any]:
    day = day or date.today().isoformat()
    cfg = config.get("reports")
    use_llm = cfg.get("llm_summary", True) if llm_summary is None else llm_summary
    summary = None
    if use_llm:
        try:
            summary = await _summarize(day)
        except Exception as e:
            db.log("reports", f"Résumé IA impossible : {e}", "error")
    stats = collect_stats(day)          # après le résumé, pour inclure ses propres tokens
    content = render_markdown(stats, summary)
    db.save_report(day, content, stats)
    db.log("reports", f"Rapport du {day} généré")
    errors: list[str] = []
    if send and cfg.get("send_to"):
        errors = await manager.notify(cfg["send_to"], content)
    return {"day": day, "content": content, "stats": stats, "send_errors": errors}


async def scheduler() -> None:
    """Boucle de fond : génère le rapport du jour à l'heure configurée, rattrape la veille si besoin."""
    await asyncio.sleep(5)
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    if config.get("reports").get("enabled") and not db.report(yesterday) and db.usage_for_day(yesterday)["requests"]:
        try:
            await generate_report(yesterday)
        except Exception as e:
            db.log("reports", f"Rattrapage du rapport impossible : {e}", "error")
    while True:
        try:
            cfg = config.get("reports")
            now = datetime.now()
            today = now.date().isoformat()
            due = now.hour * 60 + now.minute >= int(cfg.get("hour", 23)) * 60 + int(cfg.get("minute", 55))
            if cfg.get("enabled") and due and cfg.get("last_auto") != today:
                config.update({"reports": {"last_auto": today}})   # marqué avant : jamais d'envoi en double
                rep = await generate_report(today, send=True)
                if rep["send_errors"]:
                    db.log("reports", "Envoi partiel : " + " ; ".join(rep["send_errors"]), "warning")
        except Exception as e:
            db.log("reports", f"Planificateur : {e}", "error")
        await asyncio.sleep(30)
