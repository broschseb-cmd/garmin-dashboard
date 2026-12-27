"""Ergänzt den zuletzt veröffentlichten Stand um die neuesten Tage.

So braucht der Abruf alle zehn Minuten nur wenige Anfragen an Garmin, statt
jedes Mal ein ganzes Jahr neu zu laden.
"""

from __future__ import annotations

import json
import logging
import urllib.request
from datetime import date

protokoll = logging.getLogger(__name__)

ZEITLIMIT_S = 20


def lade_letzten_stand(adresse: str) -> dict | None:
    """Holt den veröffentlichten Datensatz; None, wenn es noch keinen brauchbaren gibt."""
    try:
        with urllib.request.urlopen(adresse, timeout=ZEITLIMIT_S) as antwort:
            stand = json.load(antwort)
    except (OSError, ValueError) as fehler:
        protokoll.warning("Letzter Stand nicht lesbar (%s), deshalb vollständiger Abruf", type(fehler).__name__)
        return None
    ist_brauchbar = isinstance(stand, dict) and stand.get("ist_beispiel") is False
    return stand if ist_brauchbar else None


def ergaenze_aktivitaeten(bisherige: list[dict], neue: list[dict], fenster_beginn: date) -> list[dict]:
    """Ersetzt alles ab fenster_beginn, damit auch gelöschte oder geänderte Einheiten stimmen."""
    aeltere = [einheit for einheit in bisherige if einheit["datum"] < fenster_beginn.isoformat()]
    return aeltere + [einheit for einheit in neue if einheit["datum"] >= fenster_beginn.isoformat()]


def schluessel(aktivitaet: dict) -> tuple[str, str]:
    """Erkennt eine Einheit wieder, ohne Garmins Kennung zu veröffentlichen."""
    return aktivitaet["datum"], aktivitaet["beginn"]


def uebernimm_aufzeichnungen(aktivitaeten: list[dict], bisherige: list[dict]) -> None:
    """Übernimmt Strecke, Kilometer und Zonen, damit jede Datei nur einmal geladen wird."""
    bekannte = {schluessel(a): a for a in bisherige if "strecke" in a}
    for aktivitaet in aktivitaeten:
        vorlage = bekannte.get(schluessel(aktivitaet))
        if vorlage and "strecke" not in aktivitaet:
            aktivitaet.update({feld: vorlage[feld] for feld in ("strecke", "kilometer", "zonen_s", "belastung")})


def ergaenze_gesundheit(bisherige: list[dict], neue: list[dict]) -> list[dict]:
    """Führt Tageswerte zusammen; ein neuer leerer Wert überschreibt keinen vorhandenen."""
    tage = {tag["datum"]: dict(tag) for tag in bisherige}
    for tag in neue:
        vorhandener_tag = tage.setdefault(tag["datum"], dict(tag))
        vorhandener_tag.update({feld: wert for feld, wert in tag.items() if wert is not None})
    return [tage[datum] for datum in sorted(tage)]
