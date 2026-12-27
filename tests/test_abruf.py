"""Tests für Aufbereitung, Erholung, Tempi, Plan und Garmin-Abruf."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date, datetime, timedelta

import pytest

from abruf import garmin_abruf
from abruf.__main__ import baue_dashboard_daten
from abruf.aufbereitung import bereite_aktivitaet_auf, bereite_gesundheit_auf
from abruf.beispieldaten import erzeuge_rohdaten
from abruf.erholung import bewerte_erholung
from abruf.konfiguration import Wettkampfziel, lade_konfiguration
from abruf.trainingsplan import BLOCK_FAKTOREN, erstelle_plan, ordne_absolvierte_zu, plane_wochenumfaenge

HEUTE = date(2026, 12, 23)  # Mittwoch
ERHOLT = {"stufe": "gut", "gruende": []}

GARMIN_LAUF = {
    "activityName": "Berlin Laufen",
    "startTimeLocal": "2026-12-22 08:00:00",
    "startLatitude": 52.5,
    "activityType": {"typeKey": "running"},
    "distance": 10000,
    "duration": 3600,
    "movingDuration": 3500,
    "averageHR": 148,
    "hrTimeInZone_1": 0,
    "hrTimeInZone_2": 3600,
}


def baue(heute=HEUTE, **aenderungen):
    """Baut den vollständigen Datensatz aus Beispieldaten."""
    konfiguration = replace(lade_konfiguration(), **aenderungen)
    return baue_dashboard_daten(erzeuge_rohdaten(heute), konfiguration, heute, datetime(2026, 12, 23, 7), True)


def lauf(datum: str, distanz_m: int = 8000) -> dict:
    return {"sport": "laufen", "datum": datum, "distanz_m": distanz_m, "tempo_s": 330}


def test_lauf_wird_umgerechnet_und_ohne_ort_gespeichert():
    ergebnis = bereite_aktivitaet_auf(GARMIN_LAUF)
    assert ergebnis["tempo_s"] == 350
    assert ergebnis["belastung"] == 120
    assert "Berlin" not in json.dumps(ergebnis) and "52.5" not in json.dumps(ergebnis)


def test_schwimmen_rechnet_je_100_m_und_ohne_bewegungszeit():
    roh = GARMIN_LAUF | {
        "activityType": {"typeKey": "lap_swimming"}, "distance": 2000, "duration": 2400, "movingDuration": 0,
        "poolLength": 2500, "unitOfPoolLength": {"factor": 100},
    }
    ergebnis = bereite_aktivitaet_auf(roh)
    assert (ergebnis["tempo_s"], ergebnis["bahnlaenge_m"], ergebnis["swolf"]) == (120, 25, None)


@pytest.mark.parametrize("typ", ["cycling", "strength_training", None])
def test_andere_sportarten_fallen_weg(typ):
    assert bereite_aktivitaet_auf(GARMIN_LAUF | {"activityType": {"typeKey": typ}}) is None


def test_gesundheit_vertraegt_luecken():
    tage = bereite_gesundheit_auf({
        "tageswerte": [{"calendarDate": "2026-12-01", "heartRate": {"restingValue": 47}}, {"calendarDate": "2026-12-02"}],
        "schlaf": [], "hfv": [{"calendarDate": "2026-12-01", "lastNightAvg": 62, "baseline": None}],
        "vo2max": [{"generic": None}],
    })
    assert [t["ruhepuls"] for t in tage] == [47, None]


def test_erholung_niedrig_bei_zwei_warnzeichen_und_unbekannt_ohne_daten():
    tag = dict(datum=HEUTE.isoformat(), hfv=40, hfv_unten=50, hfv_oben=60, ruhepuls=None, schlafwert=45)
    assert bewerte_erholung([tag], HEUTE)["stufe"] == "niedrig"
    assert bewerte_erholung([], HEUTE)["stufe"] == "unbekannt"


def test_plan_bleibt_innerhalb_der_woche_stabil():
    """Neue Einheiten der laufenden Woche dürfen den Wochenumfang nicht verändern."""
    aktivitaeten = baue()["aktivitaeten"]
    konfiguration = lade_konfiguration()
    mehr = [*aktivitaeten, lauf("2026-12-23", 30000)]
    umfaenge = [
        [(w["laufen_m"], w["schwimmen_m"]) for w in erstelle_plan(a, ERHOLT, konfiguration, HEUTE)["wochen"]]
        for a in (aktivitaeten, mehr)
    ]
    assert umfaenge[0] == umfaenge[1]


def test_steigerung_bleibt_ueber_ein_jahr_begrenzt():
    """Wer jeden Plan exakt erfüllt, steigert sich maßvoll und schrumpft nicht."""
    montag = date(2026, 1, 5)
    aktivitaeten = [lauf((montag - timedelta(weeks=w)).isoformat(), 20000) for w in range(1, 5)]
    verlauf = [20000] * 4
    for woche in range(52):
        aktuell = montag + timedelta(weeks=woche)
        umfang = plane_wochenumfaenge(aktivitaeten, "laufen", aktuell, 12000, None)[0]
        assert umfang <= max(verlauf[-3:]) * 1.10 + 500
        verlauf.append(umfang)
        aktivitaeten.append(lauf(aktuell.isoformat(), umfang))
    assert 1.1 < max(verlauf[-4:]) / 20000 < 2.5


def test_nach_langer_pause_startet_der_plan_beim_startumfang():
    aktivitaeten = [lauf("2026-09-01", 25000)]
    assert max(plane_wochenumfaenge(aktivitaeten, "laufen", date(2026, 12, 21), 12000, None)) <= 14500


def test_langer_lauf_waechst_hoechstens_zehn_prozent():
    daten = baue()
    beginn = (date(2026, 12, 21) - timedelta(days=30)).isoformat()
    laengster = max(a["distanz_m"] for a in daten["aktivitaeten"] if a["sport"] == "laufen" and beginn <= a["datum"] < "2026-12-21")
    for woche in daten["plan"]["wochen"]:
        lang = next(e["distanz_m"] for e in woche["einheiten"] if e["rolle"] == "lang")
        assert lang <= laengster * 1.10 + 250
        laengster = max(laengster, lang)


def test_abgleich_gleicher_tag_vor_verschoben_und_ausgelassen():
    einheiten = [{"datum": d, "sport": "laufen", "status": "geplant", "absolviert_m": None}
                 for d in ("2026-12-21", "2026-12-22", "2026-12-27")]
    ordne_absolvierte_zu(einheiten, [lauf("2026-12-22")], HEUTE)
    assert [e["status"] for e in einheiten] == ["ausgelassen", "erledigt", "geplant"]


def test_niedrige_erholung_entschaerft_nur_heute():
    dienstag = date(2026, 12, 22)
    plan = erstelle_plan([], {"stufe": "niedrig", "gruende": []}, lade_konfiguration(), dienstag)
    geaendert = [e["datum"] for w in plan["wochen"] for e in w["einheiten"] if e["hinweis"]]
    assert geaendert == [dienstag.isoformat()]


def test_plan_ohne_jede_aktivitaet():
    plan = erstelle_plan([], ERHOLT, lade_konfiguration(), HEUTE)
    assert len(plan["wochen"]) == len(BLOCK_FAKTOREN)
    assert all(e["tempo"] is None for w in plan["wochen"] for e in w["einheiten"])


def test_wettkampf_steht_im_plan_und_senkt_den_umfang():
    ziel = Wettkampfziel("Halbmarathon", date(2027, 1, 10), "laufen", 21097)
    wochen = baue(ziel=ziel)["plan"]["wochen"]
    assert wochen[2]["einheiten"][-1]["titel"] == "Halbmarathon"
    ohne_ziel = baue()["plan"]["wochen"]
    assert wochen[1]["laufen_m"] < ohne_ziel[1]["laufen_m"]


def test_startzeiten_lassen_sich_verbergen():
    assert "18:10" in json.dumps(baue())
    text = json.dumps(baue(startzeiten_zeigen=False))
    assert "beginn" not in text and "18:10" not in text


def test_garmin_fehler_verraet_keine_antwort(monkeypatch, capsys):
    from garmin_personal_api import HttpError

    from abruf.__main__ import main

    def scheitert(heute):
        raise HttpError(status_code=400, method="GET", url="https://garmin.test/x", response_text="GEHEIM")

    monkeypatch.setattr(garmin_abruf, "hole_rohdaten", scheitert)
    monkeypatch.setattr("sys.argv", ["abruf"])
    assert main() == 1
    ausgabe = capsys.readouterr()
    assert "HTTP 400" in ausgabe.err and "GEHEIM" not in ausgabe.err + ausgabe.out


def test_gesundheitsdaten_lassen_sich_verbergen():
    text = json.dumps(baue(gesundheitsdaten_zeigen=False))
    assert "vo2max" in text
    assert "ruhepuls" not in text and "schlafwert" not in text and "hfv" not in text


@pytest.mark.parametrize("versatz", range(7))
def test_jeder_wochentag_laesst_sich_bauen(versatz):
    assert baue(HEUTE + timedelta(days=versatz))["plan"]["wochen"]


def test_garmin_abruf_blaettert_und_verkraftet_fehlende_gesundheitswerte(monkeypatch):
    """Spielt die echte Client-Bibliothek gegen einen nachgestellten Garmin-Server durch."""
    monkeypatch.setattr(garmin_abruf.time, "sleep", lambda s: None)
    monkeypatch.setattr(garmin_abruf, "resolve_api_key", lambda: "key")

    class Anmeldung:
        __enter__ = lambda self: self
        __exit__ = lambda self, *a: None
        obtain_token = lambda self, key: type("Token", (), {"access_token": "t"})()

    monkeypatch.setattr(garmin_abruf, "PersonalApiAuthenticator", Anmeldung)
    ueberlastet = iter([True])

    class Antwort:
        def __init__(self, status, inhalt):
            self.status_code, self.ok, self.text = status, status < 400, json.dumps(inhalt)
            self.content = self.text.encode() if inhalt is not None else b""
            self.json = lambda: inhalt

    def nachgestelltes_get(self, url, params=None, **_):
        if "search/activities" in url:
            if next(ueberlastet, False):
                return Antwort(429, {})
            return Antwort(200, [GARMIN_LAUF] * (100 if params["start"] == 0 else 7))
        if "dailysummaries" in url:
            return Antwort(200, {"data": [{"calendarDate": params["startDate"], "heartRate": {"restingValue": 50}}]})
        if "hrv" in url:
            return Antwort(404, {})
        return Antwort(204, None)

    monkeypatch.setattr("requests.Session.get", nachgestelltes_get)
    rohdaten = garmin_abruf.hole_rohdaten(HEUTE)
    assert len(rohdaten["aktivitaeten"]) == 107
    assert len(rohdaten["tageswerte"]) == 7
    assert rohdaten["hfv"] == rohdaten["schlaf"] == []
    assert baue_dashboard_daten(rohdaten, lade_konfiguration(), HEUTE, datetime(2026, 12, 23), False)["plan"]
