"""Routes des initiatives (briefing du matin, échéances) et de la mémoire automatique."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from . import auth, initiatives, llm, memauto
from .db import db

router = APIRouter()
Auth = Depends(auth.require_auth)


@router.get("/api/initiatives")
async def overview(who: str = Auth):
    return initiatives.overview()


@router.post("/api/initiatives/briefing/test")
async def briefing_test(who: str = Auth):
    """Bouton « Tester maintenant » : le briefing est préparé et annoncé tout de suite (PC, téléphone, panel)."""
    try:
        return await initiatives.briefing(announce=True)
    except llm.OllamaError as e:
        raise HTTPException(502, f"Erreur Ollama : {e}")


@router.post("/api/memories/forget-auto")
async def forget_auto(who: str = Auth):
    """Supprime tous les souvenirs appris seuls par Jarvis (les souvenirs ajoutés à la main restent)."""
    from .assistant import load_memories, save_memories
    items = load_memories()
    auto = [m for m in items if m.get("auto")]
    for m in auto:
        memauto.forgotten(m["fact"])
    save_memories([m for m in items if not m.get("auto")])
    db.log("memoire", f"{len(auto)} souvenir(s) automatique(s) supprimé(s) depuis le panel")
    return {"ok": True, "removed": len(auto)}
