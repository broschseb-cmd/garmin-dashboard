"""Erzeugt erfundene Rohdaten im Format der Garmin Personal API.

Damit laufen Dashboard und Tests, bevor ein Garmin-Key vorliegt. Die Daten
durchlaufen dieselbe Aufbereitung wie echte.
"""

from __future__ import annotations

import math
import random
from datetime import date, datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

ZEITRAUM_TAGE = 365
MESSABSTAND_S = 5
# Nur die jüngsten Läufe bekommen eine Aufzeichnung, das genügt für Ansicht und Tests
TAGE_MIT_AUFZEICHNUNG = 28
TAGE_MIT_VERLAUF = 30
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
        "activityId": tag.toordinal(),
        "calories": dauer_s / 60 * (12 if ist_lauf else 9),
        "aerobicTrainingEffect": zufall.uniform(2.2, 4.1),
        "anaerobicTrainingEffect": 2.1 if rolle == "tempo" else 0.3,
        "trainingEffectLabel": "TEMPO" if rolle == "tempo" else "AEROBIC_BASE",
        "differenceBodyBattery": -round(dauer_s / 300),
        "locationName": "Berlin" if ist_lauf else None,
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
    if ist_lauf:
        aktivitaet |= {
            "averageRunningCadenceInStepsPerMinute": 172 + zufall.gauss(0, 3), "avgPower": 265 + zufall.gauss(0, 15),
            "avgStrideLength": 104 + zufall.gauss(0, 4), "avgGroundContactTime": 248 + zufall.gauss(0, 6),
            "avgVerticalOscillation": 8.4 + zufall.gauss(0, 0.3), "steps": dauer_s / 60 * 172,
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


def erzeuge_messpunkte(aktivitaet: dict) -> list[dict]:
    """Erfindet eine Aufzeichnung: Anlauf über eine Straße, dann Runden auf dem Tempelhofer Feld."""
    beginn = datetime.fromisoformat(aktivitaet["startTimeLocal"])
    schritte = int(aktivitaet["duration"] // MESSABSTAND_S)
    punkte = []
    for i in range(schritte + 1):
        distanz_m = aktivitaet["distance"] * i / schritte
        # Hin- und Rückweg je 900 m, dazwischen Runden
        weg_m = min(distanz_m, aktivitaet["distance"] - distanz_m, 900)
        winkel = max(0, distanz_m - 900) / 5200 * 2 * math.pi
        ist_runde = weg_m >= 900
        breite = 52.4685 - 0.0081 * (1 - weg_m / 900) + 0.0050 * (1 - math.cos(winkel)) * ist_runde
        laenge = 13.4010 + 0.0125 * math.sin(winkel) * ist_runde
        punkte.append(
            {
                "zeit": beginn + timedelta(seconds=i * MESSABSTAND_S), "ort": (breite, laenge),
                "distanz_m": distanz_m, "puls": round(aktivitaet["averageHR"] + 9 * math.sin(i / 40)),
            }
        )
    return punkte


def _erzeuge_tageswerte(datum: str, welle: float, fortschritt: float, zufall: random.Random) -> dict:
    """Erfindet Garmins Tageszusammenfassung."""
    schritte = max(2500, round(9200 + 1500 * welle + zufall.gauss(0, 2400)))
    return {
        "calendarDate": datum,
        "heartRate": {"restingValue": 52 - 4 * fortschritt - welle + zufall.gauss(0, 0.9), "minValue": 45, "maxValue": 158},
        "movement": {
            "steps": {"goal": 9000, "value": schritte, "distanceInMeters": schritte * 0.78},
            "floorsAscended": {"value": round(zufall.uniform(4, 18))},
        },
        "calories": {"burnedTotal": 2150 + schritte * 0.05, "burnedActive": 250 + schritte * 0.05},
        "intensityMinutes": {"goal": 150, "moderate": round(zufall.uniform(0, 30)), "vigorous": round(zufall.uniform(0, 35))},
        "stress": {"avgLevel": 31 - 5 * welle + zufall.gauss(0, 4), "maxLevel": 88},
        "bodyBattery": {"latestValue": 61, "maxValue": 86 + 6 * welle + zufall.gauss(0, 4), "minValue": 22 + zufall.gauss(0, 5)},
        "respiration": {"avgValue": 14},
    }


def _ergaenze_verlauf(rohdaten: dict[str, Any], tag: date, stunden: int, zufall: random.Random) -> None:
    """Erfindet Puls und Body Battery eines Tages im Abstand von zehn Minuten."""
    mitternacht = datetime(tag.year, tag.month, tag.day, tzinfo=ZoneInfo("Europe/Berlin")).timestamp() * 1000
    zeiten = [int(mitternacht + minute * 60_000) for minute in range(0, stunden * 60, 10)]
    rohdaten["puls_tage"].append({
        "calendarDate": tag.isoformat(),
        "heartRateValueDescriptors": [{"key": "timestamp", "index": 0}, {"key": "heartrate", "index": 1}],
        "heartRateValues": [
            [zeit, round((50 if i < 42 else 68) + 6 * math.sin(i / 5) + zufall.gauss(0, 3))] for i, zeit in enumerate(zeiten)
        ],
    })
    rohdaten["energie_tage"].append({
        "date": tag.isoformat(),
        "bodyBatteryValueDescriptorDTOList": [
            {"bodyBatteryValueDescriptorIndex": 0, "bodyBatteryValueDescriptorKey": "timestamp"},
            {"bodyBatteryValueDescriptorIndex": 1, "bodyBatteryValueDescriptorKey": "bodyBatteryLevel"},
        ],
        "bodyBatteryValuesArray": [
            [zeit, round(35 + i * 1.2) if i < 42 else round(85 - (i - 42) * 0.38)] for i, zeit in enumerate(zeiten)
        ],
    })


def erzeuge_rohdaten(heute: date) -> dict[str, Any]:
    """Erzeugt ein Jahr Training. Der feste Startwert macht das Ergebnis wiederholbar."""
    zufall = random.Random(42)
    rohdaten: dict[str, Any] = {
        "aktivitaeten": [], "tageswerte": [], "schlaf": [], "hfv": [], "vo2max": [],
        "gewicht": [], "sauerstoff": [], "messpunkte": {},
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
        rohdaten["tageswerte"].append(_erzeuge_tageswerte(datum, welle, fortschritt, zufall))
        schlaf_s = (7.2 + 0.4 * welle + zufall.gauss(0, 0.5)) * 3600
        mitternacht_ms = int(datetime(tag.year, tag.month, tag.day, tzinfo=timezone.utc).timestamp() * 1000)
        rohdaten["schlaf"].append(
            {
                "calendarDate": datum,
                "sleepTimeSeconds": schlaf_s,
                "deepSleepSeconds": schlaf_s * 0.18, "remSleepSeconds": schlaf_s * 0.22,
                "lightSleepSeconds": schlaf_s * 0.60, "awakeSleepSeconds": 900,
                "sleepNeed": {"actual": 480}, "avgHeartRate": 51,
                "sleepStartTimestampLocal": mitternacht_ms - 3_000_000,
                "sleepEndTimestampLocal": mitternacht_ms - 3_000_000 + int(schlaf_s * 1000) + 900_000,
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
        rohdaten["sauerstoff"].append(
            {
                "calendarDate": datum, "spO2HourlyAverages": [[1, 95 + zufall.gauss(0, 1)]],
                "spO2HourlyAveragesDescriptorList": [
                    {"spo2ValueDescIndex": 0, "spo2ValueDescKey": "timestamp"},
                    {"spo2ValueDescIndex": 1, "spo2ValueDescKey": "spO2Reading"},
                ],
            }
        )
        if tag.weekday() == 6:
            rohdaten["gewicht"].append(
                {"summaryDate": datum, "latestWeight": {"weight": 76_500 - 2500 * fortschritt + zufall.gauss(0, 300), "bmi": 23.1}}
            )
            rohdaten["vo2max"].append(
                {"generic": {"calendarDate": datum, "vo2MaxPreciseValue": 45.5 + 4 * fortschritt + zufall.gauss(0, 0.25)}}
            )
    aufzeichnung_ab = (heute - timedelta(days=TAGE_MIT_AUFZEICHNUNG)).isoformat()
    rohdaten["messpunkte"] = {
        a["activityId"]: erzeuge_messpunkte(a) for a in rohdaten["aktivitaeten"]
        if a["activityType"]["typeKey"] == "running" and a["startTimeLocal"] >= aufzeichnung_ab
    }
    rohdaten["puls_tage"], rohdaten["energie_tage"] = [], []
    for tage_zurueck in range(TAGE_MIT_VERLAUF):
        tag = heute - timedelta(days=tage_zurueck)
        # Heute endet der erfundene Verlauf um 18 Uhr
        _ergaenze_verlauf(rohdaten, tag, 24 if tage_zurueck else 18, zufall)
    return rohdaten
