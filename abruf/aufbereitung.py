"""Wandelt Garmins Rohdaten in das schlanke Format des Dashboards um.

Es wird nur übernommen, was das Dashboard anzeigt. Startkoordinaten, Namen und
Kennungen aus Garmin Connect bleiben draußen. Strecken entstehen in strecken.py.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

from .strecken import berechne_kilometer, berechne_zonen, kuerze_strecke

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
    "walking": "Gehen",
    "hiking": "Wandern",
    "cycling": "Radfahren",
    "road_biking": "Rennrad",
    "mountain_biking": "Mountainbike",
    "gravel_cycling": "Gravelbike",
    "indoor_cycling": "Radfahren drinnen",
    "virtual_ride": "Virtuelle Radfahrt",
    "strength_training": "Krafttraining",
    "indoor_cardio": "Cardio",
    "hiit": "HIIT",
    "yoga": "Yoga",
    "pilates": "Pilates",
    "elliptical": "Crosstrainer",
    "indoor_rowing": "Rudern drinnen",
    "breathwork": "Atemübung",
}
# Garmins Einordnung, wofür eine Einheit gut war
TRAININGSNUTZEN = {
    "RECOVERY": "Erholung",
    "AEROBIC_BASE": "Grundlage",
    "TEMPO": "Tempo",
    "LACTATE_THRESHOLD": "Schwelle",
    "VO2MAX": "VO₂max",
    "ANAEROBIC_CAPACITY": "Anaerob",
    "SPEED": "Schnelligkeit",
}
VERLAUF_SCHRITT_MIN = 10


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


def bestimme_sport(garmin_typ: str) -> str:
    """Ordnet Garmins Aktivitätstyp Laufen, Schwimmen oder den übrigen Sportarten zu."""
    if "swimming" in garmin_typ:
        return "schwimmen"
    if "running" in garmin_typ or garmin_typ == "virtual_run":
        return "laufen"
    return "andere"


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
    """Übersetzt eine Aktivität; leere Einträge ergeben None."""
    garmin_typ = _unterfeld(roh, "activityType", "typeKey") or ""
    sport = bestimme_sport(garmin_typ)
    distanz_m = roh.get("distance") or 0
    dauer_s = roh.get("duration") or 0
    beginn = roh.get("startTimeLocal")
    if dauer_s <= 0 or not beginn or (sport != "andere" and distanz_m <= 0):
        return None

    # Pausen am Beckenrand oder an der Ampel sollen das Tempo nicht verfälschen
    bewegungszeit_s = roh.get("movingDuration") or dauer_s
    bezugsstrecke_m = 100 if sport == "schwimmen" else 1000
    zonen_sekunden = [roh.get(f"hrTimeInZone_{zone}") or 0 for zone in range(1, 6)]

    return {
        "datum": beginn[:10],
        "beginn": beginn[11:16],
        "sport": sport,
        "art": AKTIVITAETSARTEN.get(garmin_typ, {"laufen": "Lauf", "schwimmen": "Schwimmen"}.get(sport, "Sonstiges")),
        "distanz_m": _zahl(distanz_m),
        "dauer_s": _zahl(dauer_s),
        # Schwimmen: Sekunden je 100 m, sonst je km
        "tempo_s": _zahl(bewegungszeit_s / distanz_m * bezugsstrecke_m, 1) if distanz_m else None,
        "puls": _zahl(roh.get("averageHR")),
        "puls_max": _zahl(roh.get("maxHR")),
        "hoehenmeter": _zahl(roh.get("elevationGain")),
        "zonen_s": [_zahl(sekunden) for sekunden in zonen_sekunden],
        "belastung": _berechne_belastung(zonen_sekunden, dauer_s),
        "swolf": _zahl(roh.get("averageSwolf") or roh.get("avgSwolf")) if sport == "schwimmen" else None,
        "bahnlaenge_m": _bahnlaenge_m(roh) if sport == "schwimmen" else None,
        "kalorien": _zahl(roh.get("calories")),
        "schritte": _zahl(roh.get("steps")),
        "trittfrequenz": _zahl(roh.get("averageRunningCadenceInStepsPerMinute")),
        "leistung": _zahl(roh.get("avgPower")),
        "schrittlaenge_cm": _zahl(roh.get("avgStrideLength")),
        "bodenkontakt_ms": _zahl(roh.get("avgGroundContactTime")),
        "vertikal_cm": _zahl(roh.get("avgVerticalOscillation"), 1),
        "effekt_aerob": _zahl(roh.get("aerobicTrainingEffect"), 1),
        "effekt_anaerob": _zahl(roh.get("anaerobicTrainingEffect"), 1),
        "nutzen": TRAININGSNUTZEN.get(roh.get("trainingEffectLabel")),
        "body_battery": _zahl(roh.get("differenceBodyBattery")),
        "ort": roh.get("locationName"),
    }


# Feldname im Dashboard: Weg zum Wert in Garmins Tageswerten
TAGESFELDER = {
    "ruhepuls": ("heartRate", "restingValue"),
    "puls_min": ("heartRate", "minValue"),
    "puls_max": ("heartRate", "maxValue"),
    "schritte": ("movement", "steps", "value"),
    "schrittziel": ("movement", "steps", "goal"),
    "tagesstrecke_m": ("movement", "steps", "distanceInMeters"),
    "etagen": ("movement", "floorsAscended", "value"),
    "kalorien": ("calories", "burnedTotal"),
    "kalorien_aktiv": ("calories", "burnedActive"),
    "intensiv_moderat": ("intensityMinutes", "moderate"),
    "intensiv_hoch": ("intensityMinutes", "vigorous"),
    "intensiv_ziel": ("intensityMinutes", "goal"),
    "stress": ("stress", "avgLevel"),
    "stress_max": ("stress", "maxLevel"),
    "energie": ("bodyBattery", "latestValue"),
    "energie_max": ("bodyBattery", "maxValue"),
    "energie_min": ("bodyBattery", "minValue"),
    "atmung": ("respiration", "avgValue"),
    "getrunken_ml": ("hydration", "consumedInFractionalMl"),
}
SCHLAFFELDER = {
    "schlafwert": ("sleepScores", "overall", "value"),
    "tief_s": ("deepSleepSeconds",),
    "leicht_s": ("lightSleepSeconds",),
    "rem_s": ("remSleepSeconds",),
    "wach_s": ("awakeSleepSeconds",),
    "schlafbedarf_min": ("sleepNeed", "actual"),
    "schlafpuls": ("avgHeartRate",),
}
ALLE_TAGESFELDER = (
    "ruhepuls", "schlafwert", "schlaf_h", "hfv", "hfv_unten", "hfv_oben", "vo2max",
    *(feld for feld in (*TAGESFELDER, *SCHLAFFELDER) if feld not in ("ruhepuls", "schlafwert")),
    "eingeschlafen", "aufgewacht", "gewicht_kg", "bmi", "sauerstoff",
)


def _uhrzeit(lokale_millisekunden: Any) -> str | None:
    """Garmin kodiert Ortszeiten so, als wären sie UTC; daraus wird HH:MM."""
    if not isinstance(lokale_millisekunden, int):
        return None
    return datetime.fromtimestamp(lokale_millisekunden / 1000, timezone.utc).strftime("%H:%M")


def _beschreibe_spalten(beschreibungen: list[dict] | None, endung: str) -> dict[str, int]:
    """Ordnet Garmins Spaltennamen ihrer Position in den Wertelisten zu."""
    ergebnis = {}
    for beschreibung in beschreibungen or []:
        name = next((w for f, w in beschreibung.items() if f.lower().endswith("key")), None)
        position = next((w for f, w in beschreibung.items() if f.lower().endswith(endung)), None)
        if name is not None and position is not None:
            ergebnis[str(name).lower()] = position
    return ergebnis


def _finde_spalte(spalten: dict[str, int], *woerter: str) -> int | None:
    """Position der ersten Spalte, deren Name eines der Wörter enthält."""
    return next((position for name, position in spalten.items() if any(wort in name for wort in woerter)), None)


def bereite_gesundheit_auf(rohdaten: dict[str, list[dict]]) -> list[dict]:
    """Führt alle Werte je Kalendertag zusammen."""
    tage: dict[str, dict] = {}

    def tag(datum: str | None) -> dict:
        """Liefert den Sammeleintrag eines Tages. Einträge ohne Datum laufen ins Leere."""
        return tage.setdefault(datum, {}) if datum else {}

    for eintrag in rohdaten["tageswerte"]:
        werte = {feld: _zahl(_unterfeld(eintrag, *pfad)) for feld, pfad in TAGESFELDER.items()}
        tag(eintrag.get("calendarDate")).update(werte)
    for eintrag in rohdaten["schlaf"]:
        ziel = tag(eintrag.get("calendarDate"))
        ziel.update({feld: _zahl(_unterfeld(eintrag, *pfad)) for feld, pfad in SCHLAFFELDER.items()})
        ziel["schlaf_h"] = _zahl((eintrag.get("sleepTimeSeconds") or 0) / 3600, 1) or None
        ziel["eingeschlafen"] = _uhrzeit(eintrag.get("sleepStartTimestampLocal"))
        ziel["aufgewacht"] = _uhrzeit(eintrag.get("sleepEndTimestampLocal"))
    for eintrag in rohdaten["hfv"]:
        ziel = tag(eintrag.get("calendarDate"))
        ziel["hfv"] = _zahl(eintrag.get("lastNightAvg"))
        ziel["hfv_unten"] = _zahl(_unterfeld(eintrag, "baseline", "balancedLow"))
        ziel["hfv_oben"] = _zahl(_unterfeld(eintrag, "baseline", "balancedUpper"))
    for eintrag in rohdaten["vo2max"]:
        lauf = eintrag.get("generic") or {}
        tag(lauf.get("calendarDate"))["vo2max"] = _zahl(lauf.get("vo2MaxPreciseValue") or lauf.get("vo2MaxValue"), 1)
    for eintrag in rohdaten.get("gewicht", []):
        messung = eintrag.get("latestWeight") or {}
        gramm = _zahl(messung.get("weight"))
        if gramm:
            tag(eintrag.get("summaryDate")).update(gewicht_kg=round(gramm / 1000, 1), bmi=_zahl(messung.get("bmi"), 1))
    for eintrag in rohdaten.get("sauerstoff", []):
        spalten = _beschreibe_spalten(eintrag.get("spO2HourlyAveragesDescriptorList"), "index")
        position = _finde_spalte(spalten, "spo2", "average", "reading")
        werte = [
            zeile[position] for zeile in eintrag.get("spO2HourlyAverages") or []
            if position is not None and len(zeile) > position and _zahl(zeile[position])
        ]
        if werte:
            tag(eintrag.get("calendarDate"))["sauerstoff"] = _zahl(sum(werte) / len(werte))

    return [{"datum": datum, **{feld: tage[datum].get(feld) for feld in ALLE_TAGESFELDER}} for datum in sorted(tage)]


def _bereite_tagesverlauf_auf(
    antwort: dict, datum: str, werteliste: str, spaltenliste: str, wort: str, zeitzone: str
) -> list[list[int]]:
    """Mittelt Messungen über zehn Minuten; Ergebnis: [Minute seit Mitternacht, Wert]."""
    spalten = _beschreibe_spalten(antwort.get(spaltenliste), "index")
    zeitspalte, wertspalte = _finde_spalte(spalten, "timestamp"), _finde_spalte(spalten, wort)
    if zeitspalte is None or wertspalte is None:
        return []
    abschnitte: dict[int, list[float]] = {}
    for zeile in antwort.get(werteliste) or []:
        if len(zeile) <= max(zeitspalte, wertspalte) or not zeile[zeitspalte] or not _zahl(zeile[wertspalte]):
            continue
        ortszeit = datetime.fromtimestamp(zeile[zeitspalte] / 1000, ZoneInfo(zeitzone))
        if ortszeit.date().isoformat() != datum:
            continue
        minute = (ortszeit.hour * 60 + ortszeit.minute) // VERLAUF_SCHRITT_MIN * VERLAUF_SCHRITT_MIN
        abschnitte.setdefault(minute, []).append(zeile[wertspalte])
    return [[minute, round(sum(werte) / len(werte))] for minute, werte in sorted(abschnitte.items())]


def bereite_verlaeufe_auf(rohdaten: dict[str, list[dict]], zeitzone: str) -> dict[str, dict[str, list[list[int]]]]:
    """Verlauf von Puls und Body Battery je Kalendertag."""
    verlaeufe: dict[str, dict] = {}
    for antwort in rohdaten.get("puls_tage", []):
        if datum := antwort.get("calendarDate"):
            verlaeufe.setdefault(datum, {})["puls"] = _bereite_tagesverlauf_auf(
                antwort, datum, "heartRateValues", "heartRateValueDescriptors", "heartrate", zeitzone
            )
    for antwort in rohdaten.get("energie_tage", []):
        if datum := antwort.get("date"):
            verlaeufe.setdefault(datum, {})["energie"] = _bereite_tagesverlauf_auf(
                antwort, datum, "bodyBatteryValuesArray", "bodyBatteryValueDescriptorDTOList", "level", zeitzone
            )
    return verlaeufe


def bereite_pulszonen_auf(rohdaten: list[dict]) -> list[int] | None:
    """Liefert die Untergrenzen der fünf Pulszonen, bevorzugt die fürs Laufen."""
    nach_sport = {eintrag.get("sport"): eintrag for eintrag in rohdaten}
    eintrag = nach_sport.get("RUNNING") or nach_sport.get("DEFAULT")
    if not eintrag:
        return None
    untergrenzen = [_zahl(eintrag.get(f"zone{zone}Floor")) for zone in range(1, 6)]
    return untergrenzen if all(untergrenzen) else None


def bereite_aktivitaeten_auf(
    rohliste: list[dict],
    messpunkte: dict[Any, list[dict]] | None = None,
    untergrenzen: list[int] | None = None,
    rand_ausblenden_m: float = 0,
    geheimnis: str = "",
) -> list[dict]:
    """Übersetzt alle Aktivitäten, ergänzt ihre Aufzeichnung und sortiert sie von alt nach neu."""
    aufbereitet = []
    for roh in rohliste:
        aktivitaet = bereite_aktivitaet_auf(roh)
        if not aktivitaet:
            continue
        punkte = (messpunkte or {}).get(roh.get("activityId"))
        if punkte is not None:
            aktivitaet["strecke"] = kuerze_strecke(punkte, rand_ausblenden_m, geheimnis)
            aktivitaet["kilometer"] = berechne_kilometer(punkte) if aktivitaet["sport"] != "schwimmen" else []
            # Garmins Zonenzeiten beruhen auf den Grenzen, die bei der Aufzeichnung galten
            zonen = berechne_zonen(punkte, untergrenzen)
            if zonen:
                aktivitaet["zonen_s"] = zonen
                aktivitaet["belastung"] = _berechne_belastung(zonen, aktivitaet["dauer_s"])
        aufbereitet.append(aktivitaet)
    return sorted(aufbereitet, key=lambda a: (a["datum"], a["beginn"]))
