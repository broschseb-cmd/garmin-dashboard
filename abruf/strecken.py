"""Liest die Aufzeichnung einer Aktivität und macht daraus eine veröffentlichbare Strecke.

Start und Ziel verraten oft die Wohnadresse. Deshalb fehlt um beide Punkte ein
Kreis, und zwar schon in den veröffentlichten Daten. Der Mittelpunkt ist um einen
geheimen, je Gegend gleichbleibenden Versatz verschoben: Sonst ließe sich die
Adresse als Mittelpunkt der Lücke ablesen.
"""

from __future__ import annotations

import hashlib
import hmac
import io
import math
import zipfile
from datetime import datetime

from garmin_fit_sdk import Decoder, Stream

ERDRADIUS_M = 6_371_000
METER_JE_BREITENGRAD = 111_320
# FIT-Dateien speichern Winkel als Bruchteil von 2^31
GRAD_JE_SEMICIRCLE = 180 / 2**31
VERSATZ_ANTEIL = 0.4
MAX_PUNKTE_JE_STRECKE = 160
# Längere Lücken zwischen zwei Messungen sind Pausen und zählen nicht zum Tempo
PAUSE_AB_S = 10
MINDESTREST_KM = 0.1


def lies_messpunkte(zip_inhalt: bytes) -> list[dict]:
    """Packt die FIT-Datei aus und liefert je Messung Zeit, Ort, Distanz und Puls."""
    with zipfile.ZipFile(io.BytesIO(zip_inhalt)) as archiv:
        fit_namen = [name for name in archiv.namelist() if name.lower().endswith(".fit")]
        if not fit_namen:
            return []
        inhalt = archiv.read(fit_namen[0])
    nachrichten, _ = Decoder(Stream.from_byte_array(bytearray(inhalt))).read()

    punkte = []
    for messung in nachrichten.get("record_mesgs", []):
        breite, laenge = messung.get("position_lat"), messung.get("position_long")
        hat_ort = breite is not None and laenge is not None
        if isinstance(messung.get("timestamp"), datetime):
            punkte.append(
                {
                    "zeit": messung["timestamp"],
                    "ort": (breite * GRAD_JE_SEMICIRCLE, laenge * GRAD_JE_SEMICIRCLE) if hat_ort else None,
                    "distanz_m": messung.get("distance"),
                    "puls": messung.get("heart_rate"),
                }
            )
    return punkte


def abstand_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Entfernung zweier Koordinaten auf der Erdkugel."""
    breite_a, breite_b = math.radians(a[0]), math.radians(b[0])
    halbe_breite = math.sin((breite_b - breite_a) / 2)
    halbe_laenge = math.sin(math.radians(b[1] - a[1]) / 2)
    return 2 * ERDRADIUS_M * math.asin(
        math.sqrt(halbe_breite**2 + math.cos(breite_a) * math.cos(breite_b) * halbe_laenge**2)
    )


def _verschobener_mittelpunkt(ort: tuple[float, float], radius_m: float, geheimnis: str) -> tuple[float, float]:
    """Verschiebt den Kreis. Gleiche Gegend ergibt gleichen Versatz, damit er sich nicht herausmitteln lässt."""
    gegend = f"{ort[0]:.2f},{ort[1]:.2f}".encode()
    zufallsbytes = hmac.new(geheimnis.encode(), gegend, hashlib.sha256).digest()
    winkel = int.from_bytes(zufallsbytes[:4]) / 2**32 * 2 * math.pi
    # Mindestens der halbe Versatz, sonst läge die Adresse womöglich doch in der Mitte
    weite_m = radius_m * VERSATZ_ANTEIL * (0.5 + int.from_bytes(zufallsbytes[4:8]) / 2**33)
    return (
        ort[0] + weite_m * math.cos(winkel) / METER_JE_BREITENGRAD,
        ort[1] + weite_m * math.sin(winkel) / (METER_JE_BREITENGRAD * math.cos(math.radians(ort[0]))),
    )


def kuerze_strecke(punkte: list[dict], mindestabstand_m: float, geheimnis: str) -> list[list[list[float]]]:
    """Entfernt alles in der Nähe von Start und Ziel. Übrig bleiben ein oder mehrere Teilstücke.

    Jeder Punkt der Rückgabe ist mindestens mindestabstand_m von Start und Ziel entfernt.
    """
    orte = [punkt["ort"] for punkt in punkte if punkt["ort"]]
    if not orte:
        return []
    radius_m = mindestabstand_m / (1 - VERSATZ_ANTEIL)
    mittelpunkte = [_verschobener_mittelpunkt(ort, radius_m, geheimnis) for ort in (orte[0], orte[-1])]

    teilstuecke: list[list[list[float]]] = [[]]
    for ort in orte:
        if all(abstand_m(ort, mitte) > radius_m for mitte in mittelpunkte):
            teilstuecke[-1].append([round(ort[0], 5), round(ort[1], 5)])
        elif teilstuecke[-1]:
            teilstuecke.append([])
    teilstuecke = [stueck for stueck in teilstuecke if len(stueck) > 1]

    schrittweite = math.ceil(sum(map(len, teilstuecke)) / MAX_PUNKTE_JE_STRECKE) or 1
    return [[*stueck[:-1:schrittweite], stueck[-1]] for stueck in teilstuecke]


def berechne_kilometer(punkte: list[dict]) -> list[dict]:
    """Tempo und Puls je Kilometer; der angebrochene letzte zählt ab 100 m."""
    kilometer: list[dict] = []
    zeit_s, pulswerte, abschnitt_beginn_m = 0.0, [], 0.0
    messungen = [punkt for punkt in punkte if punkt["distanz_m"] is not None]

    def schliesse_ab(laenge_m: float) -> None:
        kilometer.append(
            {
                "km": round(laenge_m / 1000, 2),
                "tempo_s": round(zeit_s / laenge_m * 1000),
                "puls": round(sum(pulswerte) / len(pulswerte)) if pulswerte else None,
            }
        )

    for vorher, jetzt in zip(messungen, messungen[1:]):
        vergangen_s = (jetzt["zeit"] - vorher["zeit"]).total_seconds()
        zeit_s += vergangen_s if vergangen_s <= PAUSE_AB_S else 0
        if jetzt["puls"]:
            pulswerte.append(jetzt["puls"])
        laenge_m = jetzt["distanz_m"] - abschnitt_beginn_m
        if laenge_m >= 1000:
            schliesse_ab(laenge_m)
            zeit_s, pulswerte, abschnitt_beginn_m = 0.0, [], jetzt["distanz_m"]
    if messungen:
        rest_m = messungen[-1]["distanz_m"] - abschnitt_beginn_m
        if rest_m >= MINDESTREST_KM * 1000 and zeit_s:
            schliesse_ab(rest_m)
    return kilometer


def berechne_zonen(punkte: list[dict], untergrenzen: list[int] | None) -> list[int] | None:
    """Sekunden je Pulszone, passend zu den heute gültigen Zonengrenzen."""
    if not untergrenzen or not any(punkt["puls"] for punkt in punkte):
        return None
    sekunden = [0.0] * 5
    for vorher, jetzt in zip(punkte, punkte[1:]):
        vergangen_s = (jetzt["zeit"] - vorher["zeit"]).total_seconds()
        zone = sum(1 for grenze in untergrenzen if (jetzt["puls"] or 0) >= grenze)
        if zone and vergangen_s <= PAUSE_AB_S:
            sekunden[zone - 1] += vergangen_s
    return [round(wert) for wert in sekunden]
