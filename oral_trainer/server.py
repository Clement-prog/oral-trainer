"""API HTTP JSON (bibliothèque standard `http.server`) — `docs/ARCHITECTURE.md` §4.6.

Socle (tâche #4) : santé, référentiel, moteurs, sessions, apprenants/progression,
création de séance et tours de simulation via le moteur de la session.
Parcours 5 phases (tâche #5) : onboarding adaptatif, cadrage, démarrage de simulation,
évaluation /20 (`scoring.py`, 409 si déjà évaluée), ancrage 90 s et progression Shu-Ha-Ri.

Lancement : `python3 -m oral_trainer.server --port 8765` (127.0.0.1, à la demande).
"""
from __future__ import annotations

import argparse
import json
import logging
import mimetypes
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

from . import __version__, ancrage, cadrage, debrief as debriefing, onboarding, scoring, simulation
from .analyse import compter_bequilles, mots
from .config import DEFAULT_HOST, DEFAULT_PORT, MAX_BODY_BYTES, WEB_DIR
from .engines import MOTEURS, EngineError, SimContext, Turn, get_engine, lister_moteurs
from .parametres import PRESSION_LIBELLES, PRESSION_PAR_MODULE, PRESSIONS, PROFIL_PAR_MODULE, TRAME_PAR_MODULE
from .referentiel import Referentiel, charger_referentiel
from .sessions import SessionStore
from .storage import ConflitError, Storage

logger = logging.getLogger("oral_trainer.server")

EXTENSIONS_STATIQUES = {".html", ".css", ".js", ".svg", ".png", ".ico", ".webmanifest"}
MODELE_RE = re.compile(r"^[\w.:/\-]{1,100}$")
ENJEU_MIN, ENJEU_MAX = 10, 280
TEXTE_MAX = 5000
EN_TETES_SECURITE = {
    "Content-Security-Policy": "default-src 'self'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


class ApiError(Exception):
    def __init__(self, status: int, message: str, **extra):
        super().__init__(message)
        self.status, self.message, self.extra = status, message, extra


class App:
    """État applicatif partagé ; dépendances injectables pour les tests."""

    def __init__(self, storage: Storage, sessions: SessionStore | None = None,
                 referentiel: Referentiel | None = None, engine_factory=get_engine, web_dir: Path = WEB_DIR):
        self.storage = storage
        self.sessions = sessions or SessionStore()
        self.referentiel = referentiel or charger_referentiel()
        self.engine_factory = engine_factory
        self.web_dir = Path(web_dir)


def _champ_texte(corps: dict, nom: str, *, requis=True, mini=1, maxi=TEXTE_MAX) -> str | None:
    valeur = corps.get(nom)
    if valeur is None and not requis:
        return None
    if not isinstance(valeur, str) or not mini <= len(valeur.strip()) <= maxi:
        raise ApiError(400, f"Champ « {nom} » invalide ({mini}–{maxi} caractères).")
    return valeur.strip()


def _duree(corps: dict) -> int | None:
    duree_ms = corps.get("duree_ms")
    if duree_ms is not None and (not isinstance(duree_ms, int) or isinstance(duree_ms, bool)
                                 or not 0 <= duree_ms <= 3_600_000):
        raise ApiError(400, "Champ « duree_ms » invalide.")
    return duree_ms


def ref_criteres(ref: Referentiel) -> tuple[str, ...]:
    return ref.ids("criteres")


class Handler(BaseHTTPRequestHandler):
    server_version = f"OralTrainer/{__version__}"
    sys_version = ""
    protocol_version = "HTTP/1.1"

    ROUTES = [
        ("GET", r"/api/health", "health"),
        ("GET", r"/api/referentiel", "referentiel"),
        ("GET", r"/api/moteurs", "moteurs"),
        ("POST", r"/api/session", "session_creer"),
        ("GET", r"/api/session", "session_lire"),
        ("DELETE", r"/api/session", "session_supprimer"),
        ("GET", r"/api/apprenants", "apprenants_lister"),
        ("POST", r"/api/apprenants", "apprenant_creer"),
        ("GET", r"/api/apprenants/(?P<pseudo>[^/]+)", "apprenant_lire"),
        ("GET", r"/api/apprenants/(?P<pseudo>[^/]+)/progression", "apprenant_progression"),
        ("POST", r"/api/seances", "seance_creer"),
        ("GET", r"/api/seances/(?P<sid>\d+)", "seance_lire"),
        ("POST", r"/api/seances/(?P<sid>\d+)/tours", "tour_ajouter"),
        ("POST", r"/api/seances/(?P<sid>\d+)/abandon", "seance_abandonner"),
        ("GET", r"/api/onboarding/questions", "onboarding_question"),
        ("POST", r"/api/onboarding", "onboarding_valider"),
        ("GET", r"/api/seances/(?P<sid>\d+)/cadrage", "cadrage"),
        ("POST", r"/api/seances/(?P<sid>\d+)/demarrer", "simulation_demarrer"),
        ("POST", r"/api/seances/(?P<sid>\d+)/evaluation", "evaluation_creer"),
        ("GET", r"/api/seances/(?P<sid>\d+)/evaluation", "evaluation_lire"),
        ("GET", r"/api/seances/(?P<sid>\d+)/ancrage", "ancrage_lire"),
        ("POST", r"/api/seances/(?P<sid>\d+)/ancrage", "ancrage_soumettre"),
    ]
    _COMPILEES = [(m, re.compile(r), n) for m, r, n in ROUTES]

    @property
    def app(self) -> App:
        return self.server.app

    # --- Journalisation : ni corps, ni clé, ni transcription (§5) -------------------------------
    def log_request(self, code="-", size="-"):
        code = getattr(code, "value", code)
        logger.info("%s %s -> %s", self.command, urlsplit(self.path).path, code)

    def log_message(self, format, *args):
        logger.debug("http: %s", self.address_string())

    # --- Réponses --------------------------------------------------------------------------------
    def _envoyer(self, status: int, corps: bytes, type_contenu: str, extra_entetes: dict | None = None):
        self.send_response(status)
        self.send_header("Content-Type", type_contenu)
        self.send_header("Content-Length", str(len(corps)))
        for k, v in {**EN_TETES_SECURITE, **(extra_entetes or {})}.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corps)

    def _json(self, status: int, donnees) -> None:
        corps = json.dumps(donnees, ensure_ascii=False).encode("utf-8")
        self._envoyer(status, corps, "application/json; charset=utf-8", {"Cache-Control": "no-store"})

    def _lire_json(self) -> dict:
        try:
            longueur = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ApiError(400, "En-tête Content-Length invalide.") from None
        if longueur > MAX_BODY_BYTES:
            self.close_connection = True
            raise ApiError(413, "Corps de requête trop volumineux (64 Kio max).")
        brut = self.rfile.read(longueur) if longueur > 0 else b""
        if not brut:
            return {}
        try:
            corps = json.loads(brut.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ApiError(400, "JSON invalide.") from None
        if not isinstance(corps, dict):
            raise ApiError(400, "Un objet JSON est attendu.")
        return corps

    # --- Routage ---------------------------------------------------------------------------------
    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def _dispatch(self, methode: str) -> None:
        chemin = urlsplit(self.path).path
        try:
            chemin_connu = False
            for m, regex, nom in self._COMPILEES:
                correspondance = regex.fullmatch(chemin)
                if correspondance:
                    chemin_connu = True
                    if m == methode:
                        params = {k: unquote(v) for k, v in correspondance.groupdict().items()}
                        corps = self._lire_json() if methode == "POST" else {}
                        status, donnees = getattr(self, f"r_{nom}")(corps, **params)
                        self._json(status, donnees)
                        return
            if chemin_connu:
                raise ApiError(405, "Méthode non autorisée.")
            if methode == "GET" and not chemin.startswith("/api/"):
                self._statique(chemin)
                return
            raise ApiError(404, "Ressource introuvable.")
        except ApiError as e:
            self.close_connection = True  # le corps a pu ne pas être lu
            self._json(e.status, {"erreur": e.message, **e.extra})
        except Exception as e:  # jamais de détail (ni clé, ni trace) côté client ou log
            logger.error("Erreur interne %s sur %s %s", type(e).__name__, methode, chemin)
            self.close_connection = True
            self._json(500, {"erreur": "Erreur interne."})

    def _statique(self, chemin: str) -> None:
        """Sert un fichier de `web/`.

        Formes acceptées : `/` (index), `/static/<fichier>` (liens de index.html) et `/<fichier>`
        (navigateur ou reverse-proxy à préfixe — Caddy `/oral/` retiré — qui demande `styles.css`
        sans `/static/`). Sécurité inchangée : cible résolue obligatoirement sous `web_dir`,
        extensions en liste blanche, aucun segment caché (`.git`, `.env`…)."""
        relatif = unquote(chemin).lstrip("/")
        if relatif.startswith("static/"):
            relatif = relatif.removeprefix("static/")
        if not relatif:
            relatif = "index.html"
        if "\x00" in relatif or any(seg.startswith(".") for seg in relatif.split("/") if seg):
            raise ApiError(404, "Ressource introuvable.")
        racine = self.app.web_dir.resolve()
        cible = (racine / relatif).resolve()
        if (not cible.is_relative_to(racine) or cible.suffix.lower() not in EXTENSIONS_STATIQUES
                or not cible.is_file()):
            raise ApiError(404, "Ressource introuvable.")
        type_contenu = mimetypes.guess_type(cible.name)[0] or "application/octet-stream"
        if type_contenu.startswith("text/") or type_contenu.endswith("javascript"):
            type_contenu += "; charset=utf-8"
        self._envoyer(200, cible.read_bytes(), type_contenu)

    # --- Aides -----------------------------------------------------------------------------------
    def _session(self, requise: bool = True):
        session = self.app.sessions.obtenir(self.headers.get("X-Session"))
        if session is None and requise:
            raise ApiError(401, "Session absente ou expirée : créez-en une via POST /api/session.")
        return session

    def _apprenant(self, pseudo: str) -> dict:
        apprenant = self.app.storage.apprenant_par_pseudo(pseudo)
        if apprenant is None:
            raise ApiError(404, "Apprenant introuvable.")
        return apprenant

    def _seance(self, sid: str) -> dict:
        seance = self.app.storage.seance(int(sid))
        if seance is None:
            raise ApiError(404, "Séance introuvable.")
        return seance

    # --- Routes ----------------------------------------------------------------------------------
    def r_health(self, corps):
        return 200, {"status": "ok", "version": __version__}

    def r_referentiel(self, corps):
        ref = self.app.referentiel.as_dict()
        ref["pressions"] = [{"id": p, "libelle": PRESSION_LIBELLES[p]} for p in PRESSIONS]
        return 200, ref

    def r_moteurs(self, corps):
        return 200, {"moteurs": lister_moteurs()}

    def r_session_creer(self, corps):
        moteur = corps.get("moteur", "simulation")
        if moteur not in MOTEURS:
            raise ApiError(400, f"Moteur inconnu. Valeurs : {', '.join(MOTEURS)}.")
        cle = corps.get("cle_api") or None
        if MOTEURS[moteur].cle_requise:
            if not isinstance(cle, str) or not 8 <= len(cle) <= 512 or any(c.isspace() for c in cle):
                raise ApiError(400, "Clé API requise et valide pour ce moteur.")
        else:
            cle = None  # le moteur local n'en a pas besoin : on ne la conserve pas
        modele = corps.get("modele") or None
        if modele is not None and (not isinstance(modele, str) or not MODELE_RE.fullmatch(modele)):
            raise ApiError(400, "Nom de modèle invalide.")
        session = self.app.sessions.creer(moteur, cle, modele or MOTEURS[moteur].modele_defaut)
        return 201, {"jeton": session.jeton, **session.public()}

    def r_session_lire(self, corps):
        return 200, self._session().public()

    def r_session_supprimer(self, corps):
        session = self._session()
        self.app.sessions.supprimer(session.jeton)
        return 200, {"supprimee": True}

    def r_apprenants_lister(self, corps):
        return 200, {"apprenants": self.app.storage.apprenants()}

    def r_apprenant_creer(self, corps):
        try:
            apprenant, cree = self.app.storage.obtenir_ou_creer_apprenant(corps.get("pseudo"))
        except ValueError as e:
            raise ApiError(400, str(e)) from None
        return (201 if cree else 200), apprenant

    def r_apprenant_lire(self, corps, pseudo):
        return 200, self._apprenant(pseudo)

    def r_apprenant_progression(self, corps, pseudo):
        apprenant = self._apprenant(pseudo)
        storage = self.app.storage
        niveaux = storage.progression(apprenant["id"])
        modules = []
        for module in self.app.referentiel.modules:
            evaluations = storage.evaluations_module(apprenant["id"], module.id)
            niveau = niveaux.get(module.id, "shu")
            modules.append({"module_id": module.id, "nom": module.nom, "niveau": niveau,
                            "notes": [e["total"] for e in evaluations],
                            "recommandation": ancrage.RECOMMANDATIONS[niveau]})
        return 200, {"pseudo": apprenant["pseudo"], "modules": modules,
                     "seances": storage.seances_apprenant(apprenant["id"])}

    def r_seance_creer(self, corps):
        session = self._session()
        ref = self.app.referentiel
        apprenant = self._apprenant(str(corps.get("pseudo", "")))
        module_id = corps.get("module_id")
        if module_id not in ref.ids("modules"):
            raise ApiError(400, "Module inconnu (m1…m6).")
        profil_id = corps.get("profil_id") or PROFIL_PAR_MODULE[module_id]
        if profil_id not in ref.ids("profils"):
            raise ApiError(400, "Profil d'interlocuteur inconnu.")
        pression = corps.get("pression") or PRESSION_PAR_MODULE[module_id]
        if pression not in PRESSIONS:
            raise ApiError(400, "Pression inconnue (bienveillant, exigeant, confrontation).")
        trame_id = corps.get("trame_id") or TRAME_PAR_MODULE[module_id]
        if trame_id not in ref.ids("trames"):
            raise ApiError(400, "Trame inconnue.")
        enjeu = _champ_texte(corps, "enjeu", mini=ENJEU_MIN, maxi=ENJEU_MAX)
        return 201, self._creer_seance(session, apprenant, module_id, profil_id, pression, enjeu, trame_id)

    def _creer_seance(self, session, apprenant, module_id, profil_id, pression, enjeu, trame_id) -> dict:
        seance = self.app.storage.creer_seance(
            apprenant_id=apprenant["id"], module_id=module_id, profil_id=profil_id, pression=pression,
            enjeu=enjeu, trame_id=trame_id, moteur=session.moteur,
            niveau=self.app.storage.niveau(apprenant["id"], module_id),
        )
        session.seance_id = seance["id"]
        return seance

    def r_seance_lire(self, corps, sid):
        seance = self._seance(sid)
        return 200, {**seance, "tours": self.app.storage.tours(seance["id"])}

    def r_seance_abandonner(self, corps, sid):
        seance = self._seance(sid)
        if seance["statut"] != "en_cours":
            raise ApiError(409, "Séance déjà clôturée.")
        return 200, self.app.storage.changer_statut(seance["id"], "abandonnee")

    def r_tour_ajouter(self, corps, sid):
        session = self._session()
        seance = self._seance(sid)
        if seance["statut"] != "en_cours":
            raise ApiError(409, "Séance clôturée : plus aucun tour possible.")
        texte = _champ_texte(corps, "texte")
        duree_ms = _duree(corps)
        historique = [Turn(t["locuteur"], t["texte"], t["tactique"]) for t in self.app.storage.tours(seance["id"])]
        historique.append(Turn("apprenant", texte))
        contexte = SimContext(seance["id"], seance["module_id"], seance["profil_id"], seance["pression"],
                              seance["enjeu"], seance["trame_id"], seance["niveau"])
        try:
            moteur = self.app.engine_factory(session.moteur, cle_api=session.cle_api, modele=session.modele)
            reponse = moteur.reply(contexte, historique)
        except EngineError as e:  # EF-04 : message neutre + bascule proposée, séance conservée
            raise ApiError(502, e.message, bascule=e.bascule) from None
        rangs = self.app.storage.ajouter_tours(seance["id"], [
            {"locuteur": "apprenant", "texte": texte, "duree_ms": duree_ms},
            {"locuteur": "interlocuteur", "texte": reponse.texte, "tactique": reponse.tactique},
        ])
        tours = self.app.storage.tours(seance["id"])
        ref = self.app.referentiel
        cumul = compter_bequilles("\n".join(t["texte"] for t in tours if t["locuteur"] == "apprenant"), ref)
        return 201, {"rang_apprenant": rangs[0], "moteur": session.moteur,
                     "replique": {"rang": rangs[1], "texte": reponse.texte, "tactique": reponse.tactique},
                     "analyse": {"nb_mots": len(mots(texte)), "tics_tour": compter_bequilles(texte, ref),
                                 "tics_cumul": cumul},  # EF-33
                     "fin_suggeree": simulation.fin_suggeree(seance["module_id"], tours)}

    # --- Phase 1 : onboarding adaptatif ------------------------------------------------------------
    def r_onboarding_question(self, corps):
        reponses = dict(parse_qsl(urlsplit(self.path).query))
        try:
            question = onboarding.question_suivante(reponses, self.app.referentiel)
        except onboarding.OnboardingError as e:
            raise ApiError(400, str(e)) from None
        etape = len([k for k in ("q1", "q2", "q2bis", "q3", "q4") if k in reponses]) + 1
        return 200, {"question": question, "etape": etape, "total": onboarding.nombre_questions(reponses),
                     "termine": question is None}

    def r_onboarding_valider(self, corps):
        session = self._session()
        apprenant = self._apprenant(str(corps.get("pseudo", "")))
        try:
            profil = onboarding.resoudre(corps.get("reponses"), self.app.referentiel)
        except onboarding.OnboardingError as e:
            raise ApiError(400, str(e)) from None
        seance = self._creer_seance(session, apprenant, profil.module_id, profil.profil_id, profil.pression,
                                    profil.enjeu, profil.trame_id)
        return 201, {"seance": seance, "profil": profil.as_dict(),
                     "recapitulatif": onboarding.recapitulatif(profil, seance["niveau"], self.app.referentiel)}

    # --- Phase 2 : cadrage ------------------------------------------------------------------------
    def r_cadrage(self, corps, sid):
        return 200, cadrage.construire(self._seance(sid), self.app.referentiel)

    # --- Phase 3 : démarrage de la simulation -----------------------------------------------------
    def r_simulation_demarrer(self, corps, sid):
        seance = self._seance(sid)
        if seance["statut"] != "en_cours":
            raise ApiError(409, "Séance clôturée.")
        tours = self.app.storage.tours(seance["id"])
        if not tours:  # idempotent : la réplique d'ouverture n'est stockée qu'une fois
            self.app.storage.ajouter_tours(seance["id"], [
                {"locuteur": "interlocuteur", "texte": simulation.ouverture(seance), "tactique": "ouverture"}])
            tours = self.app.storage.tours(seance["id"])
        return 200, {"parametres": simulation.parametres(seance["module_id"]), "tours": tours}

    # --- Phase 4 : évaluation /20 -----------------------------------------------------------------
    def r_evaluation_creer(self, corps, sid):
        seance = self._seance(sid)
        storage, ref = self.app.storage, self.app.referentiel
        if seance["statut"] == "evaluee":
            raise ApiError(409, "Séance déjà évaluée.")  # EF-45
        if seance["statut"] != "en_cours":
            raise ApiError(409, "Séance abandonnée : non notée.")  # EF-36
        tours = storage.tours(seance["id"])
        if not any(t["locuteur"] == "apprenant" for t in tours):
            raise ApiError(400, "Aucune prise de parole à évaluer.")
        carte, debrief = debriefing.construire_debrief(seance, tours, ref, self._moteur_debrief())  # EF-40…44
        storage.enregistrer_evaluation(seance["id"], "simulation", carte.notes, carte.tics, debrief)
        storage.changer_statut(seance["id"], "evaluee")
        niveau = self._maj_niveau(seance)
        return 201, {**self._evaluation_vue(seance, storage.evaluations(seance["id"])[0]), "niveau": niveau}

    def _moteur_debrief(self):
        """Moteur de la session (facultative) pour le qualitatif ; None → débrief local (la note ne change pas)."""
        session = self._session(requise=False)
        if session is None:
            return None
        try:
            return self.app.engine_factory(session.moteur, cle_api=session.cle_api, modele=session.modele)
        except (EngineError, ValueError):
            return None

    def _maj_niveau(self, seance: dict) -> dict:
        """EF-54 : recalcul Shu-Ha-Ri après chaque évaluation de simulation."""
        storage = self.app.storage
        avant = storage.niveau(seance["apprenant_id"], seance["module_id"])
        evaluations = storage.evaluations_module(seance["apprenant_id"], seance["module_id"])
        apres = ancrage.nouveau_niveau(avant, [e["total"] for e in evaluations], evaluations[-1])
        storage.definir_niveau(seance["apprenant_id"], seance["module_id"], apres)
        return {"avant": avant, "apres": apres, "recommandation": ancrage.RECOMMANDATIONS[apres]}

    def _evaluation_vue(self, seance: dict, evaluation: dict) -> dict:
        ref = self.app.referentiel
        debrief = json.loads(evaluation["debrief_json"])
        notes = {c.id: evaluation[c.id] for c in ref.criteres}
        return {"seance_id": seance["id"], "total": evaluation["total"], "notes": notes,
                "criteres": [{"id": c.id, "nom": c.nom, "note": notes[c.id], "bareme": c.bareme,
                              **debrief.get("justifications", {}).get(c.id, {})} for c in ref.criteres],
                "tics": json.loads(evaluation["tics_json"]), "debrief": debrief}

    def _evaluation_simulation(self, seance: dict) -> dict:
        evaluation = next((e for e in self.app.storage.evaluations(seance["id"]) if e["type"] == "simulation"), None)
        if evaluation is None:
            raise ApiError(404, "Séance non évaluée : passez par la phase 4.")
        return evaluation

    def r_evaluation_lire(self, corps, sid):
        seance = self._seance(sid)
        return 200, self._evaluation_vue(seance, self._evaluation_simulation(seance))

    # --- Phase 5 : ancrage ------------------------------------------------------------------------
    def r_ancrage_lire(self, corps, sid):
        seance = self._seance(sid)
        evaluation = self._evaluation_simulation(seance)
        notes = {c: evaluation[c] for c in ref_criteres(self.app.referentiel)}
        fait = next((e for e in self.app.storage.evaluations(seance["id"]) if e["type"] == "ancrage"), None)
        return 200, {**ancrage.consigne(notes, self.app.referentiel.trame(seance["trame_id"]).nom,
                                        self.app.referentiel),
                     "resultat": json.loads(fait["debrief_json"]) if fait else None}

    def r_ancrage_soumettre(self, corps, sid):
        seance = self._seance(sid)
        storage, ref = self.app.storage, self.app.referentiel
        evaluation = self._evaluation_simulation(seance)
        if any(e["type"] == "ancrage" for e in storage.evaluations(seance["id"])):
            raise ApiError(409, "Ancrage déjà réalisé pour cette séance.")
        texte = _champ_texte(corps, "texte")
        duree_ms = _duree(corps)
        notes = {c: evaluation[c] for c in ref_criteres(ref)}
        cible = scoring.critere_le_plus_faible(notes)
        apres = ancrage.renoter(cible, texte, duree_ms, seance["module_id"], seance["trame_id"], ref)
        resultat = {"critere": cible, "nom": ref.critere(cible).nom, "avant": notes[cible], "apres": apres,
                    "delta": apres - notes[cible]}
        tics = compter_bequilles(texte, ref)
        storage.enregistrer_evaluation(seance["id"], "ancrage", {**notes, cible: apres}, tics, resultat)  # EF-53
        niveau = storage.niveau(seance["apprenant_id"], seance["module_id"])
        return 201, {**resultat, "tics": tics, "niveau": niveau, "recommandation": ancrage.RECOMMANDATIONS[niveau]}


class OralTrainerServer(ThreadingHTTPServer):
    daemon_threads = True
    # SO_REUSEADDR : relance immédiate malgré les connexions en TIME_WAIT (le serveur ferme en premier).
    # Sous Linux, cela n'autorise PAS deux écouteurs simultanés sur le même port (vérifié par test).
    allow_reuse_address = True

    def __init__(self, adresse: tuple[str, int], app: App):
        self.app = app
        super().__init__(adresse, Handler)


def creer_serveur(app: App, host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> OralTrainerServer:
    return OralTrainerServer((host, port), app)


def main(argv: list[str] | None = None) -> None:
    parseur = argparse.ArgumentParser(description="Oral Trainer — serveur local")
    parseur.add_argument("--host", default=DEFAULT_HOST)
    parseur.add_argument("--port", type=int, default=DEFAULT_PORT)
    parseur.add_argument("--db", default=None, help="chemin SQLite sous le projet (défaut : data/oral_trainer.sqlite)")
    args = parseur.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    serveur = creer_serveur(App(Storage(args.db)), args.host, args.port)
    logger.info("Oral Trainer sur http://%s:%s", *serveur.server_address[:2])
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        serveur.server_close()


if __name__ == "__main__":
    main()
