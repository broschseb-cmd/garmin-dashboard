"""Holt Rohdaten über Garmins offizielle Personal API (nur lesend)."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterator
from datetime import date, timedelta
from typing import Any
from zipfile import BadZipFile

from garmin_personal_api import (
    GarminPersonalApiError,
    GarminPersonalApiClient,
    HttpError,
    PersonalApiAuthenticator,
    resolve_api_key,
)

from .strecken import lies_messpunkte

protokoll = logging.getLogger(__name__)

AKTIVITAETEN_ZEITRAUM_TAGE = 365
GESUNDHEIT_ZEITRAUM_TAGE = 182
# Schlafdaten liefert Garmin nur für höchstens 31 Tage je Anfrage
TAGE_JE_ANFRAGE = 28
AKTIVITAETEN_JE_SEITE = 100
PAUSE_ZWISCHEN_ANFRAGEN_S = 1.0
VERSUCHE_JE_ANFRAGE = 4
# So viele Tage reichen Rückblick und Tagesansicht zurück
VERLAUF_TAGE = 30
# Blutsauerstoff gibt es nur tageweise
SAUERSTOFF_TAGE = 7
AUFZEICHNUNGEN_JE_LAUF = 40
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


def _hole_aktivitaeten(client: GarminPersonalApiClient, beginn: date, heute: date) -> list[dict]:
    """Blättert durch alle Aktivitäten des Zeitraums."""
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


def _hole_messpunkte(
    client: GarminPersonalApiClient, aktivitaeten: list[dict], bekannte: frozenset[tuple[str, str]]
) -> dict[Any, list[dict]]:
    """Lädt fehlende Aufzeichnungen, neueste zuerst und je Lauf begrenzt. Der Rest folgt beim nächsten Mal."""
    messpunkte: dict[Any, list[dict]] = {}
    neueste_zuerst = sorted(aktivitaeten, key=lambda a: a.get("startTimeLocal") or "", reverse=True)
    for aktivitaet in neueste_zuerst:
        beginn, kennung = aktivitaet.get("startTimeLocal") or "", aktivitaet.get("activityId")
        if not kennung or (beginn[:10], beginn[11:16]) in bekannte:
            continue
        if len(messpunkte) >= AUFZEICHNUNGEN_JE_LAUF:
            break
        try:
            messpunkte[kennung] = lies_messpunkte(_mit_wiederholung(lambda: client.download_activity(kennung)))
        except HttpError as fehler:
            if fehler.status_code in VORUEBERGEHENDE_FEHLER:
                protokoll.warning("Aufzeichnungen folgen später (HTTP %s)", fehler.status_code)
                break
            messpunkte[kennung] = []
        except (GarminPersonalApiError, ValueError, KeyError, RuntimeError, BadZipFile) as fehler:
            # Von Hand eingetragene Einheiten haben keine lesbare Datei
            protokoll.warning("Eine Aufzeichnung ist nicht lesbar (%s)", type(fehler).__name__)
            messpunkte[kennung] = []
    return messpunkte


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


def hole_rohdaten(
    heute: date,
    aktivitaeten_tage: int = AKTIVITAETEN_ZEITRAUM_TAGE,
    gesundheit_tage: int = GESUNDHEIT_ZEITRAUM_TAGE,
    bekannte_aufzeichnungen: frozenset[tuple[str, str]] = frozenset(),
    bekannte_verlaeufe: frozenset[str] = frozenset(),
    ist_vollstaendig: bool = True,
) -> dict[str, Any]:
    """Meldet sich an und sammelt alle Rohdaten für das Dashboard.

    bekannte_aufzeichnungen nennt (Datum, Uhrzeit) der Einheiten, deren Datei nicht mehr nötig ist.
    bekannte_verlaeufe nennt die Tage, deren Pulsverlauf schon vorliegt.
    Der schnelle Abruf (ist_vollstaendig=False) spart Anfragen, die sich selten ändern.
    Der Key kommt aus der Umgebungsvariable GARMIN_PERSONAL_API_KEY.
    """
    with PersonalApiAuthenticator() as anmeldung:
        zugangstoken = anmeldung.obtain_token(resolve_api_key())

    gesundheit_beginn = heute - timedelta(days=gesundheit_tage)

    with GarminPersonalApiClient(zugangstoken.access_token) as client:

        def ueber_abschnitte(methode: Callable, huellenfeld: str | None = None) -> list[dict]:
            """Ruft eine Zeitraum-Methode abschnittsweise ab und fügt alles zusammen."""
            eintraege: list[dict] = []
            for beginn, ende in _zeitabschnitte(gesundheit_beginn, heute):
                antwort = _mit_wiederholung(lambda: methode(beginn, ende))
                eintraege.extend(_als_liste(antwort, huellenfeld))
            return eintraege

        aktivitaeten = _hole_aktivitaeten(client, heute - timedelta(days=aktivitaeten_tage), heute)
        sauerstoff_tage = [heute - timedelta(days=n) for n in range(SAUERSTOFF_TAGE)] if ist_vollstaendig else []
        verlauf_tage = [heute - timedelta(days=n) for n in range(VERLAUF_TAGE if ist_vollstaendig else 1)]
        # Heute und gestern können sich noch ändern, ältere Tage nur einmal laden
        puls_tage = [
            tag for tag in verlauf_tage if tag >= heute - timedelta(days=1) or tag.isoformat() not in bekannte_verlaeufe
        ]
        return {
            "aktivitaeten": aktivitaeten,
            "messpunkte": _hole_messpunkte(client, aktivitaeten, bekannte_aufzeichnungen),
            "tageswerte": _hole_optional("Tageswerte", lambda: ueber_abschnitte(client.get_daily_summaries, "data")),
            "schlaf": _hole_optional("Schlaf", lambda: ueber_abschnitte(client.get_daily_sleep_summaries)),
            "hfv": _hole_optional("HFV", lambda: ueber_abschnitte(client.get_daily_hrv_summaries, "hrvSummaries")),
            "vo2max": _hole_optional("VO2max", lambda: ueber_abschnitte(client.get_daily_vo2_max)),
            "pulszonen": _hole_optional(
                "Pulszonen", lambda: _als_liste(_mit_wiederholung(client.get_heart_rate_zones))
            ),
            "gewicht": _hole_optional(
                "Gewicht", lambda: ueber_abschnitte(client.get_weight_measurements, "dailyWeightSummaries")
            ),
            "sauerstoff": _hole_optional("Blutsauerstoff", lambda: [
                antwort for tag in sauerstoff_tage
                if isinstance(antwort := _mit_wiederholung(lambda: client.get_daily_spo2(tag)), dict)
            ]),
            "puls_tage": _hole_optional("Pulsverlauf", lambda: [
                antwort for tag in puls_tage
                if isinstance(antwort := _mit_wiederholung(lambda: client.get_daily_heart_rate(tag)), dict)
            ]),
            "energie_tage": _hole_optional("Body Battery", lambda: [
                eintrag for beginn, ende in _zeitabschnitte(verlauf_tage[-1], heute)
                for eintrag in _als_liste(_mit_wiederholung(lambda: client.get_daily_body_battery(beginn, ende)))
            ]),
        }
