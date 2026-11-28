"""MCP-Server: macht die Funktionen aus kern.py für Claude (oder jeden MCP-Client) nutzbar.

Start: inserat-mcp   (oder: python -m inserat_mcp.server)
Läuft lokal über stdio. Keine Netzwerkzugriffe, keine Zugangsdaten.
"""
from __future__ import annotations

try:  # MCP-SDK ab Version 2
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # MCP-SDK 1.x
    from mcp.server.fastmcp import FastMCP as _Server

from . import kern

mcp = _Server(
    "inserat-mcp",
    instructions=(
        "Hilft beim Erstellen, Prüfen und Vergleichen von Verkaufsinseraten für österreichische "
        "Plattformen (willhaben, Shpock, eBay, Facebook Marketplace, Vinted). Der Server stellt nichts "
        "online und liest keine Plattform aus. Fehlende Angaben bleiben als [Platzhalter] stehen: "
        "frag den Nutzer danach, statt sie zu erfinden."
    ),
)


@mcp.tool()
def plattformen_auflisten() -> dict:
    """Alle unterstützten Plattformen mit Schwerpunkt, Titellimit und ob das Limit geprüft ist."""
    return {k: {"name": v["name"], "schwerpunkt": v["schwerpunkt"], "titel_max": v["titel_max"],
                "titel_max_geprueft": v["titel_max_geprueft"]} for k, v in kern.plattformen().items()}


@mcp.tool()
def plattform_regeln(plattform: str) -> dict:
    """Alle Regeln einer Plattform: Limits, Bildformat, Kontaktdaten, gewerblich erlaubt, Quellen."""
    return kern.regeln(plattform)


@mcp.tool()
def inserat_erstellen(produkt: dict, plattform: str, gewerblich: bool = False,
                      verkaeufer: dict | None = None) -> dict:
    """Erstellt Titel und Text für eine Plattform und prüft das Ergebnis gleich mit.

    produkt: marke, modell, produktart, zustand (neu | wie_neu | gut | akzeptabel | defekt),
    merkmal, daten (Liste), lieferumfang, maengel, groesse, farbe, masse, preis, versand (bool), abholort.
    verkaeufer (nur gewerblich): name, ort, schlusssatz.
    """
    return kern.inserat_erstellen(produkt, plattform, gewerblich, verkaeufer)


@mcp.tool()
def inserat_fuer_alle_plattformen(produkt: dict, gewerblich: bool = False,
                                  verkaeufer: dict | None = None) -> dict:
    """Erstellt dasselbe Produkt für alle Plattformen auf einmal, zum Vergleichen und Auswählen."""
    return {k: kern.inserat_erstellen(produkt, k, gewerblich, verkaeufer) for k in kern.plattformen()}


@mcp.tool()
def inserat_pruefen(titel: str, text: str, plattform: str, gewerblich: bool = False,
                    preis: float | None = None) -> dict:
    """Prüft ein fertiges Inserat: Titellänge, Kontaktdaten, Seriennummern, offene Platzhalter,
    Markdown, Statt-Preise, Gewährleistungsausschluss bei gewerblichem Verkauf. Punkte 0 bis 100."""
    return kern.inserat_pruefen(titel, text, plattform, gewerblich, preis)


@mcp.tool()
def inserate_vergleichen(inserate: list[dict]) -> dict:
    """Vergleicht mehrere Inserate (je titel, text, plattform, optional preis, name) und reiht sie."""
    return kern.inserate_vergleichen(inserate)


@mcp.tool()
def preis_einschaetzen(zustand: str, neupreis: float | None = None,
                       vergleichspreise: list[float] | None = None,
                       verpackung_beschaedigt: bool = False, nachfolger_am_markt: bool = False) -> dict:
    """Preisvorschlag aus Neupreis und/oder Vergleichspreisen, die der Nutzer liefert.
    Der Server sucht selbst nicht im Netz und liest keine Plattform aus."""
    return kern.preis_einschaetzen(zustand, neupreis, vergleichspreise,
                                   verpackung_beschaedigt, nachfolger_am_markt)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
