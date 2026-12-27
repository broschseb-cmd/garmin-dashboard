"""Liest konfiguration/training.json und prüft die Angaben."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

PROJEKTORDNER = Path(__file__).resolve().parent.parent
KONFIGURATIONSDATEI = PROJEKTORDNER / "konfiguration" / "training.json"
AUSGABEDATEI = PROJEKTORDNER / "website" / "daten" / "dashboard.json"

# Reihenfolge entspricht date.weekday(): Montag = 0
WOCHENTAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
SPORTARTEN = ("laufen", "schwimmen")


@dataclass(frozen=True)
class Wettkampfziel:
    """Ein Wettkampf, auf den der Plan zuläuft."""

    name: str
    datum: date
    sport: str
    distanz_m: float


@dataclass(frozen=True)
class Trainingskonfiguration:
    """Alle Einstellungen, die der Nutzer selbst festlegt."""

    zeitzone: str
    lauftage: list[int]
    schwimmtage: list[int]
    startumfang_laufen_km: float
    startumfang_schwimmen_m: float
    ziel: Wettkampfziel | None
    gesundheitsdaten_zeigen: bool
    startzeiten_zeigen: bool
    orte_zeigen: bool
    strecken_rand_ausblenden_m: float


def _wochentage_zu_nummern(kuerzel_liste: list[str], feldname: str) -> list[int]:
    """Wandelt ["Di", "So"] in [1, 6] um und meldet Tippfehler verständlich."""
    unbekannt = [kuerzel for kuerzel in kuerzel_liste if kuerzel not in WOCHENTAGE]
    if unbekannt:
        raise ValueError(f"{feldname}: unbekannte Wochentage {unbekannt}. Erlaubt: {WOCHENTAGE}")
    return sorted({WOCHENTAGE.index(kuerzel) for kuerzel in kuerzel_liste})


def _lies_ziel(angaben: dict | None) -> Wettkampfziel | None:
    """Liest das optionale Wettkampfziel."""
    if not angaben:
        return None
    if angaben["sport"] not in SPORTARTEN:
        raise ValueError(f"ziel.sport muss einer von {SPORTARTEN} sein")
    return Wettkampfziel(
        name=angaben["name"],
        datum=date.fromisoformat(angaben["datum"]),
        sport=angaben["sport"],
        distanz_m=float(angaben["distanz_m"]),
    )


def lade_konfiguration(datei: Path = KONFIGURATIONSDATEI) -> Trainingskonfiguration:
    """Lädt die Konfiguration aus der JSON-Datei."""
    rohdaten = json.loads(datei.read_text(encoding="utf-8"))
    return Trainingskonfiguration(
        zeitzone=rohdaten["zeitzone"],
        lauftage=_wochentage_zu_nummern(rohdaten["lauftage"], "lauftage"),
        schwimmtage=_wochentage_zu_nummern(rohdaten["schwimmtage"], "schwimmtage"),
        startumfang_laufen_km=float(rohdaten["startumfang"]["laufen_km"]),
        startumfang_schwimmen_m=float(rohdaten["startumfang"]["schwimmen_m"]),
        ziel=_lies_ziel(rohdaten.get("ziel")),
        gesundheitsdaten_zeigen=bool(rohdaten["gesundheitsdaten_zeigen"]),
        startzeiten_zeigen=bool(rohdaten["startzeiten_zeigen"]),
        orte_zeigen=bool(rohdaten["orte_zeigen"]),
        strecken_rand_ausblenden_m=float(rohdaten["strecken_rand_ausblenden_m"]),
    )
