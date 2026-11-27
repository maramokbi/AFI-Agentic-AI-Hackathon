"""Tests du chronomètre des questions (durées écrites dans le journal de l'API)."""

from agent import chrono


def test_durees_d_une_question():
    with chrono.question() as etapes:
        with chrono.mesurer("normaliser"):
            pass
        with chrono.mesurer("outil rechercher_zones"):
            pass
    assert [nom for nom, _ in etapes] == ["normaliser", "outil rechercher_zones", "total"]
    assert chrono.resume(etapes).startswith("normaliser 0.0")


def test_hors_d_une_question_rien_n_est_note():
    with chrono.mesurer("rediger"):
        pass                                         # aucune erreur, rien à préparer


def test_l_api_ecrit_les_durees(monkeypatch, caplog):
    from agent import api

    monkeypatch.setattr(api.journal, "propagate", True)
    with caplog.at_level("INFO", logger="dalila"):
        api.chatbot(api.Demande(message="Bonjour", lang="fr"))
    assert "durées « Bonjour »" in caplog.text and "normaliser" in caplog.text and "total" in caplog.text
