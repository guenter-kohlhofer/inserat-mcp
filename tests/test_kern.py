import pytest
from inserat_mcp import kern

PRODUKT = {
    "marke": "Victron", "modell": "SmartSolar MPPT 100/30", "produktart": "Solarladeregler",
    "zustand": "neu", "merkmal": "Bluetooth", "daten": ["Ladestrom max. 30 A"],
    "lieferumfang": "Regler in Originalverpackung", "preis": 120, "versand": True, "abholort": "Graz",
}


@pytest.mark.parametrize("plattform", list(kern.plattformen()))
def test_titel_haelt_limit(plattform):
    ins = kern.inserat_erstellen(PRODUKT, plattform)
    assert len(ins["titel"]) <= kern.regeln(plattform)["titel_max"]
    assert not ins["titel"].endswith(" ")


def test_vollstaendiges_inserat_ist_bereit():
    ins = kern.inserat_erstellen(PRODUKT, "willhaben")
    assert ins["pruefung"]["bereit"], ins["pruefung"]["befunde"]


def test_fehlende_angaben_bleiben_platzhalter():
    ins = kern.inserat_erstellen({"marke": "Bosch", "produktart": "Akkuschrauber", "zustand": "gut"}, "shpock")
    assert "[" in ins["text"]
    assert not ins["pruefung"]["bereit"]


def test_kontaktdaten_auf_ebay_sind_fehler():
    pr = kern.inserat_pruefen("Bosch Akkuschrauber 18V gebraucht", "Gebraucht, guter Zustand. Ruf an: 0664 1234567", "ebay")
    assert any(b["stufe"] == "fehler" and "Telefon" in b["befund"] for b in pr["befunde"])


def test_imei_wird_erkannt():
    pr = kern.inserat_pruefen("iPhone 13 128 GB gebraucht", "Gebraucht. IMEI 356938035643809", "willhaben")
    assert not pr["bereit"]


def test_gewerblich_kein_gewaehrleistungsausschluss():
    pr = kern.inserat_pruefen("Victron Orion-Tr 24/12-30 DC-DC Wandler", "Neu. Privatverkauf, keine Gewährleistung.",
                              "willhaben", gewerblich=True)
    texte = " ".join(b["befund"] for b in pr["befunde"])
    assert "Gewährleistung" in texte and "Privatverkauf" in texte


def test_vinted_gewerblich_warnt():
    ins = kern.inserat_erstellen({**PRODUKT, "groesse": "M", "masse": "50 x 70 cm"}, "vinted", gewerblich=True)
    assert any("Pro" in h for h in ins["hinweise"])


def test_preis_aus_neupreis():
    p = kern.preis_einschaetzen("gut", neupreis=200)
    assert p["spanne"] == [100, 130]


def test_preis_mit_vergleich_und_abschlag():
    ohne = kern.preis_einschaetzen("gut", vergleichspreise=[80, 90, 100, 110, 150])
    mit = kern.preis_einschaetzen("gut", vergleichspreise=[80, 90, 100, 110, 150], nachfolger_am_markt=True)
    assert mit["spanne"][0] < mit["spanne"][1]
    assert mit["spanne"][1] < ohne["spanne"][1]


def test_preis_braucht_daten():
    with pytest.raises(ValueError):
        kern.preis_einschaetzen("gut")


def test_vergleich_reiht_besseres_zuerst():
    gut = kern.inserat_erstellen(PRODUKT, "willhaben")
    schlecht = {"titel": "REGLER", "text": "**top** 0664 1234567", "plattform": "willhaben", "name": "schlecht"}
    v = kern.inserate_vergleichen([schlecht, {**gut, "plattform": "willhaben", "name": "gut", "preis": 120}])
    assert v["reihung"][0] == "gut"
