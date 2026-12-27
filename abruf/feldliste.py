"""Zeigt, welche Felder Garmin für dieses Konto liefert: python -m abruf.feldliste

Das Protokoll ist öffentlich lesbar. Deshalb erscheinen nur Feldnamen, Datentypen
und die Angabe, ob ein Feld gefüllt ist, niemals ein Wert.
Zyklusdaten werden bewusst nicht abgefragt.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from garmin_personal_api import GarminPersonalApiClient, HttpError, PersonalApiAuthenticator, resolve_api_key

ZEITRAUM_TAGE = 7
PAUSE_S = 1.0
# Schlüssel mit langen Ziffernfolgen sind Kennungen oder Datumsangaben, also Daten
ENTHAELT_DATEN = re.compile(r"\d{4}")


def sammle_felder(wert: Any, pfad: str, felder: dict[str, set[str]]) -> None:
    """Geht die Antwort durch und merkt sich je Feldpfad nur den Datentyp."""
    if isinstance(wert, dict):
        for schluessel, inhalt in wert.items():
            name = "<Kennung>" if ENTHAELT_DATEN.search(str(schluessel)) else str(schluessel)
            sammle_felder(inhalt, f"{pfad}.{name}" if pfad else name, felder)
    elif isinstance(wert, list):
        if not wert:
            felder.setdefault(f"{pfad}[]", set()).add("leer")
        for eintrag in wert:
            sammle_felder(eintrag, f"{pfad}[]", felder)
    else:
        felder.setdefault(pfad, set()).add("leer" if wert is None else type(wert).__name__)


def zeige(bezeichnung: str, abfrage: Callable[[], Any]) -> Any:
    """Führt eine Abfrage aus und druckt ihre Feldnamen; Fehler nur als Statuscode."""
    time.sleep(PAUSE_S)
    try:
        antwort = abfrage()
    except HttpError as fehler:
        print(f"\n## {bezeichnung}: HTTP {fehler.status_code}")
        return None
    felder: dict[str, set[str]] = {}
    sammle_felder(antwort, "", felder)
    print(f"\n## {bezeichnung}: {len(felder)} Felder")
    for feldpfad, typen in felder.items():
        print(f"{feldpfad}: {'/'.join(sorted(typen))}")
    return antwort


def main() -> None:
    """Fragt jede Datenart einmal ab."""
    heute = date.today()
    gestern, beginn = heute - timedelta(days=1), heute - timedelta(days=ZEITRAUM_TAGE)
    with PersonalApiAuthenticator() as anmeldung:
        zugangstoken = anmeldung.obtain_token(resolve_api_key())

    with GarminPersonalApiClient(zugangstoken.access_token) as client:
        aktivitaeten = zeige("Aktivitäten", lambda: client.search_activities(start=0, limit=20))
        if isinstance(aktivitaeten, list) and aktivitaeten:
            zeige("Einzelne Aktivität", lambda: client.get_activity(aktivitaeten[0]["activityId"]))
        for bezeichnung, methode in {
            "Tageswerte": client.get_daily_summaries,
            "Stress": client.get_daily_stress,
            "Schritte": client.get_daily_steps,
            "Trinkmenge": client.get_daily_hydration,
            "Gewicht": client.get_weight_measurements,
            "Gewichtsziel": client.get_effective_weight_goals,
            "Schlaf je Nacht": client.get_daily_sleep_summaries,
            "Body Battery": client.get_daily_body_battery,
            "HFV": client.get_daily_hrv_summaries,
            "VO2max": client.get_daily_vo2_max,
            "Wohlbefinden": client.get_wellness_activity_summaries,
        }.items():
            zeige(bezeichnung, lambda: methode(beginn, heute))
        for bezeichnung, tagesmethode in {
            "Schlaf im Detail": client.get_daily_sleep,
            "Puls im Tagesverlauf": client.get_daily_heart_rate,
            "Blutsauerstoff": client.get_daily_spo2,
            "Fitnessalter": client.get_fitness_age,
            "Ernährung": client.get_daily_food_logs,
        }.items():
            zeige(bezeichnung, lambda: tagesmethode(gestern))
        zeige("Pulszonen", client.get_heart_rate_zones)


if __name__ == "__main__":
    main()
