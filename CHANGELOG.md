# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Geändert

- **BISTA-Cache.** Die Tools prüfen Datensätze bei Bedarf alle 30 Tage,
  im Publikationsmonat Juli täglich. Optionale SQLite-Ablage, bedingte
  GET-Anfragen und eine Abrufpause bei Ausfällen reduzieren die Last.
  Ältere Daten tragen eine Warnung mit dem letzten Prüfzeitpunkt.
  Die Live-Tests bleiben vom Cache isoliert (siehe #76 und #104).

- **Tool-Beschreibungen in Alltagssprache.** Sie nennen jetzt auch die Wörter,
  mit denen Leute fragen (Oberstufe, Matura, Gymi, Kindergarten), und grenzen
  ähnliche Tools ab: Schulort und Wohnort, nur Sek I und alle Stufen,
  Staatsangehörigkeit und Migrationshintergrund. Namen, Parameter und
  Antworten bleiben gleich.

### Behoben

- **Filterbeispiele, die nichts fanden.** Der Parametertext von
  `mittelschultyp` nannte 'FMS' und 'HMS', der von `stufe` beim Wohnort-Trend
  'Primarstufe'. Die Quelle schreibt «Fachmittelschule», «Handelsmittelschule»
  und «Primarschule»; wer dem Text folgte, bekam «Keine Daten». Die Texte
  nennen jetzt die Werte der Quelle und warnen, dass 'Sekundarstufe I' auch
  'Sekundarstufe II' trifft. Am Filter selbst ändert sich nichts.

- **README: Publikationsmonat und Stichtag getrennt.** Das englische README
  nannte den 15. September als Aktualisierungsdatum. BISTA publiziert neue
  Daten jaehrlich im Juli; Stichtag ist der 15. September des Vorjahres.
  Beide Sprachfassungen sagen das jetzt. Hinweis der Bildungsstatistik des
  Kantons Zuerich in #76.
- **Formatwechsel der Quelle wird als solcher gemeldet.** Fehlte einem
  Datensatz eine gelesene Spalte, erkannte `_confirm_shape` das zwar, beim
  Client kam aber «Unerwarteter interner Fehler. Bitte später erneut
  versuchen.» an. `_handle_error` hat dafür jetzt einen eigenen Zweig: Die
  Meldung nennt den Formatwechsel und gibt keinen Wiederholungsrat; die
  Spaltennamen bleiben im Log.
- **`obs_status` statt «1 bis 5».** Seit November 2026 kennzeichnen
  `data_lernende_sekundarstufe_i_anforderungstyp` und
  `data_lernende_regelschule_regional_staatsangehoerigkeit` unterdrueckte
  Kleinstwerte mit leerer Zelle und `obs_status` `Q` statt mit dem Text
  «1 bis 5»; normale Werte tragen `A`. Gegen die Aufnahme vom 23.9. ist das
  deckungsgleich (342 Zeilen), die Zahlen aendern sich nicht. Neu entscheidet
  `obs_status`, wo vorhanden: `Q` gilt als unterdrueckt, eine leere Zelle mit
  `A` wird als Datenfehler der Quelle gemeldet, statt als «1 bis 5» zu
  erscheinen. Hinweistext und Server-Instruktionen schreiben der Quelle den
  Wortlaut «1 bis 5» nicht mehr zu. Fixtures am 3.11.2026 neu aufgezeichnet.
- **UTF-8-BOM der BISTA-Antworten.** Seit spaetestens 21.9.2026 beginnen alle
  sechs Datensaetze mit `EF BB BF` bei unveraendertem `charset=utf-8`; das BOM
  landete im ersten Spaltennamen. `zh_edu_wohnort_trend` (erste Spalte `jahr`)
  war dadurch ausgefallen. `_fetch_csv` entfernt es jetzt vor dem Parsen.
- **`zh_edu_staatsangehoerigkeiten` nach Schultraeger.** BISTA fuehrt den
  Datensatz seit September 2026 nach `schultraeger` statt `schulgemeinde`; das
  Tool war ausgefallen. In Gemeinden mit getrennter Primar- und
  Sekundarschulgemeinde stehen nun zwei Traeger unter einem Namen. Das Tool
  zaehlt je Staatsangehoerigkeit ueber alle getroffenen Traeger zusammen und
  nennt jeden mit Typ und Code. Teilweise unterdrueckte Summen erscheinen als
  «n + k× 1 bis 5» statt als scheinbar exakte Zahl. JSON: `results` sind jetzt
  aggregierte Eintraege (`anzahl`, `unterdrueckte_zeilen`), dazu `schultraeger`.
- Fixtures am 23.9.2026 neu aufgezeichnet; `nat_regional.csv` traegt
  zusaetzlich Andelfingen als Zwei-Traeger-Fall.

### Entfernt

- **`RELEASE_NOTES_v0.3.0.md`.** Die Datei entstand bei der Release-Vorbereitung
  nach dem Vorbild von `RELEASE_NOTES_v0.2.0.md`, wurde aber nicht gebraucht:
  Der Release-Koerper von `v0.3.0` kam aus dem CHANGELOG-Abschnitt. Eine zweite
  Fassung derselben Auskunft, die niemand liest, veraltet still — und verweisen
  tat auf sie ohnehin nichts (weder README noch ein Workflow, und ins Wheel
  wandert sie nicht, weil `packages` nur `src/zh_education_mcp` umfasst).
  Kuenftige Release-Koerper kommen aus dem CHANGELOG.

## [0.3.0] - 2026-09-19

### Added — der Server ist jetzt nativ auf Spec `2026-07-28`

Die Revision zu *sprechen* hat das SDK schon erledigt: der moderne
Pro-Request-Umschlag wurde bedient, `server/discover` beantwortet, `resultType`
gesetzt. Was fehlte, war der Teil, den kein SDK beisteuern kann — was dieser
Server über sich selbst aussagt. Nachgemessen an echten Anfragen durch den
zusammengebauten ASGI-Stack, nicht aus Konstantennamen geschlossen.

**Jede moderne Antwort trug eine leere Version.** Seit `2026-07-28` stempelt der
Runner `_meta["io.modelcontextprotocol/serverInfo"]` auf *jedes* Ergebnis (Spec
#3002). Gemessen stand dort `{"name": "zh_education_mcp", "version": ""}` — kein
Titel, keine Beschreibung, keine Website. `Implementation.version` ist im Typ der
Revision ein Pflichtfeld; `""` erfüllt es formal und sagt nichts.

Das war keine Voreinstellung des SDK, die man hinnimmt, sondern unsere
Auslassung. Das SDK sagt es selbst: «An unversioned server reports an empty
`version`; the SDK never substitutes its own»
(`mcp/server/lowlevel/server.py`). Genau der Fall aus Teil 1 der `CLAUDE.md`,
andersherum — nicht «wirkt der gesetzte Wert?», sondern «was gilt, wenn man den
Eintrag weglässt?».

**`server/discover` antwortete ohne `instructions`.** Die Methode ist der
Einstieg der Revision («Servers **MUST** implement `server/discover`») und die
einzige Stelle, an der ein Client ohne Handshake erfährt, was dieser Server ist.
`instructions` stand auf `null`.

Was jetzt dort steht, ist bewusst das, was in **keiner** Tool-Beschreibung
vorkommt — die Spec verlangt genau das («should not duplicate information
already in tool descriptions»): der Stichtag 15. September, die Unterdrückung
kleiner Fallzahlen («1 bis 5»), die Attributionspflicht aus CC BY 4.0 und die
Lese-Beschränkung. Ohne den zweiten Punkt liest ein Modell eine Untergrenze als
Summe; das ist der einzige dieser vier, an dem eine Antwort inhaltlich falsch
wird. `tests/test_server_identity.py` misst die Nicht-Dopplung, statt sie zu
behaupten: jede der drei Tatsachen muss in den `instructions` stehen und in
keiner Tool-Beschreibung.

**Die Identität wird nicht in `src/` gepflegt.** Version, Beschreibung und
Website kommen aus den Distributions-Metadaten und damit aus `pyproject.toml` —
derselben Quelle, die `scripts/check_version_sync.py` als einzige zulässt. Ein
Literal wäre der Anfang genau der Drift, gegen die es dieses Skript gibt.

Die Homepage wird am **Label** gesucht, nicht an der Position: die Metadaten
führen drei URLs unter `Project-URL`, und deren Reihenfolge gehört dem
Build-Backend. «Nimm die erste» wäre heute richtig und beim nächsten
hatchling-Update still falsch — ein Test fährt den Fall mit `Homepage` an
letzter Stelle.

Fehlt die Installation (blanker Klon), bleiben Beschreibung und Website `None`
statt geraten. Beide sind in der Spec optional und fallen aus dem Stempel heraus;
eine weggelassene Auskunft ist richtig, eine erfundene nicht — dieselbe
Entscheidung wie beim Versions-Fallback `0.0.0+source`.

**`title` ist neu, `name` bleibt.** `zh_education_mcp` steht in jeder
Client-Konfiguration, die diesen Server einträgt — ein «schönerer» Name wäre ein
stiller Bruch. Dafür gibt es seit `2025-06-18` `title`, und den gibt es jetzt.

### Added — die moderne Ära wird zum ersten Mal gemessen

Bis hierher war sie im Repo nur behauptet: die READMEs beschreiben sie,
`tests/test_protocol_version.py` misst den `initialize`-Handshake — also die
*andere* Ära — und `tests/test_cache_hints.py` fragt über eine
In-Process-Sitzung, die sich ihre Revision selbst aussucht. Keine Zeile fuhr je
einen `2026-07-28`-Umschlag über HTTP durch diesen Server. Der Unterschied ist
nicht theoretisch: der Umschlag wird zur Hälfte aus HTTP-Headern geprüft, und
eine In-Process-Sitzung hat keine.

`tests/test_modern_protocol.py` (16 Fälle) tut es, in drei Schichten:

- **Die Leiter greift.** Ein Body ohne `_meta`-Umschlag wird mit `-32602`
  abgewiesen, ein `Mcp-Method`- oder `Mcp-Name`-Header, der dem Body
  widerspricht, mit `-32020`, eine unbekannte Revision mit `-32022` samt
  `supported`-Liste. Das ist der Beleg, dass die Anfrage überhaupt den modernen
  Weg genommen hat — ohne ihn wäre jede grüne Zusicherung darunter auch mit
  einem Server vereinbar, der den Umschlag schlicht ignoriert.
- **Die Pflichtfelder stehen auf dem Draht:** `resultType` und der vollständige
  `serverInfo`-Stempel.
- **Die Gegenprobe:** eine Handshake-Verbindung trägt *beides nicht* — die
  Vokabeln gehören der modernen Ära. Ohne diesen Fall prüfte die Schicht
  darüber nur, dass irgendwo Felder sind, nicht dass die Revision sie hinlegt.

Jede neue Zusicherung wurde einzeln neutralisiert; es fallen jeweils genau die
zugehörigen Tests und keine fremden.

### Behoben — `prompts/list` fehlte in der Cache-Hint-Liste

`prompts/list` ist nach `CACHEABLE_METHODS` cachebar, stand aber nicht in
`CACHE_HINTS` und antwortete deshalb mit `ttlMs: 0` / `cacheScope: private` —
«sofort veraltet, nie teilen», für ein Verzeichnis, das beim Import feststeht.
Dass dieser Server keine Prompts hat, ist kein Gegenargument: die leere Liste
steht so fest wie die gefüllten und wurde bei jeder Verbindung neu geholt.

Der eigentliche Fehler war die **Form** der Konfiguration, nicht der fehlende
Eintrag. Eine Handliste kann nur veralten, und einem Dict sieht niemand an, was
ihm fehlt. Neben `CACHE_HINTS` steht jetzt `CONTENT_METHODS` — die eine
cachebare Methode, die Inhalt statt eines Verzeichnisses liefert
(`resources/read`) — und ein Test rechnet die Differenz nach:
`CACHE_HINTS == CACHEABLE_METHODS - CONTENT_METHODS`. Nimmt das SDK eine weitere
cachebare Methode auf, fällt er, und jemand muss entscheiden; vorher wäre sie
still bei `ttlMs: 0` geblieben, sichtbar erst an der Last.

Ein zweiter Test hält fest, dass `CONTENT_METHODS` wirklich cachebare Namen
enthält — sonst zöge die Ausnahme eines Tages nichts mehr ab, ohne dass etwas
rot wird.

### Behoben

- **Browser-Clients scheiterten am Preflight.** Spec `2026-07-28` routet eine
  Streamable-HTTP-Anfrage über `Mcp-Method`, `Mcp-Name` und
  `Mcp-Protocol-Version`; die CORS-Freigabeliste nannte keinen davon, dafür mit
  `Mcp-Session-Id` den Session-Header, der für sich genommen keine Anfrage
  routet. Ein Browser darf einen nicht safelisteten Header nicht senden, wenn
  der Server ihn nicht nennt: die Anfrage starb vor dem ersten MCP-Byte,
  während stdio und Python, für die kein Preflight gilt, weiterliefen.

### Added

- **`build_http_app()`**, herausgezogen aus `_run_http`. Solange Aufbau und
  `uvicorn.run` in derselben Funktion standen, liess sich die CORS-Schicht nur
  lesen, nicht ausprobieren. `_run_http` ruft die neue Funktion auf; am
  Verhalten ändert sich nichts.

- **Frischehinweise auf den auflistenden Methoden** (SEP-2549, Spec
  `2026-07-28`): `tools/list`, `resources/list`, `resources/templates/list` und
  `server/discover` antworten mit `ttlMs` 300000 und `cacheScope` `public`.
  `resources/read` bleibt ohne Hinweis: das wäre eine Zusicherung über den
  Inhalt statt über das Verzeichnis.

- **Protokoll-Gate: beide Spec-Aeren gepinnt und geprueft**
  (`tests/test_protocol_version.py`). `mcp` 2.x bedient zwei Aeren ueber
  denselben Server — den `initialize`-Handshake, der bei `2025-11-25`
  deckelt, und den Pro-Request-Envelope, der `2026-07-28` erreicht.
  `LATEST_PROTOCOL_VERSION` ist ein Alias auf die **moderne** Aera; wer nur
  dagegen pinnt, laesst genau die Aera frei wandern, die heutige Clients
  aushandeln. Beide sind jetzt einzeln gepinnt, ein Dependabot-Bump von
  `mcp` kann keine davon still verschieben.

  Nachgemessen statt aus Konstantennamen geschlossen: ein echter `initialize`
  durch den zusammengebauten ASGI-Stack. Ein Client, der ueber den Handshake
  nach `2026-07-28` fragt, bekommt `2025-11-25` zurueck.

  Beide READMEs beschreiben die Aeren; ein Test haelt jede Sprache einzeln
  dagegen — im Portfolio sind EN und DE desselben Repos schon dreimal
  auseinandergelaufen, weil nur eine Fassung nachgezogen wurde.

- **`Mcp-Session-Id` ist weiterhin freigegeben — und das steht jetzt in einem
  Test statt in einem Satz.** Der Docstring von `tests/test_cors.py` nannte den
  Header die Spur einer Mechanik, die `2026-07-28` abgeschafft habe. Das stimmt
  nicht: `mcp` 2.x bedient beide Protokoll-Aeren, die Session gehoert zur
  Handshake-Aera, und der Server gibt den Header nicht ohne Grund auch in
  `expose_headers` frei.

  Nachgemessen statt aus Spec-Text geschlossen: `MCP_SESSION_ID_HEADER` steht
  unveraendert in `mcp/server/streamable_http.py`, und ein echter `initialize`
  durch den zusammengebauten ASGI-Stack bekommt eine Session-ID im
  Antwort-Header zurueck.

  `test_der_session_header_ist_weiterhin_freigegeben` haelt beides fest. Die
  Gegenprobe zeigt, dass es die Luecke wirklich gab: nimmt man den Header aus
  der Freigabeliste, faellt genau dieser eine Test, und die sieben bestehenden
  bleiben gruen.

### Geändert — die Live-Suite wird nicht mehr am Exit-Code eingeordnet

Der wöchentliche Live-Lauf entschied bisher in einem `case`-Block direkt im
Workflow, ob ein Issue auf- oder zugeht. Grundlage war der Exit-Code von pytest.
Dieses Repo war das erste remediierte; der Entwurf wurde danach an
`register-mcp`, `fedlex-mcp` und `swiss-transport-mcp` fertig, die seither
`scripts/classify_live_run.py` fahren. Diese Datei zieht nach — dasselbe Skript,
dieselben Tests, byte-gleich.

Zwei Lücken hatte der `case`-Block, beide am 10.8.2026 sichtbar geworden:

- Bei `finding` setzte er kein `reason`. Der Lauf meldete «Live-Suite: finding»
  und darunter eine leere Zeile: der Zustand ohne die Auskunft, wozu.
- Er ordnete nach dem Exit-Code ein, und pytest endet mit 0, wenn **jeder** Test
  übersprungen wurde. Ein solcher Lauf hätte hier `clear` gemeldet und ein
  offenes Issue geschlossen — mit einem Vergleich, den es nie gab. Genau dieser
  Fall trat am selben Tag bei `swiss-transport-mcp` ein: 7 von 7 übersprungen,
  Exit 0. Deshalb liest das Skript das JUnit-XML (`--junitxml=live-report.xml`)
  und nicht den Code; `tests - skipped == 0` ist `unknown`, nicht `clear`.

Der dritte Grund ist der allgemeine: Diese Einordnung ist der einzige Teil des
Workflows, der etwas behauptet — und in YAML kann sie niemand testen. Neben dem
Skript liegt jetzt `tests/test_classify_live_run.py` (13 Fälle).

### Behoben — ein Live-Test mass die Netzwerkstrecke statt des Retry-Verhaltens

`test_live_a_dns_hiccup_costs_an_attempt_not_the_call` faelscht die erste
DNS-Aufloesung und prueft danach, dass der Aufruf trotzdem echte Daten bringt.
Die Zusicherung dazu lautete `assert calls["n"] == 2`.

Diese Zahl gehoert uns nicht. Der Egress-Guard loest genau einmal je Request auf
(`_resolve_and_validate`); ob DANACH noch einmal aufgeloest wird, entscheidet die
Strecke. Waehlt httpx den Host selbst an, loest es ihn selbst auf — zwei
Aufloesungen fuer den geglueckten Versuch. Terminiert ein Proxy die Verbindung,
verbindet httpx zum Proxy und loest den Host nie auf — eine.

Am 10.8.2026 fiel der Test auf dem GitHub-Runner mit `assert 3 == 2` und blieb
hinter einem Proxy gruen. Gemessen hat er damit, ob ein Proxy im Weg steht, nicht
was sein Name behauptet.

Jetzt `>= 2`: nach dem Fehlschlag wurde ueberhaupt neu aufgeloest. Die eigentliche
Zusage — «kostet einen Versuch, nicht den Aufruf» — steht unbeschaedigt zwei
Zeilen weiter unten und war nie das Problem: `len(waited) == 1` pinnt genau einen
Backoff, also genau einen zusaetzlichen Versuch, und das gilt auf jeder Strecke.

Die uebrigen `calls["n"] == …` in derselben Datei bleiben exakt. Sie stehen unter
`@respx.mock`, wo nichts verbindet und die Zahl deshalb deterministisch ist.

### Added

- **Die gelesenen Feldnamen werden jetzt bestätigt, nicht nur normalisiert.**
  `_normalise_keys` nimmt seit dem 3. August 2026 die **Schreibweise** aus dem
  Spiel — das war die Lehre aus dem BISTA-Wechsel von `Schulgemeinde` auf
  `schulgemeinde`.

  Die **Identität** des Namens nimmt es nicht aus dem Spiel. Wechselt die
  Quelle einen Feldnamen — `anzahl` zu `wert`, `schulgemeinde` zu `gemeinde` —,
  hilft keine Normalisierung: Der Server fände wieder nichts und meldete
  «nicht gefunden». Derselbe Ausfall, andere Ursache.

  `_READ_FIELDS` erklärt jetzt je Endpunkt, welche Spalten der Code
  **tatsächlich anfasst** — aus dem Quelltext erhoben, nicht geraten —, und
  `_confirm_shape` bestätigt sie auf dem ersten Eintrag. Bei Abweichung fliegt
  `UpstreamSchemaError` mit den tatsächlich vorhandenen Spalten in der Meldung.

  **Ausdrücklich keine Schema-Validierung** (`FID-006` verlangt sie nicht): Eine
  neue Spalte upstream ist harmlos und lässt die Prüfung grün. Eine leere Datei
  ebenso — sie sagt nichts über die Form, und `FID-003` behandelt sie an der
  richtigen Stelle.

- **Live-Tests, die die Erklärung gegen die echte Quelle halten.**
  `tests/test_read_fields.py` prüft für alle sechs Endpunkte, dass die
  deklarierten Felder in der echten Antwort stehen — und dass die aufgezeichnete
  Fixture noch dieselbe Kopfzeile hat wie die Quelle. Ein Fixture allein kann
  diese Klasse nicht widerlegen: Es trägt die angenommene Kopfzeile und
  bestätigt sie dauerhaft.

  **Noch ohne grünen Lauf.** Am 2026-08-07 antwortete
  `https://www.bista.zh.ch/basicapi/ogd/…` auf allen sechs Endpunkten mit
  **HTTP 502** (HTML-Fehlerseite des BISTA-Webservers; die Startseite lieferte
  200, es lag also nicht am Netz und nicht am User-Agent). Nach
  [`FID-006`](https://github.com/malkreide/mcp-audit-skill/blob/main/checks/FID-006.md)
  §2.6 ist der Ausgang damit `todo`, **nicht** `pass`: Der Test existiert, aber
  er hat noch nichts belegt. Der nächste Live-Lauf entscheidet.

### Geaendert — die aufgezeichneten Fixtures stehen jetzt im `schema_fields.toml`

Als das Manifest geschrieben wurde, gab es hier keine aufgezeichneten
Kopfzeilen — nur handgeschriebene Zeilen in den Tests. Es stand deshalb
ausdruecklich drin: «Sobald eine echte CSV-Fixture dazukommt, gehoert sie
hierher.» `scripts/record_fixtures.py` hat sie geliefert; hier ist die Zeile.

Sechs `fixture = …`-Eintraege, je einer pro Datensatz. Damit haelt
`schema_field_probe` bei jedem Lauf auch die Aufzeichnung gegen die Quelle und
meldet `FIXTURE_PINS_OLD_HEADER`, sobald eine Fixture Namen pinnt, die BISTA
nicht mehr sendet.

Das ist genau der Satz, der am 3.8.2026 gefehlt hat. Die Unit-Tests waren gruen,
weil sie die Annahme des Codes gegen eine Aufzeichnung derselben Annahme hielten
— und niemand konnte das sehen, weil nichts die Aufzeichnung mit der Quelle
verglich.

Die Fixture ist dabei **nicht** der Massstab: Verglichen wird weiterhin der Code
gegen die Quelle. Die Fixture wird nur gelesen, um zu erklaeren, warum eine
gruene Suite nichts bedeutet haette.

Am Tag der Aufzeichnung meldet die Probe erwartungsgemaess nichts — eine heute
aufgezeichnete Kopfzeile kann nicht die von gestern pinnen. Geprueft wurde
trotzdem, ob die Deklaration wirkt und nicht nur dasteht: Mit einer versuchsweise
auf `Schulgemeinde` zurueckgedrehten Kopfzeile in `sek1.csv` meldet die Probe

    FIXTURE_PINS_OLD_HEADER: tests/fixtures/sek1.csv pins 1 field name(s)
    the source no longer sends (Schulgemeinde)

Eine Deklaration, die nichts tut, saehe von aussen aus wie eine aktuelle Fixture.

### Behoben — die Maturitätsquote war um den Faktor 100 zu hoch

`zh_edu_maturitaetsquote` rechnete `float(quote) * 100`. Die Quelle publiziert
`Maturitaetsquote_gymnasial` aber **bereits als Prozentzahl**: Gegenprobe an
einer echten Zeile 25/85 = 29.41, und die Spalte sagt 29.41; der Wertebereich
über alle 1658 Zeilen liegt bei 0.71 bis 54.19. Gegen die echte Quelle meldete
das Tool damit Quoten wie **«2290.0 %»** statt «22.9 %».

**Warum das niemand gesehen hat, ist der eigentliche Eintrag.** Die Fixture war
erfunden — sie trug `0.15` in dieser Spalte, eine Bruchzahl, die es in der
Quelle nicht gibt. Mit `* 100` ergaben sich daraus die vollkommen plausiblen
«15.0 %». Produktivcode und Fixture trugen denselben Irrtum, stammten aus
demselben Kopf und derselben Stunde, also konnte kein Test ihn widerlegen. Der
Fehler ist nicht beim Lesen des Codes aufgefallen, sondern beim **Aufzeichnen
der Fixtures** (siehe unten).

Festgehalten wird er jetzt zweimal: durch die Zusicherung in
`test_maturitaetsquote_zeigt_die_19_jaehrigen`, die auf der aufgezeichneten
Zeile «22.9 %» erwartet, und durch
`test_die_maturitaetsquote_wird_nicht_ein_zweites_mal_mal_hundert_genommen`,
die die **Einheit** der Quellspalte prüft statt einer Zahl — sie schlägt an,
wenn BISTA eines Tages auf Bruchzahlen umstellt. Gegenprobe geführt: Mit dem
wiederhergestellten `* 100` fallen beide.

### Hinzugefügt — die Fixtures sind aufgezeichnet, nicht mehr ausgedacht

Bis hierher standen die Unit-Test-Daten als CSV-Literale in den Testdateien,
überschrieben mit «Sample CSV-Daten (anonymisiert)» und gefüllt mit runden
Phantasiezahlen (500, 300, 10746). Ein handgeschriebener Mock kodiert die
Annahme seines Autors und kann sie deshalb prinzipiell nicht widerlegen.

Neu: **`scripts/record_fixtures.py`** zeichnet alle sechs Endpunkte von der
Live-Quelle auf und schreibt `tests/fixtures/*.csv` plus
`tests/fixtures/PROVENANCE.md` mit Endpunkt, **Aufzeichnungsdatum**,
Auswahlregel, Zeilenzahl und SHA-256 je Datei. Der Abruf liegt als Skript
daneben und nicht als Handgriff im Gedächtnis: So kostet das nächste Datum
einen Lauf statt einer Rekonstruktion.

Ohne Datum ist «aufgezeichnet» nach zwei Jahren von «ausgedacht» nicht mehr zu
unterscheiden — die Datei sieht gleich aus.

**Was der Wechsel sofort aufgedeckt hat:**

- Die Maturitätsquote war um Faktor 100 zu hoch (oben).
- Die `maturitaet`-Fixture behauptete ein Schema, das die Quelle nicht hat:
  `Kanton,Jahr` erfunden, `Stand_Gemeindegrenzen,Gemeinde_BFSCode` gefehlt.
- Die `mittelschulen`-Fixture kannte `stufe`, `finanzierung` und
  `staatsangehoerigkeit` nicht und kürzte die Typen zu «FMS»/«HMS» — die
  Quelle schreibt «Fachmittelschule» und «Handelsmittelschule» aus.
- Vier Zusicherungen hatten «2024» hartcodiert, während die Quelle auf 2025
  steht. Sie leiten den Jahrgang jetzt über `latest_year()` aus der Fixture ab:
  Ein Test, der «das aktuellste Jahr» im Namen führt und eine Jahreszahl
  hinschreibt, prüft ab dem nächsten Jahrgang etwas anderes, als er verspricht.

Die aufgezeichneten Kopfzeilen bleiben **uneinheitlich**, so wie die Quelle sie
liefert — vier Endpunkte klein, zwei gross, und zwei mischen innerhalb einer
Zeile (`gebiet_Bezeichnung`, `staatsangehoerigkeit_ISO2_Code`). Sie zu
vereinheitlichen würde genau die Eigenschaft wegputzen, an der der Server am
3.8.2026 gescheitert ist.

Der Rahmen dazu steht im Skill [`mcp-data-fidelity`](https://github.com/malkreide/mcp-data-fidelity-skill)
unter Regel 5 und im Katalog-Check `OPS-009`.

### Hinzugefuegt — die Live-Suite läuft geplant, statt nur markiert zu sein

`ci.yml` fährt `pytest tests/ -m "not live"`. Das ist richtig — ein fremder 503
darf keinen fremden Pull Request rot machen — und es liess die drei Live-Tests
seit ihrer Entstehung an keiner Stelle laufen. **`-m "not live"` ist kein Ort, an
dem Tests laufen; es ist die Abwesenheit eines solchen.**

Ausgerechnet diese drei sind die einzigen im Repo, die einer falschen
Grundannahme über BISTA widersprechen können: Jeder andere Test prüft gegen eine
Fixture, und die Fixture ist aus derselben Annahme geschrieben wie der Code. Zwei
Belege in fünf Tagen, beide von aussen gefunden statt von der Suite:

* **3.8.2026** — `r["Schulgemeinde"]` gegen `schulgemeinde`. Vier von sechs
  Datensätzen, acht Tools, alle Unit-Tests grün.
* **7.8.2026** — `r.get("Total_19_Jahre_alt")` gegen eine Zeile, deren Schlüssel
  der Fix vom 3.8. kleingeschrieben hatte. Die Spalte «19-Jährige» stand seitdem
  in jeder Antwort auf «—».

`.github/workflows/live-tests.yml`: wöchentlich montags 05:23 UTC auf einer
ungeraden Minute, dazu `workflow_dispatch`, damit die Suite nach einem Hinweis
sofort laufen kann statt bis Montag zu warten. Der PR-Lauf bleibt unverändert bei
`-m "not live"` — dies ist ein *zusätzlicher* Lauf, kein Umbau.

**Drei Antworten, nicht zwei.** `if: failure()` allein kann nicht zwischen «ein
Test ist rot» und «der Job kam gar nicht bis zu den Tests» unterscheiden; ein
gescheitertes `pip install` sähe aus wie ein gebrochener Vertrag mit der Quelle.
Ausgewertet wird deshalb der Exit-Code von pytest:

| Exit | Bedeutung | Wirkung aufs Issue |
|---|---|---|
| 0 | alle grün | offenes Issue wird geschlossen |
| 1 | Tests gefallen | Issue öffnen oder kommentieren |
| 5 | **null Tests eingesammelt** | nichts — und der Job wird rot |
| 2, 3, 4 | pytest kam nicht durch | nichts — und der Job wird rot |

Die 5 ist die wichtigste Zeile: Benennt jemand die Marke um oder verschiebt die
Tests, sammelt `-m live` null Tests ein und pytest meldet Erfolg. Ein Workflow,
der das grün bucht, hat sich selbst stillgelegt und sagt es niemandem — dieselbe
Klasse Ausfall wie ein leeres Suchergebnis, das wie eine Antwort aussieht.

Ein `unknown` schliesst nie ein Issue: zuzumachen hiesse zu behaupten, der
Vergleich sei gelaufen. Ein Issue mit stabilem Titel-Präfix und Label `upstream`
wird kommentiert statt verdoppelt, damit ein zweiter roter Montag den Thread
verlängert und nicht die Liste.

Kadenz und Zuständigkeit stehen in CONTRIBUTING (beide Sprachen) und im README —
samt dem Satz, ohne den der Job beim ersten transienten Rot deaktiviert wird: Ein
roter Live-Lauf heisst nicht zwingend «unser Fehler», sondern «der Vertrag mit
der Quelle hat sich geändert oder die Quelle ist aus».

Gemessen mit `live_schedule_probe` aus `mcp-continuous-auditor`: vorher
`LIVE_UNSCHEDULED`, jetzt `LIVE_SCHEDULED`, Exit 0.

### Behoben — «19-Jährige» stand seit dem Kopfzeilen-Fix in jeder Zeile auf «—»

`_normalise_keys` senkt seit dem 3.8.2026 jede BISTA-Kopfzeile auf
Kleinschreibung. `zh_edu_maturitaetsquote` las an einer Stelle weiter
`r.get("Total_19_Jahre_alt")` — gegen eine Zeile, deren Schlüssel längst
`total_19_jahre_alt` heissen.

`.get()` mit Default wirft nicht und loggt nicht. Die Spalte «19-Jährige» der
Maturitätsquoten-Tabelle trug seitdem in **jeder Zeile jeder Antwort** einen
Gedankenstrich, und die Quote daneben stimmte weiter — die Tabelle sah richtig
aus und war es an einer von fünf Spalten nicht.

Dass es niemandem auffiel, ist kein Zufall: Die beiden bestehenden Tests prüfen
`"Zürich" in result` und `"15.0%" in result`, also genau die zwei Spalten, die
funktionierten. Ein Test, der nur die grüne Hälfte einer Tabelle behauptet,
deckt die andere nicht ab.

Gefunden hat es `schema_field_probe` aus `mcp-continuous-auditor` gegen die
Live-Quelle — der Vergleich der Feldnamen, die dieser Code liest, mit denen, die
`www.bista.zh.ch` gerade liefert. Genau der Lauf, für den das mitgelieferte
`schema_fields.toml` da ist. Nach dem Fix: `SCHEMA_OK`, 6 von 6 Datensätzen,
Exit 0.

Zwei Regressionstests halten es fest — einer prüft die **ganze** Tabellenzeile
Spalte für Spalte statt einzelner Teilstrings, der andere fährt dieselbe Antwort
mit kleingeschriebener Kopfzeile, damit der Fix nicht an einer Schreibweise
hängt, die BISTA morgen wieder ändern kann.

### Hinzugefuegt

- **Release-Gate vor dem PyPI-Upload** (`scripts/check_release_artifacts.py`,
  eingehaengt in `publish.yml` zwischen `python -m build` und dem Upload).
  Geprueft wird das **gebaute Artefakt**, nicht die Quelldatei — und zwar
  genau das, was sonst erst nach einem erfolgreichen Upload auffiele:

  - der `mcp-name`-Marker in der Wheel-METADATA. Er muss in der Datei stehen,
    die `pyproject.toml` als `readme` deklariert; einer nur in `README.de.md`
    wandert nicht ins Wheel, und ohne ihn kann die MCP-Registry die
    PyPI-Ownership nicht belegen.
  - `server.json` description ≤ 100 Zeichen. Die Registry antwortet sonst mit
    `422` — nach dem PyPI-Upload.
  - Tag == gebaute Version. Ein Re-Run eines alten Tag-Laufs checkt den alten
    Commit aus und reproduziert denselben Fehler, waehrend der Fix im
    Default-Branch unsichtbar bleibt.

  Der Zeitpunkt ist der Punkt: Eine PyPI-Version ist unveraenderlich. Was
  hinterher auffaellt, kostet einen Versionssprung, kein Nachbessern.

### Geaendert

- **`ruff` hat eine Obergrenze bekommen** (`>=0.16,<0.17` statt `>=0.4.0`).
  Ohne sie installiert ein frischer Klon die jeweils neuste Version und
  formatiert anders als das gepinnte `ruff==0.16.1` in `ci.yml`. Genau so kam
  am 3. August ein roter Format-Check an Code zustande, den niemand angefasst
  hatte: lokal mit Standard-Zeilenbreite 88 umgebrochen, waehrend das Projekt
  100 setzt. Beim Anheben gehoeren Grenze und CI-Pin gemeinsam bewegt.

### Hinzugefuegt — Gates und Werkzeuge, die bisher kein Changelog-Eintrag nannte

Beim Schneiden dieses Releases nachgetragen: vier Aenderungen aus dem Fenster
seit `0.2.7` standen im Repo, aber in keinem Eintrag. Ein Release-Protokoll,
das die Haelfte der Gates verschweigt, laesst kuenftig niemanden nachvollziehen,
ab wann eine Pruefung galt.

- **`scripts/check_ruff_pin.py`** — prueft, dass das *aufgerufene* `ruff` der
  gepinnte ist. Der Eintrag weiter unten beschreibt noch den Zwischenstand
  (`>=0.16,<0.17` plus ein eigener Pin in `ci.yml`); beides gilt nicht mehr.
  Der Pin steht jetzt exakt und nur in `pyproject.toml` (`dev`-Extra), die CI
  installiert ihn darueber mit. Noetig wurde die Pruefung, weil ein aelteres
  `ruff` frueher im `PATH` den Pin schlaegt, ohne dass der Install etwas meldet
   — der Lauf ist dann gruen oder rot aus einem Grund, der nicht im Diff steht.

- **`.claude/hooks/session-start.sh`** — meldet beim Sessionstart, wie viele
  Commits der ausgecheckte Stand hinter dem Default-Branch liegt, und schweigt
  bei 0. Er blockiert die Session nie (`trap 'exit 0' EXIT` statt `set -e`),
  hat kurze Timeouts je Netzaufruf und ermittelt den Default-Branch, statt
  `main` zu raten. Gegenprobe in `tests/test_session_start_hook.py` (16 Tests
  gegen echte Wegwerf-Repos ueber `file://`, ohne Netz).

- **`.github/workflows/tls-probe.yml` + `scripts/tls_import_probe.py`** — eine
  Sonde auf `workflow_dispatch`, die einen Verdacht auf ein TLS- oder
  Import-Problem gegen die Quelle pruefbar macht. Kein Gate: sie taucht auf
  keinem PR auf und soll das auch nicht.

- **`.github/pull_request_template.md`** — mit der Zeile, die vor dem Merge
  einen beantworteten Codex-Review verlangt.

## [0.2.7] - 2026-08-03

### Behoben

- **Der DNS-Retry war nur gegen Mocks belegt.** Die Unit-Tests faelschen
  Aufloeser *und* Antwort; sie zeigen, dass die Schleife tut, was sie soll,
  aber nicht, dass der Aufruf am Ende echte Daten bringt. Genau diese Luecke
  hat den Fehler ueberhaupt erst durchgelassen — gemeldet hat ihn am
  3. August 2026 ein Live-Lauf, nicht die Suite.

  Ein Live-Test faelscht jetzt nur noch den **ersten** Aufloesungsversuch und
  laesst alles danach echt: echtes DNS beim zweiten Versuch, echte Verbindung,
  echte BISTA-Antwort, echte Backoff-Wartezeit. Ein zweiter Live-Test prueft
  die Egress-Blocklist (SEC-005) gegen die echte Antwort des echten Hosts
  statt gegen eine erfundene.

  Zwei Nebenbefunde, beide behoben: Die DNS-Stub-Fixture in
  `tests/test_retry_policy.py` setzt fuer Live-Tests aus (ein «Live»-Test
  gegen einen gestubbten Aufloeser prueft das Gegenteil seines Namens), und
  der gepoolte HTTP-Client wird vor und nach jedem Live-Test frisch gesetzt:
  Seine offenen Verbindungen gehoeren dem Event-Loop, in dem sie entstanden,
  und pytest-asyncio gibt jedem Test einen eigenen. Der zweite Live-Test
  scheiterte deshalb mit «Event loop is closed» — an einem Fehler des
  Testaufbaus, der wie ein Ausfall der Quelle aussieht. Unit-Tests merken
  davon nichts, weil respx die Transport-Schicht ersetzt; latent war es,
  bis ein zweiter Live-Test dazukam.

- **Ein DNS-Zucken beendete den Tool-Aufruf sofort — und wurde als
  Egress-Verstoss gemeldet.** `_resolve_and_validate` warf fuer zwei
  grundverschiedene Lagen denselben `PermissionError`: fuer den
  Policy-Verstoss (Host loest auf eine interne IP auf, SEC-005) **und** fuer
  das Scheitern von `socket.getaddrinfo` («Temporary failure in name
  resolution»). Die Retry-Schleife ueberspringt `PermissionError` bewusst —
  richtig fuer die Politik, falsch fuer den Ausfall. Bei einem Live-Lauf am
  3. August 2026 scheiterten drei Tool-Aufrufe hintereinander genau so; der
  vierte ging durch.

  Die Lagen tragen jetzt eigene Typen, `EgressBlocked` und
  `UpstreamUnresolvable`, beide weiterhin auf `PermissionError` als
  gemeinsamer Basis — bestehende `except`-Klauseln und Tests behalten damit
  ihre Bedeutung, statt still ins Leere zu laufen.

  `UpstreamUnresolvable` wird wiederholt, unter **demselben** Budget,
  derselben Versuchszahl und derselben Backoff-Kurve wie jeder andere
  Ausfall; `EgressBlocked` wird weiterhin nie wiederholt. Damit das Budget
  fuer diesen Pfad auch haelt, laeuft die Aufloesung im Thread-Pool statt im
  Event-Loop: `getaddrinfo` ist synchron, und was den Loop blockiert, kann
  die Wanduhr-Deadline nicht schneiden — aus vier Versuchen waeren sonst vier
  Blockaden ueber das Budget hinaus geworden.

  `_handle_error` trennt die Meldungen: Ein Aufloeser-Ausfall verweist nicht
  mehr auf die Egress-Konfiguration, wo dabei nichts zu finden ist, sondern
  sagt, dass es voruebergehend ist und ein erneuter Versuch die richtige
  Handlung. Die sanitisierte Form bleibt (OBS-002, keine `str(e)`-Leaks).

- **Vier von sechs Datensaetzen waren gegen die echte API kaputt: BISTA hat die
  Schreibweise der Kopfzeile gewechselt.** Der Code las `r["Schulgemeinde"]`,
  die Quelle liefert `schulgemeinde`. Der Zugriff ergab keinen Treffer,
  sondern ein leeres Ergebnis mit der Meldung «Schulgemeinde nicht gefunden» —
  ein Ausfall, der wie eine Antwort aussieht.

  Stand 3. August 2026 liefern vier der sechs genutzten Datensaetze klein,
  zwei gross, und zwei mischen **innerhalb** einer Kopfzeile
  (`gebiet_Bezeichnung`, `staatsangehoerigkeit_ISO2_Code`). Die Schluesselnamen
  werden deshalb beim Parsen normalisiert, statt eine Schreibweise zu waehlen,
  die schon zweimal gewechselt hat.

  Die Unit-Tests haben davon nichts gesehen: Ihre Fixtures pinnen die alte
  Kopfzeile, also blieben sie gruen. Gemeldet hat es allein der Live-Test — den
  CI per `-m "not live"` ausschliesst.

- **Ein Fuenftel der Zeilen liess die Tools abstuerzen.** BISTA unterdrueckt
  kleine Fallzahlen aus Datenschutzgruenden und schreibt statt einer Zahl
  `1 bis 5`; dazu kommen `NULL` und leere Zellen. Betroffen waren 18.6 % der
  Sek-I- und 18.1 % der Staatsangehoerigkeits-Zeilen. `int("1 bis 5")` wirft,
  und der Aufrufer sah davon nur «unerwarteter interner Fehler».

  Solche Werte als 0 zu zaehlen waere die schlechtere Antwort gewesen: Die
  Summe bliebe plausibel, waere still zu tief und durch nichts als falsch
  erkennbar. Sie werden jetzt aus den Summen ausgenommen, in der Tabelle als
  `1 bis 5` gezeigt, und **jede betroffene Ausgabe traegt einen Hinweis**, wie
  viele Zeilen fehlen und dass die echten Werte hoeher liegen (FID-003).

- **`_latest_year` suchte in `Jahr` statt `jahr`** und lieferte darum «Keine
  Jahresdaten verfuegbar» — derselbe Drift, eine Ebene tiefer.

- **`Staatsangehoerigkeit_ISO2_Code` wurde nie gefunden**, weil die Spalte
  gemischt geschrieben ist. Die ISO2-Spalte blieb dauerhaft auf «—».

- **Die `_no_sleep`-Fixture griff weiter, als sie durfte.** Sie patchte
  `http_client.asyncio.sleep` — das sieht lokal aus, trifft aber das *Modul*
  `asyncio` und damit jeden Import im Prozess. Jeder Test, der
  `asyncio.sleep(0)` benutzt, um dem Event-Loop das Wort zu geben, haette
  danach still nichts mehr geprueft: Er laeuft weiter und misst nichts.

  In diesem Repo gibt es derzeit keinen solchen Test, der Schaden war also
  latent. In `srgssr-mcp` ist derselbe Griff in derselben Kampagne
  zugeschnappt und hat eine Parallelitaets-Pruefung entschaerft.

  Der Backoff laeuft jetzt ueber den Modul-Alias `http_client._sleep`, und ein
  Test haelt fest, dass `asyncio.sleep` intakt bleibt.

### Hinzugefuegt

- **Retry-Politik gegenueber BISTA** (ARCH-014). Bisher gab es keine: Ein
  einzelner Netzwerkfehler, ein Timeout oder ein 503 beendete den Tool-Aufruf,
  obwohl der naechste Versuch Sekunden spaeter geklappt haette. Genau so fielen
  am 1. August in `swiss-efv-mcp` vier Live-Tests wegen eines voruebergehenden
  Ausfalls der Quelle.

  Wiederholt werden Netzwerkfehler, Timeouts, 5xx und 429 — vier Versuche. Ein
  4xx ausser 429 ist eine Aussage ueber die Anfrage und keine ueber den Moment
  und scheitert weiterhin sofort. `PermissionError` aus dem Egress-Guard ist
  eine Policy-Entscheidung und wird nie wiederholt: Vier Mal dieselbe verbotene
  Anfrage zu stellen macht sie nicht erlaubter.

- **`Retry-After` wird gelesen und schlaegt die eigene Backoff-Kurve.** Bei 429
  und 503 sagt die Quelle im Header, wann sie wieder mag — als Sekundenzahl
  oder als HTTP-Datum; beide Formen kommen vor, beide werden gelesen
  (RFC 9110 §10.2.3). Ein unbrauchbarer Header fuehrt zurueck auf die Kurve
  statt zum Absturz — auf dem Fehlerpfad ist das der Unterschied zwischen einer
  Verzoegerung und einem zweiten Fehler.

- **Backoff ist gestreut (Jitter).** Eine reine `2**attempt`-Kurve ist
  deterministisch: Faellt BISTA aus, waehrend mehrere Clients es abfragen,
  laufen deren Retries im Gleichtakt, und die Last kommt als Welle zurueck —
  genau wenn die Quelle sich erholt. Exponentielle Wartezeiten landen in
  `[0.5x, 1.5x]`; auf einem `Retry-After` ist die Streuung einseitig
  (`[1.0x, 1.25x]`), weil frueher wiederzukommen die Missachtung derselben
  Angabe waere, die man gerade liest. Deckel von 20 s auf jede Einzelwartezeit,
  angewandt **nach** dem Jittern — die andere Reihenfolge macht den Deckel zu
  gar keiner Schranke.

- **Gesamtbudget von 25 s ueber den ganzen Aufruf.** Eine Versuchszahl ist
  keine Grenze: Vier Versuche a 30 s Timeout plus Backoff sind ueber zwei
  Minuten, und die Zahl `4` sagt das nirgends. Entscheidender ist, dass die
  massgebliche Grenze gar nicht uns gehoert — der Aufrufer hat sein eigenes
  Timeout, und jenseits davon hoert niemand mehr zu. Der Anker ist gemessen:
  Das Python-MCP-SDK setzt `MCP_DEFAULT_TIMEOUT = 30.0`.

  Das Budget haengt an einer `asyncio.timeout`-Deadline, nicht am
  httpx-Timeout: httpx begrenzt pro Operation, und sein Read-Timeout beginnt
  mit jedem Chunk von vorn — eine langsam troepfelnde Antwort wuerde das Budget
  sonst ueberdauern, ohne dass ein einzelner Read ablaeuft.

### Behoben

- **Ein aufgebrauchtes Gesamtbudget las sich als «unerwarteter interner
  Fehler».** Es wirft den builtin `TimeoutError`, `_handle_error` kannte aber
  nur `httpx.TimeoutException`. Fuer den Aufrufer ist beides dasselbe: Es hat
  zu lange gedauert.

## [0.2.6] - 2026-08-02

### Behoben

- **`structlog` hatte keine Obergrenze, und der Index fuehrt bereits einen Major
  oberhalb der Untergrenze.** Deklariert war `structlog>=24.1.0`; auf PyPI liegt
  `26.1.0`. Das Artefakt aendert sich nicht — die Antwort des Resolvers auf
  die naechste frische Installation schon, und genau so wurde
  `swiss-energy-mcp` 0.3.3 uninstallierbar, als `mcp` 2.0.0 das Modul entfernt
  hat, das es importierte.

  Neu `structlog>=24.1.0,<27`. Die Grenze ist gemessen, nicht geraten: dieses Paket installiert
  und importiert heute gegen `structlog 26.1.0`, die Obergrenze laesst also zu,
  was nachweislich funktioniert, und stoppt nur den naechsten, unbekannten
  Major.

- **`starlette` hatte keine Obergrenze, und der Index fuehrt bereits einen Major
  oberhalb der Untergrenze.** Deklariert war `starlette>=0.37.0`; auf PyPI liegt
  `1.3.1`. Das Artefakt aendert sich nicht — die Antwort des Resolvers auf
  die naechste frische Installation schon, und genau so wurde
  `swiss-energy-mcp` 0.3.3 uninstallierbar, als `mcp` 2.0.0 das Modul entfernt
  hat, das es importierte.

  Neu `starlette>=0.37.0,<2`. Die Grenze ist gemessen, nicht geraten: dieses Paket installiert
  und importiert heute gegen `starlette 1.3.1`, die Obergrenze laesst also zu,
  was nachweislich funktioniert, und stoppt nur den naechsten, unbekannten
  Major.

Ein Abhaengigkeitsbereich erreicht die Nutzenden nur ueber ein neues
Release, daher der Versions-Bump. Am Code aendert sich nichts.

## [0.2.5] - 2026-08-02

### Behoben

- **Der Server startete gar nicht mehr.** `zh-education-mcp` ohne Argumente
  brach sofort ab:

  ```
  ValueError: "Settings" object has no field "host"
  ```

  `main()` setzte `mcp.settings.host` und `mcp.settings.port` — ein Rest der
  1.x-API, den die Migration auf das mcp-SDK 2.x uebersehen hat. Unter 2.x
  kennt `MCPServer.settings` nur noch `debug`, `log_level`,
  `warn_on_duplicate_*`, `dependencies`, `lifespan` und `auth`; pydantic wirft
  beim Zuweisen eines unbekannten Feldes.

  Weil die beiden Zeilen **vor** der Transport-Weiche standen, war auch stdio
  betroffen, nicht nur die HTTP-Transporte — also der Standardfall, mit dem
  Claude Desktop den Server startet.

  Die Zeilen sind ersatzlos entfernt: `_run_http` bekommt `host` und `port` als
  Argumente und reicht sie an die App und an `uvicorn.run` weiter. Ueber die
  Settings brauchte sie ohnehin niemand.

- **Kein Test hat je `main()` aufgerufen.** Es gab Import-Tests, aber
  importieren ist nicht starten, und genau dieser Unterschied war der Fehler.
  `tests/test_entrypoint.py` prueft jetzt, dass `main()` den stdio-Transport
  erreicht, dass `--host`/`--port` bis zum HTTP-Start durchkommen, und dass das
  SDK weiterhin kein `host`-Feld in den Settings hat — sollte es zurueckkehren,
  schlaegt der Test fehl und jemand entscheidet bewusst, statt dass die alte
  Zeile still wieder einzieht.

  Gegengeprueft: mit den entfernten Zeilen zurueck im Code schlagen zwei der
  drei Tests fehl.

  Aufgefallen ist der Ausfall beim ersten portfolioweiten Lauf einer Sonde, die
  das installierte Konsolen-Skript **startet** statt es nur zu importieren.

## [0.2.4] - 2026-07-31

### Hinzugefuegt

- **Der Server nennt jetzt seinen Namen.** Bisher ging gegenueber jedem
  Upstream der httpx-Default hinaus: der Betreiber der Datenquelle sah
  eine Bibliothek, nicht uns, und hatte keinen Weg, uns bei Fehlverhalten
  zu erreichen. Neu traegt den HTTP-Client
  `zh-education-mcp/<version> (+github.com/malkreide/zh-education-mcp)`.

  Die Version stammt aus `importlib.metadata` und kann nicht getrennt vom
  Paket driften.

### Fixed

- **`stateless_http` und `json_response` kamen nicht mehr bei der App an
  (SCALE-002/003).** In mcp 1.x waren beide `MCPServer`-Konstruktor-Argumente;
  die Migration auf 2.x hat sie gelöscht, ohne sie als App-Kwargs wieder
  anzuhängen. Das war ein stiller Rückschritt: der Default in `config.py` ist
  `stateless_http: bool = True`, der App-Kwarg-Default ist `False` — der Server
  hielt also wieder Session-State und verlangte Sticky Sessions, während der
  Kommentar in `tools.py` weiterhin Round-Robin ohne Sticky Sessions zusicherte.
  Nichts schlug fehl, weil der Lesepfad, an dem man es gesehen hätte, mit
  verschwunden ist.

  Beide reisen jetzt in `streamable_http_app()`. `sse_app()` bekommt sie nicht:
  SSE hat kein Stateless-Modell und kein JSON-Response-Format.

  Vier neue Tests prüfen die App-Kwargs selbst statt eines Zwischenzustands —
  inklusive eines Falls mit `stateless_http=False`, der beweist, dass der Wert
  durchreist und nicht hartkodiert ist, und eines, der festhält, dass der
  1.x-Lesepfad laut fehlschlägt (`ValueError`) statt still zu verpuffen.
  Mutationsgetestet: entfernt man die Kwargs wieder, fallen genau diese drei.

  Geprüft mit dem wörtlichen CI-Kommando: 55 passed, 1 skipped, 1 deselected;
  `ruff check src/ tests/` clean.


### Fixed

- **Capped `mcp` at `<2`.** `mcp` 2.0.0, published 2026-07-28, removed
  `mcp.server.fastmcp` — the module this server imports. With the previous
  unbounded `>=1.28.1` every fresh resolve picked 2.0.0 and failed at import
  with `ModuleNotFoundError`, in CI and for anyone running `pip install` alike.
  Verified in both directions: 2.0.0 fails, `<2` resolves to 1.29.0 and imports
  cleanly. Migrating to the 2.x API (`mcp.server.mcpserver`) stays a separate,
  deliberate piece of work.

## [0.2.0] - 2026-05-30

Production-Hardening nach MCP-Best-Practice-Audit (Skill v1.0.0, Catalog-Hash `091f446b`).
Audit-Verifikation: **42/42 Checks bestanden · 0 Findings · production-ready** (Run `2026-05-30T072745-Z-zh-education-mcp`).

### Added
- ENV-basierte Konfiguration (`MCP_TRANSPORT`/`MCP_HOST`/`MCP_PORT`/`MCP_CORS_ORIGINS`/`MCP_STATELESS_HTTP`)
- `lifespan`-verwalteter, gepoolter HTTP-Client (Connection-Pooling)
- CORS-Middleware für HTTP-Transporte (exponiert `Mcp-Session-Id`)
- Stateless HTTP (kein Sticky-Session-Routing nötig)
- Multi-Stage-`Dockerfile` (non-root, HEALTHCHECK), `docker-compose.yml` mit Resource-Limits
- `/health`-Endpoint für Load-Balancer- und Container-Probes
- Egress-Allow-List (`frozenset` + httpx-Hook, HTTPS-Zwang, Redirect-Schutz)
- Strukturiertes JSON-Logging auf stderr (`structlog`)
- Strikte Input-Validierung (`strict=True`) auf allen Tool-Modellen
- Context-Injektion (`ctx`) mit Progress-Reports und Logging bei Tool-Calls
- Optionales OpenTelemetry-Tracing pro Tool-Call (`[otel]`-Extra, `MCP_OTEL_ENABLED`)
- DNS-Auflösung + IP-Blocklist-Validierung vor jedem Egress (Anti-Rebinding)
- Dokumentation: `docs/deployment.md`, `docs/network-egress.md`, `docs/security.md`, `docs/secret-management.md`, `docs/roadmap.md`, `docs/accepted-risks.md`, `CONTRIBUTING.de.md`
- Dependabot für monatliche Dependency-Updates

### Changed
- Fehlerbehandlung sanitisiert: Originalfehler nur ins stderr-Log, Client erhält generische Meldung
- Execution-Errors werden als `isError:true` (ToolError) statt als Erfolgs-String signalisiert
- README: Cloud-Endpoint korrigiert (`/mcp` statt `/sse`), Protokoll-/Phasen-Sektion ergänzt

### Security
- SSRF-/Egress-Härtung, Container-Sandboxing, CORS, strikte Validierung (siehe Audit-Findings W1–W3)

### Phase
- Phase 1 (read-only) bestätigt; siehe `docs/roadmap.md`

## [0.1.0] - 2026-04-01

### Added
- Initial release
- `zh_edu_list_schulgemeinden`: List all school communities and Schulkreise in Canton Zurich
- `zh_edu_schulkreis_trend`: Pupil trend by school district (anchor query: Schulkreis Letzi)
- `zh_edu_overview`: Canton-wide learner overview by school level (2000–present)
- `zh_edu_sek1_profil`: Secondary I profile per school community (Sek A/B/C breakdown)
- `zh_edu_staatsangehoerigkeiten`: Nationality structure of pupils per school community
- `zh_edu_maturitaetsquote`: Gymnasium graduation rates by municipality, district, canton
- `zh_edu_wohnort_trend`: Learner trend by place of residence (Bezirk / Gemeinde)
- `zh_edu_mittelschulen`: Secondary school statistics (Gymnasium, FMS, HMS)
- 24h in-memory cache matching annual BISTA update cycle (Stichtag 15. September)
- Dual transport: stdio (Claude Desktop) + SSE (cloud / Railway)
- Pydantic v2 input validation on all tools
- Bilingual documentation: README.md (EN) + README.de.md (DE)
- Mocked test suite with respx (6 unit tests)
- Phase 1: No-auth data sources only (BISTA public API)
