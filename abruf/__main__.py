"""Startpunkt: python -m abruf [--beispiel]

Holt die Rohdaten, bereitet sie auf, plant das Training und schreibt
website/daten/dashboard.json.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import date, datetime
from zoneinfo import ZoneInfo

from .aufbereitung import bereite_aktivitaeten_auf, bereite_gesundheit_auf, bereite_pulszonen_auf
from .beispieldaten import erzeuge_rohdaten
from .erholung import bewerte_erholung
from .konfiguration import AUSGABEDATEI, Trainingskonfiguration, lade_konfiguration
from .trainingsplan import erstelle_plan


def baue_dashboard_daten(
    rohdaten: dict, konfiguration: Trainingskonfiguration, heute: date, erstellt: datetime, ist_beispiel: bool
) -> dict:
    """Verbindet alle Schritte zu dem Datensatz, den die Website liest."""
    aktivitaeten = bereite_aktivitaeten_auf(rohdaten["aktivitaeten"])
    gesundheit = bereite_gesundheit_auf(rohdaten)
    erholung = bewerte_erholung(gesundheit, heute)
    plan = erstelle_plan(aktivitaeten, erholung, konfiguration, heute)

    if not konfiguration.startzeiten_zeigen:
        aktivitaeten = [{feld: wert for feld, wert in a.items() if feld != "beginn"} for a in aktivitaeten]

    if not konfiguration.gesundheitsdaten_zeigen:
        # VO2max bleibt als Leistungswert sichtbar, alles andere wird entfernt
        gesundheit = [
            {"datum": tag["datum"], "vo2max": tag["vo2max"]} for tag in gesundheit if tag["vo2max"] is not None
        ]
        erholung = {"stufe": "verborgen", "gruende": []}
        for einheit in plan["wochen"][0]["einheiten"]:
            einheit["hinweis"] = None

    return {
        "erstellt": erstellt.isoformat(timespec="minutes"),
        "heute": heute.isoformat(),
        "ist_beispiel": ist_beispiel,
        "aktivitaeten": aktivitaeten,
        "gesundheit": gesundheit,
        "pulszonen": bereite_pulszonen_auf(rohdaten["pulszonen"]),
        "erholung": erholung,
        "plan": plan,
    }


def main() -> int:
    """Liest die Aufrufoptionen und führt den Abruf aus."""
    optionen = argparse.ArgumentParser(description="Garmin-Daten für das Dashboard abrufen")
    optionen.add_argument("--beispiel", action="store_true", help="erfundene Beispieldaten statt Garmin verwenden")
    argumente = optionen.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    konfiguration = lade_konfiguration()
    jetzt = datetime.now(ZoneInfo(konfiguration.zeitzone))

    if argumente.beispiel:
        rohdaten = erzeuge_rohdaten(jetzt.date())
    else:
        # Erst hier laden: Mit --beispiel braucht man das Garmin-Paket nicht
        from garmin_personal_api import HttpError

        from .garmin_abruf import hole_rohdaten

        try:
            rohdaten = hole_rohdaten(jetzt.date())
        except HttpError as fehler:
            if fehler.status_code in (401, 403):
                print("Garmin lehnt den API-Key ab. Vermutlich ist er abgelaufen: bitte neu erstellen und "
                      "das GitHub-Secret GARMIN_PERSONAL_API_KEY ersetzen.", file=sys.stderr)
            else:
                # Protokolle öffentlicher Repositories kann jeder lesen: nur den Statuscode
                # nennen, nie die Antwort von Garmin
                print(f"Garmin antwortet mit HTTP {fehler.status_code}. Bitte später erneut starten.", file=sys.stderr)
            return 1

    daten = baue_dashboard_daten(rohdaten, konfiguration, jetzt.date(), jetzt, argumente.beispiel)
    AUSGABEDATEI.parent.mkdir(parents=True, exist_ok=True)
    AUSGABEDATEI.write_text(json.dumps(daten, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(daten['aktivitaeten'])} Einheiten geschrieben")
    return 0


if __name__ == "__main__":
    sys.exit(main())
