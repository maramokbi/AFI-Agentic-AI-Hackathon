"""Charge (ou recharge) toute la base de Rafik.

    python -m rafik.ingest.charger            # schéma + données (le journal d'audit est conservé)
    python -m rafik.ingest.charger --vecteurs # calcule aussi les vecteurs manquants (Ollama + bge-m3)
"""
from __future__ import annotations

import datetime as dt
import re
import sys
from decimal import Decimal

from sqlalchemy import delete, text

from ..config import reglages
from ..db import creer_schema, session
from ..models import (
    Article, Commission, Evenement, JourFerie, Journal, Lot, Marche, Passage, RegleDelai, Seuil, Texte,
)
from ..textnorm import normaliser
from . import decret, excel, referentiel, simule


def _decouper(contenu: str, taille: int) -> list[str]:
    """Découpe un article long en morceaux de paragraphes entiers (≤ taille caractères)."""
    if len(contenu) <= taille:
        return [contenu]
    morceaux, courant = [], ""
    for para in contenu.split("\n"):
        if courant and len(courant) + len(para) + 1 > taille:
            morceaux.append(courant)
            courant = para
        else:
            courant = f"{courant}\n{para}" if courant else para
    if courant:
        morceaux.append(courant)
    return morceaux


def _passages(s, texte: Texte, art: Article) -> int:
    taille = reglages().taille_passage
    n = 0
    for langue, contenu in (("fr", art.contenu_fr), ("ar", art.contenu_ar)):
        if not contenu:
            continue
        entete = f"{art.libelle} — {texte.titre_fr if langue == 'fr' else (texte.titre_ar or texte.titre_fr)}"
        for i, morceau in enumerate(_decouper(contenu, taille)):
            s.add(Passage(article_id=art.id, texte_id=texte.id, langue=langue, ordre=i, contenu=morceau,
                          contenu_norm=normaliser(f"{entete}\n{morceau}")))
            n += 1
    return n


def charger_decret(s) -> dict:
    c = decret.charger()
    t = Texte(code=c["code"], titre_fr=c["titre_fr"], titre_ar=c["titre_ar"], nature="decret", rang="reglementaire",
              organisme="Présidence du Gouvernement — JORT n° 22 du 18 mars 2014", date_publication=dt.date(2014, 3, 18),
              date_effet=dt.date(2014, 6, 1), statut="modifie", url=c["url"], reference_source=c["reference_source"])
    s.add(t)
    s.flush()
    nb_p = 0
    for a in c["articles"]:
        art = Article(texte_id=t.id, numero=a["numero"], libelle=a["libelle"], version=a["version"],
                      valide_du=dt.date.fromisoformat(a["valide_du"]) if a["valide_du"] else None,
                      valide_au=dt.date.fromisoformat(a["valide_au"]) if a["valide_au"] else None,
                      section_fr=a.get("section_fr"), contenu_fr=a["contenu_fr"], contenu_ar=a["contenu_ar"],
                      note_version=a["note_version"])
        s.add(art)
        s.flush()
        nb_p += _passages(s, t, art)
    # le décret modificatif est enregistré comme texte de référence (son contenu est intégré à la version consolidée)
    s.add(Texte(code="D2018-416", titre_fr="Décret gouvernemental n° 2018-416 du 11 mai 2018, modifiant et complétant "
                "le décret n° 2014-1039 portant réglementation des marchés publics",
                titre_ar="أمر حكومي عدد 416 لسنة 2018 مؤرخ في 11 ماي 2018 يتعلق بتنقيح وإتمام الأمر عدد 1039 لسنة 2014",
                nature="decret", rang="reglementaire", organisme="Présidence du Gouvernement",
                date_publication=dt.date(2018, 5, 11), date_effet=dt.date(2018, 5, 11), statut="en_vigueur",
                url=c["url"], reference_source="Modifications intégrées à la version consolidée : art. 53 (§1 à 3) et "
                "art. 77 (§2 ajouté), selon les notes de la source. Date d'effet à confirmer au JORT."))
    return {"articles": len(c["articles"]), "passages": nb_p}


def charger_simule_documents(s) -> int:
    n = 0
    for doc in simule.DOCUMENTS:
        t = Texte(code=doc["code"], titre_fr=doc["titre_fr"], titre_ar=doc["titre_ar"], nature=doc["nature"],
                  rang=doc["rang"], organisme=doc["organisme"], date_publication=doc["date_publication"],
                  date_effet=doc["date_publication"], statut="non_confirme" if doc["statut_validation"] != "valide"
                  else "en_vigueur", statut_validation=doc["statut_validation"],
                  confidentialite=doc["confidentialite"], simule=True,
                  reference_source="Document SIMULÉ pour la démonstration")
        s.add(t)
        s.flush()
        for numero, libelle, fr, ar in doc["articles"]:
            art = Article(texte_id=t.id, numero=numero, libelle=libelle, version="initiale",
                          valide_du=doc["date_publication"], contenu_fr=fr, contenu_ar=ar)
            s.add(art)
            s.flush()
            n += _passages(s, t, art)
    return n


def charger_referentiel(s) -> None:
    for cat, lfr, lar, mn, mx in referentiel.SEUILS:
        s.add(Seuil(categorie=cat, libelle_fr=lfr, libelle_ar=lar, minimum=mn, maximum=mx, article="Art. 50"))
    for code, nfr, nar, role, base, prec in referentiel.COMMISSIONS:
        s.add(Commission(code=code, nom_fr=nfr, nom_ar=nar, role_fr=role, base=base, precaution=prec))
    for (code, ifr, iar, phase, cat, src, art, decl, clo, sens, duree, unite, cond, sujet, rappel, actif, statut,
         note) in referentiel.REGLES:
        s.add(RegleDelai(code=code, intitule_fr=ifr, intitule_ar=iar, phase=phase, categorie=cat, source_ref=src,
                         article_numero=art, texte_code=referentiel.D if art else None, declencheur=decl, cloture=clo,
                         sens=sens, duree=duree, unite=unite, condition=cond, sujet=sujet, rappel_j=rappel, actif=actif,
                         statut_validation=statut, note=note))
    # règle portée par la note interne simulée qui contredit l'article 72
    for doc in simule.DOCUMENTS:
        rc = doc.get("regle_conflit")
        if rc:
            s.add(RegleDelai(code=rc["code"], intitule_fr="Avis de la commission de contrôle (selon la note interne)",
                             intitule_ar="رأي لجنة المراقبة (حسب المذكرة الداخلية)", phase="controle",
                             categorie="interne", source_ref=f"{doc['code']} (SIMULÉ)", article_numero=None,
                             texte_code=doc["code"], declencheur=rc["declencheur"], cloture=rc["cloture"], sens="max",
                             duree=rc["duree"], unite=rc["unite"], sujet=rc["sujet"], rappel_j=5, actif=False,
                             statut_validation="en_attente_note", simule=True,
                             note="Règle extraite d'une note interne SIMULÉE en attente de validation."))
    for date, lib, prev in referentiel.JOURS_FERIES:
        s.add(JourFerie(date=date, libelle=lib, previsionnel=prev))


def charger_marches(s) -> dict:
    reels = excel.lire()
    for m in reels:
        mm = Marche(reference=m["reference"], objet_ar=m["objet_ar"], nature=m["nature"], nature_deduite=True,
                    procedure=m["procedure"], delai_execution_j=m["delai_execution_j"], plan_statut=m["plan_statut"],
                    numero_ca=m["numero_ca"], numero_cicm=m["numero_cicm"], observation_cicm=m["observation_cicm"],
                    relance=m["relance"], source=m["source"], simule=False, donnees_excel=m["donnees_excel"])
        for l in m["lots"]:
            mm.lots.append(Lot(numero=l["numero"], titulaire=l["titulaire"], montant=l["montant"],
                               infructueux=l["infructueux"]))
        for e in m["evenements"]:
            mm.evenements.append(Evenement(type=e["type"], date=e["date"], heure=e["heure"], detail=e["detail"],
                                           source="excel", saisi_par="import Excel AFI"))
        s.add(mm)
    for m in simule.MARCHES:
        mm = Marche(reference=m["reference"], objet_ar=m["objet_ar"], objet_fr=m["objet_fr"], nature=m["nature"],
                    nature_deduite=False, procedure=m["procedure"], delai_execution_j=m["delai_execution_j"],
                    montant_estime_ttc=Decimal(m["montant_estime_ttc"]), plan_statut=m["plan_statut"],
                    source="simule", simule=True)
        for l in m["lots"]:
            mm.lots.append(Lot(numero=l["numero"], titulaire=l["titulaire"], montant=Decimal(l["montant"]),
                               infructueux=l["infructueux"]))
        for type_, date, detail in m["evenements"]:
            mm.evenements.append(Evenement(type=type_, date=date, detail=detail, source="simule",
                                           saisi_par="données simulées"))
        s.add(mm)
    return {"reels": len(reels), "simules": len(simule.MARCHES)}


def reinitialiser_demo() -> dict:
    """Remet la démonstration dans son état initial sans recalculer les vecteurs : règles, notes simulées,
    événements saisis à la main. Le journal d'audit est conservé (une ligne trace la réinitialisation)."""
    from ..moteur import calendrier
    with session() as s:
        n_ev = s.execute(delete(Evenement).where(Evenement.source == "saisie")).rowcount
        for table in (RegleDelai, Seuil, Commission, JourFerie):
            s.execute(delete(table))
        charger_referentiel(s)
        for doc in simule.DOCUMENTS:
            t = s.query(Texte).filter(Texte.code == doc["code"]).one_or_none()
            if t:
                t.statut_validation = doc["statut_validation"]
                t.statut = "non_confirme" if doc["statut_validation"] != "valide" else "en_vigueur"
                t.valide_par = t.valide_le = None
        s.add(Journal(role="systeme", action="reinitialisation_demo", objet="règles, notes, événements saisis",
                      details={"evenements_saisis_supprimes": n_ev}))
    calendrier.vider_cache()
    return {"evenements_saisis_supprimes": n_ev}


def tout_charger() -> dict:
    creer_schema()
    with session() as s:
        for table in (Passage, Article, Texte, Evenement, Lot, Marche, RegleDelai, Seuil, Commission, JourFerie):
            s.execute(delete(table))
        r_decret = charger_decret(s)
        r_sim = charger_simule_documents(s)
        charger_referentiel(s)
        r_m = charger_marches(s)
        s.add(Journal(role="systeme", action="chargement_base", objet="toutes les données",
                      details={"decret": r_decret, "passages_simules": r_sim, "marches": r_m}))
    return {"decret": r_decret, "passages_simules": r_sim, "marches": r_m}


if __name__ == "__main__":
    print(tout_charger())
    if "--vecteurs" in sys.argv:
        from .vecteurs import calculer_manquants
        print(calculer_manquants())
    with session() as s:
        for t in ("texte", "article", "passage", "marche", "lot", "evenement", "regle_delai", "seuil", "commission",
                  "jour_ferie"):
            print(t, s.execute(text(f"SELECT count(*) FROM {t}")).scalar())
