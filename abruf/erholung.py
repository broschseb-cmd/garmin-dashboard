"""Schätzt aus HFV, Ruhepuls und Schlaf, wie erholt der Körper heute ist.

Das ist eine Trainingshilfe und keine medizinische Bewertung.
"""

from __future__ import annotations

from datetime import date, timedelta
from statistics import median

RUHEPULS_VERGLEICH_TAGE = 28
RUHEPULS_ERHOEHUNG_SCHLAEGE = 5
SCHLAFWERT_SCHWACH = 60
MINDESTTAGE_FUER_VERGLEICH = 7
# "Gut erholt" stützt sich auf mindestens zwei der drei Werte HFV, Ruhepuls und Schlaf
MINDESTWERTE_FUER_GUT = 2


def bewerte_erholung(gesundheit: list[dict], heute: date) -> dict:
    """Gibt Stufe (gut, mittel, niedrig, vorlaeufig, unbekannt) und die Gründe zurück."""
    # Die Werte der letzten Nacht liegen je nach Synchronisation bei heute oder gestern
    juengste_tage = {heute.isoformat(), (heute - timedelta(days=1)).isoformat()}
    aktuelle = [tag for tag in gesundheit if tag["datum"] in juengste_tage]

    def neuester_wert(feld: str) -> tuple[float | None, dict]:
        """Sucht rückwärts den neuesten vorhandenen Wert."""
        for tag in reversed(aktuelle):
            if tag[feld] is not None:
                return tag[feld], tag
        return None, {}

    warnzeichen: list[str] = []
    vorhandene_werte = 0

    hfv, hfv_tag = neuester_wert("hfv")
    if hfv is not None and hfv_tag["hfv_unten"]:
        vorhandene_werte += 1
        if hfv < hfv_tag["hfv_unten"]:
            warnzeichen.append(f"HFV {hfv} ms liegt unter deinem Normalbereich ab {hfv_tag['hfv_unten']} ms")

    ruhepuls, ruhepuls_tag = neuester_wert("ruhepuls")
    if ruhepuls is not None:
        vergleich_beginn = (heute - timedelta(days=RUHEPULS_VERGLEICH_TAGE)).isoformat()
        vergleichswerte = [
            tag["ruhepuls"]
            for tag in gesundheit
            if vergleich_beginn <= tag["datum"] < ruhepuls_tag["datum"] and tag["ruhepuls"] is not None
        ]
        if len(vergleichswerte) >= MINDESTTAGE_FUER_VERGLEICH:
            vorhandene_werte += 1
            ueblich = round(median(vergleichswerte))
            if ruhepuls >= ueblich + RUHEPULS_ERHOEHUNG_SCHLAEGE:
                warnzeichen.append(f"Ruhepuls {ruhepuls} liegt über deinen üblichen {ueblich}")

    schlafwert, _ = neuester_wert("schlafwert")
    if schlafwert is not None:
        vorhandene_werte += 1
        if schlafwert < SCHLAFWERT_SCHWACH:
            warnzeichen.append(f"Schlafwert {schlafwert} von 100")

    if vorhandene_werte == 0:
        return {"stufe": "unbekannt", "gruende": []}
    if not warnzeichen and vorhandene_werte < MINDESTWERTE_FUER_GUT:
        return {"stufe": "vorlaeufig", "gruende": []}
    stufe = {0: "gut", 1: "mittel"}.get(len(warnzeichen), "niedrig")
    return {"stufe": stufe, "gruende": warnzeichen}
