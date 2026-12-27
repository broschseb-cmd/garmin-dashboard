"""Startpunkt: python -m abruf [--beispiel | --schnell]

Holt die Rohdaten, bereitet sie auf, plant das Training und schreibt
website/daten/dashboard.json.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .aufbereitung import (
    bereite_aktivitaeten_auf,
    bereite_gesundheit_auf,
    bereite_pulszonen_auf,
    bereite_verlaeufe_auf,
)
from .beispieldaten import erzeuge_rohdaten
from .erholung import bewerte_erholung
from .konfiguration import AUSGABEDATEI, Trainingskonfiguration, lade_konfiguration
from .letzter_stand import (
    ergaenze_aktivitaeten,
    ergaenze_gesundheit,
    lade_letzten_stand,
    schluessel,
    uebernimm_aufzeichnungen,
)
from .trainingsplan import erstelle_plan

ADRESSE_LETZTER_STAND = "https://broschseb-cmd.github.io/garmin-dashboard/daten/dashboard.json"
# So viele Tage holt der schnelle Abruf neu. Eine Woche deckt verspätete Synchronisationen ab.
SCHNELLABRUF_TAGE = 7
# Tagesverläufe werden so lange aufgehoben, wie der Rückblick reicht
VERLAUF_TAGE = 30
# Eigener Rückgabewert: Nichts Neues, der veröffentlichte Stand soll stehen bleiben
STAND_BEHALTEN = 75


def baue_dashboard_daten(
    rohdaten: dict,
    konfiguration: Trainingskonfiguration,
    heute: date,
    erstellt: datetime,
    ist_beispiel: bool,
    letzter_stand: dict | None = None,
    aufzeichnungen: list[dict] | None = None,
    fruehere_verlaeufe: dict[str, dict] | None = None,
    geheimnis: str = "",
) -> dict:
    """Verbindet alle Schritte zu dem Datensatz, den die Website liest.

    Mit letzter_stand enthalten die Rohdaten nur die jüngsten Tage und ergänzen ihn.
    aufzeichnungen sind frühere Einheiten, deren Strecke schon ausgewertet ist.
    """
    gesundheit = bereite_gesundheit_auf(rohdaten)
    pulszonen = bereite_pulszonen_auf(rohdaten["pulszonen"]) or (letzter_stand or {}).get("pulszonen")
    aktivitaeten = bereite_aktivitaeten_auf(
        rohdaten["aktivitaeten"], rohdaten.get("messpunkte"), pulszonen,
        konfiguration.strecken_rand_ausblenden_m, geheimnis,
    )
    uebernimm_aufzeichnungen(aktivitaeten, aufzeichnungen or [])
    # Neue Tage ergänzen die bekannten; ein Tag kann aus zwei Abrufen stammen
    aeltester_tag = (heute - timedelta(days=VERLAUF_TAGE - 1)).isoformat()
    verlaeufe = {datum: dict(tag) for datum, tag in (fruehere_verlaeufe or {}).items()}
    for datum, tag in bereite_verlaeufe_auf(rohdaten, konfiguration.zeitzone).items():
        verlaeufe.setdefault(datum, {}).update(tag)
    verlaeufe = {datum: tag for datum, tag in sorted(verlaeufe.items()) if datum >= aeltester_tag}
    if letzter_stand:
        fenster_beginn = heute - timedelta(days=SCHNELLABRUF_TAGE)
        aktivitaeten = ergaenze_aktivitaeten(letzter_stand["aktivitaeten"], aktivitaeten, fenster_beginn)
        gesundheit = ergaenze_gesundheit(letzter_stand["gesundheit"], gesundheit)
    erholung = bewerte_erholung(gesundheit, heute)
    plan = erstelle_plan(aktivitaeten, erholung, konfiguration, heute)

    if not konfiguration.orte_zeigen:
        aktivitaeten = [{feld: wert for feld, wert in a.items() if feld not in ("ort", "strecke")} for a in aktivitaeten]
    if not konfiguration.startzeiten_zeigen:
        aktivitaeten = [{feld: wert for feld, wert in a.items() if feld != "beginn"} for a in aktivitaeten]

    if not konfiguration.gesundheitsdaten_zeigen:
        # VO2max bleibt als Leistungswert sichtbar, alles andere wird entfernt
        gesundheit = [
            {"datum": tag["datum"], "vo2max": tag["vo2max"]} for tag in gesundheit if tag["vo2max"] is not None
        ]
        erholung = {"stufe": "verborgen", "gruende": []}
        verlaeufe = {}
        for einheit in plan["wochen"][0]["einheiten"]:
            einheit["hinweis"] = None

    return {
        "erstellt": erstellt.isoformat(timespec="minutes"),
        "heute": heute.isoformat(),
        "ist_beispiel": ist_beispiel,
        "aktivitaeten": aktivitaeten,
        "gesundheit": gesundheit,
        "pulszonen": pulszonen,
        "erholung": erholung,
        "verlaeufe": verlaeufe,
        # Alte Strecken gelten nur weiter, solange diese Einstellung gleich bleibt
        "strecken_rand_m": konfiguration.strecken_rand_ausblenden_m,
        "plan": plan,
    }


def main() -> int:
    """Liest die Aufrufoptionen und führt den Abruf aus."""
    optionen = argparse.ArgumentParser(description="Garmin-Daten für das Dashboard abrufen")
    optionen.add_argument("--beispiel", action="store_true", help="erfundene Beispieldaten statt Garmin verwenden")
    optionen.add_argument("--schnell", action="store_true", help="nur die letzten Tage holen und den Stand ergänzen")
    argumente = optionen.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    # Der Garmin-Client protokolliert Adressen samt Kennung der Einheiten, das Protokoll ist aber öffentlich
    logging.getLogger("garmin_personal_api").setLevel(logging.WARNING)

    konfiguration = lade_konfiguration()
    jetzt = datetime.now(ZoneInfo(konfiguration.zeitzone))

    # Ausgeblendete Werte fehlen im veröffentlichten Stand, dann hilft nur der vollständige Abruf
    alles_sichtbar = konfiguration.gesundheitsdaten_zeigen and konfiguration.startzeiten_zeigen
    alles_sichtbar = alles_sichtbar and konfiguration.orte_zeigen
    veroeffentlicht = None
    if alles_sichtbar and not argumente.beispiel:
        veroeffentlicht = lade_letzten_stand(ADRESSE_LETZTER_STAND)
    letzter_stand = veroeffentlicht if argumente.schnell else None
    # Gleicher Randabstand heißt: Die bereits gekürzten Strecken dürfen bleiben
    gleicher_rand = (veroeffentlicht or {}).get("strecken_rand_m") == konfiguration.strecken_rand_ausblenden_m
    aufzeichnungen = [a for a in veroeffentlicht["aktivitaeten"] if "strecke" in a] if gleicher_rand else []
    fruehere_verlaeufe = (veroeffentlicht or {}).get("verlaeufe", {})
    if letzter_stand and not gleicher_rand:
        letzter_stand = None

    if argumente.beispiel:
        rohdaten = erzeuge_rohdaten(jetzt.date())
    else:
        # Erst hier laden: Mit --beispiel braucht man das Garmin-Paket nicht
        from garmin_personal_api import HttpError
        from requests import RequestException

        from .garmin_abruf import hole_rohdaten

        bekannte = frozenset(schluessel(a) for a in aufzeichnungen)
        try:
            if letzter_stand:
                rohdaten = hole_rohdaten(
                    jetzt.date(), SCHNELLABRUF_TAGE, SCHNELLABRUF_TAGE, bekannte, ist_vollstaendig=False
                )
            else:
                rohdaten = hole_rohdaten(
                    jetzt.date(), bekannte_aufzeichnungen=bekannte, bekannte_verlaeufe=frozenset(fruehere_verlaeufe)
                )
        except RequestException as fehler:
            print(f"Garmin ist nicht erreichbar ({type(fehler).__name__}).", file=sys.stderr)
            return STAND_BEHALTEN if argumente.schnell else 1
        except HttpError as fehler:
            if fehler.status_code in (401, 403):
                print("Garmin lehnt den API-Key ab. Vermutlich ist er abgelaufen: bitte neu erstellen und "
                      "das GitHub-Secret GARMIN_PERSONAL_API_KEY ersetzen.", file=sys.stderr)
            else:
                # Protokolle öffentlicher Repositories kann jeder lesen: nur den Statuscode
                # nennen, nie die Antwort von Garmin
                print(f"Garmin antwortet mit HTTP {fehler.status_code}. Bitte später erneut starten.", file=sys.stderr)
            # Der schnelle Abruf kommt in zehn Minuten wieder. Nur die vollständigen Läufe
            # am Morgen und Abend schlagen fehl und lösen damit eine Mail von GitHub aus.
            return STAND_BEHALTEN if argumente.schnell else 1

    daten = baue_dashboard_daten(
        rohdaten, konfiguration, jetzt.date(), jetzt, argumente.beispiel, letzter_stand, aufzeichnungen,
        fruehere_verlaeufe,
        # Der Key ist das einzige Geheimnis und verlässt den Lauf nicht, er bestimmt nur den Versatz
        geheimnis=os.environ.get("GARMIN_PERSONAL_API_KEY", ""),
    )
    AUSGABEDATEI.parent.mkdir(parents=True, exist_ok=True)
    AUSGABEDATEI.write_text(json.dumps(daten, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(daten['aktivitaeten'])} Einheiten geschrieben")
    return 0


if __name__ == "__main__":
    sys.exit(main())
