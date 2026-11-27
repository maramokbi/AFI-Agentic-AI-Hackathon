"""Modèles SQLAlchemy du schéma `dalila` (créé par donnees/sql/01_dalila_schema.sql).

Les colonnes vecteur et tsvector ne sont pas mappées : l'admin ne les affiche pas,
elles sont recalculées par la ré-indexation.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, Numeric, REAL, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    __table_args__ = {"schema": "dalila"}


class Gouvernorat(Base):
    __tablename__ = "gouvernorats"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom_fr: Mapped[str] = mapped_column(Text)
    nom_ar: Mapped[str | None] = mapped_column(Text)
    a_verifier: Mapped[bool] = mapped_column(Boolean, default=True)

    def __str__(self) -> str:
        return self.nom_fr


class Code(Base):
    __tablename__ = "codes"
    champ: Mapped[str] = mapped_column(Text, primary_key=True)
    code: Mapped[int] = mapped_column(Integer, primary_key=True)
    libelle_fr: Mapped[str | None] = mapped_column(Text)
    disponible: Mapped[bool | None] = mapped_column(Boolean)
    nb_lignes: Mapped[int | None] = mapped_column(Integer)


class Zone(Base):
    __tablename__ = "zones"
    code_zone: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom_fr: Mapped[str | None] = mapped_column(Text)
    nom_ar: Mapped[str | None] = mapped_column(Text)
    gouv_id: Mapped[int | None] = mapped_column(ForeignKey("dalila.gouvernorats.id"))
    gouvernorat: Mapped[Gouvernorat | None] = relationship()
    superficie_totale_m2: Mapped[int | None] = mapped_column(Integer)
    superficie_amenagee_m2: Mapped[int | None] = mapped_column(Integer)
    dev_regional: Mapped[bool | None] = mapped_column(Boolean)
    type_code: Mapped[int | None] = mapped_column(Integer)
    niveau_code: Mapped[int | None] = mapped_column(Integer)
    direction_regionale: Mapped[int | None] = mapped_column(Integer)
    prix_m2: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    prix_prive: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    prix_taux: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    annee_creation: Mapped[str | None] = mapped_column(Text)
    longitude: Mapped[float | None] = mapped_column(Numeric(asdecimal=False))
    latitude: Mapped[float | None] = mapped_column(Numeric(asdecimal=False))
    visible_carte: Mapped[bool | None] = mapped_column(Boolean)
    assainie: Mapped[bool | None] = mapped_column(Boolean)
    annee_assainissement: Mapped[str | None] = mapped_column(Text)
    verrouille: Mapped[bool] = mapped_column(Boolean, default=False)
    maj: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    def __str__(self) -> str:
        return f"{self.nom_fr} ({self.code_zone})"


class Lot(Base):
    __tablename__ = "lots"
    lot_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code_zone: Mapped[int | None] = mapped_column(Integer)
    numero: Mapped[str | None] = mapped_column(Text)
    superficie_m2: Mapped[int | None] = mapped_column(Integer)
    nature_code: Mapped[int | None] = mapped_column(Integer)
    etat_code: Mapped[int | None] = mapped_column(Integer)
    etape_code: Mapped[int | None] = mapped_column(Integer)
    valide_code: Mapped[int | None] = mapped_column(Integer)
    attribue: Mapped[bool | None] = mapped_column(Boolean)
    main_levee: Mapped[bool | None] = mapped_column(Boolean)
    verrouille: Mapped[bool] = mapped_column(Boolean, default=False)
    maj: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Commodite(Base):
    __tablename__ = "commodites"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code_zone: Mapped[int] = mapped_column(Integer)
    libelle_fr: Mapped[str | None] = mapped_column(Text)
    libelle_ar: Mapped[str | None] = mapped_column(Text)
    distance: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    unite: Mapped[str | None] = mapped_column(Text)
    valeur: Mapped[str | None] = mapped_column(Text)
    verrouille: Mapped[bool] = mapped_column(Boolean, default=False)


class ServiceProximite(Base):
    __tablename__ = "services_proximite"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    code_zone: Mapped[int] = mapped_column(Integer)
    categorie: Mapped[str] = mapped_column(Text)
    nom: Mapped[str | None] = mapped_column(Text)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 7))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 7))
    distance_km: Mapped[Decimal | None] = mapped_column(Numeric(7, 2))
    verrouille: Mapped[bool] = mapped_column(Boolean, default=False)


class Connaissance(Base):
    __tablename__ = "connaissances"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    question: Mapped[str] = mapped_column(Text)
    reponse: Mapped[str] = mapped_column(Text)
    mots_cles: Mapped[str | None] = mapped_column(Text)
    lang: Mapped[str | None] = mapped_column(Text)
    actif: Mapped[bool] = mapped_column(Boolean, default=True)
    verrouille: Mapped[bool] = mapped_column(Boolean, default=False)
    maj: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class SourceWeb(Base):
    __tablename__ = "sources_web"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    source: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)
    titre: Mapped[str | None] = mapped_column(Text)
    contenu: Mapped[str | None] = mapped_column(Text)
    actif: Mapped[bool] = mapped_column(Boolean, default=True)
    verrouille: Mapped[bool] = mapped_column(Boolean, default=False)
    maj: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code_zone: Mapped[int | None] = mapped_column(Integer)
    type: Mapped[str] = mapped_column(Text, default="cahier_charges")
    fichier: Mapped[str] = mapped_column(Text)
    nom_original: Mapped[str | None] = mapped_column(Text)
    url_publique: Mapped[str | None] = mapped_column(Text)
    sha256: Mapped[str | None] = mapped_column(Text)
    nb_pages: Mapped[int | None] = mapped_column(Integer)
    langues_ocr: Mapped[str] = mapped_column(Text, default="fr")
    statut: Mapped[str] = mapped_column(Text, default="nouveau")
    actif: Mapped[bool] = mapped_column(Boolean, default=True)
    maj: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    def __str__(self) -> str:
        return self.nom_original or self.fichier


class Page(Base):
    __tablename__ = "pages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("dalila.documents.id", ondelete="CASCADE"))
    document: Mapped[Document] = relationship()
    numero: Mapped[int] = mapped_column(Integer)
    image: Mapped[str | None] = mapped_column(Text)
    texte_ocr: Mapped[str | None] = mapped_column(Text)
    texte_corrige: Mapped[str | None] = mapped_column(Text)
    confiance: Mapped[float | None] = mapped_column(REAL)
    langue: Mapped[str | None] = mapped_column(Text)
    moteur: Mapped[str | None] = mapped_column(Text)
    statut: Mapped[str] = mapped_column(Text, default="a_faire")
    erreur: Mapped[str | None] = mapped_column(Text)
    maj: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Chunk(Base):
    __tablename__ = "chunks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    origine: Mapped[str] = mapped_column(Text)
    origine_id: Mapped[int] = mapped_column(BigInteger)
    rang: Mapped[int] = mapped_column(Integer)
    code_zone: Mapped[int | None] = mapped_column(Integer)
    page_debut: Mapped[int | None] = mapped_column(Integer)
    page_fin: Mapped[int | None] = mapped_column(Integer)
    titre: Mapped[str | None] = mapped_column(Text)
    texte: Mapped[str] = mapped_column(Text)
    langue: Mapped[str] = mapped_column(Text)
    texte_fr: Mapped[str | None] = mapped_column(Text)
    traduction_ok: Mapped[bool | None] = mapped_column(Boolean)
    url: Mapped[str | None] = mapped_column(Text)
    empreinte: Mapped[str] = mapped_column(Text)
    maj: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class RegleZone(Base):
    __tablename__ = "regles_zone"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code_zone: Mapped[int] = mapped_column(Integer)
    document_id: Mapped[int | None] = mapped_column(ForeignKey("dalila.documents.id", ondelete="CASCADE"))
    regle: Mapped[str] = mapped_column(Text)
    valeur: Mapped[str] = mapped_column(Text)
    page: Mapped[int | None] = mapped_column(Integer)
    extrait: Mapped[str | None] = mapped_column(Text)
    valide: Mapped[bool] = mapped_column(Boolean, default=False)
    maj: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Journal(Base):
    __tablename__ = "journal"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    quand: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    auteur: Mapped[str | None] = mapped_column(Text)
    table_nom: Mapped[str] = mapped_column(Text)
    ligne_id: Mapped[str | None] = mapped_column(Text)
    action: Mapped[str] = mapped_column(Text)
    avant: Mapped[dict | None] = mapped_column(JSONB)
    apres: Mapped[dict | None] = mapped_column(JSONB)
