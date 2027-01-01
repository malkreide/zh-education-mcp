> 🇨🇭 **Teil des [Swiss Public Data MCP Portfolios](https://github.com/malkreide)**

# 📊 zh-education-mcp

![Version](https://img.shields.io/badge/version-0.3.0-blue)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![MCP](https://img.shields.io/badge/MCP-Model%20Context%20Protocol-purple)](https://modelcontextprotocol.io/)
[![No Auth Required](https://img.shields.io/badge/auth-none%20required-brightgreen)](https://github.com/malkreide/zh-education-mcp)
![CI](https://github.com/malkreide/zh-education-mcp/actions/workflows/ci.yml/badge.svg)

> MCP-Server für Bildungsstatistiken des Kantons und der Stadt Zürich (BISTA)

[🇬🇧 English Version](README.md)

---

## Überblick

`zh-education-mcp` verbindet KI-Assistenten mit der **Bildungsstatistik Kanton Zürich (BISTA)** — den offiziellen Bildungsdaten des Kantons Zürich. Der Server bietet strukturierten Zugang zu Lernendenzahlen, Schulkreis-Trends, Sekundarschulprofilen, Nationalitätenstrukturen und Maturitätsquoten.

| Quelle | Daten | API |
|--------|-------|-----|
| **BISTA Kanton Zürich** | Lernenden-Statistiken (Volksschule, Mittelschulen, Maturität) | REST/CSV |

Alle Daten stammen von der **BISTA Public API** (`bista.zh.ch/basicapi/ogd/`) — kein API-Schlüssel erforderlich. Neue Daten erscheinen jährlich im Juli; Stichtag ist der 15. September des Vorjahres.

**Anker-Abfrage:** *«Wie hat sich die Anzahl Lernender im Schulkreis Letzi in den letzten 5 Jahren entwickelt?»*

---

## Demo

<p align="center">
  <img src="assets/demo.png" alt="zh-education-mcp Demo: Claude fragt BISTA-Daten ab" width="720">
</p>

---

## Funktionen

- 📊 **8 Tools** für Bildungsdaten über alle Schulstufen
- 🔍 **Schulkreis-Trends** — Lernendenzahlen für alle Schulkreise (Letzi, Glattal, Schwamendingen, Oerlikon, Uto, Waidberg, Zürichberg) ab 2000
- 🏫 **Sekundarschulprofile** — Aufschlüsselung nach Anforderungstyp (Sek A/B/C, Mittelschule, Sonderklassen)
- 🌐 **Nationalitätenstruktur** — Häufigste Staatsangehörigkeiten der Lernenden pro Schulgemeinde
- 🎓 **Maturitätsquoten** — Gymnasiale Maturitätsquote nach Gemeinde, Bezirk und Kanton
- 📈 **Kantonsweite Übersicht** — Alle Lernenden nach Stufe, Schultyp, Geschlecht und Staatsangehörigkeit
- 🏠 **Wohnort-Trends** — Lernendenzahlen nach Wohnort (Bezirk / Gemeinde)
- 🏛️ **Mittelschulen** — Gymnasium, FMS, HMS Statistiken
- 🔓 **Kein API-Schlüssel** — alle Daten unter CC BY 4.0
- ☁️ **Dual Transport** — stdio (Claude Desktop) + Streamable HTTP (Cloud)

---

## Voraussetzungen

- Python 3.11+
- [uv](https://github.com/astral-sh/uv) (empfohlen) oder pip

---

## Installation

```bash
# Repository klonen
git clone https://github.com/malkreide/zh-education-mcp.git
cd zh-education-mcp

# Installieren
pip install -e .
# oder mit uv:
uv pip install -e .
```

Oder mit `uvx` (ohne permanente Installation):

```bash
uvx zh-education-mcp
```

---

## Schnellstart

```bash
# stdio (für Claude Desktop)
python -m zh_education_mcp.server

# Streamable HTTP (Port 8000)
python -m zh_education_mcp.server --http --port 8000
```

Sofort ausprobieren in Claude Desktop:

> *«Wie hat sich die Lernendenzahl im Schulkreis Letzi entwickelt?»*
> *«Zeige die Maturitätsquote der Stadt Zürich»*
> *«Welche Nationalitäten sind in Adliswil am häufigsten?»*

→ [Weitere Anwendungsbeispiele nach Zielgruppe](EXAMPLES.md) →

---

## Konfiguration

### Claude Desktop

`~/Library/Application Support/Claude/claude_desktop_config.json` (macOS) oder `%APPDATA%\Claude\claude_desktop_config.json` (Windows) bearbeiten:

```json
{
  "mcpServers": {
    "zh-education": {
      "command": "python",
      "args": ["-m", "zh_education_mcp.server"]
    }
  }
}
```

Oder mit `uvx`:

```json
{
  "mcpServers": {
    "zh-education": {
      "command": "uvx",
      "args": ["zh-education-mcp"]
    }
  }
}
```

### Cloud-Deployment (Streamable HTTP für Browser-Zugang)

Für die Nutzung via **claude.ai im Browser** (z. B. auf verwalteten Arbeitsplätzen ohne lokale Software):

**Render.com (empfohlen):**
1. Repository auf GitHub pushen/forken
2. Auf [render.com](https://render.com): New Web Service → Runtime **Docker** (nutzt das mitgelieferte `Dockerfile`)
3. Env-Vars setzen: `MCP_TRANSPORT=streamable-http`, `MCP_HOST=0.0.0.0`, `MCP_PORT=8000`, `MCP_CORS_ORIGINS=https://claude.ai`
4. In claude.ai unter Einstellungen → MCP Servers hinzufügen: `https://your-app.onrender.com/mcp`

> 💡 *«stdio für den Entwickler-Laptop, Streamable HTTP für den Browser.»*

Health-Probe: `GET /health`. Vollständiger Deployment-Guide (Container, Load Balancing,
CORS, Resource-Limits): [`docs/deployment.md`](docs/deployment.md).

---

## Verfügbare Tools

| Tool | Beschreibung |
|------|-------------|
| `zh_edu_list_schulgemeinden` | Alle Schulgemeinden / Schulkreise im Kanton Zürich auflisten |
| `zh_edu_schulkreis_trend` | Lernenden-Trend nach Schulkreis (ab 2000) |
| `zh_edu_overview` | Kantonsweite Lernenden-Übersicht nach Schulstufe |
| `zh_edu_sek1_profil` | Sekundarstufe-I-Profil (Sek A/B/C Aufschlüsselung) |
| `zh_edu_staatsangehoerigkeiten` | Staatsangehörigkeitsstruktur pro Schulgemeinde |
| `zh_edu_maturitaetsquote` | Gymnasiale Maturitätsquote nach Gemeinde / Bezirk |
| `zh_edu_wohnort_trend` | Lernenden-Trend nach Wohnort (Bezirk / Gemeinde) |
| `zh_edu_mittelschulen` | Mittelschulstatistiken (Gymnasium, FMS, HMS) |

### Beispiel-Abfragen

| Abfrage | Tool |
|---------|------|
| *«Alle Schulkreise in Zürich auflisten»* | `zh_edu_list_schulgemeinden` |
| *«Lernenden-Trend Letzi über 5 Jahre»* | `zh_edu_schulkreis_trend` |
| *«Wie viele Sek A vs Sek B in Winterthur?»* | `zh_edu_sek1_profil` |
| *«Top-Nationalitäten in Zürich-Letzi»* | `zh_edu_staatsangehoerigkeiten` |
| *«Maturitätsquote der Stadt Zürich»* | `zh_edu_maturitaetsquote` |

---

## Architektur

```
┌─────────────────┐     ┌──────────────────────────────┐     ┌──────────────────────────┐
│   Claude / AI   │────▶│  zh-education-mcp            │────▶│  BISTA Kanton Zürich     │
│   (MCP Host)    │◀────│  (MCP Server)                │◀────│  REST/CSV (Public API)   │
└─────────────────┘     │                              │     └──────────────────────────┘
                        │  8 Tools                     │
                        │  Stdio | Streamable HTTP     │
                        │  BISTA-Cache                 │
                        │  Keine Auth erforderlich     │
                        └──────────────────────────────┘
```

---

## Projektstruktur

```
zh-education-mcp/
├── src/zh_education_mcp/
│   ├── __init__.py              # Package
│   ├── config.py               # ENV-Settings (MCP_*)
│   ├── constants.py            # API-Basis, Endpunkte, Timeouts
│   ├── logging_setup.py        # strukturiertes stderr-Logging
│   ├── identity.py             # Server-Identität für `_meta` / `server/discover`
│   ├── provenance.py           # Response-Envelope, Lizenz-Attribution
│   ├── http_client.py          # Egress-Guard, Connection-Pool, Lifespan
│   ├── bista_cache.py          # Fristen und optionale SQLite-Ablage
│   ├── data.py                 # CSV-Abruf, Filter, Fehlerbehandlung
│   ├── models.py               # Pydantic-Input-Modelle
│   ├── tools.py                # FastMCP-Instanz, 8 Tools, 2 Resources
│   └── server.py               # schlanke Kompositionsschicht + Einstieg
├── tests/
│   └── test_server.py           # Unit-Tests (gemocktes HTTP mit respx)
├── docs/                        # Deployment, Security, Egress, Roadmap, …
├── Dockerfile                   # Multi-Stage, non-root, Healthcheck
├── docker-compose.yml           # Resource-Limits, read-only rootfs
├── .github/workflows/ci.yml     # GitHub Actions (Python 3.11/3.12/3.13)
├── .github/dependabot.yml       # monatliche Dependency-Updates
├── pyproject.toml
├── CHANGELOG.md
├── CONTRIBUTING.md              # + CONTRIBUTING.de.md
├── SECURITY.md                  # + SECURITY.de.md
├── LICENSE
├── README.md                    # English Version
└── README.de.md                 # Diese Datei (Deutsch)
```

---

## BISTA-Cache

Alle acht Tools teilen sich sechs Datensätze. Der Server lädt nur angefragte Datensätze.
Gleichzeitige Zugriffe auf denselben Endpunkt warten innerhalb eines Prozesses auf den
laufenden Abruf. Die fünf Minuten für MCP-Verzeichnislisten bleiben unverändert.

- **Fristen.** Eine Bestätigung gilt 30 Tage. Beim ersten Zugriff im Juli (Schweizer
  Zeit) wird auch ein jüngerer Juni-Bestand geprüft. Bestätigungen im Juli gelten
  24 Stunden, auch über den Monatswechsel hinweg.
- **Abruf.** Der nächste fällige GET verwendet bevorzugt `If-None-Match` mit dem
  gespeicherten ETag, sonst `If-Modified-Since` mit Last-Modified. Ohne Validator
  bleibt es beim normalen GET. Ein 304 erneuert die Bestätigung. Ein 200 ersetzt
  die Daten nach der CSV-Prüfung. Die Unterstützung dieser Header durch BISTA ist offen.
- **Ausfall.** Bei Timeout, DNS- oder Netzfehler, HTTP 429 oder 5xx genügt mit
  nutzbarer Kopie ein Versuch. Bis unter 90 Tage seit der letzten Bestätigung
  erscheint eine Warnung im Markdown oder `cache.stale=true` mit
  `cache.last_validated_at` (UTC) und `cache.reason` im JSON. Das Prüfdatum
  ist kein statistischer Stichtag. Ohne brauchbare Kopie gilt das bisherige
  Retry-Budget, danach folgt ein Fehler. Nach einem erfolglosen Abruf pausiert
  der Endpunkt mindestens sechs Stunden. Ein längeres Retry-After hat Vorrang.
  Formatfehler, widersprüchliche Zählwerte und Egress-Sperren bleiben Fehler.

Standard ist der Arbeitsspeicher. Für häufige Neustarts empfiehlt sich ein privates,
beschreibbares Verzeichnis ausserhalb des Repositorys, zum Beispiel
`MCP_BISTA_CACHE_DIR=/var/cache/zh-education-mcp`. Im Container ein dauerhaftes
Volume mit Schreibrecht für UID 10001 verwenden. Die lokale Datei
`bista-v1.sqlite3` enthält öffentliche CSV-Texte, URL, Prüf- und Wartezeiten und
HTTP-Validatoren. Filter und Tool-Eingaben werden nicht gespeichert.
Bei Speicherfehlern arbeitet der Server im RAM weiter. Prozessübergreifend gibt
es keine Abrufsperre. Zum Leeren den Dienst stoppen und die Cache-Datei entfernen.
Ohne vorherigen erfolgreichen Abruf kann der Cache keinen Ausfall überbrücken.

## Bekannte Einschränkungen

- **Jährliche Aktualisierung:** BISTA-Daten werden einmal jährlich im Juli aktualisiert; Stichtag ist der 15. September des Vorjahres. Korrekturen ausserhalb des Juli können bis zu 30 Tage verzögert sichtbar werden.
- **CSV-basierte API:** Die BISTA-API liefert CSV-Daten; grosse Datensätze können einen Moment zum Parsen brauchen.
- **Schulgemeinde-Namen:** Namen müssen exakt übereinstimmen (`zh_edu_list_schulgemeinden` zeigt gültige Namen).

---

## Sicherheit & Grenzen

| Thema | Details |
|-------|---------|
| **Keine Personendaten** | BISTA-Statistiken sind aggregiert — es werden keine individuellen Schülerdaten offengelegt. Alle Zahlen sind auf Ebene Schulgemeinde anonymisiert. |
| **Nur lesend** | Alle Tools sind schreibgeschützt (`readOnlyHint: true`). Die Quelldaten bei BISTA bleiben unverändert. Optional schreibt der Server einen lokalen Cache. |
| **Keine Authentifizierung** | Die BISTA-API ist vollständig öffentlich. Es werden keine API-Schlüssel, Tokens oder Zugangsdaten gespeichert oder übertragen. |
| **Rate Limits** | Die Cache-Fristen sind lokale Vorgaben. Eine verbindliche Zugriffslimite von BISTA ist derzeit nicht bestätigt. |
| **Datenlizenz** | Alle Daten stehen unter [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) des Kantons Zürich. Quellenangabe: *Bildungsstatistik Kanton Zürich (BISTA)*. |
| **Nutzungsbedingungen** | Die Nutzung unterliegt den [BISTA-Nutzungsbedingungen](https://pub.bista.zh.ch). Der MCP-Server ist ein unabhängiges Open-Source-Projekt ohne Verbindung zum Kanton Zürich. |
| **KI-Ausgabe-Hinweis** | Statistiken werden 1:1 von der BISTA-API durchgereicht. KI-generierte Interpretationen oder Zusammenfassungen sollten am [offiziellen BISTA-Portal](https://pub.bista.zh.ch) verifiziert werden. |

---

## Testen

```bash
# Unit-Tests (keine API-Aufrufe)
PYTHONPATH=src pytest tests/ -m "not live"

# Integrationstests (echte API-Aufrufe)
pytest tests/ -m "live"
```

Die Live-Suite läuft ausserdem **zeitgesteuert**: jeden Montag 05:23 UTC, dazu
von Hand ([`live-tests.yml`](.github/workflows/live-tests.yml)). Ein roter Lauf
öffnet ein Issue mit Label `upstream`, ein grüner schliesst es. `-m "not live"`
ist kein Ort, an dem Tests laufen, und diese drei sind die einzigen hier, die
einer falschen Grundannahme über BISTA widersprechen können — siehe
[CONTRIBUTING](CONTRIBUTING.de.md#die-live-suite-wann-sie-läuft-und-wer-ein-rotes-ergebnis-sieht).

---

## MCP-Protokoll-Version

Dieser Server bedient **zwei Protokoll-Aeren** ueber denselben Endpunkt. Die
erste Anfrage einer Verbindung entscheidet, welche gilt; ein spaeterer Anspruch
aus der jeweils anderen Aera wird abgewiesen.

| Aera | Revision | Wer sie erreicht |
|---|---|---|
| `initialize`-Handshake | `2024-11-05` … **`2025-11-25`** | Was heutige Clients sprechen. Der Server antwortet mit der angefragten Revision — oder mit der Obergrenze `2025-11-25`, wenn die Anfrage etwas Neueres verlangt. |
| Pro-Request-Envelope | **`2026-07-28`** | Eine Anfrage mit dem `2026-07-28`-`_meta`-Envelope oeffnet eine moderne Verbindung. |

Beide Revisionen sind in
[`tests/test_protocol_version.py`](tests/test_protocol_version.py) gepinnt und
werden gegen das installierte SDK geprueft; ein Dependabot-Bump von `mcp` kann
also keine der beiden still verschieben. Die Handshake-Obergrenze wird an einem echten `initialize` durch den
zusammengebauten ASGI-Stack gemessen, nicht aus einem Konstantennamen
abgelesen.

Zu beachten: `LATEST_PROTOCOL_VERSION` im SDK ist ein Alias auf die **moderne**
Aera, nicht auf die Handshake-Aera — wer nur dagegen pinnt, laesst genau die
Aera frei wandern, die heutige Clients tatsaechlich aushandeln.

### Was der Server auf der modernen Aera von sich aus leistet

Die Revision zu *sprechen* erledigt das SDK. Was ein Server beitragen muss,
steht hier — und wird in
[`tests/test_modern_protocol.py`](tests/test_modern_protocol.py) an echten
Anfragen durch den zusammengebauten ASGI-Stack gemessen, nicht an Konstanten:

| Was `2026-07-28` verlangt | Wie dieser Server es erfuellt |
|---|---|
| `serverInfo`-Stempel auf **jeder** Antwort (Spec #3002) | Name, Titel, Version, Beschreibung und Website — aus den Paket-Metadaten, siehe [`identity.py`](src/zh_education_mcp/identity.py) |
| `server/discover` («Servers **MUST** implement») | Antwortet mit `supportedVersions`, `capabilities` und `instructions` |
| `instructions` fuer das Modell | Stichtag, unterdrueckte Fallzahlen, Lizenzpflicht, Lese-Beschraenkung — bewusst das, was in keiner Tool-Beschreibung steht |
| `resultType` auf jedem Ergebnis | Vom SDK gesetzt, hier gegen den Draht geprueft |
| Umschlag- und Header-Pruefung (`Mcp-Method`, `Mcp-Name`, `Mcp-Protocol-Version`) | Ein widersprechender Header wird mit `-32020` abgewiesen, ein fehlender Umschlag mit `-32602` |
| Frischehinweise (SEP-2549) | Alle cachebaren **Verzeichnis**-Methoden tragen `ttlMs` 300 000 / `cacheScope` `public`; `resources/read` bewusst nicht |

Die Identitaet wird **nicht** in `src/` gepflegt: Version, Beschreibung und
Website kommen aus den Distributions-Metadaten und damit aus `pyproject.toml` —
derselben Quelle, die [`check_version_sync.py`](scripts/check_version_sync.py)
als einzige zulaesst. Vor dieser Fassung stempelte der Server
`version: ""` auf jede Antwort der modernen Aera.

**Update-Politik.** Faellt das Gate, die Konstante nicht blind nachziehen: erst
das Spec-Changelog zwischen den beiden Revisionen lesen, pruefen, ob sich der
Server weiterhin richtig verhaelt, dann Konstante, diesen Abschnitt, `README.md`
und [`CHANGELOG.md`](CHANGELOG.md) gemeinsam bewegen.

**Projektphase:** Phase 1 — *read-only* (alle Tools `readOnlyHint: true`). Siehe
[docs/roadmap.md](docs/roadmap.md).

---

## Release

Publiziert wird über ein GitHub-Release (`release: published` →
[`publish.yml`](.github/workflows/publish.yml)): Build → Gate → PyPI → MCP-Registry.

Das Gate ([`check_release_artifacts.py`](scripts/check_release_artifacts.py)) läuft
**vor** dem Upload und prüft das gebaute Wheel, nicht die Quelldateien:

- genau ein `mcp-name:`-Marker (ein HTML-Kommentar, siehe unten in `README.md`)
  in der Wheel-METADATA — damit belegt die MCP-Registry die PyPI-Ownership —
  passend zum `name` in `server.json`
- `server.json` `description` höchstens 100 Zeichen; die Registry antwortet sonst
  mit `422`, und zwar erst *nachdem* der PyPI-Upload bereits durch ist
- `server.json`-Version gleich `pyproject.toml`-Version, und der Git-Tag gleich
  der tatsächlich gebauten Version

Es steht vor dem Upload, weil dahinter nichts mehr korrigierbar ist: Eine
PyPI-Version ist unveränderlich, der Fix kostet einen Versionssprung.

**Wer diese README bearbeitet:** Der Marker ganz unten in `README.md` wird als
Teil der Paket-Beschreibung ausgeliefert (`readme = "README.md"` in
`pyproject.toml`); wer ihn entfernt, bringt das Gate zu Fall. `README.de.md`
trägt keinen Marker und wird nicht publiziert. Der Versions-Badge oben wird auf
jedem Pull Request von [`check_version_sync.py`](scripts/check_version_sync.py)
gegen `pyproject.toml` und `server.json` geprüft.

---

## Changelog

Siehe [CHANGELOG.md](CHANGELOG.md)

---

## Mitmachen

Siehe [CONTRIBUTING.de.md](CONTRIBUTING.de.md) · [🇬🇧 Contributing](CONTRIBUTING.md)

---

## Sicherheit

Siehe [SECURITY.de.md](SECURITY.de.md) · [🇬🇧 Security](SECURITY.md)

---

## Lizenz

MIT-Lizenz — siehe [LICENSE](LICENSE)

---

## Autor

Hayal Oezkan · [malkreide](https://github.com/malkreide)

---

## Credits & Verwandte Projekte

- **BISTA:** [pub.bista.zh.ch](https://pub.bista.zh.ch) — Bildungsstatistik Kanton Zürich (CC BY 4.0)
- **Protokoll:** [Model Context Protocol](https://modelcontextprotocol.io/) — Anthropic / Linux Foundation
- **Verwandt:** [zurich-opendata-mcp](https://github.com/malkreide/zurich-opendata-mcp) — Zürcher Open Data (Parking, Wetter, Parlament)
- **Verwandt:** [swiss-cultural-heritage-mcp](https://github.com/malkreide/swiss-cultural-heritage-mcp) — Schweizer Kulturerbe-Daten
- **Verwandt:** [fedlex-mcp](https://github.com/malkreide/fedlex-mcp) — Schweizer Bundesrecht
- **Portfolio:** [Swiss Public Data MCP Portfolio](https://github.com/malkreide)
