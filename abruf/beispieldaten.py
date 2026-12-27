"""Erzeugt erfundene Rohdaten im Format der Garmin Personal API.

Damit laufen Dashboard und Tests, bevor ein Garmin-Key vorliegt. Die Daten
durchlaufen dieselbe Aufbereitung wie echte.
"""

from __future__ import annotations

import math
import random
from datetime import date, timedelta

ZEITRAUM_TAGE = 365
# (Wochentag, Sport, Rolle, Anteil am Wochenumfang)
WOCHENMUSTER = [
    (0, "schwimmen", "technik", 0.45),
    (1, "laufen", "tempo", 0.28),
    (3, "laufen", "locker", 0.28),
    (4, "schwimmen", "tempo", 0.55),
    (6, "laufen", "lang", 0.44),
]
# Anteil der Zeit in den fünf Pulszonen je Trainingsart
ZONEN_ANTEILE = {
    "locker": (0.15, 0.62, 0.20, 0.03, 0.0),
    "lang": (0.10, 0.60, 0.26, 0.04, 0.0),
    "tempo": (0.12, 0.28, 0.22, 0.28, 0.10),
    "technik": (0.35, 0.50, 0.13, 0.02, 0.0),
}
TEMPO_AUFSCHLAG_LAUFEN = {"locker": 34, "lang": 40, "tempo": 0}


def _erzeuge_aktivitaet(tag: date, sport: str, rolle: str, anteil: float, fortschritt: float, zufall: random.Random) -> dict:
    """Erzeugt eine einzelne Einheit. fortschritt läuft über das Jahr von 0 bis 1."""
    entlastung = 0.75 if tag.toordinal() // 7 % 4 == 3 else 1.0
    schwankung = zufall.uniform(0.9, 1.1)
    ist_lauf = sport == "laufen"

    if ist_lauf:
        distanz_m = (20_000 + 14_000 * fortschritt) * anteil * entlastung * schwankung
        tempo_s = 352 - 26 * fortschritt + TEMPO_AUFSCHLAG_LAUFEN[rolle] + zufall.gauss(0, 6)
        dauer_s = distanz_m / 1000 * tempo_s
    else:
        distanz_m = round((3000 + 1600 * fortschritt) * anteil * entlastung * schwankung / 50) * 50
        tempo_s = 136 - 14 * fortschritt + (6 if rolle == "technik" else 0) + zufall.gauss(0, 2.2)
        dauer_s = distanz_m / 100 * tempo_s

    puls = {"locker": 139, "lang": 142, "tempo": 156, "technik": 124}[rolle] - (0 if ist_lauf else 6)
    aktivitaet = {
        "activityName": "Beispiel",
        "startTimeLocal": f"{tag.isoformat()} {'18:10:00' if tag.weekday() < 5 else '09:30:00'}",
        "activityType": {"typeKey": "running" if ist_lauf else "lap_swimming"},
        "distance": distanz_m,
        # Beckenschwimmen enthält Pausen am Rand
        "duration": dauer_s * (1.0 if ist_lauf else 1.18),
        "movingDuration": dauer_s,
        "averageHR": puls + zufall.gauss(0, 3),
        "maxHR": puls + 22 + zufall.gauss(0, 4),
        "elevationGain": distanz_m / 1000 * zufall.uniform(3, 11) if ist_lauf else None,
    }
    for zone, zonenanteil in enumerate(ZONEN_ANTEILE[rolle], start=1):
        aktivitaet[f"hrTimeInZone_{zone}"] = dauer_s * zonenanteil
    if not ist_lauf:
        aktivitaet |= {
            "averageSwolf": 47 - 6 * fortschritt + zufall.gauss(0, 1),
            "poolLength": 2500,
            "unitOfPoolLength": {"factor": 100},
        }
    return aktivitaet


def erzeuge_rohdaten(heute: date) -> dict[str, list[dict]]:
    """Erzeugt ein Jahr Training. Der feste Startwert macht das Ergebnis wiederholbar."""
    zufall = random.Random(42)
    rohdaten: dict[str, list[dict]] = {
        "aktivitaeten": [], "tageswerte": [], "schlaf": [], "hfv": [], "vo2max": [],
        "pulszonen": [{"sport": "RUNNING", **{f"zone{z}Floor": p for z, p in enumerate((96, 115, 134, 153, 172), 1)}}],
    }

    for tage_zurueck in range(ZEITRAUM_TAGE, -1, -1):
        tag = heute - timedelta(days=tage_zurueck)
        fortschritt = 1 - tage_zurueck / ZEITRAUM_TAGE
        for wochentag, sport, rolle, anteil in WOCHENMUSTER:
            # Rund jede zwölfte Einheit fällt aus; heute steht noch nichts drin
            if tag.weekday() == wochentag and tage_zurueck > 0 and zufall.random() > 0.08:
                rohdaten["aktivitaeten"].append(
                    _erzeuge_aktivitaet(tag, sport, rolle, anteil, fortschritt, zufall)
                )

        datum = tag.isoformat()
        welle = math.sin(tage_zurueck / 9)
        rohdaten["tageswerte"].append(
            {"calendarDate": datum, "heartRate": {"restingValue": 52 - 4 * fortschritt - welle + zufall.gauss(0, 0.9)}}
        )
        rohdaten["schlaf"].append(
            {
                "calendarDate": datum,
                "sleepTimeSeconds": (7.2 + 0.4 * welle + zufall.gauss(0, 0.5)) * 3600,
                "sleepScores": {"overall": {"value": min(96, 78 + 5 * welle + zufall.gauss(0, 6))}},
            }
        )
        rohdaten["hfv"].append(
            {
                "calendarDate": datum,
                "lastNightAvg": 54 + 5 * fortschritt + 4 * welle + zufall.gauss(0, 3),
                "baseline": {"balancedLow": 48 + 4 * fortschritt, "balancedUpper": 64 + 4 * fortschritt},
            }
        )
        if tag.weekday() == 6:
            rohdaten["vo2max"].append(
                {"generic": {"calendarDate": datum, "vo2MaxPreciseValue": 45.5 + 4 * fortschritt + zufall.gauss(0, 0.25)}}
            )
    return rohdaten
