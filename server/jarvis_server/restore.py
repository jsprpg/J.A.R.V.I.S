"""Restauration d'une sauvegarde, appliquée au démarrage de Jarvis.

Le panel prépare la restauration (archive vérifiée puis extraite dans DATA_DIR/.restore) ; elle est appliquée ici,
au lancement suivant, avant que la configuration et la base ne soient ouvertes : aucun fichier n'est alors utilisé,
rien ne peut réécrire l'ancien état par-dessus. Ce module ne dépend que de la bibliothèque standard (il est appelé
avant le chargement du reste du serveur).
"""
from __future__ import annotations

import json
import os
import re
import shutil
from datetime import datetime
from pathlib import Path, PurePosixPath

STAGING = ".restore"                      # restauration prête, appliquée au prochain démarrage
RESULT = ".restore-result.json"           # compte rendu de la dernière restauration appliquée
MANIFEST = "jarvis-backup.json"           # fiche de la sauvegarde, à la racine de l'archive

# Jamais sauvegardés ni restaurés : caches régénérables, téléchargements, sauvegardes elles-mêmes, et « update »
# (une demande déposée là déclenche le service de mise à jour, exécuté en root sur Linux).
EXCLUDED_TOP = {"backups", "blender", "whisper", "kokoro", "voices", "downloads", "update", STAGING, RESULT}
# Journaux SQLite : un ancien journal à côté d'une base restaurée la corromprait.
SQLITE_SIDE = ("-wal", "-shm", "-journal")


def safe_relpath(name: str) -> PurePosixPath | None:
    """Chemin relatif sûr dans le dossier des données, ou None (absolu, « .. », lecteur, dossier exclu…)."""
    name = (name or "").replace("\\", "/")
    if not name or name.startswith("/") or ":" in name or "\x00" in name:
        return None
    parts = [p for p in name.split("/") if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts):
        return None
    if parts[0] in EXCLUDED_TOP or parts[0].startswith(".restore"):
        return None
    if re.search(r"(-wal|-shm|-journal|\.part|\.tmp)$", parts[-1]):
        return None
    return PurePosixPath(*parts)


def pending(data_dir: Path) -> dict | None:
    """Restauration préparée et pas encore appliquée (fiche info.json), ou None."""
    info = data_dir / STAGING / "info.json"
    if not info.is_file() or not (data_dir / STAGING / "data").is_dir():
        return None
    try:
        return json.loads(info.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def apply_pending(data_dir: Path) -> bool:
    """Applique la restauration préparée, s'il y en a une. Renvoie True si des fichiers ont été remplacés.

    Les fichiers de la sauvegarde remplacent ceux du serveur ; les fichiers créés depuis sont conservés.
    Ne lève jamais d'exception : le compte rendu (réussite ou erreurs) est écrit dans .restore-result.json.
    """
    data_dir = Path(data_dir)
    stage = data_dir / STAGING
    info = pending(data_dir)
    if info is None:
        if stage.exists():                # préparation interrompue : rien d'utilisable
            shutil.rmtree(stage, ignore_errors=True)
        return False
    src_root = stage / "data"
    root = data_dir.resolve()
    restored, errors = 0, []
    for path in sorted(src_root.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        rel = safe_relpath(path.relative_to(src_root).as_posix())
        target = (root / rel) if rel else None
        if target is None or not target.resolve().is_relative_to(root):
            errors.append(f"ignoré : {path.relative_to(src_root).as_posix()}")
            continue
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.suffix == ".db":
                for side in SQLITE_SIDE:
                    side_file = target.with_name(target.name + side)
                    if side_file.exists():
                        side_file.unlink()
            os.replace(path, target)
            restored += 1
        except OSError as e:
            errors.append(f"{rel} : {e}")
    result = {"at": datetime.now().isoformat(timespec="seconds"), "source": info.get("source", ""),
              "safety": info.get("safety", ""), "restored": restored, "errors": errors[:50],
              "ok": not errors, "logged": False}
    try:
        (data_dir / RESULT).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    shutil.rmtree(stage, ignore_errors=True)
    return restored > 0
