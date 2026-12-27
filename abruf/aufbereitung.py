"""Wandelt Garmins Rohdaten in das schlanke Format des Dashboards um.

Es wird nur übernommen, was das Dashboard anzeigt. Koordinaten und
Aktivitätsnamen (enthalten oft Ortsnamen) bleiben bewusst draußen.
"""

from __future__ import annotations

from typing import Any

# Gewichtung je Pulszone (Methode nach Edwards): Minuten in Zone 5 zählen fünffach
ZONEN_GEWICHTE = (1, 2, 3, 4, 5)
# Ohne Pulsdaten wird eine lockere Einheit angenommen (Zone 2)
ERSATZGEWICHT_OHNE_PULS = 2

AKTIVITAETSARTEN = {
    "running": "Lauf",
    "trail_running": "Traillauf",
    "treadmill_running": "Laufband",
    "track_running": "Bahnlauf",
    "indoor_running": "Hallenlauf",
    "virtual_run": "Virtueller Lauf",
    "lap_swimming": "Becken",
    "open_water_swimming": "Freiwasser",
}


def _zahl(wert: Any, stellen: int = 0) -> float | int | None:
    """Rundet Zahlen und gibt für alles andere None zurück."""
    if isinstance(wert, bool) or not isinstance(wert, (int, float)):
        return None
    return round(wert, stellen) if stellen else round(wert)


def _unterfeld(eintrag: Any, *pfad: str) -> Any:
    """Liest ein verschachteltes Feld, ohne bei Lücken abzubrechen."""
    for feld in pfad:
        if not isinstance(eintrag, dict):
            return None
        eintrag = eintrag.get(feld)
    return eintrag


def bestimme_sport(garmin_typ: str) -> str | None:
    """Ordnet Garmins Aktivitätstyp Laufen oder Schwimmen zu."""
    if "swimming" in garmin_typ:
        return "schwimmen"
    if "running" in garmin_typ or garmin_typ == "virtual_run":
        return "laufen"
    return None


def _berechne_belastung(zonen_sekunden: list[float], dauer_s: float) -> int:
    """Belastungspunkte aus Zeit je Pulszone; ohne Pulsdaten aus der Dauer geschätzt."""
    if sum(zonen_sekunden) > 0:
        return round(sum(s / 60 * g for s, g in zip(zonen_sekunden, ZONEN_GEWICHTE)))
    return round(dauer_s / 60 * ERSATZGEWICHT_OHNE_PULS)


def _bahnlaenge_m(roh: dict) -> int | None:
    """Rechnet die Bahnlänge über Garmins Einheitenfaktor in Meter um."""
    laenge = roh.get("poolLength")
    faktor = _unterfeld(roh, "unitOfPoolLength", "factor")
    if not laenge or not faktor:
        return None
    return _zahl(laenge / faktor)


def bereite_aktivitaet_auf(roh: dict) -> dict | None:
    """Übersetzt eine Aktivität; andere Sportarten und leere Einträge ergeben None."""
    garmin_typ = _unterfeld(roh, "activityType", "typeKey") or ""
    sport = bestimme_sport(garmin_typ)
    distanz_m = roh.get("distance") or 0
    dauer_s = roh.get("duration") or 0
    beginn = roh.get("startTimeLocal")
    if sport is None or distanz_m <= 0 or dauer_s <= 0 or not beginn:
        return None

    # Pausen am Beckenrand oder an der Ampel sollen das Tempo nicht verfälschen
    bewegungszeit_s = roh.get("movingDuration") or dauer_s
    bezugsstrecke_m = 1000 if sport == "laufen" else 100
    zonen_sekunden = [roh.get(f"hrTimeInZone_{zone}") or 0 for zone in range(1, 6)]

    return {
        "datum": beginn[:10],
        "beginn": beginn[11:16],
        "sport": sport,
        "art": AKTIVITAETSARTEN.get(garmin_typ, "Lauf" if sport == "laufen" else "Schwimmen"),
        "distanz_m": _zahl(distanz_m),
        "dauer_s": _zahl(dauer_s),
        # Laufen: Sekunden je km, Schwimmen: Sekunden je 100 m
        "tempo_s": _zahl(bewegungszeit_s / distanz_m * bezugsstrecke_m, 1),
        "puls": _zahl(roh.get("averageHR")),
        "puls_max": _zahl(roh.get("maxHR")),
        "hoehenmeter": _zahl(roh.get("elevationGain")),
        "zonen_s": [_zahl(sekunden) for sekunden in zonen_sekunden],
        "belastung": _berechne_belastung(zonen_sekunden, dauer_s),
        "swolf": _zahl(roh.get("averageSwolf") or roh.get("avgSwolf")) if sport == "schwimmen" else None,
        "bahnlaenge_m": _bahnlaenge_m(roh) if sport == "schwimmen" else None,
    }


def bereite_gesundheit_auf(rohdaten: dict[str, list[dict]]) -> list[dict]:
    """Führt Tageswerte, Schlaf, HFV und VO2max je Kalendertag zusammen."""
    tage: dict[str, dict] = {}

    def tag(datum: str | None) -> dict:
        """Liefert den Sammeleintrag eines Tages. Einträge ohne Datum laufen ins Leere."""
        return tage.setdefault(datum, {}) if datum else {}

    for eintrag in rohdaten["tageswerte"]:
        tag(eintrag.get("calendarDate"))["ruhepuls"] = _zahl(_unterfeld(eintrag, "heartRate", "restingValue"))
    for eintrag in rohdaten["schlaf"]:
        ziel = tag(eintrag.get("calendarDate"))
        ziel["schlafwert"] = _zahl(_unterfeld(eintrag, "sleepScores", "overall", "value"))
        ziel["schlaf_h"] = _zahl((eintrag.get("sleepTimeSeconds") or 0) / 3600, 1) or None
    for eintrag in rohdaten["hfv"]:
        ziel = tag(eintrag.get("calendarDate"))
        ziel["hfv"] = _zahl(eintrag.get("lastNightAvg"))
        ziel["hfv_unten"] = _zahl(_unterfeld(eintrag, "baseline", "balancedLow"))
        ziel["hfv_oben"] = _zahl(_unterfeld(eintrag, "baseline", "balancedUpper"))
    for eintrag in rohdaten["vo2max"]:
        lauf = eintrag.get("generic") or {}
        tag(lauf.get("calendarDate"))["vo2max"] = _zahl(lauf.get("vo2MaxPreciseValue") or lauf.get("vo2MaxValue"), 1)

    alle_felder = ("ruhepuls", "schlafwert", "schlaf_h", "hfv", "hfv_unten", "hfv_oben", "vo2max")
    return [{"datum": datum, **{feld: tage[datum].get(feld) for feld in alle_felder}} for datum in sorted(tage)]


def bereite_pulszonen_auf(rohdaten: list[dict]) -> list[int] | None:
    """Liefert die Untergrenzen der fünf Pulszonen, bevorzugt die fürs Laufen."""
    nach_sport = {eintrag.get("sport"): eintrag for eintrag in rohdaten}
    eintrag = nach_sport.get("RUNNING") or nach_sport.get("DEFAULT")
    if not eintrag:
        return None
    untergrenzen = [_zahl(eintrag.get(f"zone{zone}Floor")) for zone in range(1, 6)]
    return untergrenzen if all(untergrenzen) else None


def bereite_aktivitaeten_auf(rohliste: list[dict]) -> list[dict]:
    """Übersetzt alle Aktivitäten und sortiert sie von alt nach neu."""
    aufbereitet = [bereite_aktivitaet_auf(roh) for roh in rohliste]
    return sorted((a for a in aufbereitet if a), key=lambda a: (a["datum"], a["beginn"]))
