"""Offline-Vertrag für BISTA. HTTPX hat hier ausschliesslich einen MockTransport."""

from __future__ import annotations

import asyncio
import json
import sqlite3
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest
from fixture_data import csv_fixture
from mcp.server.mcpserver.exceptions import ToolError

from zh_education_mcp import data, http_client, models, tools
from zh_education_mcp.config import settings
from zh_education_mcp.constants import EP_SEK1, EP_UEBERSICHT

DAY = 86400
START = datetime(2026, 11, 3, 12, tzinfo=UTC).timestamp()
CSV = csv_fixture("uebersicht")


@pytest.fixture
async def api(monkeypatch):
    state = SimpleNamespace(now=START, requests=[], reply=httpx.Response(200, text=CSV))

    async def respond(request):
        state.requests.append(request)
        await asyncio.sleep(0)
        if isinstance(state.reply, Exception):
            raise state.reply
        return state.reply

    monkeypatch.setattr(data, "_now", lambda: state.now)
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        monkeypatch.setattr(http_client, "_client", client)
        yield state


@pytest.fixture
def db(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "bista_cache_dir", tmp_path)
    return tmp_path / "bista-v1.sqlite3"


async def overview(**kwargs):
    return await tools.zh_edu_overview(models.UebersichtInput(**kwargs))


async def test_one_get_for_concurrent_readers_and_thirty_days(api):
    assert settings.bista_cache_dir is None
    results = await asyncio.gather(*(overview() for _ in range(12)))
    assert len(set(results)) == len(api.requests) == 1
    api.now += 30 * DAY - 1
    await overview(stufe="Primarstufe")
    assert len(api.requests) == 1
    api.now += 1
    api.reply = httpx.Response(200, text=CSV.replace("Primarstufe", "Teststufe"))
    assert "Teststufe" in await overview()
    assert len(api.requests) == 2
    assert not any(k.startswith("if-") for k in api.requests[-1].headers)


async def test_july_boundary_in_zurich_and_last_day_of_july(api):
    api.now = datetime(2027, 6, 30, 21, 59, 59, tzinfo=UTC).timestamp()
    await overview()
    api.now += 1
    await overview()
    assert len(api.requests) == 2
    api.now += DAY - 1
    await overview()
    assert len(api.requests) == 2
    api.now += 1
    await overview()
    assert len(api.requests) == 3
    api.now = datetime(2027, 7, 31, 12, tzinfo=UTC).timestamp()
    await overview()
    api.now += DAY
    await overview()
    assert len(api.requests) == 5
    api.now += DAY
    await overview()
    assert len(api.requests) == 5


@pytest.mark.parametrize("etag", [True, False])
async def test_restart_then_304_renews_only_metadata(api, db, etag):
    date = "Tue, 03 Nov 2026 12:00:00 GMT"
    headers = {"Last-Modified": date}
    if etag:
        headers["ETag"] = 'W/"one"'
    api.reply = httpx.Response(200, text=CSV, headers=headers)
    original = await overview()
    data._cache.clear()
    api.now += 29 * DAY
    assert await overview() == original
    assert len(api.requests) == 1
    api.now += DAY
    api.reply = httpx.Response(304)
    assert await overview() == original
    assert len(api.requests) == 2
    sent = api.requests[-1].headers
    if etag:
        assert sent["If-None-Match"] == 'W/"one"'
        assert "If-Modified-Since" not in sent
    else:
        assert sent["If-Modified-Since"] == date
    data._cache.clear()
    api.now += DAY
    assert await overview() == original
    assert len(api.requests) == 2


async def test_unconditional_304_fails(api):
    api.reply = httpx.Response(304)
    with pytest.raises(httpx.HTTPStatusError):
        await data._fetch_csv(EP_UEBERSICHT)
    assert len(api.requests) == 1


@pytest.mark.parametrize(
    ("tool", "model", "kwargs", "fixture"),
    [
        ("list_schulgemeinden", models.ListSchulgemeindensInput, {}, "sek1"),
        ("sek1_profil", models.Sek1ProfilInput, {"schulgemeinde": "Adliswil"}, "sek1"),
        ("schulkreis_trend", models.SchulkreisTrendInput, {"schulgemeinde": "Adliswil"}, "sek1"),
        ("overview", models.UebersichtInput, {}, "uebersicht"),
        ("wohnort_trend", models.WohnortTrendInput, {}, "wohnort"),
        ("maturitaetsquote", models.MaturitaetsquoteInput, {}, "maturitaet"),
        ("mittelschulen", models.MittelschulenInput, {}, "mittelschulen"),
        (
            "staatsangehoerigkeiten",
            models.StaatsangehoerigkeitInput,
            {"schulgemeinde": "Andelfingen"},
            "nat_regional",
        ),
    ],
)
async def test_every_tool_marks_an_outage_in_both_formats(api, tool, model, kwargs, fixture):
    call = getattr(tools, f"zh_edu_{tool}")
    api.reply = httpx.Response(200, text=csv_fixture(fixture))
    fresh = json.loads(await call(model(response_format="json", **kwargs)))
    assert fresh["results"] and "cache" not in fresh
    api.now += 31 * DAY
    api.reply = TimeoutError("intern")
    md = await call(model(**kwargs))
    assert md.startswith("> **Achtung – ältere Daten") and "03.11.2026 um 12:00 UTC" in md
    assert "intern" not in md and "CC BY 4.0" in md
    result = json.loads(await call(model(response_format="json", **kwargs)))
    assert result.pop("cache") == {
        "stale": True,
        "last_validated_at": "2026-11-03T12:00:00+00:00",
        "reason": "upstream_unavailable",
    }
    assert result == fresh
    assert len(api.requests) == 2


@pytest.mark.parametrize(
    "error",
    [
        httpx.ReadTimeout("timeout"),
        httpx.ConnectError("offline"),
        http_client.UpstreamUnresolvable("DNS"),
        httpx.Response(503),
        httpx.Response(429),
    ],
)
async def test_outage_backoff_survives_restart_and_recovers(api, db, error):
    await overview()
    api.now += 30 * DAY
    api.reply = error
    assert "ältere Daten" in await overview(jahr=1900)
    data._cache.clear()
    api.now += 6 * 3600 - 1
    result = json.loads(await overview(jahr=1900, response_format="json"))
    assert result["match_type"] == "none" and result["cache"]["stale"]
    assert len(api.requests) == 2
    with pytest.raises(data.RefreshPaused):
        await data._fetch_csv(EP_UEBERSICHT)
    api.now += 1
    api.reply = httpx.Response(200, text=CSV)
    assert "ältere Daten" not in await overview()
    assert len(api.requests) == 3


async def test_no_extension_beyond_ninety_days_during_pause(api, db):
    await overview()
    api.now += 90 * DAY - 1
    api.reply = httpx.Response(503)
    assert "ältere Daten" in await overview()
    api.now += 1
    with pytest.raises(ToolError, match="Abrufpause"):
        await overview()
    data._cache.clear()
    with pytest.raises(ToolError, match="Abrufpause"):
        await overview()
    assert len(api.requests) == 2


async def test_cold_rate_limit_respects_long_retry_after_across_restart(api, db):
    api.reply = httpx.Response(429, headers={"Retry-After": str(DAY)})
    with pytest.raises(ToolError, match="Rate-Limit"):
        await overview()
    data._cache.clear()
    api.now += DAY - 1
    with pytest.raises(ToolError, match="Abrufpause"):
        await overview()
    assert len(api.requests) == 1
    api.now += 1
    api.reply = httpx.Response(200, text=CSV)
    assert "Primarstufe" in await overview()


@pytest.mark.parametrize(
    ("response", "match"),
    [
        (httpx.Response(404), "nicht gefunden"),
        (httpx.Response(403), "HTTP 403"),
        (http_client.EgressBlocked("intern"), "Egress"),
        (httpx.Response(200, text="jahr,wert\n2026,1\n"), "Format"),
        (httpx.Response(200, text="jahr,stufe,anzahl,obs_status\n2026,X,,A\n"), "Datenfehler"),
    ],
)
async def test_deterministic_failures_are_visible(api, response, match):
    await overview()
    api.now += 30 * DAY
    api.reply = response
    with pytest.raises(ToolError, match=match):
        await overview(response_format="json")


async def test_local_damage_never_supplies_a_validator(api, db):
    api.reply = httpx.Response(200, text=CSV, headers={"ETag": '"old"'})
    await overview()
    data._cache.clear()
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE datasets SET csv='jahr,wert'||char(10)||'2026,2'")
    api.reply = httpx.Response(200, text=CSV)
    assert "Primarstufe" in await overview()
    assert len(api.requests) == 2
    assert "If-None-Match" not in api.requests[-1].headers


async def test_storage_unavailable_and_endpoints_are_independent(api, tmp_path, monkeypatch):
    path = tmp_path / "file"
    path.touch()
    monkeypatch.setattr(settings, "bista_cache_dir", path)
    await overview()
    api.reply = httpx.Response(200, text=csv_fixture("sek1"))
    assert (await data._fetch_csv(EP_SEK1))[0]["schulgemeinde"]
    assert "Primarstufe" in await overview()
    assert len(api.requests) == 2


@pytest.mark.parametrize("directive", ["no-store", "no-cache", "private", "must-revalidate"])
async def test_source_can_prevent_reuse(api, db, directive):
    api.reply = httpx.Response(200, text=CSV, headers={"Cache-Control": directive})
    for _ in range(2):
        assert "Primarstufe" in await overview()
    data._cache.clear()
    await overview()
    assert len(api.requests) == 3


async def test_200_replaces_validator_and_csv_on_disk(api, db):
    api.reply = httpx.Response(200, text=CSV, headers={"ETag": '"one"'})
    await overview()
    api.now += 30 * DAY
    api.reply = httpx.Response(200, text=CSV.replace("Primarstufe", "Teststufe"))
    assert "Teststufe" in await overview()
    assert api.requests[-1].headers["If-None-Match"] == '"one"'
    data._cache.clear()
    assert "Teststufe" in await overview()
    assert len(api.requests) == 2
    api.now += 30 * DAY
    await overview()
    assert "If-None-Match" not in api.requests[-1].headers


async def test_schema_change_is_not_hidden_by_a_later_outage(api, db):
    await overview()
    api.now += 30 * DAY
    api.reply = httpx.Response(200, text="jahr,wert\n2026,1\n")
    with pytest.raises(ToolError, match="Format"):
        await overview()
    data._cache.clear()
    api.reply = TimeoutError()
    with pytest.raises(ToolError, match="Zeitüberschreitung"):
        await overview()


async def test_no_stale_flag_leaks_into_another_dataset(api):
    await overview()
    api.now += 30 * DAY
    api.reply = TimeoutError()
    assert "ältere Daten" in await overview()
    api.reply = httpx.Response(200, text=csv_fixture("sek1"))
    other = await tools.zh_edu_list_schulgemeinden(models.ListSchulgemeindensInput())
    assert "Adliswil" in other and "ältere Daten" not in other
    assert "ältere Daten" in await overview()


async def test_one_get_per_due_date_in_a_year_of_daily_restarts(api, db):
    api.now = datetime(2027, 1, 1, 12, tzinfo=UTC).timestamp()
    for _ in range(365):
        data._cache.clear()
        await data._fetch_csv(EP_UEBERSICHT)
        api.now += DAY
    # Jan–Jun 7, Juli 31, Aug–Dez 6. Nur ein Endpunkt, keine Ausfälle.
    assert len(api.requests) == 44


async def test_invalid_csv_or_html_cannot_become_a_snapshot(api):
    for text in ("\ufeff<html>Pause</html>", "jahr,stufe,anzahl\n2026,Test\n"):
        api.reply = httpx.Response(200, text=text)
        with pytest.raises(ToolError, match="CSV"):
            await overview()
    api.reply = httpx.Response(200, text=CSV)
    assert "Primarstufe" in await overview()
    assert len(api.requests) == 3


async def test_after_max_age_no_validator_or_fallback(api, db):
    api.reply = httpx.Response(200, text=CSV, headers={"ETag": '"old"'})
    await overview()
    api.now += 90 * DAY
    api.reply = TimeoutError()
    with pytest.raises(ToolError, match="Zeitüberschreitung"):
        await overview()
    assert "If-None-Match" not in api.requests[-1].headers


async def test_future_disk_timestamp_never_looks_fresh(api, db):
    await overview()
    data._cache.clear()
    api.now -= 1
    api.reply = TimeoutError()
    with pytest.raises(ToolError, match="Zeitüberschreitung"):
        await overview()


async def test_304_timestamp_is_the_one_shown_during_a_later_outage(api, db):
    api.reply = httpx.Response(200, text=CSV, headers={"ETag": '"one"'})
    await overview()
    api.now += 30 * DAY
    api.reply = httpx.Response(304)
    await overview()
    data._cache.clear()
    api.now += 30 * DAY
    api.reply = TimeoutError()
    assert "03.12.2026 um 12:00 UTC" in await overview()
