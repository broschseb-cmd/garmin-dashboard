"""Holt Rohdaten über Garmins offizielle Personal API (nur lesend)."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterator
from datetime import date, timedelta
from typing import Any

from garmin_personal_api import (
    GarminPersonalApiClient,
    HttpError,
    PersonalApiAuthenticator,
    resolve_api_key,
)

protokoll = logging.getLogger(__name__)

AKTIVITAETEN_ZEITRAUM_TAGE = 365
GESUNDHEIT_ZEITRAUM_TAGE = 182
# Schlafdaten liefert Garmin nur für höchstens 31 Tage je Anfrage
TAGE_JE_ANFRAGE = 28
AKTIVITAETEN_JE_SEITE = 100
PAUSE_ZWISCHEN_ANFRAGEN_S = 1.0
VERSUCHE_JE_ANFRAGE = 4
VORUEBERGEHENDE_FEHLER = {429, 500, 502, 503, 504}


def _mit_wiederholung(anfrage: Callable[[], Any]) -> Any:
    """Führt eine Anfrage aus und wiederholt sie bei Überlastung mit wachsender Pause."""
    for versuch in range(VERSUCHE_JE_ANFRAGE):
        time.sleep(PAUSE_ZWISCHEN_ANFRAGEN_S)
        try:
            return anfrage()
        except HttpError as fehler:
            letzter_versuch = versuch == VERSUCHE_JE_ANFRAGE - 1
            if fehler.status_code not in VORUEBERGEHENDE_FEHLER or letzter_versuch:
                raise
            wartezeit_s = 10 * 2**versuch
            protokoll.warning("Garmin antwortet mit %s, neuer Versuch in %s s", fehler.status_code, wartezeit_s)
            time.sleep(wartezeit_s)


def _zeitabschnitte(beginn: date, ende: date) -> Iterator[tuple[date, date]]:
    """Zerlegt einen Zeitraum in Abschnitte, die Garmin je Anfrage erlaubt."""
    abschnittsbeginn = beginn
    while abschnittsbeginn <= ende:
        abschnittsende = min(abschnittsbeginn + timedelta(days=TAGE_JE_ANFRAGE - 1), ende)
        yield abschnittsbeginn, abschnittsende
        abschnittsbeginn = abschnittsende + timedelta(days=1)


def _als_liste(antwort: Any, huellenfeld: str | None = None) -> list[dict]:
    """Garmin liefert je nach Datenart eine Liste oder eine Hülle um die Liste."""
    if isinstance(antwort, dict) and huellenfeld:
        antwort = antwort.get(huellenfeld)
    return antwort if isinstance(antwort, list) else []


def _hole_aktivitaeten(client: GarminPersonalApiClient, heute: date) -> list[dict]:
    """Blättert durch alle Aktivitäten des Zeitraums."""
    beginn = heute - timedelta(days=AKTIVITAETEN_ZEITRAUM_TAGE)
    aktivitaeten: list[dict] = []
    while True:
        seite = _als_liste(
            _mit_wiederholung(
                lambda: client.search_activities(
                    start=len(aktivitaeten),
                    limit=AKTIVITAETEN_JE_SEITE,
                    start_date=beginn,
                    end_date=heute,
                )
            )
        )
        aktivitaeten.extend(seite)
        if len(seite) < AKTIVITAETEN_JE_SEITE:
            return aktivitaeten


def _hole_optional(bezeichnung: str, abruf: Callable[[], list]) -> list:
    """Gesundheitswerte sind Beiwerk: Fehlen sie, läuft der Abruf trotzdem weiter."""
    try:
        return abruf()
    except HttpError as fehler:
        # Ein abgelehnter Key betrifft alles und darf nicht verschluckt werden
        if fehler.status_code == 401:
            raise
        protokoll.warning("%s nicht verfügbar (HTTP %s)", bezeichnung, fehler.status_code)
        return []


def hole_rohdaten(heute: date) -> dict[str, list[dict]]:
    """Meldet sich an und sammelt alle Rohdaten für das Dashboard.

    Der Key kommt aus der Umgebungsvariable GARMIN_PERSONAL_API_KEY.
    """
    with PersonalApiAuthenticator() as anmeldung:
        zugangstoken = anmeldung.obtain_token(resolve_api_key())

    gesundheit_beginn = heute - timedelta(days=GESUNDHEIT_ZEITRAUM_TAGE)

    with GarminPersonalApiClient(zugangstoken.access_token) as client:

        def ueber_abschnitte(methode: Callable, huellenfeld: str | None = None) -> list[dict]:
            """Ruft eine Zeitraum-Methode abschnittsweise ab und fügt alles zusammen."""
            eintraege: list[dict] = []
            for beginn, ende in _zeitabschnitte(gesundheit_beginn, heute):
                antwort = _mit_wiederholung(lambda: methode(beginn, ende))
                eintraege.extend(_als_liste(antwort, huellenfeld))
            return eintraege

        return {
            "aktivitaeten": _hole_aktivitaeten(client, heute),
            "tageswerte": _hole_optional("Tageswerte", lambda: ueber_abschnitte(client.get_daily_summaries, "data")),
            "schlaf": _hole_optional("Schlaf", lambda: ueber_abschnitte(client.get_daily_sleep_summaries)),
            "hfv": _hole_optional("HFV", lambda: ueber_abschnitte(client.get_daily_hrv_summaries, "hrvSummaries")),
            "vo2max": _hole_optional("VO2max", lambda: ueber_abschnitte(client.get_daily_vo2_max)),
            "pulszonen": _hole_optional(
                "Pulszonen", lambda: _als_liste(_mit_wiederholung(client.get_heart_rate_zones))
            ),
        }
