/* Oral Trainer — client web autonome (aucun build, aucune dépendance).
 * Machine à états : accueil → phase1 → phase2 → phase3 → phase4 → phase5 → bilan (docs/ARCHITECTURE.md §4.7).
 * Web Speech API : SpeechRecognition fr-FR (STT) + speechSynthesis (TTS), repli saisie texte (EF-31).
 * La clé API n'est jamais stockée côté client : envoyée une seule fois à POST /api/session (EF-03).
 */
"use strict";

const ECRANS = ["accueil", "phase1", "phase2", "phase3", "phase4", "phase5", "bilan"];
const ORDRE_ONBOARDING = ["q1", "q2", "q2bis", "q3", "q4"];
const LIBELLES_TACTIQUES = {
  ouverture: "ouverture", question_ouverte: "question ouverte", demande_precision: "demande de précision",
  effet_miroir: "effet miroir", interruption: "interruption", silence: "silence tactique",
  objection_prix: "objection prix", preuve_chiffree: "preuve chiffrée exigée", effet_columbo: "effet Columbo",
  ultimatum: "ultimatum", faux_dilemme: "faux dilemme", proces_intention: "procès d'intention",
  cadrage_accusatoire: "cadrage accusatoire",
};

const etat = {
  jeton: null, moteur: "simulation", pseudo: null, referentiel: null, moteurs: [],
  reponses: {}, seance: null, recap: null, sim: null, chrono: null, saisie: null,
  ticsCumul: 0, silences: 0, envoiEnCours: false,
};

/* --- Outils DOM -------------------------------------------------------------------------------- */
const $ = (sel, racine = document) => racine.querySelector(sel);

/** Construit un élément ; le texte passe toujours par textContent (aucune injection HTML). */
function h(tag, attrs = {}, ...enfants) {
  const el = document.createElement(tag);
  for (const [cle, valeur] of Object.entries(attrs || {})) {
    if (valeur === null || valeur === undefined || valeur === false) continue;
    if (cle === "class") el.className = valeur;
    else if (cle.startsWith("on")) el.addEventListener(cle.slice(2), valeur);
    else if (valeur === true) el.setAttribute(cle, "");
    else el.setAttribute(cle, String(valeur));
  }
  for (const enfant of enfants.flat()) {
    if (enfant === null || enfant === undefined || enfant === false) continue;
    el.append(enfant instanceof Node ? enfant : document.createTextNode(String(enfant)));
  }
  return el;
}

function vider(el) { el.replaceChildren(); return el; }
function mmss(s) {
  const t = Math.max(0, Math.round(s));
  return `${String(Math.floor(t / 60)).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}`;
}

/* --- API --------------------------------------------------------------------------------------- */
/* Derrière un reverse-proxy à préfixe (ex. Caddy `/oral/` → 127.0.0.1:8765), un chemin absolu
 * « /api/… » sortirait du préfixe : on résout donc chaque appel relativement au document
 * (`https://hote/oral/` + `api/…` → `https://hote/oral/api/…`). Sans préfixe, rien ne change. */
function urlApi(chemin) {
  return new URL(chemin.replace(/^\/+/, ""), document.baseURI).href;
}

async function api(methode, chemin, corps) {
  const options = { method: methode, headers: {} };
  if (etat.jeton) options.headers["X-Session"] = etat.jeton;
  if (corps !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(corps);
  }
  const reponse = await fetch(urlApi(chemin), options);
  const donnees = await reponse.json().catch(() => ({}));
  if (!reponse.ok) {
    const erreur = new Error(donnees.erreur || `Erreur ${reponse.status}`);
    erreur.status = reponse.status;
    erreur.donnees = donnees;
    throw erreur;
  }
  return donnees;
}

function alerter(message) {
  const el = $("#alerte");
  el.textContent = message;
  el.hidden = !message;
}

/* --- Navigation -------------------------------------------------------------------------------- */
function afficher(nom) {
  alerter("");
  for (const ecran of ECRANS) $(`#ecran-${ecran}`).hidden = ecran !== nom;
  const rang = ECRANS.indexOf(nom);
  for (const li of document.querySelectorAll("#etapes li")) {
    const r = ECRANS.indexOf(li.dataset.ecran);
    li.classList.toggle("faite", r < rang);
    if (r === rang) li.setAttribute("aria-current", "step"); else li.removeAttribute("aria-current");
  }
  const titre = $(`#ecran-${nom} h1, #ecran-${nom} h2`);
  if (titre && nom !== "accueil") titre.focus();
  window.scrollTo(0, 0);
}

/* --- Béquilles (liste issue du référentiel) ---------------------------------------------------- */
function regexBequilles() {
  const liste = (etat.referentiel && etat.referentiel.bequilles) || ["euh", "du coup", "en fait"];
  const motifs = liste.map((b) => b.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).sort((a, b) => b.length - a.length);
  return new RegExp(`(?<![\\p{L}'’])(${motifs.join("|")})(?![\\p{L}])`, "giu");
}
function compterBequilles(texte) { return (texte.match(regexBequilles()) || []).length; }

/** Texte → fragment avec les béquilles surlignées par <mark> (EF-41). */
function surligner(texte) {
  const frag = document.createDocumentFragment();
  let dernier = 0;
  for (const m of texte.matchAll(regexBequilles())) {
    frag.append(texte.slice(dernier, m.index), h("mark", {}, m[0]));
    dernier = m.index + m[0].length;
  }
  frag.append(texte.slice(dernier));
  return frag;
}

/* --- Chronomètre (EF-25, EF-30, EF-51) --------------------------------------------------------- */
class Chrono {
  constructor(el, dureeS, { alerteS = null, decompte = false, surAlerte = null, surFin = null } = {}) {
    Object.assign(this, { el, dureeS, alerteS, decompte, surAlerte, surFin });
    this.debut = null; this.minuterie = null; this.alerte = false; this.fini = false;
    this.rendre(0);
  }
  demarrer() {
    if (this.minuterie) return;
    this.debut = performance.now();
    this.minuterie = setInterval(() => this.tic(), 250);
  }
  ecoule() { return this.debut ? (performance.now() - this.debut) / 1000 : 0; }
  tic() {
    const e = this.ecoule();
    this.rendre(e);
    if (!this.alerte && this.alerteS !== null && e >= this.alerteS) {
      this.alerte = true; this.el.classList.add("alerte"); if (this.surAlerte) this.surAlerte();
    }
    if (!this.fini && e >= this.dureeS) {
      this.fini = true; this.el.classList.add("fini"); if (this.surFin) this.surFin();
    }
  }
  rendre(e) { this.el.textContent = this.decompte ? mmss(this.dureeS - e) : `${mmss(e)} / ${mmss(this.dureeS)}`; }
  arreter() { clearInterval(this.minuterie); this.minuterie = null; }
}

/* --- Saisie vocale + repli texte (EF-31, EF-35) ------------------------------------------------ */
const Reconnaissance = window.SpeechRecognition || window.webkitSpeechRecognition || null;

function creerSaisie(conteneur, { surBrouillon = () => {}, surParole = () => {} } = {}) {
  const zone = h("textarea", { id: `${conteneur.id}-texte`, "aria-label": "Votre réponse",
    placeholder: Reconnaissance ? "Parlez (bouton micro) ou tapez votre réponse…" : "Tapez votre réponse…" });
  const interim = h("p", { class: "interim", "aria-live": "polite" });
  const info = h("p", { class: "aide" });
  const micro = h("button", { type: "button", class: "btn btn-secondaire btn-micro", "aria-pressed": "false" },
    h("span", { class: "voyant", "aria-hidden": "true" }), "Micro");
  let reco = null, actif = false, debutParole = null, dureeMs = 0, vocal = false;

  zone.addEventListener("input", () => surBrouillon(zone.value));

  function arreter() {
    actif = false;
    micro.setAttribute("aria-pressed", "false");
    if (reco) { try { reco.stop(); } catch (_) { /* déjà arrêtée */ } }
    if (debutParole) { dureeMs += performance.now() - debutParole; debutParole = null; }
    interim.textContent = "";
  }

  function basculerTexte(message) {
    arreter();
    micro.hidden = true;
    info.textContent = message;
    zone.focus();
  }

  if (!Reconnaissance) {
    micro.hidden = true;
    info.textContent = "Reconnaissance vocale indisponible dans ce navigateur : mode saisie texte.";
  } else {
    micro.addEventListener("click", () => {
      if (actif) { arreter(); return; }
      reco = new Reconnaissance();
      reco.lang = "fr-FR";
      reco.interimResults = true;
      reco.continuous = true;
      reco.onresult = (ev) => {
        let provisoire = "";
        for (let i = ev.resultIndex; i < ev.results.length; i++) {
          const r = ev.results[i];
          if (r.isFinal) zone.value = `${zone.value} ${r[0].transcript}`.trim();
          else provisoire += r[0].transcript;
        }
        if (!debutParole) debutParole = performance.now();
        surParole();
        interim.textContent = provisoire;
        surBrouillon(`${zone.value} ${provisoire}`);
      };
      reco.onerror = (ev) => {
        if (ev.error === "not-allowed" || ev.error === "service-not-allowed" || ev.error === "audio-capture") {
          basculerTexte("Micro indisponible ou refusé : mode saisie texte activé.");
        }
      };
      reco.onend = () => { if (actif) { try { reco.start(); } catch (_) { arreter(); } } };
      try {
        reco.start();
        actif = true; vocal = true;
        micro.setAttribute("aria-pressed", "true");
      } catch (_) {
        basculerTexte("Impossible de démarrer le micro : mode saisie texte activé.");
      }
    });
  }

  vider(conteneur).append(h("div", { class: "zone-saisie" }, h("div", { class: "actions" }, micro), interim, zone, info));
  return {
    texte: () => zone.value.trim(),
    dureeMs: () => (vocal && dureeMs > 0 ? Math.round(dureeMs) : null),
    reinitialiser() { arreter(); zone.value = ""; dureeMs = 0; vocal = false; surBrouillon(""); },
    arreter,
    focus: () => zone.focus(),
  };
}

/* --- Synthèse vocale de l'interlocuteur (EF-32) ------------------------------------------------ */
function parler(texte, tactique, apres = () => {}) {
  if (!$("#tts").checked || !("speechSynthesis" in window) || tactique === "silence") { apres(); return; }
  window.speechSynthesis.cancel();
  const enonce = new SpeechSynthesisUtterance(texte);
  enonce.lang = "fr-FR";
  enonce.rate = 1;
  enonce.onend = apres;
  enonce.onerror = apres;
  window.speechSynthesis.speak(enonce);
}

/* ===============================================================================================
 * Accueil : pseudonyme + moteur (EF-01…03)
 * =============================================================================================== */
async function initialiser() {
  try {
    const [ref, moteurs] = await Promise.all([api("GET", "/api/referentiel"), api("GET", "/api/moteurs")]);
    etat.referentiel = ref;
    etat.moteurs = moteurs.moteurs;
  } catch (e) {
    alerter("Serveur injoignable : lancez « python3 -m oral_trainer.server ».");
    return;
  }
  const select = $("#moteur");
  for (const m of etat.moteurs) select.append(h("option", { value: m.id, selected: m.defaut }, m.libelle));
  const majCle = () => {
    const m = etat.moteurs.find((x) => x.id === select.value);
    $("#bloc-cle").hidden = !m.cle_requise;
    $("#modele").placeholder = m.modele_defaut ? `Par défaut : ${m.modele_defaut}` : "";
  };
  select.addEventListener("change", majCle);
  majCle();
  $("#form-accueil").addEventListener("submit", demarrerParcours);
  $("#tts").addEventListener("change", () => { if (!$("#tts").checked && "speechSynthesis" in window) speechSynthesis.cancel(); });
  $("#sim-envoyer").addEventListener("click", envoyerTour);
  $("#sim-terminer").addEventListener("click", terminerSimulation);
  $("#sim-abandonner").addEventListener("click", abandonnerSimulation);
}

async function ouvrirSession(moteur, cle, modele) {
  const corps = { moteur };
  if (cle) corps.cle_api = cle;
  if (modele) corps.modele = modele;
  const session = await api("POST", "/api/session", corps);
  etat.jeton = session.jeton;
  etat.moteur = session.moteur;
  const libelle = (etat.moteurs.find((m) => m.id === session.moteur) || {}).libelle || session.moteur;
  $("#moteur-actif").textContent = `Moteur : ${libelle}${session.modele ? ` (${session.modele})` : ""}`;
}

async function demarrerParcours(ev) {
  ev.preventDefault();
  const pseudo = $("#pseudo").value.trim();
  const champCle = $("#cle-api");
  try {
    const apprenant = await api("POST", "/api/apprenants", { pseudo });
    etat.pseudo = apprenant.pseudo;
    await ouvrirSession($("#moteur").value, champCle.value.trim(), $("#modele").value.trim());
    champCle.value = ""; // la clé ne reste pas dans le DOM
    nouvelleSeance();
  } catch (e) {
    alerter(e.message);
  }
}

/* ===============================================================================================
 * Phase 1 : onboarding adaptatif (EF-10…13, CA-8)
 * =============================================================================================== */
function nouvelleSeance() {
  etat.reponses = {};
  etat.seance = null;
  afficher("phase1");
  poserQuestion();
}

async function poserQuestion() {
  const conteneur = $("#onboarding");
  let donnees;
  try {
    donnees = await api("GET", `/api/onboarding/questions?${new URLSearchParams(etat.reponses)}`);
  } catch (e) { alerter(e.message); return; }
  if (donnees.termine) { await validerOnboarding(); return; }
  const q = donnees.question;
  const enfants = [h("p", { class: "progression-q" }, `Question ${donnees.etape} sur ${donnees.total}`),
    h("h3", { id: "intitule-q" }, q.intitule)];

  if (q.type === "choix") {
    enfants.push(h("ul", { class: "choix", "aria-labelledby": "intitule-q" }, q.options.map((o) =>
      h("li", {}, h("button", { type: "button", onclick: () => repondre(q.id, o.id) },
        o.suggere ? h("span", { class: "badge" }, "Suggéré") : null,
        h("span", { class: "libelle" }, o.libelle),
        o.detail ? h("span", { class: "detail" }, o.detail) : null)))));
  } else {
    const zone = h("textarea", { id: "q4", maxlength: q.max, "aria-describedby": "aide-q4 compteur-q4",
      placeholder: "Obtenir un budget de 40 k€ du COMEX" });
    zone.value = etat.reponses.q4 || "";
    const compteur = h("p", { id: "compteur-q4", class: "compteur-car" });
    const valider = h("button", { type: "button", class: "btn btn-principal" }, "Valider le diagnostic");
    const maj = () => {
      const n = zone.value.trim().length;
      compteur.textContent = `${n} / ${q.max} caractères (minimum ${q.min})`;
      compteur.classList.toggle("invalide", n > 0 && n < q.min);
      valider.disabled = n < q.min || n > q.max;
    };
    zone.addEventListener("input", maj);
    valider.addEventListener("click", () => repondre("q4", zone.value.trim()));
    maj();
    enfants.push(h("p", { id: "aide-q4", class: "aide" }, q.aide), zone, compteur, h("div", { class: "actions" }, valider));
  }
  const repondues = ORDRE_ONBOARDING.filter((k) => k in etat.reponses);
  if (repondues.length) {
    enfants.push(h("div", { class: "actions" }, h("button", { type: "button", class: "btn btn-discret",
      onclick: questionPrecedente }, "← Question précédente")));
  }
  vider(conteneur).append(...enfants);
  const premier = conteneur.querySelector(".choix button, textarea");
  if (premier) premier.focus();
}

function repondre(id, valeur) {
  etat.reponses[id] = valeur;
  poserQuestion();
}

function questionPrecedente() {
  const repondues = ORDRE_ONBOARDING.filter((k) => k in etat.reponses);
  delete etat.reponses[repondues[repondues.length - 1]];
  if (etat.reponses.q2 !== "inconnu") delete etat.reponses.q2bis;
  poserQuestion();
}

async function validerOnboarding() {
  let resultat;
  try {
    resultat = await api("POST", "/api/onboarding", { pseudo: etat.pseudo, reponses: etat.reponses });
  } catch (e) { alerter(e.message); return; }
  etat.seance = resultat.seance;
  etat.recap = resultat.recapitulatif;
  const r = resultat.recapitulatif;
  vider($("#onboarding")).append(
    h("h3", {}, "Votre profil de séance"),
    h("div", { class: "carte" }, h("dl", { class: "recap" },
      h("dt", {}, "Module"), h("dd", {}, r.module.nom),
      h("dt", {}, "Interlocuteur"), h("dd", {}, r.profil.nom, h("span", { class: "detail" }, `Clé de calibrage : ${r.profil.calibrage}`)),
      h("dt", {}, "Pression"), h("dd", {}, r.pression.libelle),
      h("dt", {}, "Enjeu"), h("dd", {}, r.enjeu),
      h("dt", {}, "Trame"), h("dd", {}, r.trame.nom),
      h("dt", {}, "Niveau"), h("dd", {}, h("span", { class: "niveau" }, r.niveau.toUpperCase())))),
    h("div", { class: "actions" },
      h("button", { type: "button", class: "btn btn-principal", onclick: ouvrirCadrage }, "Passer au cadrage"),
      h("button", { type: "button", class: "btn btn-discret", onclick: modifierDiagnostic }, "Modifier mes réponses")));
  $("#onboarding .btn-principal").focus();
}

async function modifierDiagnostic() {
  try { await api("POST", `/api/seances/${etat.seance.id}/abandon`, {}); } catch (_) { /* déjà clôturée */ }
  etat.seance = null;
  delete etat.reponses.q4;
  poserQuestion();
}

/* ===============================================================================================
 * Phase 2 : cadrage & brief 60 s (EF-20…26)
 * =============================================================================================== */
async function ouvrirCadrage() {
  let c;
  try { c = await api("GET", `/api/seances/${etat.seance.id}/cadrage`); } catch (e) { alerter(e.message); return; }
  afficher("phase2");
  const t = c.trame;
  const blocTrame = h("div", { class: "carte" }, h("h3", {}, `Trame : ${t.nom}`), h("p", { class: "detail" }, t.usage));
  if (t.mode === "rappel") blocTrame.append(h("p", {}, t.rappel));
  else blocTrame.append(h("ol", { class: "etapes-trame" }, t.etapes.map((e) => h("li", {}, e))));
  if (t.variante_profil) blocTrame.append(h("p", {}, t.variante_profil));
  blocTrame.append(h("p", { class: "aide" }, "Exemple adapté à votre enjeu :"), h("blockquote", { class: "exemple" }, t.exemple));

  const cartes = [
    h("div", { class: "carte" }, h("h3", {}, `Calibrage : ${c.profil.nom}`),
      h("ul", {}, c.profil.leviers.filter(Boolean).map((l) => h("li", {}, l)))),
    h("div", { class: "carte" }, h("h3", {}, `Pression : ${c.pression.libelle}`),
      h("p", { class: "detail" }, "Tactiques que l'interlocuteur peut employer :"),
      h("ul", {}, c.pression.tactiques.map((x) => h("li", {}, x)))),
  ];
  const vakog = h("div", { class: "carte" }, h("h3", {}, "Repères VAKOG"),
    h("div", { class: "vakog" }, c.vakog.canaux.map((k) => h("div", {}, h("strong", {}, k.nom), k.mots.join(", ")))),
    h("p", { class: "detail" }, c.vakog.equilibre));
  const lexique = h("div", { class: "carte" }, h("h3", {}, "Lexique"),
    h("table", {}, h("thead", {}, h("tr", {}, h("th", { scope: "col" }, "Bannir"), h("th", { scope: "col" }, "Dire plutôt"))),
      h("tbody", {}, c.lexique.substitutions.map((s) => h("tr", {}, h("td", { class: "interdit" }, s.interdit), h("td", {}, s.recommande.join(" / ")))))),
    h("p", {}, c.lexique.regle_negation));
  const extra = [];
  if (c.ratio_ecoute) extra.push(h("p", {}, h("strong", {}, "Ratio cible : "), c.ratio_ecoute));
  if (c.negociation) extra.push(h("ul", {}, Object.values(c.negociation).map((x) => h("li", {}, x))));
  const blocExtra = extra.length ? h("div", { class: "carte" }, h("h3", {}, "Règles tactiques"), ...extra) : null;

  const chronoEl = h("span", { class: "chrono", role: "timer", "aria-live": "off" });
  const notes = h("textarea", { "aria-label": "Notes de préparation (non évaluées, non enregistrées)",
    placeholder: "Vos notes libres : message clé, preuve, prochaine étape…" });
  const lancer = h("button", { type: "button", class: "btn btn-secondaire" }, `Lancer le brief ${c.brief.duree_s} s`);
  const brief = h("div", { class: "carte" }, h("h3", {}, "Brief de préparation"),
    h("p", { class: "detail" }, c.brief.amp), h("div", { class: "actions" }, lancer, chronoEl), notes,
    h("p", { class: "aide" }, "Notes non évaluées et jamais envoyées au serveur."));
  const chrono = new Chrono(chronoEl, c.brief.duree_s, { decompte: true, surFin: () => { chrono.arreter(); $("#go-simulation").focus(); } });
  lancer.addEventListener("click", () => { chrono.demarrer(); notes.focus(); lancer.disabled = true; });

  vider($("#cadrage")).append(blocTrame, h("div", { class: "grille" }, ...cartes), h("div", { class: "grille" }, vakog, lexique),
    blocExtra, brief,
    h("div", { class: "actions" }, h("button", { type: "button", id: "go-simulation", class: "btn btn-principal",
      onclick: () => { chrono.arreter(); demarrerSimulation(); } }, "Démarrer la simulation")));
}

/* ===============================================================================================
 * Phase 3 : simulation vocale (EF-30…36, EF-04)
 * =============================================================================================== */
let finDerniereReplique = null;

function ajouterBulle(tour) {
  const interlocuteur = tour.locuteur === "interlocuteur";
  const bulle = h("li", { class: `bulle ${interlocuteur ? "bulle-interlocuteur" : "bulle-apprenant"}` },
    h("span", { class: "qui" }, interlocuteur ? "Interlocuteur" : "Vous"),
    interlocuteur ? tour.texte : surligner(tour.texte));
  if (interlocuteur && tour.tactique && tour.tactique !== "question_ouverte") {
    bulle.append(h("span", { class: "tactique" }, `Tactique : ${LIBELLES_TACTIQUES[tour.tactique] || tour.tactique}`));
  }
  $("#dialogue").append(bulle);
  bulle.scrollIntoView({ block: "nearest" });
}

function infoSimulation(message, ...actions) {
  const el = $("#sim-info");
  vider(el).append(message, ...actions);
  el.hidden = !message;
}

function majTics(brouillon = "") {
  $("#sim-tics").textContent = String(etat.ticsCumul + compterBequilles(brouillon));
}

async function demarrerSimulation() {
  let donnees;
  try { donnees = await api("POST", `/api/seances/${etat.seance.id}/demarrer`, {}); } catch (e) { alerter(e.message); return; }
  afficher("phase3");
  etat.sim = donnees.parametres;
  etat.ticsCumul = 0;
  etat.silences = 0;
  $("#sim-silences").textContent = "0";
  vider($("#dialogue"));
  infoSimulation("");
  for (const tour of donnees.tours) ajouterBulle(tour);
  etat.ticsCumul = donnees.tours.filter((t) => t.locuteur === "apprenant").reduce((n, t) => n + compterBequilles(t.texte), 0);
  majTics();
  $("#sim-terminer").disabled = !donnees.tours.some((t) => t.locuteur === "apprenant");

  if (etat.chrono) etat.chrono.arreter();
  etat.chrono = new Chrono($("#sim-chrono"), etat.sim.duree_s, {
    alerteS: etat.sim.alerte_s,
    surAlerte: () => infoSimulation("80 % du temps écoulé : allez à l'essentiel."),
    surFin: () => {
      infoSimulation("Temps écoulé. ", h("button", { type: "button", class: "btn btn-principal", onclick: terminerSimulation }, "Terminer et évaluer"));
    },
  });
  etat.chrono.demarrer();
  etat.saisie = creerSaisie($("#sim-saisie"), {
    surBrouillon: majTics,
    surParole: () => {
      if (finDerniereReplique !== null) { // EF-35 : silence plein tenu avant de répondre
        if (performance.now() - finDerniereReplique >= etat.sim.silence_plein_ms) {
          etat.silences += 1;
          $("#sim-silences").textContent = String(etat.silences);
        }
        finDerniereReplique = null;
      }
    },
  });
  const derniere = donnees.tours[donnees.tours.length - 1];
  parler(derniere.texte, derniere.tactique, () => { finDerniereReplique = performance.now(); });
  etat.saisie.focus();
}

async function envoyerTour() {
  const texte = etat.saisie.texte();
  if (!texte) { alerter("Votre réponse est vide."); etat.saisie.focus(); return; }
  if (etat.envoiEnCours) return;
  etat.envoiEnCours = true;
  $("#sim-envoyer").disabled = true;
  etat.saisie.arreter();
  const corps = { texte };
  const duree = etat.saisie.dureeMs();
  if (duree !== null) corps.duree_ms = duree;
  try {
    const r = await api("POST", `/api/seances/${etat.seance.id}/tours`, corps);
    alerter("");
    ajouterBulle({ locuteur: "apprenant", texte });
    ajouterBulle({ locuteur: "interlocuteur", texte: r.replique.texte, tactique: r.replique.tactique });
    etat.ticsCumul = Object.values(r.analyse.tics_cumul).reduce((a, b) => a + b, 0);
    etat.saisie.reinitialiser();
    majTics();
    $("#sim-terminer").disabled = false;
    if (r.fin_suggeree) {
      infoSimulation("Nombre d'échanges prévu atteint. ",
        h("button", { type: "button", class: "btn btn-principal", onclick: terminerSimulation }, "Passer au débrief"));
    }
    parler(r.replique.texte, r.replique.tactique, () => { finDerniereReplique = performance.now(); });
  } catch (e) {
    if (e.status === 502 && e.donnees && e.donnees.bascule) { // EF-04 : séance conservée
      infoSimulation(`${e.message} `, h("button", { type: "button", class: "btn btn-principal", onclick: basculerSimulation },
        "Continuer en simulation locale"));
    } else {
      alerter(e.message);
    }
  } finally {
    etat.envoiEnCours = false;
    $("#sim-envoyer").disabled = false;
  }
}

async function basculerSimulation() {
  try {
    await ouvrirSession("simulation");
    infoSimulation("");
    await envoyerTour();
  } catch (e) { alerter(e.message); }
}

function quitterSimulation() {
  if (etat.chrono) etat.chrono.arreter();
  if (etat.saisie) etat.saisie.arreter();
  if ("speechSynthesis" in window) speechSynthesis.cancel();
}

async function abandonnerSimulation() {
  if (!window.confirm("Abandonner la séance ? Elle ne sera pas notée.")) return;
  quitterSimulation();
  try { await api("POST", `/api/seances/${etat.seance.id}/abandon`, {}); } catch (e) { alerter(e.message); }
  nouvelleSeance();
}

/* ===============================================================================================
 * Phase 4 : débriefing /20 (EF-40…45)
 * =============================================================================================== */
async function terminerSimulation() {
  quitterSimulation();
  let ev;
  try {
    ev = await api("POST", `/api/seances/${etat.seance.id}/evaluation`, {});
  } catch (e) {
    if (e.status === 409) {
      try { ev = await api("GET", `/api/seances/${etat.seance.id}/evaluation`); } catch (e2) { alerter(e2.message); return; }
    } else { alerter(e.message); return; }
  }
  afficher("phase4");
  rendreDebrief(ev);
}

function rendreDebrief(ev) {
  const d = ev.debrief;
  const analyse = d.analyse || {};
  const criteres = h("ol", { class: "criteres" }, ev.criteres.map((c) => {
    const remplie = h("div", { class: "jauge-remplie" });
    remplie.style.width = `${(100 * c.note) / c.bareme}%`; // CSSOM : autorisé par la CSP
    return h("li", {},
      h("div", { class: "critere-entete" }, h("span", {}, c.nom), h("span", {}, `${c.note} / ${c.bareme}`)),
      h("div", { class: "jauge", role: "meter", "aria-valuemin": 0, "aria-valuemax": c.bareme, "aria-valuenow": c.note,
        "aria-label": c.nom }, remplie),
      h("p", {}, c.phrase || ""),
      d.commentaires && d.commentaires[c.id] ? h("p", { class: "detail" }, d.commentaires[c.id]) : null,
      c.verbatim ? h("blockquote", { class: "verbatim" }, surligner(`« ${c.verbatim} »`)) : null);
  }));
  const lignesTics = Object.entries(ev.tics).map(([b, n]) => h("tr", {}, h("td", {}, `« ${b} »`), h("td", {}, String(n))));
  const tics = h("div", { class: "carte" }, h("h3", {}, "Relevé des tics de langage"),
    h("table", {}, h("thead", {}, h("tr", {}, h("th", { scope: "col" }, "Béquille"), h("th", { scope: "col" }, "Occurrences"))),
      h("tbody", {}, lignesTics)),
    h("p", { class: "detail" }, `${analyse.tics_pour_100 ?? 0} tics pour 100 mots · ${analyse.nb_mots ?? 0} mots`
      + (analyse.debit_mpm ? ` · débit ${analyse.debit_mpm} mots/min` : "")
      + (d.ratio_parole !== null && d.ratio_parole !== undefined ? ` · temps de parole ${d.ratio_parole} %` : "")),
    d.verbatims_tics.length ? h("ul", {}, d.verbatims_tics.map((v) => h("li", {}, surligner(v)))) : h("p", {}, "Aucune béquille relevée."));
  const axes = h("div", { class: "carte axes" }, h("h3", {}, "Axes d'amélioration concrets"),
    (d.axes || []).length
      ? h("ol", {}, d.axes.map((a) => h("li", { class: "axe" },
        h("div", { class: "critere-entete" }, h("span", {}, a.nom), h("span", {}, `${a.note} / 4 · +${a.gain_potentiel} pt possible`)),
        h("ul", { class: "constats" }, a.constats.map((c) => h("li", {}, c))),
        h("ul", { class: "actions-axe" }, a.actions.map((x) => h("li", {}, x))),
        h("p", { class: "detail" }, `Exercice : ${a.exercice}`),
        h("p", { class: "detail" }, `Objectif mesurable : ${a.indicateur}`))))
      : h("p", {}, "Aucun critère sous 4/4 : verrouillez ce niveau en montant la pression."),
    (d.points_forts || []).length
      ? h("p", { class: "detail" }, `Points forts à préserver : ${d.points_forts.map((p) => p.nom).join(", ")}.`) : null);
  const reformulations = h("div", { class: "carte" }, h("h3", {}, "3 reformulations d'élite"),
    d.reformulations.map((r) => h("div", { class: "reformulation" },
      r.original ? h("span", { class: "avant" }, r.original) : null,
      h("span", { class: "apres" }, r.reformulation),
      h("span", { class: "detail" }, r.regle))));

  vider($("#debrief")).append(
    h("div", { class: "carte" }, h("div", { class: "score" }, h("span", { class: "score-total" }, String(ev.total)),
      h("span", { class: "score-sur" }, "/ 20")), h("p", {}, d.verdict),
      d.synthese ? h("p", {}, d.synthese) : null,
      d.repli ? h("p", { class: "detail" }, d.repli) : null,
      ev.niveau ? h("p", { class: "detail" }, `Niveau ${ev.niveau.apres.toUpperCase()}`
        + (ev.niveau.avant !== ev.niveau.apres ? ` (avant : ${ev.niveau.avant.toUpperCase()})` : "")) : null),
    h("div", { class: "carte priorite" }, h("h3", {}, `Priorité unique : ${d.priorite.nom}`), h("p", {}, d.priorite.consigne)),
    axes,
    h("div", { class: "carte" }, h("h3", {}, "Grille sur 20"), criteres),
    h("div", { class: "grille" }, tics, reformulations),
    h("div", { class: "actions" },
      h("button", { type: "button", class: "btn btn-principal", onclick: ouvrirAncrage }, "Phase 5 : ancrage 90 s"),
      h("button", { type: "button", class: "btn btn-discret", onclick: ouvrirBilan }, "Passer au bilan")));
}

/* ===============================================================================================
 * Phase 5 : ancrage 90 s (EF-50…53)
 * =============================================================================================== */
async function ouvrirAncrage() {
  let a;
  try { a = await api("GET", `/api/seances/${etat.seance.id}/ancrage`); } catch (e) { alerter(e.message); return; }
  afficher("phase5");
  const conteneur = vider($("#ancrage"));
  conteneur.append(h("div", { class: "carte priorite" }, h("h3", {}, `Critère ciblé : ${a.nom} (${a.note_avant} / 4)`),
    h("p", {}, a.consigne)));
  if (a.resultat) { rendreResultatAncrage(a.resultat); return; }
  const chronoEl = h("span", { class: "chrono", role: "timer" });
  const zone = h("div", { id: "ancrage-saisie" });
  const valider = h("button", { type: "button", class: "btn btn-principal" }, "Valider le micro-exercice");
  conteneur.append(h("div", { class: "actions" }, chronoEl), zone, h("div", { class: "actions" }, valider));
  const saisie = creerSaisie(zone);
  const chrono = new Chrono(chronoEl, a.duree_s, { decompte: true, alerteS: Math.round(a.duree_s * 0.8),
    surFin: () => { saisie.arreter(); chrono.arreter(); valider.focus(); } });
  chrono.demarrer();
  saisie.focus();
  valider.addEventListener("click", async () => {
    const texte = saisie.texte();
    if (!texte) { alerter("Votre réponse est vide."); return; }
    saisie.arreter();
    chrono.arreter();
    const corps = { texte };
    if (saisie.dureeMs() !== null) corps.duree_ms = saisie.dureeMs();
    try {
      const r = await api("POST", `/api/seances/${etat.seance.id}/ancrage`, corps);
      zone.remove(); valider.remove(); chronoEl.remove();
      rendreResultatAncrage(r);
    } catch (e) { alerter(e.message); }
  });
}

function rendreResultatAncrage(r) {
  const signe = r.delta > 0 ? "positif" : r.delta < 0 ? "negatif" : "";
  $("#ancrage").append(
    h("div", { class: "carte" }, h("h3", {}, r.nom),
      h("p", { class: `delta ${signe}` }, `${r.avant} → ${r.apres} (${r.delta > 0 ? "+" : ""}${r.delta})`),
      r.recommandation ? h("p", { class: "detail" }, r.recommandation) : null),
    h("div", { class: "actions" }, h("button", { type: "button", class: "btn btn-principal", onclick: ouvrirBilan }, "Voir le bilan")));
  $("#ancrage .btn-principal").focus();
}

/* ===============================================================================================
 * Bilan : progression Shu-Ha-Ri (EF-55)
 * =============================================================================================== */
async function ouvrirBilan() {
  let p;
  try { p = await api("GET", `/api/apprenants/${encodeURIComponent(etat.pseudo)}/progression`); } catch (e) { alerter(e.message); return; }
  afficher("bilan");
  const courant = etat.seance && etat.seance.module_id;
  const liste = h("ul", { class: "modules" }, p.modules.map((m) => {
    const barres = h("div", { class: "barres", role: "img",
      "aria-label": m.notes.length ? `Notes : ${m.notes.join(", ")} sur 20` : "Aucune note" },
      m.notes.slice(-12).map((n) => { const b = h("span", { class: "barre", title: `${n}/20` }); b.style.height = `${(100 * n) / 20}%`; return b; }));
    return h("li", { class: `carte module-ligne${m.module_id === courant ? " courant" : ""}` },
      h("strong", {}, m.nom), h("span", { class: "niveau" }, m.niveau.toUpperCase()),
      m.notes.length ? barres : h("span", { class: "detail" }, "Pas encore évalué."),
      m.module_id === courant ? h("p", { class: "detail" }, m.recommandation) : null);
  }));
  vider($("#bilan")).append(liste, h("div", { class: "actions" },
    h("button", { type: "button", class: "btn btn-principal", onclick: nouvelleSeance }, "Nouvelle séance")));
}

document.addEventListener("DOMContentLoaded", initialiser);

/* Exposé pour d'éventuels tests navigateur ; aucune donnée sensible. */
window.OralTrainer = { etat, compterBequilles, mmss };
