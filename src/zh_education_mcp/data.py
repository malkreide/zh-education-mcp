"""Daten-Zugriff: Cache, CSV-Fetch, Filter-/Jahr-Helfer und Fehler-Sanitisierung."""

from __future__ import annotations

import asyncio
import csv
import io
import time

import httpx

from . import bista_cache as disk
from .bista_cache import Slot, Snapshot
from .config import settings
from .constants import (
    BISTA_API,
    EP_MATURITAET,
    EP_MITTELSCHULEN,
    EP_NAT_REGIONAL,
    EP_SEK1,
    EP_UEBERSICHT,
    EP_WOHNORT,
    MAX_CACHE_AGE,
    OUTAGE_BACKOFF,
)
from .http_client import UpstreamUnresolvable, _http_get, parse_retry_after
from .logging_setup import log

# ─────────────────────────── Cache ─────────────────────────────────────────────
_cache: dict[str, Slot] = {}
_now = time.time


def _handle_error(e: Exception) -> str:
    """Einheitliche, handlungsorientierte Fehlermeldungen (auf Deutsch).

    Der **originale** Fehler wird strukturiert ins stderr-Log geschrieben
    (OBS-002); an den LLM/Client geht ausschliesslich eine sanitisierte
    Meldung ohne Internals (keine Stacktraces, keine ``str(e)``-Leaks).
    """
    log.error("tool_error", error_type=type(e).__name__, error=str(e))

    if isinstance(e, RefreshPaused):
        return "Fehler: BISTA war nicht erreichbar. Bitte nach der Abrufpause erneut versuchen."
    if isinstance(e, csv.Error):
        return "Fehler: Die CSV-Antwort von BISTA ist fehlerhaft."
    if isinstance(e, httpx.HTTPStatusError):
        code = e.response.status_code
        if code == 404:
            return "Fehler: Ressource nicht gefunden. Bitte Parameter prüfen."
        if code == 429:
            return "Fehler: Rate-Limit erreicht. Bitte nach der Abrufpause erneut versuchen."
        if code in (502, 503):
            return "Fehler: Dienst vorübergehend nicht verfügbar. Bitte erneut versuchen."
        return f"Fehler: API-Anfrage fehlgeschlagen (HTTP {code})."
    # ``TimeoutError`` (builtin) kommt aus dem Gesamtbudget der Retry-Schleife,
    # ``httpx.TimeoutException`` aus einer einzelnen Operation. Für den Aufrufer
    # ist beides dasselbe: Es hat zu lange gedauert. Ohne den builtin-Fall fiele
    # ein aufgebrauchtes Budget in den Zweig «unerwarteter interner Fehler».
    if isinstance(e, httpx.TimeoutException | TimeoutError):
        return "Fehler: Zeitüberschreitung. Der Dienst antwortet nicht. Bitte erneut versuchen."
    # Reihenfolge ist hier die Aussage: ``UpstreamUnresolvable`` **ist** ein
    # ``PermissionError`` (gemeinsame Basis, damit bestehende Handler weiter
    # greifen). Stünde der Egress-Zweig zuerst, verschluckte er den
    # Auflöser-Ausfall wieder und schickte Nutzende in die Egress-Konfiguration,
    # wo bei einem DNS-Aussetzer nichts zu finden ist.
    if isinstance(e, UpstreamUnresolvable):
        return (
            "Fehler: Die Adresse der Datenquelle liess sich gerade nicht auflösen (DNS). "
            "Das ist meist vorübergehend — bitte erneut versuchen."
        )
    if isinstance(e, PermissionError):
        return "Fehler: Ausgehende Anfrage durch Egress-Policy blockiert."
    # Vor dem Sammelzweig, weil «bitte später erneut» hier falsch wäre: Die
    # Quelle hat geantwortet, und dieselbe Abfrage liefert morgen dieselbe
    # widersprüchliche Zelle. Ein deterministischer Fehler bekommt keinen
    # Wiederholungsrat.
    # Dasselbe für die Form: `_confirm_shape` hat den Formatwechsel erkannt und
    # benannt. Im Sammelzweig kam davon «unerwarteter interner Fehler, bitte
    # später erneut» an — so am 21.9.2026, als `zh_edu_wohnort_trend` wegen
    # eines BOM ausfiel. Die Spaltennamen bleiben im Log (OBS-002).
    if isinstance(e, UpstreamSchemaError):
        return (
            "Fehler: BISTA hat das Format dieses Datensatzes geändert — eine Spalte, "
            "die der Server liest, fehlt. Ein erneuter Versuch ändert daran nichts; "
            "der Server muss an das neue Format angepasst werden."
        )
    if isinstance(e, UpstreamDataError):
        return (
            "Fehler: BISTA liefert einen Zählwert, der als gültig markiert ist "
            "(`obs_status`), aber keine Zahl enthält. Das ist ein Datenfehler der "
            "Quelle; der Server gibt dafür keine Zahl aus, statt eine zu raten."
        )
    return "Fehler: Unerwarteter interner Fehler. Bitte später erneut versuchen."


class UpstreamSchemaError(RuntimeError):
    """Die Antwort kam an, sieht aber anders aus, als der Code sie liest.

    Von einem Netz- oder Egress-Fehler getrennt, weil die Behebung eine andere
    ist: Dort ist BISTA nicht erreichbar, hier hat BISTA geantwortet und seine
    Kopfzeile geändert.
    """


class UpstreamDataError(RuntimeError):
    """Eine einzelne Zelle widerspricht sich selbst.

    Nicht die Form der Antwort ist falsch (das wäre `UpstreamSchemaError`),
    sondern ein Wert: `obs_status` sagt «gültig», `anzahl` enthält keine Zahl.
    """


# Was der Code je Endpunkt tatsächlich anfasst — nach `_normalise_keys`, also
# durchgehend kleingeschrieben.
#
# Bewusst NICHT die vollständige Kopfzeile: `FID-006` verlangt ausdrücklich
# keine Schema-Validierung. Ein Wächter, der bei einer harmlosen neuen Spalte
# rot wird, ist nach dem zweiten Fehlalarm abgeschaltet — und dann bewacht er
# gar nichts mehr. Geprüft wird die Hülle bis zur gelesenen Ebene und die
# Felder, die danach ausgelesen werden.
#
# Die Listen sind aus dem Quelltext erhoben (Feldliterale je Werkzeug plus die
# Filter, die `_filter_rows` als Schlüsselwort bekommt) und gegen die
# aufgezeichneten Fixtures geprüft; `test_every_declared_field_exists_in_its_fixture`
# hält das fest.
_READ_FIELDS: dict[str, frozenset[str]] = {
    EP_SEK1: frozenset({"jahr", "schulgemeinde", "anforderungstyp", "anzahl"}),
    EP_UEBERSICHT: frozenset({"jahr", "stufe", "anzahl"}),
    EP_NAT_REGIONAL: frozenset(
        {
            "jahr",
            # Seit September 2026 `schultraeger` statt `schulgemeinde`; siehe
            # `tools._schultraeger_of`.
            "schultraeger",
            "schultraeger_code",
            "schultraeger_typ",
            "staatsangehoerigkeit",
            "staatsangehoerigkeit_iso2_code",
            "anzahl",
        }
    ),
    EP_MATURITAET: frozenset(
        {
            "bezirk",
            "gemeinde",
            "total_abschluss_gymnasial",
            "total_19_jahre_alt",
            "maturitaetsquote_gymnasial",
        }
    ),
    EP_WOHNORT: frozenset({"jahr", "gebiet_bezeichnung", "stufe", "anzahl"}),
    EP_MITTELSCHULEN: frozenset({"jahr", "mittelschultyp", "anzahl"}),
}


def _confirm_shape(endpoint: str, rows: list[dict]) -> None:
    """Bestätigt die gelesenen Feldnamen auf dem ersten Eintrag (FID-006).

    `_normalise_keys` nimmt die **Schreibweise** aus dem Spiel; diese Prüfung
    nimmt die **Identität** dazu. Beides braucht es: Am 3. August 2026 wechselte
    BISTA die Schreibweise, und der Server fand nichts mehr. Wechselt die Quelle
    stattdessen einen Feldnamen — `anzahl` zu `wert`, `schulgemeinde` zu
    `gemeinde` —, hilft keine Normalisierung, und der Ausfall sähe genauso aus:
    ein leeres Ergebnis mit der Meldung «nicht gefunden».

    Eine leere Datei ist **kein** Befund. Sie kann eine Aussage der Quelle sein,
    und `FID-003` behandelt sie an der richtigen Stelle; hier ginge es um die
    Form, und über die sagt eine Datei ohne Zeilen nichts.
    """
    expected = _READ_FIELDS.get(endpoint)
    if expected is None or not rows:
        return
    present = set(rows[0])
    missing = sorted(expected - present)
    if missing:
        raise UpstreamSchemaError(
            f"BISTA `{endpoint}`: Der Datensatz führt {missing} nicht mehr. "
            f"Vorhandene Spalten: {sorted(present)}. Das ist keine Leermenge — "
            "die Quelle hat ihre Kopfzeile geändert, und die betroffenen "
            "Werkzeuge würden sonst «nicht gefunden» melden."
        )


def _normalise_keys(row: dict) -> dict:
    """Senkt die Spaltennamen einer CSV-Zeile auf Kleinschreibung.

    BISTA schreibt die Kopfzeile nicht einheitlich, und die Schreibweise hat
    sich bereits geändert: Am 3. August 2026 lieferten vier der sechs genutzten
    Datensätze `schulgemeinde`, zwei `Schulgemeinde` — und zwei mischten sogar
    innerhalb einer Kopfzeile (`gebiet_Bezeichnung`,
    `staatsangehoerigkeit_ISO2_Code`).

    Der Code hatte die Grossschreibung fest verdrahtet und fand danach nichts
    mehr: `r["Schulgemeinde"]` gegen eine Zeile mit `schulgemeinde` ergibt
    keinen Treffer, sondern ein leeres Ergebnis mit der Meldung «nicht
    gefunden» — ein Ausfall, der wie eine Antwort aussieht.

    Hier zu normalisieren ist der einzige Ort, an dem es einmal geschehen muss,
    und macht den Rest des Codes gegen den nächsten Wechsel unempfindlich. Die
    Alternative — auf die neue Schreibweise umstellen — hätte beim nächsten
    Rückwechsel dasselbe Loch gerissen.
    """
    return {(k or "").lower(): v for k, v in row.items()}


def _strip_bom(text: str) -> str:
    """Entfernt ein führendes UTF-8-BOM aus dem CSV-Text.

    Seit spätestens 21. September 2026 stellt BISTA allen sechs genutzten
    Datensätzen ein BOM (``EF BB BF``) voran, meldet aber weiter
    ``charset=utf-8`` statt ``utf-8-sig``. httpx dekodiert darum korrekt nach
    dem Header und lässt ``\ufeff`` stehen — es landet im **ersten**
    Spaltennamen: ``stand`` wird zu ``\ufeffstand``.

    Das sieht harmlos aus, solange die erste Spalte keine gelesene ist. Bei
    ``data_lernende_nach_wohngemeinde`` ist sie es: Dort steht ``jahr`` vorn,
    und `_confirm_shape` meldete «führt ['jahr'] nicht mehr», obwohl die Spalte
    unverändert da war. Am Text statt an den Bytes, damit die Zeichensatzwahl
    des Headers weiter gilt.
    """
    return text.removeprefix("\ufeff")


def _parse_csv(endpoint: str, text: str) -> list[dict]:
    text = _strip_bom(text)
    if text.lstrip().startswith("<"):
        raise csv.Error("HTML statt CSV")
    reader = csv.DictReader(io.StringIO(text), strict=True)
    rows = []
    for row in reader:
        if None in row or None in row.values():
            raise csv.Error("Unvollständige oder überzählige CSV-Felder")
        rows.append(_normalise_keys(row))
    _confirm_shape(endpoint, rows)
    # Auch JSON-Ausgaben dürfen keine widersprüchlichen Zählwerte dauerhaft speichern.
    for row in rows:
        if row.get("obs_status") and "anzahl" in row:
            _row_count(row)
    return rows


async def _restore(endpoint: str, url: str, slot: Slot) -> None:
    record = await disk.read(url)
    if record is None:
        return
    checked, etag, modified, text, retry_at = record
    try:
        # Die Pause gilt auch dann, wenn der Bestand inzwischen zu alt ist.
        slot.retry_at = float(retry_at)
        if text is not None:
            if not 0 <= _now() - checked < MAX_CACHE_AGE:
                return
            for value in (etag, modified):
                if value is not None and (not value.isascii() or not value.isprintable()):
                    raise ValueError("Ungültiger Validator")
            rows = await asyncio.to_thread(_parse_csv, endpoint, text)
            if not rows:
                raise ValueError("Leerer Cache")
            slot.snapshot = Snapshot(rows, checked, etag, modified)
    except (
        AttributeError,
        TypeError,
        ValueError,
        csv.Error,
        UpstreamSchemaError,
        UpstreamDataError,
    ):
        log.warning("disk_cache_invalid", endpoint=endpoint)
        slot.snapshot = None
        await disk.discard(url)


class RefreshPaused(RuntimeError):
    """Kein brauchbarer Bestand während der Wartezeit nach einem Ausfall."""


async def _refresh(
    endpoint: str, url: str, old: Snapshot | None
) -> tuple[Snapshot, str | None, bool]:
    """Genau ein GET bei nutzbarem Ersatz. Nur ein 200 bringt eine neue CSV."""
    headers = old.validators() if old else {}
    resp = await _http_get(url, headers=headers, retry=old is None)
    if resp.status_code == 304 and old and headers:
        text = None
        rows = old.rows
        etag = resp.headers.get("etag", old.etag)
        modified = resp.headers.get("last-modified", old.modified)
    else:
        resp.raise_for_status()
        if resp.status_code != 200:
            raise csv.Error("Keine vollständige CSV-Antwort")
        text = resp.text
        rows = await asyncio.to_thread(_parse_csv, endpoint, text)
        etag = resp.headers.get("etag")
        modified = resp.headers.get("last-modified")

    directives = {
        part.strip().lower().split("=")[0]
        for part in resp.headers.get("cache-control", "").split(",")
    }
    cacheable = bool(rows) and directives.isdisjoint(
        {"no-store", "no-cache", "private", "must-revalidate"}
    )
    return Snapshot(rows, _now(), etag, modified), text, cacheable


async def _load_csv(endpoint: str, ctx: object | None = None) -> tuple[list[dict], float | None]:
    """Daten und bei Ausfall Zeitpunkt der letzten Bestätigung, pro Abruf getrennt."""
    url = f"{BISTA_API}/{endpoint}"
    if endpoint not in _cache:
        _cache[endpoint] = Slot()
    slot = _cache[endpoint]
    persistent = settings.bista_cache_dir is not None and endpoint in _READ_FIELDS
    async with slot.lock:
        if persistent and slot.snapshot is None and not slot.retry_at:
            await _restore(endpoint, url, slot)
        old = slot.snapshot
        now = _now()
        if old and old.fresh(now):
            if ctx is not None:
                await ctx.info(f"Cache-Treffer für {endpoint} ({len(old.rows)} Zeilen).")
            return old.rows, None
        if now < slot.retry_at:
            if old and old.usable(now):
                return old.rows, old.checked
            raise RefreshPaused

        start = time.perf_counter()
        if ctx is not None:
            await ctx.info(f"Lade BISTA-Datensatz {endpoint} …")
            await ctx.report_progress(0.0, 1.0, "Abruf gestartet")
        usable = old if old and old.usable(now) else None
        try:
            new, text, cacheable = await _refresh(endpoint, url, usable)
        except (csv.Error, UpstreamSchemaError, UpstreamDataError):
            # Ein Formatbruch darf beim nächsten Timeout nicht als Ausfall verschwinden.
            slot.snapshot = None
            if persistent:
                await disk.discard(url)
            raise
        except (
            TimeoutError,
            UpstreamUnresolvable,
            httpx.TimeoutException,
            httpx.NetworkError,
            httpx.RemoteProtocolError,
            httpx.HTTPStatusError,
        ) as exc:
            if isinstance(exc, httpx.HTTPStatusError):
                code = exc.response.status_code
                if code != 429 and not 500 <= code < 600:
                    if code in (401, 403, 404, 410):
                        slot.snapshot = None
                        if persistent:
                            await disk.discard(url)
                    raise
            delay = parse_retry_after(getattr(exc, "response", None)) or 0
            slot.retry_at = _now() + max(OUTAGE_BACKOFF, delay)
            if persistent:
                await disk.pause(url, slot.retry_at)
            if usable is None or not usable.usable(_now()):
                raise
            log.warning(
                "cache_stale",
                endpoint=endpoint,
                checked=usable.checked,
                error_type=type(exc).__name__,
            )
            if ctx is not None:
                await ctx.report_progress(1.0, 1.0, "BISTA nicht erreichbar, ältere Daten")
            return usable.rows, usable.checked

        slot.retry_at = 0
        slot.snapshot = new if cacheable else None
        if persistent:
            if cacheable:
                await disk.write(url, new, text, old.checked if old else None)
            else:
                await disk.discard(url)
        rows = new.rows
        ms = round((time.perf_counter() - start) * 1000)
        log.info("fetch_ok", endpoint=endpoint, rows=len(rows), ms=ms, revalidated=text is None)
        if ctx is not None:
            await ctx.report_progress(1.0, 1.0, f"{len(rows)} Zeilen geladen")
        return rows, None


async def _fetch_csv(endpoint: str, ctx: object | None = None) -> list[dict]:
    """Rückwärtskompatibler Zugriff ohne Möglichkeit, ältere Daten zu kennzeichnen."""
    rows, stale = await _load_csv(endpoint, ctx)
    if stale is not None:
        raise RefreshPaused
    return rows


def _filter_rows(rows: list[dict], **filters: str | int | None) -> list[dict]:
    """Filtert Zeilen anhand beliebiger Feld=Wert-Paare (case-insensitive für Strings)."""
    result = rows
    for key, val in filters.items():
        if val is None:
            continue
        if isinstance(val, int):
            result = [r for r in result if r.get(key) == str(val)]
        else:
            val_lower = str(val).lower()
            result = [r for r in result if val_lower in r.get(key, "").lower()]
    return result


def _parse_count(value: object) -> int | None:
    """Zahl aus einem BISTA-Zählwert, oder ``None``, wenn keine da ist.

    BISTA unterdrückt kleine Fallzahlen (1 bis 5) aus Datenschutzgründen. Bis
    September 2026 stand dann der Bereich ``1 bis 5`` in der Zelle; zwei
    Datensätze führen seither eine leere Zelle mit ``obs_status`` ``Q`` (siehe
    `_row_count`). Dazu kommt ``NULL``. Am 3. August 2026 waren das 18.6 % der Sek-I-Zeilen und
    18.1 % der Staatsangehörigkeits-Zeilen — kein Randfall.

    ``int("1 bis 5")`` wirft, und der Aufrufer sah davon nur «unerwarteter
    interner Fehler». Sie als 0 zu zählen wäre schlimmer: Die Summe wäre
    plausibel, still zu tief und durch nichts als falsch erkennbar. Deshalb
    ``None`` — der Aufrufer entscheidet, und die Tools weisen die Zahl der
    unterdrückten Zeilen aus, statt sie verschwinden zu lassen (FID-003).
    """
    raw = str(value if value is not None else "").strip()
    return int(raw) if raw.isdigit() else None


def _row_count(row: dict) -> int | None:
    """Zählwert einer Zeile, mit ``obs_status``, wo die Quelle ihn liefert.

    Am 2. November 2026 führten `data_lernende_sekundarstufe_i_anforderungstyp`
    und `data_lernende_regelschule_regional_staatsangehoerigkeit` eine neue
    Spalte ``obs_status`` (SDMX-Kennzeichen): ``A`` für einen normalen Wert,
    ``Q`` für einen unterdrückten. Am 3.11. gegen die Aufnahme vom 23.9.
    nachgemessen, 342 Zeilen: jede Zahl unverändert mit ``A``, jedes frühere
    ``1 bis 5`` jetzt eine leere Zelle mit ``Q`` — ausnahmslos.

    Vorher war «keine Zahl» das einzige Merkmal einer Unterdrückung. Das
    reicht nicht mehr: Eine leere Zelle mit ``A`` ist keine Unterdrückung,
    sondern ein Widerspruch, und als «1 bis 5» ausgegeben wäre sie eine
    erfundene Auskunft. Deshalb:

    - ``Q`` → ``None`` (unterdrückt), auch wenn eine Zahl dastünde;
    - eine Zahl → die Zahl;
    - keine Zahl, kein ``obs_status`` → ``None`` wie bisher (die vier
      Datensätze ohne die Spalte schreiben weiter ``NULL`` oder nichts);
    - keine Zahl, aber ein anderer ``obs_status`` → `UpstreamDataError`.
    """
    status = str(row.get("obs_status") or "").strip()
    if status == "Q":
        return None
    n = _parse_count(row.get("anzahl"))
    if n is None and status:
        raise UpstreamDataError(
            f"anzahl={row.get('anzahl')!r} bei obs_status={status!r} (jahr={row.get('jahr')!r})"
        )
    return n


def _suppression_note(suppressed: int, total: int) -> str | None:
    """Hinweiszeile auf unterdrückte Werte, oder ``None``, wenn es keine gibt.

    Eine Summe, aus der ein Fünftel der Zeilen stillschweigend fehlt, ist keine
    Summe — sie ist eine Untergrenze, die sich als Summe ausgibt.
    """
    if suppressed <= 0:
        return None
    return (
        f"\n> **Hinweis:** {suppressed} von {total} Zeilen enthalten keinen Zahlenwert "
        f"(BISTA weist kleine Fallzahlen von 1 bis 5 nicht als Zahl aus). "
        f"Sie sind in den Summen **nicht** enthalten; die echten Werte liegen "
        f"entsprechend höher."
    )


def _latest_year(rows: list[dict], year_field: str = "jahr") -> int | None:
    """Ermittelt das aktuellste Jahr aus den Daten."""
    years = {int(r[year_field]) for r in rows if r.get(year_field, "").isdigit()}
    return max(years) if years else None
