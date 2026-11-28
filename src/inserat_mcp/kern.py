"""Fachlogik: Inserate erstellen, prüfen, vergleichen, Preis einschätzen.

Reines Python ohne MCP-Abhängigkeit, damit sich alles direkt testen lässt.
Der MCP-Server (server.py) ruft nur diese Funktionen auf.

Grundsätze (übernommen aus dem Skill willhaben-inserate):
- Keine erfundenen Angaben. Was fehlt, bleibt als sichtbarer [Platzhalter].
- Keine Statt- oder UVP-Preise ohne Beleg.
- Keine Seriennummern, IMEI oder Kontaktdaten, wo die Plattform das verbietet.
- Nichts wird automatisch auf einer Plattform eingestellt oder ausgelesen.
"""
from __future__ import annotations

import json
import re
import statistics
from importlib import resources

ZUSTAENDE = {
    "neu": "Neu, originalverpackt",
    "wie_neu": "Wie neu, kaum benutzt",
    "gut": "Gebraucht, guter Zustand",
    "akzeptabel": "Gebraucht, mit Gebrauchsspuren",
    "defekt": "Defekt, für Bastler oder als Ersatzteil",
}

# Preisfaktoren relativ zum aktuellen Neupreis. Herleitung siehe README, Abschnitt Preis.
PREISFAKTOR = {
    "neu": (0.85, 0.90),
    "wie_neu": (0.65, 0.75),
    "gut": (0.50, 0.65),
    "akzeptabel": (0.35, 0.50),
    "defekt": (0.10, 0.25),
}


def plattformen() -> dict:
    text = resources.files("inserat_mcp").joinpath("daten/plattformen.json").read_text("utf-8")
    daten = json.loads(text)
    daten.pop("_hinweis", None)
    return daten


def regeln(plattform: str) -> dict:
    alle = plattformen()
    schluessel = plattform.strip().lower()
    if schluessel not in alle:
        raise ValueError(f"Unbekannte Plattform '{plattform}'. Verfügbar: {', '.join(alle)}")
    return alle[schluessel]


# ---------------------------------------------------------------- Erstellen

def _titel_bauen(p: dict, max_len: int, plattform: str) -> str:
    teile = [p.get("marke"), p.get("modell"), p.get("produktart")]
    if plattform == "vinted":
        teile += [p.get("groesse") and f"Gr. {p['groesse']}", p.get("farbe")]
    elif p.get("merkmal"):
        teile.append(p["merkmal"])
    if plattform == "ebay" and p.get("zustand") in ("neu",):
        teile.append("NEU OVP")
    woerter = [t.strip() for t in teile if t and str(t).strip()]
    titel = ""
    for w in woerter:  # wortweise auffüllen, nie mitten im Wort abschneiden
        kandidat = f"{titel} {w}".strip()
        if len(kandidat) > max_len:
            break
        titel = kandidat
    return titel or "[Titel: Marke Modell Produktart]"


def inserat_erstellen(produkt: dict, plattform: str, gewerblich: bool = False,
                      verkaeufer: dict | None = None) -> dict:
    """Baut Titel und Text für eine Plattform aus strukturierten Produktdaten.

    produkt: marke, modell, produktart, zustand (siehe ZUSTAENDE), merkmal,
             daten (Liste technischer Angaben), lieferumfang, maengel,
             groesse, farbe, masse, preis, versand (bool), abholort
    """
    r = regeln(plattform)
    p = dict(produkt)
    hinweise: list[str] = []

    titel = _titel_bauen(p, r["titel_max"], plattform)
    if not r.get("titel_max_geprueft"):
        hinweise.append(f"Titellimit {r['titel_max']} Zeichen ist eine Annahme ({r['titel_max_quelle']}).")

    zeilen: list[str] = []
    kopf = " ".join(x for x in [p.get("marke"), p.get("modell")] if x) or "[Marke Modell]"
    art = p.get("produktart") or "[Produktart]"
    zeilen.append(f"{kopf}, {art}.")
    zustand = ZUSTAENDE.get(p.get("zustand", ""), "[Zustand: neu / wie neu / gebraucht]")
    zeilen.append(f"Zustand: {zustand}.")

    if p.get("daten"):
        zeilen += ["", "Technische Daten laut Hersteller:"] + [f"- {d}" for d in p["daten"]]
    if plattform == "vinted":
        zeilen.append(f"Größe: {p.get('groesse') or '[Größe]'}")
        zeilen.append(f"Maße: {p.get('masse') or '[Länge x Breite in cm, flach gemessen]'}")
    elif p.get("masse"):
        zeilen.append(f"Maße: {p['masse']}")

    zeilen += ["", f"Lieferumfang: {p.get('lieferumfang') or '[was dabei ist]'}."]
    if p.get("maengel"):
        zeilen.append(f"Hinweis: {p['maengel']}")
    elif p.get("zustand") not in ("neu", None):
        zeilen.append("Hinweis: [Gebrauchsspuren oder Mängel beschreiben, sonst 'keine bekannten Mängel']")

    if plattform == "vinted":
        zeilen.append("Versand über Vinted.")
    else:
        versand = p.get("versand")
        ort = p.get("abholort") or "[Ort]"
        if versand is True:
            zeilen.append(f"Abholung in {ort} oder Versand möglich.")
        elif versand is False:
            zeilen.append(f"Nur Abholung in {ort}.")
        else:
            zeilen.append(f"[Abholung in {ort} / Versand möglich]")

    zeilen.append("")
    if gewerblich:
        if not r["gewerblich_moeglich"]:
            hinweise.append(r.get("gewerblich_hinweis", "Plattform ist für private Verkäufe gedacht."))
        v = verkaeufer or {}
        zeilen.append(f"Verkauf durch {v.get('name') or '[Firmenname]'}, {v.get('ort') or '[Ort]'}.")
        zeilen.append(v.get("schlusssatz") or "Verkauf mit Rechnung und gesetzlicher Gewährleistung.")
        if p.get("versand"):
            hinweise.append("Gewerblich mit Versand: Käufer haben 14 Tage Rücktrittsrecht (FAGG), darüber informieren.")
        hinweise.append("Gewerblich: Impressum (Name, Anschrift, Kontakt) muss erreichbar sein (§ 5 ECG).")
    else:
        zeilen.append("Privatverkauf.")

    text = "\n".join(zeilen).strip()
    if r["kontaktdaten_im_text"].startswith("nicht erlaubt"):
        hinweise.append("Keine Telefonnummer, E-Mail oder Links in den Text schreiben.")

    preis = p.get("preis")
    return {
        "plattform": r["name"],
        "titel": titel,
        "text": text,
        "preis": f"{preis} €" if preis else "[Preis]",
        "bildformat": r["bildformat"],
        "einstellen": r["automatisches_einstellen"],
        "hinweise": hinweise,
        "pruefung": inserat_pruefen(titel, text, plattform, gewerblich, preis),
    }


# ---------------------------------------------------------------- Prüfen

_MUSTER = {
    "telefon": re.compile(r"(\+43|0043|\b0)[\s/-]?\d{3,4}[\s/-]?\d{3,}"),
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
    "link": re.compile(r"https?://|www\.", re.I),
    "imei": re.compile(r"\b\d{15}\b"),
    "seriennummer": re.compile(r"\b(S/?N|Seriennummer|Serial)\s*[:#]?\s*[A-Z0-9-]{5,}", re.I),
    "markdown": re.compile(r"\*\*|__|^#+\s", re.M),
    "platzhalter": re.compile(r"\[[^\]]+\]"),
    "statt_preis": re.compile(r"\b(statt|UVP|Neupreis|Listenpreis)\b", re.I),
    "gewaehrleistungsausschluss": re.compile(r"(keine|ohne)\s+(Gewährleistung|Garantie|Rücknahme)", re.I),
    "privat_floskel": re.compile(r"Privatverkauf", re.I),
    "grossbuchstaben": re.compile(r"\b[A-ZÄÖÜ]{6,}\b"),
}


def inserat_pruefen(titel: str, text: str, plattform: str, gewerblich: bool = False,
                    preis: float | None = None) -> dict:
    """Prüft ein fertiges Inserat gegen Plattformregeln und Grundsätze.

    Ergebnis: Liste von Befunden mit Stufe 'fehler' (vor Veröffentlichung beheben),
    'warnung' (prüfen) oder 'tipp', dazu eine Punktzahl 0 bis 100.
    """
    r = regeln(plattform)
    befunde: list[dict] = []

    def add(stufe: str, was: str):
        befunde.append({"stufe": stufe, "befund": was})

    if len(titel) > r["titel_max"]:
        sicher = "" if r.get("titel_max_geprueft") else " (Limit ist eine Annahme)"
        add("fehler", f"Titel hat {len(titel)} Zeichen, erlaubt sind {r['titel_max']}{sicher}.")
    if len(titel) < 15:
        add("tipp", "Titel ist sehr kurz. Marke, Modell und Produktart helfen bei der Suche.")
    if _MUSTER["grossbuchstaben"].search(titel.replace("NEU OVP", "")):
        add("tipp", "Ganze Wörter in Großbuchstaben wirken wie Schreien.")

    alles = f"{titel}\n{text}"
    verboten = r["kontaktdaten_im_text"].startswith("nicht erlaubt")
    for art in ("telefon", "email", "link"):
        if _MUSTER[art].search(alles):
            add("fehler" if verboten else "warnung",
                f"{art.capitalize()} im Text gefunden. " +
                ("Die Plattform verbietet Kontaktdaten im Inserat." if verboten
                 else "Öffentliche Kontaktdaten ziehen Spam an."))
    if _MUSTER["imei"].search(alles) or _MUSTER["seriennummer"].search(alles):
        add("fehler", "Sieht nach Seriennummer oder IMEI aus. Nie veröffentlichen.")
    if _MUSTER["markdown"].search(text):
        add("warnung", "Markdown-Zeichen (** oder #) gefunden. Die Plattform zeigt sie als Sternchen an.")
    offen = _MUSTER["platzhalter"].findall(alles)
    if offen:
        add("fehler", f"{len(offen)} offene Platzhalter: {', '.join(offen[:5])}")
    if _MUSTER["statt_preis"].search(text):
        add("warnung", "Statt-, UVP- oder Neupreis erwähnt. Nur mit Beleg angeben.")

    if gewerblich:
        if _MUSTER["gewaehrleistungsausschluss"].search(text):
            add("fehler", "Gewerbliche Verkäufer dürfen die Gewährleistung gegenüber Verbrauchern nicht ausschließen (KSchG, VGG).")
        if _MUSTER["privat_floskel"].search(text):
            add("fehler", "Gewerblicher Verkauf darf nicht als Privatverkauf bezeichnet werden.")
        if not r["gewerblich_moeglich"]:
            add("warnung", r.get("gewerblich_hinweis", "Plattform ist für Privatverkäufe gedacht."))

    if len(text) < 80:
        add("tipp", "Text ist sehr kurz. Zustand, Lieferumfang und Abholung oder Versand nennen.")
    if not re.search(r"zustand|neu|gebraucht|defekt", alles, re.I):
        add("warnung", "Kein Zustand genannt.")
    if preis is not None and preis <= 0:
        add("warnung", "Preis 0 oder negativ. Für Verschenken die passende Kategorie wählen.")

    abzug = {"fehler": 25, "warnung": 10, "tipp": 3}
    punkte = max(0, 100 - sum(abzug[b["stufe"]] for b in befunde))
    return {
        "plattform": r["name"],
        "punkte": punkte,
        "bereit": not any(b["stufe"] == "fehler" for b in befunde),
        "befunde": befunde,
    }


# ---------------------------------------------------------------- Vergleichen

def inserate_vergleichen(inserate: list[dict]) -> dict:
    """Vergleicht mehrere Inserate (eigene Entwürfe oder vom Nutzer eingefügte Texte).

    Jedes Element: titel, text, plattform, optional preis, name.
    Liefert pro Inserat Punkte, Länge, Preis und Befunde, dazu eine Reihung.
    """
    zeilen = []
    for i, ins in enumerate(inserate, 1):
        pr = inserat_pruefen(ins.get("titel", ""), ins.get("text", ""), ins.get("plattform", "willhaben"),
                             ins.get("gewerblich", False), ins.get("preis"))
        zeilen.append({
            "name": ins.get("name") or f"Inserat {i}",
            "plattform": pr["plattform"],
            "preis": ins.get("preis"),
            "punkte": pr["punkte"],
            "titel_zeichen": len(ins.get("titel", "")),
            "text_zeichen": len(ins.get("text", "")),
            "fehler": sum(b["stufe"] == "fehler" for b in pr["befunde"]),
            "befunde": pr["befunde"],
        })
    reihung = sorted(zeilen, key=lambda z: (-z["punkte"], z["preis"] if z["preis"] is not None else 1e12))
    preise = [z["preis"] for z in zeilen if z["preis"]]
    return {
        "inserate": zeilen,
        "reihung": [z["name"] for z in reihung],
        "preis_spanne": [min(preise), max(preise)] if preise else None,
        "hinweis": "Bewertet wird die Qualität des Textes, nicht ob das Angebot echt oder günstig ist.",
    }


# ---------------------------------------------------------------- Preis

def preis_einschaetzen(zustand: str, neupreis: float | None = None,
                       vergleichspreise: list[float] | None = None,
                       verpackung_beschaedigt: bool = False, nachfolger_am_markt: bool = False) -> dict:
    """Preisvorschlag aus Daten, die der Nutzer oder Claude aus erlaubten Quellen liefert.

    Der Server sucht selbst keine Preise und liest keine Plattform aus.
    neupreis: günstigster aktueller Neupreis inkl. Versand (z. B. aus einem Preisvergleich).
    vergleichspreise: Angebotspreise ähnlicher Inserate, von Hand gesammelt.
    """
    if zustand not in PREISFAKTOR:
        raise ValueError(f"Zustand muss einer von {', '.join(PREISFAKTOR)} sein.")
    if not neupreis and not vergleichspreise:
        raise ValueError("Bitte Neupreis oder mindestens einen Vergleichspreis angeben.")

    begruendung: list[str] = []
    spannen: list[tuple[float, float]] = []
    if neupreis:
        lo, hi = PREISFAKTOR[zustand]
        spannen.append((neupreis * lo, neupreis * hi))
        begruendung.append(f"{int(lo*100)} bis {int(hi*100)} % vom Neupreis {neupreis:.0f} € (Zustand {zustand}).")
    if vergleichspreise:
        v = sorted(vergleichspreise)
        med = statistics.median(v)
        q1, q3 = (statistics.quantiles(v, n=4)[0], statistics.quantiles(v, n=4)[2]) if len(v) >= 4 else (v[0], v[-1])
        spannen.append((q1, q3))
        begruendung.append(f"{len(v)} Vergleichsangebote, Median {med:.0f} €. Angebotspreise sind keine Verkaufspreise, meist wird verhandelt.")
        if len(v) < 4:
            begruendung.append("Weniger als 4 Vergleichspreise: Einschätzung unsicher.")

    lo = statistics.mean(s[0] for s in spannen)
    hi = statistics.mean(s[1] for s in spannen)
    faktor = 1.0
    if verpackung_beschaedigt:
        faktor *= 0.93
        begruendung.append("Abschlag etwa 7 % für beschädigte Verpackung.")
    if nachfolger_am_markt:
        faktor *= 0.85
        begruendung.append("Abschlag etwa 15 %, weil ein Nachfolgemodell am Markt ist.")
    lo, hi = lo * faktor, hi * faktor

    def runden(x: float) -> int:
        schritt = 1 if x < 20 else 5 if x < 200 else 10
        return int(round(x / schritt) * schritt)

    return {
        "spanne": [runden(lo), runden(hi)],
        "einstiegspreis": runden(hi),
        "begruendung": begruendung,
        "tipp": "Am oberen Rand einstellen, Käufer verhandeln. Nach einer Woche ohne Anfrage um 10 % senken.",
    }
