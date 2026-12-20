"""Moteur « simulation » : local, sans clé, sans réseau, déterministe (P4, EF-05).

Adapte les répliques au module (m1–m6), au profil psychologique (8 profils),
à la tactique planifiée et à la progression dans l'échange (début / milieu / fin),
sans modifier `planifier_tactique`.
"""
from __future__ import annotations

import random
import re

from ..parametres import planifier_tactique
from ..simulation import TOURS_MAX
from .base import Reply, SimContext, Turn, numero_tour

# Accroche courte de référence par profil (conservée pour compatibilité).
STYLE_PROFIL = {
    "securitaire": "Avant d'aller plus loin, j'ai besoin de garanties. ",
    "econome": "Parlons chiffres. ",
    "orgueilleux": "À mon niveau, je n'ai pas de temps à perdre. ",
    "exclusif": "Ce que vous me décrivez, je l'ai déjà vu ailleurs. ",
    "affectif": "Je vous écoute, mais j'ai besoin de sentir que vous me comprenez. ",
    "pragmatique": "Allons droit au but. ",
    "paranoiaque": "Hmm. ",
    "manipulateur": "Soyons honnêtes entre nous. ",
}

# Accroches par profil et par moment de l'échange (début / milieu / fin).
# Toutes se terminent par une ponctuation forte + espace pour s'enchaîner sans casse.
STYLES_PROFIL: dict[str, dict[str, list[str]]] = {
    "securitaire": {
        "debut": [
            "Avant d'aller plus loin, j'ai besoin de garanties. ",
            "Je veux surtout éviter les mauvaises surprises. ",
        ],
        "milieu": [
            "Sur ce point, quel précédent avez-vous ? ",
            "Comment sécurisez-vous la mise en œuvre ? ",
        ],
        "fin": [
            "Je ne signe rien sans filet de sécurité. ",
            "Avant de valider, rassurez-moi sur le risque réel. ",
        ],
    },
    "econome": {
        "debut": [
            "Parlons chiffres. ",
            "Allons droit sur le retour attendu. ",
        ],
        "milieu": [
            "Rapporté à la marge, ça donne quoi ? ",
            "Comparez cela au coût de l'inaction. ",
        ],
        "fin": [
            "À ce montant, l'arbitrage reste serré. ",
            "Dites-moi où se joue l'équilibre financier. ",
        ],
    },
    "orgueilleux": {
        "debut": [
            "À mon niveau, je n'ai pas de temps à perdre. ",
            "Faites court et montrez que vous maîtrisez le sujet. ",
        ],
        "milieu": [
            "Ne me récitez pas un argumentaire standard. ",
            "Je veux du niveau, pas des généralités. ",
        ],
        "fin": [
            "Vous avez une dernière minute pour être décisif. ",
            "Montrez-moi pourquoi je devrais vous retenir, moi. ",
        ],
    },
    "exclusif": {
        "debut": [
            "Ce que vous me décrivez, je l'ai déjà vu ailleurs. ",
            "J'attends quelque chose qu'on ne trouve pas partout. ",
        ],
        "milieu": [
            "Qu'est-ce qui rend votre approche vraiment singulière ? ",
            "Tout le monde promet ça. Quelle est votre vraie différence ? ",
        ],
        "fin": [
            "Je veux savoir pourquoi c'est rare, pas pourquoi c'est correct. ",
            "En quoi aurions-nous un coup d'avance avec vous ? ",
        ],
    },
    "affectif": {
        "debut": [
            "Je vous écoute, mais j'ai besoin de sentir que vous me comprenez. ",
            "Au-delà du dossier, parlons des personnes concernées. ",
        ],
        "milieu": [
            "Comment mes équipes vont-elles le vivre au quotidien ? ",
            "J'ai besoin de sentir une vraie qualité d'écoute. ",
        ],
        "fin": [
            "Si le courant passe, on peut avancer. ",
            "Avant de décider, dites-moi ce que cela change humainement. ",
        ],
    },
    "pragmatique": {
        "debut": [
            "Allons droit au but. ",
            "Soyons concrets dès la première phrase. ",
        ],
        "milieu": [
            "Restons simples et opérationnels. ",
            "Traduisons ça en faits concrets. ",
        ],
        "fin": [
            "Concluons sur du tangible. ",
            "Il me faut une décision simple et actionnable. ",
        ],
    },
    "paranoiaque": {
        "debut": [
            "Hmm. ",
            "Soyez bref. ",
        ],
        "milieu": [
            "Factuel. ",
            "Source ? ",
        ],
        "fin": [
            "Prouvez-le. ",
            "Pas de promesse. Des faits. ",
        ],
    },
    "manipulateur": {
        "debut": [
            "Soyons clairs entre nous. ",
            "Je vais être très direct avec vous. ",
        ],
        "milieu": [
            "Je note que vous tournez autour du sujet. ",
            "C'est intéressant, mais on sait tous ce que ça veut dire. ",
        ],
        "fin": [
            "Vous avez déjà cédé sur l'essentiel, allons jusqu'au bout. ",
            "À vous de jouer, la balle est clairement dans votre camp. ",
        ],
    },
}

# Banque générique (repli pour tout module non spécialisé ou tactique absente).
BANQUE: dict[str, list[str]] = {
    "question_ouverte": [
        "Comment voyez-vous concrètement la suite, par rapport à « {enjeu} » ?",
        "Qu'est-ce qui vous fait penser que c'est la bonne approche ?",
        "Dans quelle mesure cela change-t-il quelque chose pour moi ?",
    ],
    "demande_precision": [
        "Précisez. Qu'entendez-vous exactement par là ?",
        "C'est flou. Donnez-moi un exemple concret.",
        "Reformulez en une phrase simple, sans jargon.",
    ],
    "effet_miroir": [
        "… {miroir} ?",
        "Pardon, « {miroir} » ?",
    ],
    "interruption": [
        "Je vous arrête tout de suite : où voulez-vous en venir ?",
        "Pardon de vous couper, mais ça ne répond pas à ma question.",
    ],
    "silence": [
        "… (silence de 4 secondes)",
    ],
    "objection_prix": [
        "C'est trop cher. Vos concurrents font la même chose pour moins.",
        "À ce prix-là, je ne vois pas comment le justifier en interne.",
    ],
    "preuve_chiffree": [
        "Vous avez des chiffres ? Sinon c'est du vent.",
        "Combien, exactement, et sur quel délai ?",
    ],
    "effet_columbo": [
        "Ah, juste une dernière chose avant de conclure : il faudrait revoir les conditions de départ.",
        "Avant de nous quitter, un détail me revient : on inclut aussi le suivi sans surcoût, n'est-ce pas ?",
    ],
    "ultimatum": [
        "Vous avez jusqu'à vendredi. Après, c'est non.",
        "C'est oui maintenant ou j'appelle quelqu'un d'autre cet après-midi.",
    ],
    "faux_dilemme": [
        "Soit vous baissez votre prix, soit on arrête là. Choisissez.",
        "En clair, soit vous acceptez mes conditions, soit vous n'êtes pas sérieux.",
    ],
    "proces_intention": [
        "Vous cherchez surtout à placer votre solution, pas à régler mon problème.",
        "Soyons lucides, vous voulez surtout boucler votre trimestre.",
    ],
    "cadrage_accusatoire": [
        "Avouez que votre proposition est bancale depuis le début.",
        "Vous n'avez manifestement pas préparé ce rendez-vous correctement.",
    ],
}

# Banque par module × tactique × phase ("debut" | "milieu" | "fin").
# Les entrées manquantes retombent automatiquement sur `BANQUE`.
BANQUE_MODULES: dict[str, dict[str, dict[str, list[str]]]] = {
    "m1": {  # Réflexe & Improvisation Structurée (BLUF, What/So What/Now What, ADD, AAA)
        "question_ouverte": {
            "debut": [
                "Quelle est votre conclusion en une phrase sur « {enjeu} » ?",
                "Qu'est-ce qu'on doit retenir en priorité là tout de suite ?",
            ],
            "milieu": [
                "Et maintenant, quel impact concret cela a-t-il pour nous ?",
                "Comment résumez-vous ce point en deux phrases maximum ?",
            ],
            "fin": [
                "Quelle action décidez-vous dès demain matin sur « {enjeu} » ?",
                "Pour conclure à chaud, quelle est votre recommandation nette ?",
            ],
        },
        "demande_precision": {
            "debut": [
                "Donnez-moi d'abord le message clé, puis le détail.",
                "Vous partez trop loin : répondez directement à la question.",
            ],
            "milieu": [
                "Et alors ? Qu'est-ce que ça change concrètement ?",
                "Précisez l'exemple : vous restez trop théorique.",
            ],
            "fin": [
                "En une phrase : quelle est la prochaine étape exacte ?",
                "Donnez-moi un seul mot d'ordre clair pour clore le point.",
            ],
        },
        "interruption": {
            "debut": [
                "Stop. Commencez par votre conclusion, pas par l'historique.",
            ],
            "milieu": [
                "Je vous coupe : je n'ai toujours pas entendu la solution.",
                "Pardon, mais vous tournez en rond. Répondez net.",
            ],
            "fin": [
                "On n'a plus le temps. Votre arbitrage en dix secondes ?",
            ],
        },
        "preuve_chiffree": {
            "milieu": [
                "Citez un chiffre ou un fait précis pour appuyer votre réponse.",
            ],
            "fin": [
                "Quel résultat mesurable puis-je répéter en comité tout à l'heure ?",
            ],
        },
        "objection_prix": {
            "milieu": [
                "Sur le papier c'est bien, mais ça coûte combien de temps et d'argent ?",
            ],
            "fin": [
                "Si je dois arbitrer avec zéro budget en plus, que proposez-vous ?",
            ],
        },
        "cadrage_accusatoire": {
            "milieu": [
                "Votre réponse manque de structure, vous improvisez complètement.",
            ],
            "fin": [
                "On vous attendait sur une position claire et vous êtes resté vague.",
            ],
        },
    },
    "m2": {  # Pitch Magnétique & Rupture Schématique (10s / 30s)
        "question_ouverte": {
            "debut": [
                "En dix secondes, qui aidez-vous et quel résultat tangible obtenez-vous ?",
                "Qu'est-ce qui rend votre approche impossible à confondre avec une autre ?",
            ],
            "milieu": [
                "Quelle contrainte concrète évitez-vous exactement à vos clients ?",
            ],
            "fin": [
                "Quelle image concrète voulez-vous que je garde en tête en sortant ?",
                "Pourquoi devrais-je vous rappeler dès demain plutôt qu'un autre ?",
            ],
        },
        "demande_precision": {
            "debut": [
                "Oubliez votre métier : dites-moi le problème exact que vous réglez.",
                "Trop abstrait. Donnez-moi une cible précise et un résultat visible.",
            ],
            "milieu": [
                "À quoi ça ressemble concrètement chez un client, trois mois après ?",
            ],
            "fin": [
                "En une seule phrase mémorable, quelle est votre promesse ?",
                "Retirez les mots creux. Qu'est-ce que j'y gagne vraiment ?",
            ],
        },
        "interruption": {
            "debut": [
                "Stop. J'ai déjà entendu ce titre de poste vingt fois ce matin.",
            ],
            "fin": [
                "Je vous arrête : si je ne retiens qu'une phrase, laquelle ?",
            ],
        },
        "preuve_chiffree": {
            "fin": [
                "Un exemple chiffré en cinq secondes, sinon je passe au stand suivant.",
            ],
        },
        "objection_prix": {
            "fin": [
                "Ça a l'air séduisant, mais quel est le ticket d'entrée pour tester ?",
            ],
        },
    },
    "m3": {  # Découverte Stratégique & Approche Dirigeant (SAMBA, 70/30, langage financier)
        "question_ouverte": {
            "debut": [
                "Qu'avez-vous déjà compris de notre contexte avant de me parler de votre offre ?",
                "Comment reliez-vous « {enjeu} » à nos priorités de marge cette année ?",
            ],
            "milieu": [
                "Dans quelle mesure ce sujet mérite-t-il l'attention de la direction maintenant ?",
                "Comment aborderiez-vous la décision avec le reste du comité ?",
            ],
            "fin": [
                "Si nous avançons, quel arbitrage daté attendez-vous de ma part ?",
                "Quelle question auriez-vous dû me poser dès le début ?",
            ],
        },
        "demande_precision": {
            "debut": [
                "Vous allez trop vite sur votre solution. Qu'est-ce que vous cherchez à valider chez nous ?",
            ],
            "milieu": [
                "Vous parlez opérationnel ; moi je raisonne trésorerie et risque. Précisez.",
                "Qui porte vraiment le budget et qui valide le résultat selon vous ?",
            ],
            "fin": [
                "Soyez exact sur le calendrier et les ressources nécessaires côté interne.",
            ],
        },
        "interruption": {
            "milieu": [
                "Je vous coupe : c'est encore vous qui parlez. Qu'avez-vous retenu de ma situation ?",
                "Évitez la présentation catalogue. Quel est le point d'entrée chez nous ?",
            ],
            "fin": [
                "J'ai une autre réunion dans deux minutes : votre prochaine étape précise ?",
            ],
        },
        "preuve_chiffree": {
            "milieu": [
                "Quel impact attendez-vous sur notre marge ou notre coût du capital ?",
                "Quel délai de retour sur investissement observez-vous chez nos pairs ?",
            ],
            "fin": [
                "Chiffrez le coût de l'inaction sur six mois, sinon je reporte au trimestre prochain.",
            ],
        },
        "objection_prix": {
            "milieu": [
                "Le budget est déjà arbitré pour l'exercice. Comment justifiez-vous une ligne dédiée ?",
            ],
            "fin": [
                "En période de tension sur la trésorerie, pourquoi prioriser cela maintenant ?",
            ],
        },
        "effet_columbo": {
            "fin": [
                "Un détail avant de boucler l'agenda : il faudra aussi convaincre notre directeur financier, seul.",
            ],
        },
    },
    "m4": {  # Influence Indirecte, VAKOG & Cadrage (métaphores, positif, perte évitée)
        "question_ouverte": {
            "debut": [
                "Qu'est-ce qui nous pousse vraiment à bouger plutôt qu'à rester comme aujourd'hui ?",
                "Comment imaginez-vous la situation dans six mois si « {enjeu} » se réalise ?",
            ],
            "milieu": [
                "En quoi ce changement rassure-t-il une équipe déjà très sollicitée ?",
                "Qu'est-ce qu'on risque concrètement à ne rien modifier cette année ?",
            ],
            "fin": [
                "À quoi reconnaîtrons-nous, très vite, que nous avons pris la bonne direction ?",
            ],
        },
        "demande_precision": {
            "debut": [
                "Vous me dites ce qu'il faut éviter. Dites-moi plutôt ce que vous voulez obtenir.",
            ],
            "milieu": [
                "Rendez ça plus concret : donnez-moi une image simple que toute l'équipe comprend.",
                "Qui d'autre a franchi ce cap avec des contraintes proches des nôtres ?",
            ],
            "fin": [
                "Décrivez précisément le premier pas qui ne fait peur à personne.",
            ],
        },
        "interruption": {
            "milieu": [
                "Attendez : vous essayez de me rassurer avec des mots négatifs. Soyez clair et direct.",
            ],
            "fin": [
                "Ne me vendez pas du rêve : montrez-moi ce que je perds si je diffère.",
            ],
        },
        "preuve_chiffree": {
            "milieu": [
                "Donnez-moi un repère concret qui rend l'enjeu tangible pour le terrain.",
            ],
            "fin": [
                "Combien nous coûte vraiment le statu quo chaque mois ?",
            ],
        },
        "objection_prix": {
            "milieu": [
                "J'ai surtout le sentiment d'ajouter un coût pour un bénéfice incertain.",
            ],
            "fin": [
                "Pourquoi engager ce budget aujourd'hui plutôt que d'attendre l'an prochain ?",
            ],
        },
        "proces_intention": {
            "milieu": [
                "Vous utilisez de belles formules pour me faire accepter un risque que je ne veux pas.",
            ],
        },
    },
    "m5": {  # Assertivité & Recadrage sous Tension (CALM, 4 I, débit posé)
        "question_ouverte": {
            "debut": [
                "Qu'est-ce que vous me demandez exactement, et pourquoi maintenant ?",
            ],
            "milieu": [
                "Et vous comptez régler ce déséquilibre comment, sans ralentir l'équipe ?",
            ],
            "fin": [
                "Quelle limite claire posez-vous pour la suite de notre collaboration ?",
            ],
        },
        "demande_precision": {
            "debut": [
                "Vous dites que c'est trop lourd. Soyez précis sur ce qui bloque.",
            ],
            "milieu": [
                "Quel est l'impact réel sur le délai si on garde le rythme actuel ?",
            ],
            "fin": [
                "Qu'est-ce que vous acceptez exactement, et qu'est-ce que vous refusez ?",
            ],
        },
        "interruption": {
            "debut": [
                "Je n'ai pas le temps de discuter votre confort, on a un livrable à tenir.",
            ],
            "milieu": [
                "Arrêtez de tourner autour : c'est oui ou c'est non pour reprendre ce dossier ?",
                "Écoutez, tout le monde fait des efforts ici, ne commencez pas à négocier.",
            ],
            "fin": [
                "Coupez court aux explications. Vous vous engagez ou pas ?",
            ],
        },
        "ultimatum": {
            "milieu": [
                "Soit c'est livré vendredi comme je l'ai demandé, soit je remonte le sujet au-dessus.",
            ],
            "fin": [
                "Décidez maintenant : vous assumez le périmètre complet ou je le confie à quelqu'un d'autre.",
            ],
        },
        "faux_dilemme": {
            "milieu": [
                "En gros, soit vous êtes solidaire de l'équipe, soit vous nous laissez tomber.",
            ],
            "fin": [
                "Choisissez : vous acceptez l'urgence sans discuter ou vous bloquez le projet.",
            ],
        },
        "proces_intention": {
            "milieu": [
                "Vous dites vouloir aider, mais en réalité vous refusez surtout la charge.",
                "Franchement, vous cherchez juste à vous couvrir en cas de retard.",
            ],
            "fin": [
                "Tout ce discours revient à dire que vous n'êtes pas engagé.",
            ],
        },
        "cadrage_accusatoire": {
            "debut": [
                "C'est encore à cause de votre manque d'anticipation qu'on en est là.",
            ],
            "milieu": [
                "Avouez que vous n'avez pas tenu vos engagements de départ.",
            ],
            "fin": [
                "Vous avez créé le problème, maintenant ne me faites pas la leçon.",
            ],
        },
        "preuve_chiffree": {
            "milieu": [
                "Donnez-moi des faits précis sur votre charge, pas un ressenti.",
            ],
        },
    },
    "m6": {  # Négociation Hardball & Défense sous le Feu (POE, BATNA, Columbo, contreparties)
        "question_ouverte": {
            "debut": [
                "Sur « {enjeu} », quelle marge de manœuvre réelle avez-vous pour qu'on avance ?",
            ],
            "milieu": [
                "Qu'est-ce qui compte vraiment pour vous au-delà du prix facial ?",
            ],
            "fin": [
                "Qu'est-ce que vous êtes prêt à poser sur la table pour signer cette semaine ?",
            ],
        },
        "demande_precision": {
            "debut": [
                "Détaillez ce qui justifie ce niveau d'honoraires, ligne par ligne.",
            ],
            "milieu": [
                "Si on enlève cette clause, qu'est-ce qui reste concrètement garanti ?",
            ],
            "fin": [
                "Confirmez-moi votre dernier niveau ferme, sans condition cachée.",
            ],
        },
        "interruption": {
            "milieu": [
                "Je vous coupe : gardez vos arguments de valeur, parlez-moi de remise.",
                "Ne me vendez pas la qualité, tout le monde la promet dans ce secteur.",
            ],
            "fin": [
                "On n'avancera pas si vous ne faites pas un geste immédiat.",
            ],
        },
        "objection_prix": {
            "debut": [
                "Votre devis est 20 % au-dessus de mes deux autres offres. Faites un effort.",
            ],
            "milieu": [
                "Enlevez 15 % et on peut discuter sérieusement du contrat.",
                "À ce tarif, ma direction achats bloque automatiquement le dossier.",
            ],
            "fin": [
                "Un dernier geste sur le prix et je signe dans l'heure.",
            ],
        },
        "preuve_chiffree": {
            "milieu": [
                "Combien économisez-vous réellement si on signe sur douze mois au lieu de six ?",
            ],
            "fin": [
                "Chiffrez votre contrepartie exacte, sinon notre discussion s'arrête ici.",
            ],
        },
        "effet_columbo": {
            "milieu": [
                "Au passage, j'ai oublié de préciser que le support prioritaire doit être inclus.",
            ],
            "fin": [
                "Ah, juste une dernière chose avant de signer : on passe le paiement à 60 jours fin de mois.",
                "Avant qu'on se serre la main, un détail : il faudra geler vos tarifs sur deux ans.",
            ],
        },
        "ultimatum": {
            "milieu": [
                "Je boucle la sélection vendredi midi. Passé ce délai, j'engage le concurrent.",
            ],
            "fin": [
                "C'est mon dernier mot : alignez-vous aujourd'hui ou je retire l'offre.",
            ],
        },
        "faux_dilemme": {
            "milieu": [
                "Soit vous baissez de 15 %, soit je garde mon prestataire actuel.",
            ],
            "fin": [
                "Décidez : ou vous acceptez ce contrat tel quel, ou nous n'avons plus rien à nous dire.",
            ],
        },
        "proces_intention": {
            "milieu": [
                "Vous profitez de notre urgence pour gonfler votre tarif.",
            ],
            "fin": [
                "Vous cherchez clairement à nous enfermer dans un contrat rigide.",
            ],
        },
        "cadrage_accusatoire": {
            "milieu": [
                "Vous avez promis de la souplesse au début, et maintenant vous bloquez tout.",
            ],
            "fin": [
                "Votre offre est hors marché depuis le premier jour, assumez-le.",
            ],
        },
    },
}


def phase_tour(tour: int, module_id: str) -> str:
    """Moment de la simulation : `debut` (1er tour), `milieu`, ou `fin` (dernier tour et au-delà)."""
    tours_max = TOURS_MAX.get(module_id, 4)
    if tour <= 1:
        return "debut"
    if tour >= tours_max:
        return "fin"
    return "milieu"


def _miroir(historique: list[Turn]) -> str:
    dernier = next((t.texte for t in reversed(historique) if t.locuteur == "apprenant"), "")
    mots = re.findall(r"[\wÀ-ÿ'’-]+", dernier)
    return " ".join(mots[-3:]) if mots else "c'est-à-dire"


def _nettoyer_enjeu(enjeu: str) -> str:
    propre = (enjeu or "").strip().rstrip(". ")
    return propre or "ce sujet"


def _choisir_accroche(profil_id: str, phase: str, rng: random.Random) -> str:
    styles_phase = STYLES_PROFIL.get(profil_id)
    if styles_phase:
        options = styles_phase.get(phase) or []
        if options:
            return rng.choice(options)
    return STYLE_PROFIL.get(profil_id, "")


class LocalEngine:
    name = "simulation"
    libelle = "Simulation locale (sans clé)"
    cle_requise = False
    modele_defaut = None

    def __init__(self, cle_api: str | None = None, modele: str | None = None, transport=None):
        self.modele = None

    def reply(self, contexte: SimContext, historique: list[Turn]) -> Reply:
        tour = max(numero_tour(historique), 1)
        tactique = planifier_tactique(contexte.pression, tour, contexte.seance_id)
        phase = phase_tour(tour, contexte.module_id)
        rng = random.Random(f"local:{contexte.seance_id}:{tour}:{contexte.module_id}:{contexte.profil_id}")

        deja_dits = {t.texte for t in historique if t.locuteur == "interlocuteur"}
        enjeu = _nettoyer_enjeu(contexte.enjeu)
        miroir = _miroir(historique)

        # Sélectionne le gabarit en évitant les répétitions exactes (et de corps) dans la séance.
        module_tactiques = BANQUE_MODULES.get(contexte.module_id, {})
        par_phase = module_tactiques.get(tactique)
        if par_phase:
            candidats = par_phase.get(phase)
            if not candidats:
                if phase == "debut":
                    candidats = par_phase.get("milieu") or BANQUE[tactique]
                elif phase == "fin":
                    candidats = par_phase.get("milieu") or BANQUE[tactique]
                else:
                    candidats = BANQUE[tactique]
        else:
            candidats = BANQUE[tactique]

        # On ne préfixe pas les tactiques non verbales / miroir pur.
        accroche = "" if tactique in ("effet_miroir", "silence") else _choisir_accroche(
            contexte.profil_id, phase, rng
        )
        corps_formates = [g.format(enjeu=enjeu, miroir=miroir) for g in candidats]
        non_vus = [
            (accroche + c) for c in corps_formates
            if (accroche + c) not in deja_dits and not any(d.endswith(c) for d in deja_dits)
        ]
        if not non_vus and candidats is not BANQUE[tactique]:
            repli_formates = [g.format(enjeu=enjeu, miroir=miroir) for g in BANQUE[tactique]]
            non_vus = [
                (accroche + c) for c in repli_formates
                if (accroche + c) not in deja_dits and not any(d.endswith(c) for d in deja_dits)
            ]
        texte = rng.choice(non_vus or [accroche + c for c in corps_formates])
        return Reply(texte, tactique)

    def __repr__(self) -> str:
        return "LocalEngine()"
