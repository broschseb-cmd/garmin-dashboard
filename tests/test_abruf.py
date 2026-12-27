"""Tests für Aufbereitung, Erholung, Tempi, Plan und Garmin-Abruf."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date, datetime, timedelta

import pytest

from abruf import garmin_abruf, strecken
from abruf.__main__ import baue_dashboard_daten
from abruf.aufbereitung import bereite_aktivitaet_auf, bereite_gesundheit_auf
from abruf.beispieldaten import erzeuge_messpunkte, erzeuge_rohdaten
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


def test_andere_sportarten_erscheinen_auch_ohne_distanz():
    kraft = {"activityType": {"typeKey": "strength_training"}, "duration": 1800, "startTimeLocal": "2026-12-22 08:00:00"}
    ergebnis = bereite_aktivitaet_auf(kraft)
    assert (ergebnis["sport"], ergebnis["art"], ergebnis["tempo_s"]) == ("andere", "Krafttraining", None)
    assert bereite_aktivitaet_auf(GARMIN_LAUF | {"distance": 0}) is None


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

    def scheitert(*_, **__):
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


def test_erholung_bleibt_mit_nur_einem_wert_vorlaeufig():
    tag = dict(datum=HEUTE.isoformat(), hfv=67, hfv_unten=None, hfv_oben=None, ruhepuls=65, schlafwert=88)
    assert bewerte_erholung([tag], HEUTE)["stufe"] == "vorlaeufig"


def test_schneller_abruf_ergibt_dasselbe_wie_der_vollstaendige():
    """Nur die letzte Woche plus veröffentlichter Stand muss dem vollen Abruf gleichen."""
    konfiguration, erstellt = lade_konfiguration(), datetime(2026, 12, 23, 7)
    alles = erzeuge_rohdaten(HEUTE)
    voll = baue_dashboard_daten(alles, konfiguration, HEUTE, erstellt, False)
    ab = (HEUTE - timedelta(days=7)).isoformat()
    juengste = alles | {"aktivitaeten": [a for a in alles["aktivitaeten"] if a["startTimeLocal"][:10] >= ab]}
    # Im letzten Stand steckt eine inzwischen gelöschte Einheit
    stand = voll | {"aktivitaeten": [*voll["aktivitaeten"], voll["aktivitaeten"][-1] | {"datum": HEUTE.isoformat()}]}
    assert baue_dashboard_daten(juengste, konfiguration, HEUTE, erstellt, False, stand) == voll


def test_leere_werte_ueberschreiben_keine_vorhandenen():
    from abruf.letzter_stand import ergaenze_gesundheit

    ergebnis = ergaenze_gesundheit([{"datum": "2026-12-22", "hfv": 60}], [{"datum": "2026-12-22", "hfv": None}])
    assert ergebnis == [{"datum": "2026-12-22", "hfv": 60}]


def test_abgelehnter_schnellabruf_laesst_den_stand_stehen(monkeypatch, tmp_path):
    from garmin_personal_api import HttpError

    from abruf import __main__ as start

    def scheitert(*_, **__):
        raise HttpError(status_code=429, method="GET", url="https://garmin.test/x", response_text="")

    ausgabe = tmp_path / "dashboard.json"
    monkeypatch.setattr(start, "AUSGABEDATEI", ausgabe)
    monkeypatch.setattr(start, "lade_letzten_stand", lambda adresse: {"ist_beispiel": False, "aktivitaeten": [], "strecken_rand_m": 300})
    monkeypatch.setattr(garmin_abruf, "hole_rohdaten", scheitert)
    monkeypatch.setattr("sys.argv", ["abruf", "--schnell"])
    assert start.main() == start.STAND_BEHALTEN and not ausgabe.exists()


def test_strecke_verraet_start_und_ziel_nicht():
    """Kein veröffentlichter Punkt liegt näher als der Randabstand an Start oder Ziel."""
    aktivitaet = erzeuge_rohdaten(HEUTE)["aktivitaeten"][-1] | {"distance": 9000, "duration": 3000, "averageHR": 140}
    punkte = erzeuge_messpunkte(aktivitaet)
    for geheimnis in ("a", "b", "c", "d"):
        strecke = strecken.kuerze_strecke(punkte, 300, geheimnis)
        alle = [tuple(p) for stueck in strecke for p in stueck]
        assert 20 < len(alle) <= strecken.MAX_PUNKTE_JE_STRECKE + len(strecke)
        for ende in (punkte[0]["ort"], punkte[-1]["ort"]):
            assert min(strecken.abstand_m(p, ende) for p in alle) >= 299
    # Bleibt der Lauf nahe am Start, erscheint gar keine Strecke
    assert strecken.kuerze_strecke(punkte[:20], 300, "a") == []


def test_oeffentliche_daten_enthalten_weder_kennung_noch_startkoordinaten():
    daten = baue()
    text = json.dumps(daten)
    assert "activityId" not in text and "startLatitude" not in text and "52.4604" not in text
    assert any(a.get("strecke") for a in daten["aktivitaeten"])
    ohne_orte = json.dumps(baue(orte_zeigen=False))
    assert "strecke\"" not in ohne_orte and "Berlin" not in ohne_orte


def test_fit_datei_wird_gelesen():
    """Schreibt mit Garmins eigenem Werkzeug eine Datei und liest sie zurück."""
    import io
    import zipfile
    from datetime import timezone

    from garmin_fit_sdk import Encoder, Profile

    schreiber = Encoder()
    beginn = datetime(2026, 12, 26, 11, tzinfo=timezone.utc)
    schreiber.write_mesg({"mesg_num": Profile["mesg_num"]["FILE_ID"], "type": "activity", "time_created": beginn})
    for sekunde in range(0, 700, 1):
        schreiber.write_mesg({
            "mesg_num": Profile["mesg_num"]["RECORD"], "timestamp": beginn + timedelta(seconds=sekunde),
            "position_lat": round((52.5 + sekunde * 3 / 111_320) * 2**31 / 180), "position_long": round(13.4 * 2**31 / 180),
            "distance": sekunde * 3.0, "heart_rate": 150,
        })
    zip_datei = io.BytesIO()
    with zipfile.ZipFile(zip_datei, "w") as archiv:
        archiv.writestr("lauf.fit", bytes(schreiber.close()))

    punkte = strecken.lies_messpunkte(zip_datei.getvalue())
    assert len(punkte) == 700 and punkte[0]["ort"] == pytest.approx((52.5, 13.4), abs=1e-5)
    kilometer = strecken.berechne_kilometer(punkte)
    assert len(kilometer) == 2 and kilometer[0]["tempo_s"] == pytest.approx(333, abs=1) and kilometer[0]["puls"] == 150
    assert strecken.berechne_zonen(punkte, [100, 120, 140, 160, 180]) == [0, 0, 699, 0, 0]


def test_aufzeichnungen_werden_uebernommen_statt_neu_geladen():
    from abruf.letzter_stand import uebernimm_aufzeichnungen

    neu = [{"datum": "2026-12-22", "beginn": "08:00", "zonen_s": [1]}]
    alt = [{"datum": "2026-12-22", "beginn": "08:00", "strecke": [[1]], "kilometer": [], "zonen_s": [2], "belastung": 5}]
    uebernimm_aufzeichnungen(neu, alt)
    assert neu[0]["strecke"] == [[1]] and neu[0]["zonen_s"] == [2]


def test_tagesverlauf_wird_auf_zehn_minuten_gemittelt():
    verlaeufe = baue()["verlaeufe"]
    assert len(verlaeufe) == 30 and len(verlaeufe["2026-12-22"]["puls"]) == 144
    heute = verlaeufe[HEUTE.isoformat()]
    assert heute["puls"][0][0] == 0 and len(heute["puls"]) == len(heute["energie"]) == 108


def test_verlaeufe_bleiben_erhalten_und_laufen_nach_30_tagen_aus():
    """Der schnelle Abruf holt nur heute, ältere Tage kommen aus dem letzten Stand."""
    roh = erzeuge_rohdaten(HEUTE)
    nur_heute = roh | {"puls_tage": roh["puls_tage"][:1], "energie_tage": roh["energie_tage"][:1]}
    frueher = {"2026-12-22": {"puls": [[0, 50]]}, "2026-10-01": {"puls": [[0, 50]]}}
    daten = baue_dashboard_daten(
        nur_heute, lade_konfiguration(), HEUTE, datetime(2026, 12, 23, 7), False, fruehere_verlaeufe=frueher
    )
    assert list(daten["verlaeufe"]) == ["2026-12-22", "2026-12-23"]
