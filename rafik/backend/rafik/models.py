"""Tables de Rafik (PostgreSQL + pgvector).

Trois familles :
- référentiel juridique : textes, articles (versionnés), passages indexés (vecteurs + plein texte) ;
- marchés : marchés, lots, événements datés (la source de vérité des échéances) ;
- règles : seuils, commissions, règles de délai (catégorie, source, déclencheur, activation), jours fériés ;
- traçabilité : journal d'audit, conversations.
"""
from __future__ import annotations

import datetime as dt

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON, Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from .config import reglages

DIM = reglages().dimension


class Base(DeclarativeBase):
    pass


# --------------------------------------------------------------------------- référentiel juridique
class Texte(Base):
    __tablename__ = "texte"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(60), unique=True)          # ex. D2014-1039
    titre_fr: Mapped[str] = mapped_column(Text)
    titre_ar: Mapped[str | None] = mapped_column(Text)
    nature: Mapped[str] = mapped_column(String(30))                      # decret, note_interne, manuel, guide, ccag
    rang: Mapped[str] = mapped_column(String(20))                        # reglementaire, doctrine, interne, contractuel
    organisme: Mapped[str] = mapped_column(String(120))
    date_publication: Mapped[dt.date | None] = mapped_column(Date)
    date_effet: Mapped[dt.date | None] = mapped_column(Date)
    statut: Mapped[str] = mapped_column(String(20), default="en_vigueur")  # en_vigueur, modifie, abroge, projet, non_confirme
    statut_validation: Mapped[str] = mapped_column(String(20), default="valide")  # valide, en_attente, rejete
    confidentialite: Mapped[str] = mapped_column(String(20), default="public")  # public, interne
    url: Mapped[str | None] = mapped_column(Text)
    reference_source: Mapped[str | None] = mapped_column(Text)          # d'où vient la copie utilisée
    simule: Mapped[bool] = mapped_column(Boolean, default=False)
    valide_par: Mapped[str | None] = mapped_column(String(60))
    valide_le: Mapped[dt.datetime | None] = mapped_column(DateTime)
    articles: Mapped[list["Article"]] = relationship(back_populates="texte", cascade="all, delete-orphan")


class Article(Base):
    __tablename__ = "article"
    __table_args__ = (UniqueConstraint("texte_id", "numero", "version"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    texte_id: Mapped[int] = mapped_column(ForeignKey("texte.id", ondelete="CASCADE"))
    numero: Mapped[int] = mapped_column(Integer)
    libelle: Mapped[str] = mapped_column(String(40))                     # « Art. 53 », « Note DG §2 »
    version: Mapped[str] = mapped_column(String(40), default="initiale")
    valide_du: Mapped[dt.date | None] = mapped_column(Date)
    valide_au: Mapped[dt.date | None] = mapped_column(Date)             # exclu ; vide = en vigueur
    section_fr: Mapped[str | None] = mapped_column(Text)
    contenu_fr: Mapped[str | None] = mapped_column(Text)
    contenu_ar: Mapped[str | None] = mapped_column(Text)
    note_version: Mapped[str | None] = mapped_column(Text)              # ex. « 1er paragraphe modifié par le décret 2018-416 »
    texte: Mapped[Texte] = relationship(back_populates="articles")


class Passage(Base):
    """Unité de recherche : un article (ou un morceau d'article) dans une langue."""
    __tablename__ = "passage"
    id: Mapped[int] = mapped_column(primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("article.id", ondelete="CASCADE"))
    texte_id: Mapped[int] = mapped_column(ForeignKey("texte.id", ondelete="CASCADE"))
    langue: Mapped[str] = mapped_column(String(2))
    ordre: Mapped[int] = mapped_column(Integer, default=0)
    contenu: Mapped[str] = mapped_column(Text)
    contenu_norm: Mapped[str] = mapped_column(Text)
    embedding = mapped_column(Vector(DIM), nullable=True)


# --------------------------------------------------------------------------- marchés
class Marche(Base):
    __tablename__ = "marche"
    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str] = mapped_column(String(40), unique=True)      # 06/2026, SIM-01/2025
    objet_ar: Mapped[str | None] = mapped_column(Text)
    objet_fr: Mapped[str | None] = mapped_column(Text)
    nature: Mapped[str] = mapped_column(String(30))                      # travaux, etudes, etudes_info, fournitures_info, fournitures_autres, services_autres
    nature_deduite: Mapped[bool] = mapped_column(Boolean, default=True)
    procedure: Mapped[str] = mapped_column(String(20))                   # ordinaire, simplifiee, cadre
    delai_execution_j: Mapped[int | None] = mapped_column(Integer)
    montant_estime_ttc: Mapped[float | None] = mapped_column(Numeric(16, 3))
    plan_statut: Mapped[str | None] = mapped_column(String(30))          # programme, non_programme, non_renseigne
    numero_ca: Mapped[str | None] = mapped_column(String(20))
    numero_cicm: Mapped[str | None] = mapped_column(String(20))
    observation_cicm: Mapped[str | None] = mapped_column(Text)
    relance: Mapped[int] = mapped_column(Integer, default=1)             # 1 = première tentative
    source: Mapped[str] = mapped_column(String(60))                       # excel:ligne 8 / simule
    simule: Mapped[bool] = mapped_column(Boolean, default=False)
    donnees_excel: Mapped[dict | None] = mapped_column(JSON)             # valeurs brutes utiles (contrôle qualité)
    lots: Mapped[list["Lot"]] = relationship(back_populates="marche", cascade="all, delete-orphan", order_by="Lot.numero")
    evenements: Mapped[list["Evenement"]] = relationship(back_populates="marche", cascade="all, delete-orphan",
                                                          order_by="Evenement.date")


class Lot(Base):
    __tablename__ = "lot"
    id: Mapped[int] = mapped_column(primary_key=True)
    marche_id: Mapped[int] = mapped_column(ForeignKey("marche.id", ondelete="CASCADE"))
    numero: Mapped[int] = mapped_column(Integer)
    titulaire: Mapped[str | None] = mapped_column(String(200))
    montant: Mapped[float | None] = mapped_column(Numeric(16, 3))
    infructueux: Mapped[bool] = mapped_column(Boolean, default=False)
    marche: Mapped[Marche] = relationship(back_populates="lots")


class Evenement(Base):
    __tablename__ = "evenement"
    id: Mapped[int] = mapped_column(primary_key=True)
    marche_id: Mapped[int] = mapped_column(ForeignKey("marche.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(40))
    date: Mapped[dt.date] = mapped_column(Date)
    heure: Mapped[str | None] = mapped_column(String(5))
    detail: Mapped[str | None] = mapped_column(Text)
    piece: Mapped[str | None] = mapped_column(Text)                      # pièce justificative
    source: Mapped[str] = mapped_column(String(20), default="saisie")   # excel, saisie, simule
    saisi_par: Mapped[str | None] = mapped_column(String(60))
    valide_par: Mapped[str | None] = mapped_column(String(60))
    cree_le: Mapped[dt.datetime] = mapped_column(DateTime, server_default=func.now())
    marche: Mapped[Marche] = relationship(back_populates="evenements")


# --------------------------------------------------------------------------- règles
class Seuil(Base):
    __tablename__ = "seuil"
    id: Mapped[int] = mapped_column(primary_key=True)
    categorie: Mapped[str] = mapped_column(String(40), unique=True)
    libelle_fr: Mapped[str] = mapped_column(Text)
    libelle_ar: Mapped[str] = mapped_column(Text)
    minimum: Mapped[float] = mapped_column(Numeric(16, 3))
    maximum: Mapped[float] = mapped_column(Numeric(16, 3))
    article: Mapped[str] = mapped_column(String(40))


class Commission(Base):
    __tablename__ = "commission"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    nom_fr: Mapped[str] = mapped_column(Text)
    nom_ar: Mapped[str] = mapped_column(Text)
    role_fr: Mapped[str] = mapped_column(Text)
    base: Mapped[str] = mapped_column(Text)
    precaution: Mapped[str | None] = mapped_column(Text)


class RegleDelai(Base):
    __tablename__ = "regle_delai"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    intitule_fr: Mapped[str] = mapped_column(Text)
    intitule_ar: Mapped[str | None] = mapped_column(Text)
    phase: Mapped[str] = mapped_column(String(40))
    categorie: Mapped[str] = mapped_column(String(20))                   # reglementaire, interne, contractuel, indicatif
    source_ref: Mapped[str] = mapped_column(Text)                         # « Art. 72 — Décret 2014-1039 »
    article_numero: Mapped[int | None] = mapped_column(Integer)
    texte_code: Mapped[str | None] = mapped_column(String(60))
    declencheur: Mapped[str] = mapped_column(String(40))                  # type d'événement qui ouvre le délai
    cloture: Mapped[str | None] = mapped_column(String(40))               # type d'événement qui le satisfait
    sens: Mapped[str] = mapped_column(String(10), default="apres")        # apres / avant (ex. 3 jours avant l'ouverture)
    duree: Mapped[int] = mapped_column(Integer)
    unite: Mapped[str] = mapped_column(String(20))                        # calendaires, ouvrables
    condition: Mapped[dict | None] = mapped_column(JSON)                  # ex. {"procedure": "simplifiee"}
    sujet: Mapped[str] = mapped_column(String(40))                        # pour détecter les conflits entre sources
    rappel_j: Mapped[int] = mapped_column(Integer, default=5)            # paramètre d'alerte interne (pas un délai légal)
    actif: Mapped[bool] = mapped_column(Boolean, default=True)
    statut_validation: Mapped[str] = mapped_column(String(30), default="valide")  # valide, en_attente_note, bloque_conflit
    note: Mapped[str | None] = mapped_column(Text)
    simule: Mapped[bool] = mapped_column(Boolean, default=False)
    valide_par: Mapped[str | None] = mapped_column(String(60))
    valide_le: Mapped[dt.datetime | None] = mapped_column(DateTime)


class JourFerie(Base):
    __tablename__ = "jour_ferie"
    date: Mapped[dt.date] = mapped_column(Date, primary_key=True)
    libelle: Mapped[str] = mapped_column(Text)
    previsionnel: Mapped[bool] = mapped_column(Boolean, default=False)


# --------------------------------------------------------------------------- traçabilité
class Journal(Base):
    __tablename__ = "journal"
    id: Mapped[int] = mapped_column(primary_key=True)
    horodatage: Mapped[dt.datetime] = mapped_column(DateTime, server_default=func.now())
    role: Mapped[str] = mapped_column(String(30))
    action: Mapped[str] = mapped_column(String(60))
    objet: Mapped[str | None] = mapped_column(Text)
    details: Mapped[dict | None] = mapped_column(JSON)


class Echange(Base):
    """Question posée à Rafik et réponse donnée, avec les outils appelés et les sources (traçabilité, XI)."""
    __tablename__ = "echange"
    id: Mapped[int] = mapped_column(primary_key=True)
    horodatage: Mapped[dt.datetime] = mapped_column(DateTime, server_default=func.now())
    session_id: Mapped[str] = mapped_column(String(64))
    role: Mapped[str] = mapped_column(String(30))
    langue: Mapped[str] = mapped_column(String(4))
    question: Mapped[str] = mapped_column(Text)
    reponse: Mapped[str] = mapped_column(Text)
    outils: Mapped[list | None] = mapped_column(JSON)
    sources: Mapped[list | None] = mapped_column(JSON)
    controles: Mapped[dict | None] = mapped_column(JSON)
    duree_ms: Mapped[int | None] = mapped_column(Integer)
    signalement: Mapped[str | None] = mapped_column(Text)


INDEX_SQL = [
    # plein texte : arabe et français racinisés + « simple » pour les numéros et sigles
    """CREATE INDEX IF NOT EXISTS passage_fts ON passage USING gin (
        (CASE WHEN langue = 'ar' THEN to_tsvector('arabic', contenu_norm) ELSE to_tsvector('french', contenu_norm) END
         || to_tsvector('simple', contenu_norm)))""",
    "CREATE INDEX IF NOT EXISTS passage_vec ON passage USING hnsw (embedding vector_cosine_ops)",
    "CREATE INDEX IF NOT EXISTS evenement_marche ON evenement (marche_id, type)",
    "CREATE INDEX IF NOT EXISTS article_num ON article (texte_id, numero)",
]
