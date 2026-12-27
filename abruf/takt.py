"""Entscheidet, ob jetzt ein Abruf fällig ist: python -m abruf.takt < laeufe.json

Eingabe ist die Antwort der GitHub-API mit den letzten Läufen von "Dashboard aktualisieren".
Ausgabe ist "vollstaendig", "schnell" oder "nichts". Braucht nur die Standardbibliothek,
damit der Taktgeber ohne Installation auskommt.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")

# Tagsüber (5 bis 22 Uhr) alle zehn Minuten, nachts alle zwei Stunden. Die Abstände sind
# etwas kleiner, weil der Taktgeber nie auf die Sekunde genau kommt.
TAG_BEGINN = time(5)
TAG_ENDE = time(22)
ABSTAND_TAG = timedelta(minutes=8)
ABSTAND_NACHT = timedelta(minutes=115)

# Ab diesen Uhrzeiten ist jeweils ein vollständiger Abruf fällig
VOLLSTAENDIG_AB = (time(6, 17), time(19, 17))

# So heißt der schnelle Lauf in dashboard-aktualisieren.yml (run-name). Alle anderen sind vollständig.
TITEL_SCHNELL = "Schneller Abruf"


def letzter_vollstaendiger_termin(jetzt: datetime) -> datetime:
    """Der jüngste Termin für einen vollständigen Abruf, der schon vorbei ist."""
    termine = [
        datetime.combine(jetzt.date() - timedelta(days=tage_zurueck), uhrzeit, BERLIN)
        for tage_zurueck in (0, 1)
        for uhrzeit in VOLLSTAENDIG_AB
    ]
    return max(termin for termin in termine if termin <= jetzt)


def bestimme_abruf(jetzt: datetime, laeufe: list[dict]) -> str:
    """Vergleicht die bisherigen Läufe mit dem Zeitplan. `jetzt` ist Berliner Zeit."""
    # Fehlgeschlagene Läufe zählen mit, sonst käme bei einer Störung alle zehn Minuten eine Fehlermail
    gestartet = [
        (datetime.fromisoformat(lauf["created_at"]).astimezone(BERLIN), lauf["display_title"] == TITEL_SCHNELL)
        for lauf in laeufe
        if lauf["conclusion"] != "cancelled"
    ]
    if not any(zeit >= letzter_vollstaendiger_termin(jetzt) and not schnell for zeit, schnell in gestartet):
        return "vollstaendig"

    ist_tag = TAG_BEGINN <= jetzt.time() < TAG_ENDE
    abstand = ABSTAND_TAG if ist_tag else ABSTAND_NACHT
    letzter_start = max(zeit for zeit, _ in gestartet)
    return "schnell" if jetzt - letzter_start >= abstand else "nichts"


if __name__ == "__main__":
    print(bestimme_abruf(datetime.now(BERLIN), json.load(sys.stdin)["workflow_runs"]))
