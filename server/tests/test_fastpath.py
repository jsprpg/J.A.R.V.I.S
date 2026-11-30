"""Réponses instantanées : les ordres simples sont reconnus, tout le reste part à l'IA."""
import asyncio

import pytest

from jarvis_server import apps, fastpath, meteo, timers
from jarvis_server.config import config

CASES = [
    ("Quelle heure est-il ?", "texte"),
    ("Jarvis, il est quelle heure", "texte"),
    ("On est quel jour aujourd'hui ?", "texte"),
    ("Mets en pause", "device_media"),
    ("pause", "device_media"),
    ("Jarvis, mets la musique en pause s'il te plaît", "device_media"),
    ("Reprends la musique", "device_media"),
    ("Musique suivante", "device_media"),
    ("Passe à la chanson suivante", "device_media"),
    ("Chanson précédente", "device_media"),
    ("Monte le son de 3 crans", "device_media"),
    ("Baisse le volume un peu", "device_media"),
    ("Plus fort", "device_media"),
    ("Coupe le son", "device_media"),
    ("Arrête la musique", "device_media"),
    ("Mets un minuteur de 10 minutes", "timer_create"),
    ("Lance un chrono de 1h30", "timer_create"),
    ("Ouvre l'application Calculatrice", "device_open_app"),
    ("Itinéraire à pied vers la tour Eiffel", "app_action"),
    ("Emmène-moi à la plage avec Waze", "app_action"),
    ("Mets Get Lucky sur YouTube Music", "app_action"),
    # minuteurs, alarmes, rappels
    ("Annule le minuteur", "timer_cancel"),
    ("Annule tous les minuteurs", "timer_cancel"),
    ("Combien de temps reste-t-il sur le minuteur ?", "timer_list"),
    ("Mets le minuteur en pause", "timer_pause"),
    ("Reprends le minuteur", "timer_pause"),
    ("Réveille-moi à 7 h", "timer_create"),
    ("Réveille-moi demain à 6 h 30", "timer_create"),
    ("Mets une alarme à 18 h", "timer_create"),
    ("Rappelle-moi dans 20 minutes de sortir le linge", "timer_create"),
    ("Rappelle-moi de sortir le linge dans une demi-heure", "timer_create"),
    # météo (réponses HTTP simulées), calculs, musique par genre
    ("Quel temps fait-il à Paris ?", "meteo"),
    ("Est-ce qu'il va pleuvoir demain à Lyon ?", "meteo"),
    ("La météo au Havre", "meteo"),
    ("Combien font 12 fois 7 ?", "texte"),
    ("15 % de 80", "texte"),
    ("Mets de la musique", "app_action"),
    ("Mets du jazz", "app_action"),
    # doivent aller à l'IA
    ("Quel temps fait-il à Tokyo pendant les JO de 2028 ?", None),
    ("Quel temps fait-il à Tokyo pendant les vacances ?", None),
    ("Quel temps fait-il ?", None),                     # pas de ville par défaut
    ("Il fait combien dehors ?", None),
    ("Quelle température pour cuire un poulet ?", None),
    ("Annule le minuteur et mets-en un de 5 minutes", None),
    ("Combien de temps reste-t-il ?", None),            # aucun minuteur : question sur autre chose
    ("Rappelle-moi dans 20 minutes de sortir le linge et envoie un SMS à Paul", None),
    ("Rappelle-moi", None),
    ("Réveille-moi dans 10 minutes", None),
    ("Mets du sel", None),
    ("Combien font 3 pommes plus 2 poires ?", None),
    ("Quelle est la température de l'eau ?", None),
    ("Combien de temps reste-t-il avant Noël ?", None),
    ("30/11/2026", None),                               # une date, pas une division
    ("06-12-34-56-78", None),
    ("Quelle heure est-il à Tokyo ?", None),
    ("Mets en pause puis envoie un message à Paul", None),
    ("Stop", None),
    ("Silence", None),
    ("Pourquoi le ciel est bleu ?", None),
    ("Ouvre youtube", None),
    ("Mets un minuteur pour les pâtes", None),
    ("Monte le son et mets la chanson suivante", None),
    ("Appelle maman", None),
]


@pytest.fixture
def fakes(monkeypatch):
    calls = []

    async def client_call(name, args):
        calls.append((name, args))
        return "« Calculatrice » est ouvert sur le PC." if name == "device_open_app" else "Volume monté."

    async def fake_build(args, source):
        return {"url": "https://exemple.test", "label": str(args)}

    async def fake_timer(name, args, source="api"):
        return "Programmé : " + str(args)

    monkeypatch.setattr(apps, "build", fake_build)
    monkeypatch.setattr(timers, "call_tool", fake_timer)
    _meteo_simulee(monkeypatch)
    monkeypatch.setattr(timers, "_items", [])
    monkeypatch.setattr(timers, "_loaded", True)
    monkeypatch.setitem(config.data, "weather_city", "")
    return calls, client_call


# ----- météo : réponses Open-Meteo simulées, jamais de réseau dans les tests ----------------------------------------
PREVISIONS = {
    "current": {"temperature_2m": 6.4, "apparent_temperature": 3.9, "weather_code": 3, "precipitation": 0.0},
    "daily": {"time": ["2026-11-30", "2026-12-01", "2026-12-02"], "weather_code": [3, 61, 0],
              "temperature_2m_max": [7.6, 9.2, 11.0], "temperature_2m_min": [2.1, 4.0, 5.0],
              "precipitation_probability_max": [10, 70, 5], "precipitation_sum": [0.0, 3.2, 0.0]},
}


def _meteo_simulee(monkeypatch, fail: bool = False) -> list:
    requetes = []

    async def fake_get(url, params):
        requetes.append((url, dict(params)))
        if fail:
            raise meteo.httpx.ConnectError("hors ligne")
        if "geocoding" in url:
            if params["name"].lower() == "nullepart":
                return {"generationtime_ms": 0.1}
            return {"results": [{"name": params["name"], "latitude": 45.76, "longitude": 4.83}]}
        return PREVISIONS

    monkeypatch.setattr(meteo, "_get", fake_get)
    monkeypatch.setattr(meteo, "_geo_cache", {})
    monkeypatch.setattr(meteo, "_fc_cache", {})
    return requetes


@pytest.mark.parametrize("text,want", CASES)
def test_reconnaissance(text, want, fakes):
    calls, client_call = fakes
    ctx = {"actions": []}
    r = asyncio.run(fastpath.answer(text, "mobile", ctx, ["device_media", "device_open_app"], client_call))
    got = None if r is None else (r["tools_used"][0] if r["tools_used"] else "texte")
    assert got == want, (text, r)


def test_arguments(fakes):
    calls, client_call = fakes
    ctx = {"actions": []}
    asyncio.run(fastpath.answer("Itinéraire à pied vers la tour Eiffel", "mobile", ctx, [], client_call))
    assert "'mode': 'pied'" in ctx["actions"][0]["label"] and "la tour Eiffel" in ctx["actions"][0]["label"]
    asyncio.run(fastpath.answer("Monte le son de 3 crans", "mobile", {}, ["device_media"], client_call))
    assert calls[-1] == ("device_media", {"action": "volume_plus", "fois": 3})


def test_desactive(fakes, monkeypatch):
    from jarvis_server.config import config
    monkeypatch.setitem(config.data, "fast_intents", False)
    assert asyncio.run(fastpath.answer("Quelle heure est-il ?", "panel", {})) is None


def test_sans_appareil_pas_de_media(fakes):
    """Depuis le panel (pas d'appareil), « pause » part à l'IA."""
    assert asyncio.run(fastpath.answer("pause", "panel", {}, [], None)) is None


def test_appli_introuvable(fakes):
    async def absent(name, args):
        return "Application « Truc » introuvable sur ce PC."
    r = asyncio.run(fastpath.answer("Ouvre l'application Truc", "client", {}, ["device_open_app"], absent))
    assert "ne trouve pas" in r["reply"]


def _ask(text, source="mobile", ctx=None, names=None, client_call=None):
    return asyncio.run(fastpath.answer(text, source, {} if ctx is None else ctx, names or [], client_call))


# ----- météo ---------------------------------------------------------------------------------------------------------
def test_meteo_reponses(fakes):
    r = _ask("Quel temps fait-il à Lyon ?")
    assert r["reply"] == ("À Lyon, 6 degrés et ciel couvert en ce moment. Aujourd'hui, entre 2 et 8 degrés, "
                          "sans pluie prévue.")
    assert _ask("Est-ce qu'il va pleuvoir demain à Lyon ?")["reply"].startswith("Oui, il risque de pleuvoir demain")
    assert _ask("Est-ce qu'il va pleuvoir après-demain à Lyon ?")["reply"].startswith("Non, pas de pluie prévue")
    assert _ask("Quel temps fera-t-il demain à Lyon ?")["reply"] == \
        "Demain à Lyon : pluie faible, entre 4 et 9 degrés, pluie probable."
    assert _ask("La météo au Havre")["reply"].startswith("Au Havre, 6 degrés")


def test_meteo_seulement_la_ville(fakes, monkeypatch):
    """Seul le nom de la ville part sur Internet, jamais la phrase entière."""
    requetes = _meteo_simulee(monkeypatch)
    _ask("Jarvis, quel temps fait-il à Saint-Étienne s'il te plaît ?")
    geo, prev = requetes
    assert geo[1] == {"name": "Saint-Étienne", "count": 1, "language": "fr", "format": "json"}
    assert "name" not in prev[1] and prev[1]["latitude"] == 45.76


def test_meteo_ville_par_defaut(fakes, monkeypatch):
    monkeypatch.setitem(config.data, "weather_city", "Lyon")
    assert _ask("Il fait combien dehors ?")["reply"] == "Il fait 6 degrés à Lyon, ressenti 4."
    assert _ask("Quel temps fait-il ?")["tools_used"] == ["meteo"]


def test_meteo_repli_vers_l_ia(fakes, monkeypatch):
    """Réseau coupé ou ville inconnue : la question part à l'IA."""
    assert _ask("Quel temps fait-il à Nullepart ?") is None
    requetes = _meteo_simulee(monkeypatch, fail=True)
    assert _ask("Quel temps fait-il à Lyon ?") is None and requetes
    requetes.clear()
    assert _ask("Quel temps fait-il à Tokyo pendant les JO de 2028 ?") is None and not requetes


# ----- calculs -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("text,want", [
    ("Combien font 12 fois 7 ?", "Ça fait 84."),
    ("15 % de 80", "Ça fait 12."),
    ("Combien fait 2,5 plus 3 ?", "Ça fait 5,5."),
    ("Calcule 100 divisé par 3", "Ça fait 33,3333."),
    ("Combien font trois fois quatre", "Ça fait 12."),
    ("Racine carrée de 144", "Ça fait 12."),
    ("2 puissance 10", "Ça fait 1024."),
    ("10 divisé par 0", "On ne peut pas diviser par zéro."),
    ("Combien font 12 x 7 moins 4 ?", "Ça fait 80."),
])
def test_calculs(text, want, fakes):
    assert _ask(text)["reply"] == want


def test_calcul_sans_eval(fakes):
    """Rien d'autre que des nombres et des opérations : pas de code exécuté, pas de puissance démesurée."""
    assert _ask("Combien font 9 puissance 9 puissance 9 ?") is None
    assert _ask("__import__('os') plus 1") is None


# ----- minuteurs, alarmes et rappels (vrais minuteurs, dossier de données temporaire) ---------------------------------
@pytest.fixture
def vrais_minuteurs(monkeypatch):
    monkeypatch.setattr(timers, "_items", [])
    monkeypatch.setattr(timers, "_loaded", True)


def _scenario(steps):
    """Exécute dans une même boucle : (fonction de préparation | phrase) → réponses des phrases."""
    async def run():
        out = []
        for s in steps:
            if callable(s):
                s()
            else:
                r = await fastpath.answer(s, "mobile", {}, [], None)
                out.append(r and r["reply"])
        return out
    return asyncio.run(run())


def test_minuteur_restant_pause_annule(vrais_minuteurs):
    r = _scenario([lambda: timers.create(duration="10 min"), "Combien de temps reste-t-il ?",
                   "Mets le minuteur en pause", "Mets le minuteur en pause", "Reprends le minuteur",
                   "Annule le minuteur", "Annule le minuteur"])
    assert r[0].startswith("Il reste 9 minutes") or r[0] == "Il reste 10 minutes."
    assert r[1].startswith("Minuteur en pause, il reste") and r[2] == "Le minuteur est déjà en pause."
    assert r[3].startswith("Minuteur relancé")
    assert r[4] == "Minuteur annulé." and r[5] == "Aucun minuteur en cours."
    assert not timers.items()


def test_plusieurs_minuteurs(vrais_minuteurs):
    r = _scenario([lambda: timers.create(duration="10 min", label="pâtes"), lambda: timers.create(duration="3 min"),
                   "Annule le minuteur", "Mets le minuteur en pause", "Combien de temps reste-t-il ?",
                   "Annule tous les minuteurs"])
    assert r[0] is None and r[1] is None                # lequel ? l'IA demande
    assert "sur « pâtes »" in r[2] and " et " in r[2]
    assert r[3] == "2 minuteurs annulés." and not timers.items()


def test_arrete_la_sonnerie(vrais_minuteurs):
    def sonne():
        t = timers.create(duration="1 min")
        t.update(status="sonne", ringing=True)
    r = _scenario([sonne, "Arrête le minuteur"])
    assert r == ["Sonnerie arrêtée."] and not timers.items()


def test_alarme_et_rappel_reels(vrais_minuteurs):
    from datetime import date, timedelta
    r = _scenario(["Réveille-moi demain à 6 h 30", "Rappelle-moi dans 20 minutes de sortir le linge",
                   "Mets une alarme à 8 h du soir"])
    assert r[0] == "Réveil programmé demain à 6 h 30."
    assert r[1] == "Rappel programmé dans 20 minutes : sortir le linge."
    reveil, rappel, alarme = timers._items[:3]           # dans l'ordre de création
    assert reveil["kind"] == "alarme" and reveil["time"] == "06:30" and reveil["label"] == "Réveil"
    assert reveil["date"] == (date.today() + timedelta(days=1)).isoformat()
    assert rappel["kind"] == "minuteur" and rappel["duration"] == 1200 and rappel["say"] == "Rappel : sortir le linge."
    assert alarme["time"] == "20:00"


def test_musique_par_genre(fakes):
    ctx = {"actions": []}
    asyncio.run(fastpath.answer("Mets du jazz", "mobile", ctx, [], None))
    assert "'action': 'rechercher'" in ctx["actions"][0]["label"] and "'cible': 'jazz'" in ctx["actions"][0]["label"]
    assert asyncio.run(fastpath.answer("Mets du jazz", "panel", {}, [], None)) is None
