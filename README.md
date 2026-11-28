# inserat-mcp: Verkaufsinserate für Österreich erstellen, prüfen und vergleichen

**Ein MCP-Server, der Claude (oder jedem anderen KI-Assistenten mit MCP) Werkzeuge gibt, um Inserate für willhaben, Shpock, eBay, Facebook Marketplace und Vinted zu schreiben, auf Fehler zu prüfen und einen fairen Preis einzuschätzen.**

[Zurück zum Portfolio](https://guenter-kohlhofer.github.io/portfolio/) · Bilder dazu: [willhaben-inserate](https://github.com/guenter-kohlhofer/willhaben-inserate)

## Problem

Wer etwas verkauft, schreibt dasselbe Inserat mehrmals: für willhaben anders als für eBay, für Vinted wieder anders. Dabei passieren immer dieselben Fehler: Titel zu lang und abgeschnitten, Telefonnummer im Text, wo die Plattform das verbietet, eine Seriennummer auf dem Foto, ein vergessener Platzhalter, oder bei Händlern der Satz „keine Gewährleistung“, der in Österreich gegenüber Verbrauchern nicht gilt.

Ein Sprachmodell allein schreibt flüssige Texte, hält aber Regeln nicht zuverlässig ein und erfindet gerne fehlende Angaben.

## Lösung

Die Regeln stecken in **geprüftem Python-Code**, nicht im Prompt. Claude ruft die Werkzeuge über das [Model Context Protocol](https://modelcontextprotocol.io) auf und bekommt strukturierte Ergebnisse zurück:

| Werkzeug | Was es tut |
|---|---|
| `plattformen_auflisten` | Plattformen mit Schwerpunkt und Titellimit |
| `plattform_regeln` | Alle Regeln einer Plattform, mit Quelle und ob sie geprüft sind |
| `inserat_erstellen` | Titel und Text aus Produktdaten, gleich mitgeprüft |
| `inserat_fuer_alle_plattformen` | Dasselbe Produkt für alle Plattformen auf einmal |
| `inserat_pruefen` | Befunde in drei Stufen (Fehler, Warnung, Tipp) und Punkte von 0 bis 100 |
| `inserate_vergleichen` | Mehrere Entwürfe oder eingefügte Inserate nebeneinander, gereiht |
| `preis_einschaetzen` | Preisspanne aus Neupreis und Vergleichspreisen, mit Begründung |

Was geprüft wird: Titellänge pro Plattform, Telefon, E-Mail und Links (auf eBay und Vinted ein Fehler), IMEI und Seriennummern, offene `[Platzhalter]`, Markdown-Sternchen, Statt- und UVP-Preise ohne Beleg, und bei gewerblichem Verkauf: kein Gewährleistungsausschluss, nicht als „Privatverkauf“ bezeichnen, Hinweise auf Rücktrittsrecht (FAGG) und Impressum (§ 5 ECG).

### Bewusste Grenzen

- **Kein Scraping, kein automatisches Einstellen.** Die Nutzungsbedingungen der Plattformen verbieten das größtenteils. Der Server bereitet alles fertig vor, eingestellt wird von Hand. eBay hätte eine offizielle API, die ist hier bewusst nicht eingebaut.
- **Keine erfundenen Angaben.** Was fehlt, bleibt als sichtbarer `[Platzhalter]` stehen, und die Prüfung meldet ihn als Fehler. Claude soll nachfragen, statt zu raten.
- **Preise kommen vom Menschen.** `preis_einschaetzen` rechnet nur mit Preisen, die Nutzerin oder Nutzer liefern (zum Beispiel aus einem Preisvergleich).
- **Ehrlich markierte Annahmen.** Nur das eBay-Titellimit (80 Zeichen) ist aus einer offiziellen Quelle belegt. Alle anderen Limits und Bildformate sind in [`plattformen.json`](src/inserat_mcp/daten/plattformen.json) als Annahme gekennzeichnet, und das Werkzeug sagt das bei jeder Ausgabe dazu.

## Beispiel

Eingabe ([`examples/fahrrad.json`](examples/fahrrad.json)): Marke, Modell, Zustand, Lieferumfang, Mangel, Abholort. Ausgabe für willhaben:

```
KTM Life Joy E-Bike Damen Bosch Motor

KTM Life Joy, E-Bike Damen.
Zustand: Gebraucht, guter Zustand.

Technische Daten laut Hersteller:
- Rahmenhöhe 46 cm
- Akku 500 Wh

Lieferumfang: E-Bike, Ladegerät, 2 Schlüssel.
Hinweis: Kratzer am Rahmen hinten links, siehe Foto 4
Nur Abholung in Graz-Liebenau.

Privatverkauf.
```

Preis mit Neupreis 2.999 €, fünf Vergleichsangeboten und Nachfolgemodell am Markt: **1.210 bis 1.560 €**, mit Begründung für jeden Schritt.

## Selbst ausprobieren

```bash
git clone https://github.com/guenter-kohlhofer/inserat-mcp
cd inserat-mcp
pip install -e ".[test]"
pytest -q            # 15 Tests
```

In Claude Desktop eintragen (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "inserat": { "command": "inserat-mcp" }
  }
}
```

Dann zum Beispiel: „Mach mir ein Inserat für mein altes E-Bike, für willhaben und Facebook, und prüf es.“

## Aufbau

```
src/inserat_mcp/kern.py              Fachlogik, ohne MCP testbar
src/inserat_mcp/server.py            MCP-Server, dünne Schicht über kern.py
src/inserat_mcp/daten/plattformen.json   Regeln pro Plattform, mit Quelle und Prüfstatus
tests/                               pytest, läuft bei jedem Push per GitHub Actions
examples/                            Beispielprodukt
```

## Nächste Schritte

- Limits der übrigen Plattformen an offiziellen Hilfeseiten prüfen und in `plattformen.json` als geprüft markieren
- Stil pro Plattform stärker unterscheiden (heute gleicher Text, nur Titel, Pflichtfelder und Hinweise unterscheiden sich)
- Werkzeug, das die Bildpipeline aus [willhaben-inserate](https://github.com/guenter-kohlhofer/willhaben-inserate) mit dem passenden Bildformat pro Plattform aufruft

## Hinweis

Keine Rechtsberatung: Die Hinweise zu Gewährleistung, Rücktrittsrecht und Impressum sind eine Gedächtnisstütze nach österreichischer Rechtslage, kein Ersatz für eine Prüfung im Einzelfall. Der Code entstand mit KI-Unterstützung (Claude). Aufgabenstellung, Regeln, Tests und Betrieb liegen bei mir.

Günter Kohlhofer, Graz · [Portfolio](https://guenter-kohlhofer.github.io/portfolio/) · [GitHub](https://github.com/guenter-kohlhofer)
