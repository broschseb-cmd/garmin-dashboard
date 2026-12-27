"""Tests für den Zeitplan des Taktgebers."""

from datetime import datetime, timezone

import pytest

from abruf.takt import BERLIN, bestimme_abruf


def lauf(uhrzeit: str, titel: str = "Schneller Abruf", ergebnis: str | None = "success", tag: int = 27) -> dict:
    """Ein Lauf, wie ihn die GitHub-API liefert (Startzeit in UTC)."""
    start = datetime.fromisoformat(f"2026-12-{tag}T{uhrzeit}").replace(tzinfo=BERLIN).astimezone(timezone.utc)
    return {"created_at": start.strftime("%Y-%m-%dT%H:%M:%SZ"), "display_title": titel, "conclusion": ergebnis}


VOLL_ABENDS = lauf("19:20", "Vollständiger Abruf", tag=26)
VOLL_MORGENS = lauf("06:20", "Vollständiger Abruf")


@pytest.mark.parametrize(
    ("uhrzeit", "laeufe", "erwartet"),
    [
        ("12:10", [VOLL_MORGENS, lauf("12:00")], "schnell"),
        ("12:05", [VOLL_MORGENS, lauf("12:00")], "nichts"),
        # Läuft noch einer, startet kein zweiter
        ("12:05", [VOLL_MORGENS, lauf("12:00", ergebnis=None)], "nichts"),
        # Nachts zählt der Abstand von zwei Stunden, auch über Mitternacht
        ("00:30", [VOLL_ABENDS, lauf("23:00", tag=26)], "nichts"),
        ("01:00", [VOLL_ABENDS, lauf("23:00", tag=26)], "schnell"),
        ("05:00", [VOLL_ABENDS, lauf("04:00")], "schnell"),
        # Zweimal täglich vollständig, auch nachgeholt, aber nach einem Fehler nicht sofort wieder
        ("06:16", [VOLL_ABENDS, lauf("06:06")], "schnell"),
        ("06:18", [VOLL_ABENDS, lauf("06:16")], "vollstaendig"),
        ("09:00", [VOLL_ABENDS, lauf("08:50")], "vollstaendig"),
        ("06:35", [lauf("06:25", "Vollständiger Abruf", "failure")], "schnell"),
        ("06:35", [VOLL_ABENDS, lauf("06:25", "Vollständiger Abruf", "cancelled")], "vollstaendig"),
        ("12:00", [], "vollstaendig"),
    ],
)
def test_takt(uhrzeit, laeufe, erwartet):
    jetzt = datetime.fromisoformat(f"2026-12-27T{uhrzeit}").replace(tzinfo=BERLIN)
    assert bestimme_abruf(jetzt, laeufe) == erwartet
