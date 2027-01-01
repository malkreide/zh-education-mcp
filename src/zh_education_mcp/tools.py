"""MCP-Server-Instanz, Health-Route und die 8 Bildungsstatistik-Tools."""

from __future__ import annotations

import json

from mcp.server.caching import CacheableMethod, CacheHint
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from starlette.responses import JSONResponse

from .constants import (
    EP_MATURITAET,
    EP_MITTELSCHULEN,
    EP_NAT_REGIONAL,
    EP_SEK1,
    EP_UEBERSICHT,
    EP_WOHNORT,
)
from .data import (
    _filter_rows,
    _handle_error,
    _latest_year,
    _load_csv,
    _row_count,
    _suppression_note,
)
from .http_client import lifespan
from .identity import (
    SERVER_DESCRIPTION,
    SERVER_INSTRUCTIONS,
    SERVER_NAME,
    SERVER_TITLE,
    SERVER_VERSION,
    SERVER_WEBSITE_URL,
)
from .models import (
    ListSchulgemeindensInput,
    MaturitaetsquoteInput,
    MittelschulenInput,
    SchulkreisTrendInput,
    Sek1ProfilInput,
    StaatsangehoerigkeitInput,
    UebersichtInput,
    WohnortTrendInput,
)
from .provenance import PROVENANCE, ResponseFormat, _envelope, _not_found, _source_footer, _warning
from .telemetry import traced

# ─────────────────────────── Server ────────────────────────────────────────────
# stateless_http=True ⇒ kein serverseitiger Session-State ⇒ horizontal
# skalierbar ohne Sticky Sessions (SCALE-002/003), passend zu read-only Daten.
# SEP-2549, Spec 2026-07-28: die auflistenden Methoden tragen `ttlMs` und
# `cacheScope`. Das SDK setzt beides auf «sofort veraltet, nie geteilt» — ein
# Server ohne `cache_hints` verhaelt sich also nicht neutral, sondern laesst
# jeden Client bei jeder Verbindung neu auflisten, fuer Listen, die beim Import
# feststehen und sich zur Laufzeit des Prozesses nicht aendern koennen.
#
# `public` folgt aus der Sache, nicht aus Bequemlichkeit: die 8 Tools werden
# per Dekorator beim Import registriert, es gibt keine Filterung nach Aufrufer.
# Sobald eine Liste vom Aufrufer abhaengt, muss der Scope im selben Commit auf
# `private` wechseln.
#
# `resources/read` steht bewusst nicht dabei: das waere eine Zusicherung ueber
# den INHALT statt ueber das Verzeichnis.
LIST_CACHE_TTL_MS = 300_000

# Annotiert, nicht inferiert: `MCPServer` nimmt
# `Mapping[CacheableMethod, CacheHint]`, und ein Dict-Literal ohne Annotation
# inferiert mypy als `str`. Zur Laufzeit stimmt beides — ein `mypy src/`-Gate
# meldet den Unterschied, die Tests nicht.
CACHE_HINTS: dict[CacheableMethod, CacheHint] = {
    "tools/list": CacheHint(ttl_ms=LIST_CACHE_TTL_MS, scope="public"),
    "resources/list": CacheHint(ttl_ms=LIST_CACHE_TTL_MS, scope="public"),
    "resources/templates/list": CacheHint(ttl_ms=LIST_CACHE_TTL_MS, scope="public"),
    "prompts/list": CacheHint(ttl_ms=LIST_CACHE_TTL_MS, scope="public"),
    "server/discover": CacheHint(ttl_ms=LIST_CACHE_TTL_MS, scope="public"),
}

# Die Regel hinter dem Dict oben, maschinenlesbar — und der Grund, warum
# `prompts/list` nachtraeglich dazukam.
#
# Die Liste war von Hand gefuehrt und deshalb unvollstaendig: `prompts/list`
# ist nach `CACHEABLE_METHODS` cachebar, stand aber nicht da, und niemand sieht
# einem Dict an, was ihm fehlt. Dass dieser Server heute keine Prompts hat,
# aendert daran nichts — die leere Liste steht beim Import fest wie die
# gefuellten und wurde bei jeder Verbindung neu geholt.
#
# `resources/read` ist der einzige cachebare Eintrag, der Inhalt liefert statt
# eines Verzeichnisses; ein Hinweis darauf waere eine Zusicherung ueber die
# BISTA-Daten, nicht ueber unser Verzeichnis. Genau diese eine Ausnahme steht
# hier, und `tests/test_cache_hints.py` rechnet die Differenz nach. Nimmt das
# SDK eine weitere Methode in `CACHEABLE_METHODS` auf, faellt der Test — dann
# ist zu entscheiden, nicht stillschweigend bei `ttlMs: 0` zu bleiben.
CONTENT_METHODS = frozenset({"resources/read"})

# Identitaet: seit Spec 2026-07-28 steht sie in `_meta` JEDER Antwort und
# fuellt `server/discover`. Vorher gab dieser Server dort `version: ""` und
# `instructions: null` aus — siehe `identity.py` fuer die Messung und dafuer,
# warum die Werte aus den Paket-Metadaten kommen statt aus Literalen.
mcp = MCPServer(
    SERVER_NAME,
    title=SERVER_TITLE,
    description=SERVER_DESCRIPTION,
    website_url=SERVER_WEBSITE_URL,
    version=SERVER_VERSION,
    instructions=SERVER_INSTRUCTIONS,
    cache_hints=CACHE_HINTS,
    lifespan=lifespan,
)


@mcp.custom_route("/health", methods=["GET"])
async def health(_request):  # noqa: ANN001 — Starlette Request
    """Health-Probe für Load-Balancer und Docker HEALTHCHECK (SCALE-004)."""
    return JSONResponse({"status": "ok", "service": "zh-education-mcp"})


# ══════════════════════════════════════════════════════════════════════════════
#  RESOURCES — zweites MCP-Primitiv neben Tools (ARCH-008)
# ══════════════════════════════════════════════════════════════════════════════


@mcp.resource(
    "zh-edu://datenquellen",
    name="BISTA-Datenquellen",
    description="Katalog der verfügbaren BISTA-Datensätze und ihrer Tool-Zuordnung.",
    mime_type="application/json",
)
def datenquellen_resource() -> str:
    """Statischer Katalog der angebundenen BISTA-Datensätze (read-only Resource)."""
    return json.dumps(
        {
            "source": PROVENANCE,
            "datasets": [
                {
                    "endpoint": EP_SEK1,
                    "tools": [
                        "zh_edu_list_schulgemeinden",
                        "zh_edu_schulkreis_trend",
                        "zh_edu_sek1_profil",
                    ],
                },
                {"endpoint": EP_UEBERSICHT, "tools": ["zh_edu_overview"]},
                {"endpoint": EP_NAT_REGIONAL, "tools": ["zh_edu_staatsangehoerigkeiten"]},
                {"endpoint": EP_MATURITAET, "tools": ["zh_edu_maturitaetsquote"]},
                {"endpoint": EP_WOHNORT, "tools": ["zh_edu_wohnort_trend"]},
                {"endpoint": EP_MITTELSCHULEN, "tools": ["zh_edu_mittelschulen"]},
            ],
        },
        ensure_ascii=False,
        indent=2,
    )


@mcp.resource(
    "zh-edu://lizenz",
    name="Lizenz & Attribution",
    description="Quelle, Lizenz (CC BY 4.0) und Modifikationshinweis für alle Daten.",
    mime_type="application/json",
)
def lizenz_resource() -> str:
    """Provenance-/Lizenz-Information als read-only Resource (CH-004)."""
    return json.dumps(PROVENANCE, ensure_ascii=False, indent=2)


# ══════════════════════════════════════════════════════════════════════════════
#  TOOL 1 — Schulgemeinden auflisten
# ══════════════════════════════════════════════════════════════════════════════


@mcp.tool(
    name="zh_edu_list_schulgemeinden",
    annotations={
        "title": "Schulgemeinden auflisten",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    },
)
@traced("zh_edu_list_schulgemeinden")
async def zh_edu_list_schulgemeinden(
    params: ListSchulgemeindensInput, ctx: Context | None = None
) -> str:
    """Listet die gültigen Namen aller Schulgemeinden und Schulkreise im Kanton Zürich auf.

    Extrahiert die eindeutigen Schulgemeinden aus den Sekundarstufe-I-Daten.
    Nützlich als Einstieg, um gültige Namen für andere Tools zu finden.

    Args:
        params (ListSchulgemeindensInput):
            - suchbegriff (str | None): Filter nach Teilstring (z. B. 'Zürich')
            - response_format: 'markdown' oder 'json'

    Returns:
        str: Alphabetische Liste aller Schulgemeinden.
    """
    try:
        rows, stale = await _load_csv(EP_SEK1, ctx)
        gemeinden = sorted({r["schulgemeinde"] for r in rows if r.get("schulgemeinde")})

        if params.suchbegriff:
            needle = params.suchbegriff.lower()
            gemeinden = [g for g in gemeinden if needle in g.lower()]

        if not gemeinden:
            return _not_found(
                params.response_format,
                "Keine Schulgemeinden gefunden für den angegebenen Suchbegriff.",
                stale=stale,
                filter=params.suchbegriff,
            )

        if params.response_format == ResponseFormat.JSON:
            return _envelope(gemeinden, stale=stale, match_type="exact", filter=params.suchbegriff)

        lines = ["# Schulgemeinden Kanton Zürich\n"]
        if params.suchbegriff:
            lines.append(f"**Filter:** *{params.suchbegriff}*\n")
        lines.append(f"Gefunden: **{len(gemeinden)}** Schulgemeinden\n")
        for g in gemeinden:
            lines.append(f"- {g}")
        return _warning(stale) + "\n".join(lines) + _source_footer()

    except Exception as e:
        # Execution-Error sauber als isError:true tool-result signalisieren
        # (OBS-001). Die Meldung ist bereits sanitisiert (OBS-002).
        raise ToolError(_handle_error(e)) from e


# ══════════════════════════════════════════════════════════════════════════════
#  TOOL 2 — Schulkreis-Trend
# ══════════════════════════════════════════════════════════════════════════════


@mcp.tool(
    name="zh_edu_schulkreis_trend",
    annotations={
        "title": "Lernenden-Trend nach Schulkreis",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    },
)
@traced("zh_edu_schulkreis_trend")
async def zh_edu_schulkreis_trend(params: SchulkreisTrendInput, ctx: Context | None = None) -> str:
    """Zeigt, wie sich die Schülerzahlen der Oberstufe (Sek I) je Schulgemeinde entwickeln.

    Liefert die Lernenden der Sekundarstufe I einer Schulgemeinde oder eines
    Schulkreises über die letzten N Jahre, aufgeschlüsselt nach Anforderungstyp
    (Sek A, Sek B, Sek C etc.). Andere Stufen sind nicht enthalten: Kindergarten
    und Primarschule liefert `zh_edu_wohnort_trend`, dort nach Wohnort.

    Args:
        params (SchulkreisTrendInput):
            - schulgemeinde (str): Name der Schulgemeinde (z. B. 'Zürich-Letzi')
            - letzte_n_jahre (int): Anzahl Jahre rückwärts (Standard: 5)
            - response_format: 'markdown' oder 'json'

    Returns:
        str: Trend-Übersicht mit Jahresvergleich und Gesamtentwicklung.
    """
    try:
        rows, stale = await _load_csv(EP_SEK1, ctx)
        matched = _filter_rows(rows, schulgemeinde=params.schulgemeinde)

        if not matched:
            gemeinden = sorted({r["schulgemeinde"] for r in rows if r.get("schulgemeinde")})
            suggestions = [g for g in gemeinden if params.schulgemeinde.lower()[:4] in g.lower()][
                :5
            ]
            hint = f" Meinten Sie: {', '.join(suggestions)}?" if suggestions else ""
            return _not_found(
                params.response_format,
                f"Schulgemeinde '{params.schulgemeinde}' nicht gefunden.{hint}\n\n"
                f"Tipp: Verwende `zh_edu_list_schulgemeinden`, um gültige Namen zu sehen.",
                stale=stale,
                suggestions=suggestions,
                schulgemeinde=params.schulgemeinde,
            )

        latest = _latest_year(matched)
        if latest is None:
            return _not_found(params.response_format, "Keine Jahresdaten verfügbar.", stale=stale)

        cutoff = latest - params.letzte_n_jahre + 1
        filtered = [r for r in matched if r.get("jahr", "").isdigit() and int(r["jahr"]) >= cutoff]
        filtered.sort(key=lambda r: (int(r.get("jahr", 0)), r.get("anforderungstyp", "")))

        if params.response_format == ResponseFormat.JSON:
            return _envelope(filtered, stale=stale, schulgemeinde=params.schulgemeinde)

        lines = [f"# Trend {params.schulgemeinde} ({cutoff}–{latest})\n"]

        by_year: dict[int, dict[str, int]] = {}
        suppressed = 0
        for r in filtered:
            yr = int(r["jahr"])
            typ = r.get("anforderungstyp", "Unbekannt")
            anzahl = _row_count(r)
            if anzahl is None:  # unterdrueckt (1 bis 5), nicht null
                suppressed += 1
                continue
            by_year.setdefault(yr, {})[typ] = anzahl

        typen = sorted({r.get("anforderungstyp", "") for r in filtered} - {""})
        header = "| Jahr | " + " | ".join(typen) + " | Total |"
        sep = "|------|" + "|".join(["------:"] * len(typen)) + "|------:|"
        lines.extend([header, sep])

        for yr in sorted(by_year):
            vals = by_year[yr]
            total = sum(vals.values())
            cells = [str(vals.get(t, 0)) for t in typen]
            lines.append(f"| {yr} | " + " | ".join(cells) + f" | **{total}** |")

        years_list = sorted(by_year.keys())
        if len(years_list) >= 2:
            first_total = sum(by_year[years_list[0]].values())
            last_total = sum(by_year[years_list[-1]].values())
            diff = last_total - first_total
            sign = "+" if diff >= 0 else ""
            lines.append(
                f"\n**Veränderung {years_list[0]}→{years_list[-1]}:** {sign}{diff} Lernende"
            )

        note = _suppression_note(suppressed, len(filtered))
        if note:
            lines.append(note)
        return _warning(stale) + "\n".join(lines) + _source_footer()

    except Exception as e:
        # Execution-Error sauber als isError:true tool-result signalisieren
        # (OBS-001). Die Meldung ist bereits sanitisiert (OBS-002).
        raise ToolError(_handle_error(e)) from e


# ══════════════════════════════════════════════════════════════════════════════
#  TOOL 3 — Kantonsweite Übersicht
# ══════════════════════════════════════════════════════════════════════════════


@mcp.tool(
    name="zh_edu_overview",
    annotations={
        "title": "Kantonsweite Lernenden-Übersicht",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    },
)
@traced("zh_edu_overview")
async def zh_edu_overview(params: UebersichtInput, ctx: Context | None = None) -> str:
    """Zeigt, wie viele Schülerinnen und Schüler es im ganzen Kanton Zürich je Stufe gibt.

    Datenquelle: BISTA-Übersicht aller Lernenden im Kanton Zürich.
    Umfasst alle Lernenden vom Kindergarten bis zur Tertiärstufe, nach Stufe,
    Schultyp und Geschlecht. Den Kindergarten führt die Quelle als
    «Primarstufe 1-2», die Primarschule als «Primarstufe 3-8».

    Args:
        params (UebersichtInput):
            - jahr (int | None): Bestimmtes Jahr (leer = aktuellstes)
            - stufe (str | None): Filter nach Schulstufe
            - response_format: 'markdown' oder 'json'

    Returns:
        str: Übersichtstabelle mit Lernenden nach Stufe und Schultyp.
    """
    try:
        rows, stale = await _load_csv(EP_UEBERSICHT, ctx)

        jahr = params.jahr or _latest_year(rows)
        if jahr is None:
            return _not_found(params.response_format, "Keine Jahresdaten verfügbar.", stale=stale)

        filtered = [r for r in rows if r.get("jahr") == str(jahr)]
        if params.stufe:
            filtered = _filter_rows(filtered, stufe=params.stufe)

        if not filtered:
            return _not_found(
                params.response_format,
                f"Keine Daten für Jahr {jahr} gefunden.",
                stale=stale,
                jahr=jahr,
            )

        if params.response_format == ResponseFormat.JSON:
            return _envelope(filtered, stale=stale, jahr=jahr)

        lines = [f"# Übersicht Lernende Kanton Zürich — {jahr}\n"]

        by_stufe: dict[str, int] = {}
        suppressed = 0
        for r in filtered:
            stufe = r.get("stufe", "Unbekannt")
            anzahl = _row_count(r)
            if anzahl is None:
                suppressed += 1
                continue
            by_stufe[stufe] = by_stufe.get(stufe, 0) + anzahl

        lines.append("| Stufe | Lernende |")
        lines.append("|-------|--------:|")
        total = 0
        for stufe in sorted(by_stufe):
            lines.append(f"| {stufe} | {by_stufe[stufe]:,} |")
            total += by_stufe[stufe]
        lines.append(f"| **Total** | **{total:,}** |")

        note = _suppression_note(suppressed, len(filtered))
        if note:
            lines.append(note)
        note = _suppression_note(suppressed, len(filtered))
        if note:
            lines.append(note)
        return _warning(stale) + "\n".join(lines) + _source_footer()

    except Exception as e:
        # Execution-Error sauber als isError:true tool-result signalisieren
        # (OBS-001). Die Meldung ist bereits sanitisiert (OBS-002).
        raise ToolError(_handle_error(e)) from e


# ══════════════════════════════════════════════════════════════════════════════
#  TOOL 4 — Sek-I-Profil
# ══════════════════════════════════════════════════════════════════════════════


@mcp.tool(
    name="zh_edu_sek1_profil",
    annotations={
        "title": "Sekundarstufe I Profil",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    },
)
@traced("zh_edu_sek1_profil")
async def zh_edu_sek1_profil(params: Sek1ProfilInput, ctx: Context | None = None) -> str:
    """Zeigt, wie sich die Oberstufe (Sek I) einer Schulgemeinde auf Sek A, B und C verteilt.

    Schlüsselt die Lernenden der Sekundarstufe I nach Anforderungstyp auf:
    Sek A (höchste Anforderungen), Sek B, Sek C, Mittelschule, Sonderklassen.

    Args:
        params (Sek1ProfilInput):
            - schulgemeinde (str): Schulgemeinde (z. B. 'Zürich-Letzi')
            - jahr (int | None): Bestimmtes Jahr (leer = aktuellstes)
            - response_format: 'markdown' oder 'json'

    Returns:
        str: Profil mit Anzahl und Anteil pro Anforderungstyp.
    """
    try:
        rows, stale = await _load_csv(EP_SEK1, ctx)
        matched = _filter_rows(rows, schulgemeinde=params.schulgemeinde)

        if not matched:
            return _not_found(
                params.response_format,
                f"Schulgemeinde '{params.schulgemeinde}' nicht gefunden.\n\n"
                f"Tipp: Verwende `zh_edu_list_schulgemeinden`, um gültige Namen zu sehen.",
                stale=stale,
                schulgemeinde=params.schulgemeinde,
            )

        jahr = params.jahr or _latest_year(matched)
        if jahr is None:
            return _not_found(params.response_format, "Keine Jahresdaten verfügbar.", stale=stale)

        year_data = [r for r in matched if r.get("jahr") == str(jahr)]
        if not year_data:
            return _not_found(
                params.response_format,
                f"Keine Daten für {params.schulgemeinde} im Jahr {jahr}.",
                stale=stale,
                schulgemeinde=params.schulgemeinde,
                jahr=jahr,
            )

        if params.response_format == ResponseFormat.JSON:
            return _envelope(year_data, stale=stale, schulgemeinde=params.schulgemeinde, jahr=jahr)

        lines = [f"# Sek-I-Profil {params.schulgemeinde} — {jahr}\n"]
        lines.append("| Anforderungstyp | Lernende | Anteil |")
        lines.append("|-----------------|--------:|-------:|")

        counted = [(r, _row_count(r)) for r in year_data]
        suppressed = sum(1 for _, n in counted if n is None)
        total = sum(n for _, n in counted if n is not None)
        for r, _n in sorted(counted, key=lambda p: (p[1] is None, -(p[1] or 0))):
            typ = r.get("anforderungstyp", "Unbekannt")
            if _n is None:
                lines.append(f"| {typ} | 1 bis 5 | — |")
                continue
            pct = f"{_n / total * 100:.1f}%" if total > 0 else "—"
            lines.append(f"| {typ} | {_n:,} | {pct} |")
        lines.append(f"| **Total** | **{total:,}** | **100%** |")

        note = _suppression_note(suppressed, len(year_data))
        if note:
            lines.append(note)
        return _warning(stale) + "\n".join(lines) + _source_footer()

    except Exception as e:
        # Execution-Error sauber als isError:true tool-result signalisieren
        # (OBS-001). Die Meldung ist bereits sanitisiert (OBS-002).
        raise ToolError(_handle_error(e)) from e


# ══════════════════════════════════════════════════════════════════════════════
#  TOOL 5 — Staatsangehörigkeiten
# ══════════════════════════════════════════════════════════════════════════════


def _schultraeger_of(rows: list[dict]) -> list[dict]:
    """Die Schulträger hinter den Zeilen, je einmal, nach Code sortiert.

    Seit September 2026 führt BISTA den Datensatz zu Staatsangehörigkeiten
    nicht mehr nach Schulgemeinde, sondern nach Schulträger. In Gemeinden mit
    getrennter Primar- und Sekundarschulgemeinde stehen damit **zwei** Träger
    unter demselben Namen (am 23.9.2026 etwa Andelfingen: K023
    Primarschulgemeinde, K031 Sekundarschulgemeinde). Wer zusammenzählt, muss
    sagen, was er zusammengezählt hat.
    """
    seen: dict[str, dict] = {}
    for r in rows:
        code = r.get("schultraeger_code", "")
        seen.setdefault(
            code,
            {
                "schultraeger": r.get("schultraeger", ""),
                "schultraeger_typ": r.get("schultraeger_typ") or "ohne Angabe",
                "schultraeger_code": code,
            },
        )
    return [seen[c] for c in sorted(seen)]


def _traeger_line(traeger: list[dict]) -> str:
    """Eine Zeile, die sagt, über welche Träger die Werte laufen."""
    parts = [
        f"{t['schultraeger']} ({t['schultraeger_typ']}, {t['schultraeger_code']})" for t in traeger
    ]
    if len(traeger) == 1:
        return f"Schulträger: {parts[0]}\n"
    return f"Zusammengezählt über {len(traeger)} Schulträger: {'; '.join(parts)}\n"


def _sum_by_nationality(rows: list[dict]) -> list[dict]:
    """Zählt je Staatsangehörigkeit über alle Schulträger zusammen.

    Ohne das erschiene «Schweiz» in einer Gemeinde mit zwei Trägern zweimal in
    der Rangliste, je mit einem Teilwert. Unterdrückte Werte («1 bis 5») werden
    nicht als 0 und nicht als Zahl mitgezählt, sondern als Anzahl mitgeführt:
    Eine Summe aus 8 und «1 bis 5» ist nicht 8, sondern 9 bis 13 (FID-003).

    Sortiert nach bekanntem Wert absteigend; reine Unterdrückungen ans Ende.
    """
    acc: dict[str, dict] = {}
    for r in rows:
        nat = r.get("staatsangehoerigkeit", "Unbekannt")
        entry = acc.setdefault(
            nat,
            {
                "staatsangehoerigkeit": nat,
                "staatsangehoerigkeit_iso2_code": r.get("staatsangehoerigkeit_iso2_code", ""),
                "anzahl": 0,
                "unterdrueckte_zeilen": 0,
            },
        )
        n = _row_count(r)
        if n is None:
            entry["unterdrueckte_zeilen"] += 1
        else:
            entry["anzahl"] += n
    return sorted(acc.values(), key=lambda e: (e["anzahl"] == 0, -e["anzahl"]))


@mcp.tool(
    name="zh_edu_staatsangehoerigkeiten",
    annotations={
        "title": "Staatsangehörigkeiten der Lernenden",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    },
)
@traced("zh_edu_staatsangehoerigkeiten")
async def zh_edu_staatsangehoerigkeiten(
    params: StaatsangehoerigkeitInput, ctx: Context | None = None
) -> str:
    """Zeigt die Staatsangehörigkeiten (Nationalitäten) der Schulkinder einer Schulgemeinde.

    Liefert die häufigsten Nationalitäten der Schüler·innen in einer
    Schulgemeinde, inkl. ISO2-Ländercode und Anteil. Für Fragen, aus welchen
    Ländern Kinder stammen oder wie viele Ausländer·innen sind. Gezählt wird die
    Staatsangehörigkeit, nicht Geburtsort, Erstsprache oder Migrationshintergrund.

    BISTA führt diese Zahlen nach Schulträger. Hat eine Gemeinde getrennte
    Primar- und Sekundarschulgemeinden, oder trifft der Name mehrere Träger,
    werden die Werte je Staatsangehörigkeit zusammengezählt; die Antwort nennt
    jeden einbezogenen Träger mit Typ und Code.

    Args:
        params (StaatsangehoerigkeitInput):
            - schulgemeinde (str): Schulgemeinde (z. B. 'Zürich-Letzi')
            - top_n (int): Anzahl Top-Nationalitäten (Standard: 10)
            - jahr (int | None): Bestimmtes Jahr (leer = aktuellstes)
            - response_format: 'markdown' oder 'json'

    Returns:
        str: Rangliste der häufigsten Nationalitäten mit Anteil und den
        einbezogenen Schulträgern.
    """
    try:
        rows, stale = await _load_csv(EP_NAT_REGIONAL, ctx)
        matched = _filter_rows(rows, schultraeger=params.schulgemeinde)

        if not matched:
            return _not_found(
                params.response_format,
                f"Schulgemeinde '{params.schulgemeinde}' nicht gefunden.\n\n"
                f"Tipp: Verwende `zh_edu_list_schulgemeinden`, um gültige Namen zu sehen.",
                stale=stale,
                schulgemeinde=params.schulgemeinde,
            )

        jahr = params.jahr or _latest_year(matched)
        if jahr is None:
            return _not_found(params.response_format, "Keine Jahresdaten verfügbar.", stale=stale)

        year_data = [r for r in matched if r.get("jahr") == str(jahr)]
        traeger = _schultraeger_of(year_data)
        nats = _sum_by_nationality(year_data)
        top = nats[: params.top_n]

        if params.response_format == ResponseFormat.JSON:
            return _envelope(
                top,
                stale=stale,
                schulgemeinde=params.schulgemeinde,
                jahr=jahr,
                top_n=params.top_n,
                schultraeger=traeger,
            )

        suppressed = sum(n["unterdrueckte_zeilen"] for n in nats)
        total = sum(n["anzahl"] for n in nats)
        lines = [f"# Staatsangehörigkeiten {params.schulgemeinde} — {jahr}\n"]
        lines.append(_traeger_line(traeger))
        lines.append(
            f"Top {params.top_n} von {len(nats)} Nationalitäten (Total: {total:,} Lernende)\n"
        )
        lines.append("| # | Staatsangehörigkeit | ISO2 | Lernende | Anteil |")
        lines.append("|---|---------------------|------|--------:|-------:|")

        for i, n in enumerate(top, 1):
            nat, iso2 = n["staatsangehoerigkeit"], n["staatsangehoerigkeit_iso2_code"] or "—"
            known, supp = n["anzahl"], n["unterdrueckte_zeilen"]
            if not supp:
                cell = f"{known:,}"
            elif not known:
                cell = "1 bis 5" if supp == 1 else f"{supp}× 1 bis 5"
            else:
                cell = f"{known:,} + {supp}× 1 bis 5"
            pct = f"{known / total * 100:.1f}%" if known and total > 0 else "—"
            if known and supp:
                pct = f"≥ {pct}"
            lines.append(f"| {i} | {nat} | {iso2} | {cell} | {pct} |")

        note = _suppression_note(suppressed, len(year_data))
        if note:
            lines.append(note)
        return _warning(stale) + "\n".join(lines) + _source_footer()

    except Exception as e:
        # Execution-Error sauber als isError:true tool-result signalisieren
        # (OBS-001). Die Meldung ist bereits sanitisiert (OBS-002).
        raise ToolError(_handle_error(e)) from e


# ══════════════════════════════════════════════════════════════════════════════
#  TOOL 6 — Maturitätsquote
# ══════════════════════════════════════════════════════════════════════════════


@mcp.tool(
    name="zh_edu_maturitaetsquote",
    annotations={
        "title": "Gymnasiale Maturitätsquote",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    },
)
@traced("zh_edu_maturitaetsquote")
async def zh_edu_maturitaetsquote(params: MaturitaetsquoteInput, ctx: Context | None = None) -> str:
    """Zeigt die gymnasiale Maturitätsquote (Maturaquote) nach Gemeinde, Bezirk und Kanton.

    Die Maturitätsquote berechnet sich als Anteil der gymnasialen Abschlüsse
    an der 19-jährigen Wohnbevölkerung einer Gemeinde: Wie viele Jugendliche
    machen die Matura am Gymnasium? Berufs- und Fachmatura sind nicht enthalten.

    Args:
        params (MaturitaetsquoteInput):
            - gemeinde (str | None): Gemeindename filtern
            - bezirk (str | None): Bezirk filtern
            - response_format: 'markdown' oder 'json'

    Returns:
        str: Maturitätsquoten-Tabelle mit Abschlüssen und Quote pro Gemeinde.
    """
    try:
        rows, stale = await _load_csv(EP_MATURITAET, ctx)

        filtered = rows
        if params.gemeinde:
            filtered = _filter_rows(filtered, gemeinde=params.gemeinde)
        if params.bezirk:
            filtered = _filter_rows(filtered, bezirk=params.bezirk)

        if not filtered:
            return _not_found(
                params.response_format,
                "Keine Daten für die angegebenen Filter gefunden.",
                stale=stale,
            )

        def _quote(r: dict) -> float:
            raw = (r.get("maturitaetsquote_gymnasial") or "").strip()
            try:
                return float(raw)
            except ValueError:  # leere Zelle — ans Ende statt Absturz
                return -1.0

        filtered.sort(key=_quote, reverse=True)

        if params.response_format == ResponseFormat.JSON:
            return _envelope(filtered, stale=stale)

        lines = ["# Gymnasiale Maturitätsquote Kanton Zürich\n"]
        if params.gemeinde:
            lines.append(f"**Filter Gemeinde:** *{params.gemeinde}*")
        if params.bezirk:
            lines.append(f"**Filter Bezirk:** *{params.bezirk}*")
        lines.append(f"\nGefunden: **{len(filtered)}** Gemeinden\n")

        lines.append("| Gemeinde | Bezirk | Abschlüsse | 19-Jährige | Quote |")
        lines.append("|----------|--------|----------:|-----------:|------:|")

        for r in filtered[:50]:
            gem = r.get("gemeinde", "—")
            bez = r.get("bezirk", "—")
            abschl = r.get("total_abschluss_gymnasial", "—")
            pop = r.get("total_19_jahre_alt", "—")
            quote = r.get("maturitaetsquote_gymnasial", "—")
            # KEIN `* 100`. Die Quelle publiziert diese Spalte bereits als
            # Prozentzahl: Gegenprobe an einer echten Zeile 25/85 = 29.41, und
            # die Spalte sagt 29.41; der Wertebereich ueber alle 1658 Zeilen
            # liegt bei 0.71 bis 54.19. Mit der Multiplikation meldete das Tool
            # «2290.0 %» statt «22.9 %».
            #
            # Aufgefallen ist das erst, als die Fixtures aufgezeichnet statt
            # ausgedacht wurden: Die alte Fixture schrieb 0.15 in diese Spalte
            # — eine Bruchzahl, die es in der Quelle nicht gibt — und `* 100`
            # ergab daraus die plausiblen «15.0 %». Fixture und Produktivcode
            # trugen denselben Irrtum, also konnte kein Test ihn widerlegen.
            try:
                quote_str = f"{float(quote):.1f}%" if quote != "—" else "—"
            except (ValueError, TypeError):
                quote_str = f"{quote}%"
            lines.append(f"| {gem} | {bez} | {abschl} | {pop} | {quote_str} |")

        return _warning(stale) + "\n".join(lines) + _source_footer()

    except Exception as e:
        # Execution-Error sauber als isError:true tool-result signalisieren
        # (OBS-001). Die Meldung ist bereits sanitisiert (OBS-002).
        raise ToolError(_handle_error(e)) from e


# ══════════════════════════════════════════════════════════════════════════════
#  TOOL 7 — Wohnort-Trend
# ══════════════════════════════════════════════════════════════════════════════


@mcp.tool(
    name="zh_edu_wohnort_trend",
    annotations={
        "title": "Lernenden-Trend nach Wohnort",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    },
)
@traced("zh_edu_wohnort_trend")
async def zh_edu_wohnort_trend(params: WohnortTrendInput, ctx: Context | None = None) -> str:
    """Zeigt, wie sich die Schülerzahlen nach Wohnort (Bezirk/Gemeinde) entwickeln.

    Basiert auf dem Wohnort der Lernenden, nicht dem Schulort. Umfasst alle
    Stufen vom Kindergarten über die Primarschule bis zur Tertiärstufe.
    Aufschlüsselung nach Gebietstyp (Kanton, Bezirk, Gemeinde) und Schulstufe.

    Args:
        params (WohnortTrendInput):
            - gebiet (str | None): Gebietsbezeichnung filtern
            - stufe (str | None): Schulstufe filtern
            - letzte_n_jahre (int): Anzahl Jahre (Standard: 5)
            - response_format: 'markdown' oder 'json'

    Returns:
        str: Trend-Tabelle der Lernenden nach Wohnort und Stufe.
    """
    try:
        rows, stale = await _load_csv(EP_WOHNORT, ctx)

        filtered = rows
        if params.gebiet:
            filtered = _filter_rows(filtered, gebiet_bezeichnung=params.gebiet)
        if params.stufe:
            filtered = _filter_rows(filtered, stufe=params.stufe)

        if not filtered:
            return _not_found(
                params.response_format,
                "Keine Daten für die angegebenen Filter gefunden.",
                stale=stale,
            )

        latest = _latest_year(filtered)
        if latest is None:
            return _not_found(params.response_format, "Keine Jahresdaten verfügbar.", stale=stale)

        cutoff = latest - params.letzte_n_jahre + 1
        filtered = [r for r in filtered if r.get("jahr", "").isdigit() and int(r["jahr"]) >= cutoff]

        if not filtered:
            return _not_found(
                params.response_format,
                f"Keine Daten im Zeitraum {cutoff}–{latest} gefunden.",
                stale=stale,
            )

        if params.response_format == ResponseFormat.JSON:
            return _envelope(filtered, stale=stale)

        lines = [f"# Lernende nach Wohnort ({cutoff}–{latest})\n"]
        if params.gebiet:
            lines.append(f"**Filter Gebiet:** *{params.gebiet}*")
        if params.stufe:
            lines.append(f"**Filter Stufe:** *{params.stufe}*")

        by_year: dict[int, int] = {}
        suppressed = 0
        for r in filtered:
            yr = int(r["jahr"])
            n = _row_count(r)
            if n is None:
                suppressed += 1
                continue
            by_year[yr] = by_year.get(yr, 0) + n

        lines.append("\n| Jahr | Lernende |")
        lines.append("|------|--------:|")
        for yr in sorted(by_year):
            lines.append(f"| {yr} | {by_year[yr]:,} |")

        years_list = sorted(by_year.keys())
        if len(years_list) >= 2:
            diff = by_year[years_list[-1]] - by_year[years_list[0]]
            sign = "+" if diff >= 0 else ""
            lines.append(
                f"\n**Veränderung {years_list[0]}→{years_list[-1]}:** {sign}{diff} Lernende"
            )

        note = _suppression_note(suppressed, len(filtered))
        if note:
            lines.append(note)
        return _warning(stale) + "\n".join(lines) + _source_footer()

    except Exception as e:
        # Execution-Error sauber als isError:true tool-result signalisieren
        # (OBS-001). Die Meldung ist bereits sanitisiert (OBS-002).
        raise ToolError(_handle_error(e)) from e


# ══════════════════════════════════════════════════════════════════════════════
#  TOOL 8 — Mittelschulen
# ══════════════════════════════════════════════════════════════════════════════


@mcp.tool(
    name="zh_edu_mittelschulen",
    annotations={
        "title": "Mittelschulstatistiken",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    },
)
@traced("zh_edu_mittelschulen")
async def zh_edu_mittelschulen(params: MittelschulenInput, ctx: Context | None = None) -> str:
    """Zeigt Schülerzahlen der Mittelschulen im Kanton Zürich: Gymnasium (Gymi), FMS, HMS.

    Umfasst Lernendenzahlen nach Mittelschultyp, Bildungsart, Geschlecht
    und Staatsangehörigkeit.

    Args:
        params (MittelschulenInput):
            - mittelschultyp (str | None): Schultyp filtern (z. B. 'Gymnasium')
            - jahr (int | None): Bestimmtes Jahr (leer = aktuellstes)
            - response_format: 'markdown' oder 'json'

    Returns:
        str: Mittelschulstatistiken nach Typ und Bildungsart.
    """
    try:
        rows, stale = await _load_csv(EP_MITTELSCHULEN, ctx)

        jahr = params.jahr or _latest_year(rows)
        if jahr is None:
            return _not_found(params.response_format, "Keine Jahresdaten verfügbar.", stale=stale)

        filtered = [r for r in rows if r.get("jahr") == str(jahr)]
        if params.mittelschultyp:
            filtered = _filter_rows(filtered, mittelschultyp=params.mittelschultyp)

        if not filtered:
            return _not_found(
                params.response_format,
                f"Keine Mittelschuldaten für Jahr {jahr} gefunden.",
                stale=stale,
                jahr=jahr,
            )

        if params.response_format == ResponseFormat.JSON:
            return _envelope(filtered, stale=stale, jahr=jahr)

        lines = [f"# Mittelschulen Kanton Zürich — {jahr}\n"]
        if params.mittelschultyp:
            lines.append(f"**Filter:** *{params.mittelschultyp}*\n")

        by_typ: dict[str, int] = {}
        suppressed = 0
        for r in filtered:
            typ = r.get("mittelschultyp", "Unbekannt")
            n = _row_count(r)
            if n is None:
                suppressed += 1
                continue
            by_typ[typ] = by_typ.get(typ, 0) + n

        lines.append("| Mittelschultyp | Lernende |")
        lines.append("|----------------|--------:|")
        total = 0
        for typ in sorted(by_typ):
            lines.append(f"| {typ} | {by_typ[typ]:,} |")
            total += by_typ[typ]
        lines.append(f"| **Total** | **{total:,}** |")

        return _warning(stale) + "\n".join(lines) + _source_footer()

    except Exception as e:
        # Execution-Error sauber als isError:true tool-result signalisieren
        # (OBS-001). Die Meldung ist bereits sanitisiert (OBS-002).
        raise ToolError(_handle_error(e)) from e
