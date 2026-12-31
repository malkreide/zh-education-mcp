"""Die Filterwerte in den Parametertexten muessen in der Quelle vorkommen.

Bis Dezember 2026 nannte ``mittelschultyp`` als Beispiele 'FMS' und 'HMS', und
``stufe`` beim Wohnort-Trend 'Primarstufe'. Die Quelle schreibt
«Fachmittelschule», «Handelsmittelschule» und «Primarschule»: Wer dem Text
folgte, bekam «Keine Daten». Geprueft wird gegen die aufgezeichneten Fixtures.
"""

from __future__ import annotations

import csv
import io
import re

import pytest
from fixture_data import csv_fixture

from zh_education_mcp.data import _filter_rows
from zh_education_mcp.models import MittelschulenInput, UebersichtInput, WohnortTrendInput

FAELLE = [
    (MittelschulenInput, "mittelschultyp", "mittelschulen"),
    (UebersichtInput, "stufe", "uebersicht"),
    (WohnortTrendInput, "stufe", "wohnort"),
]


def _zeilen(fixture: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(csv_fixture(fixture).lstrip("\ufeff"))))


@pytest.mark.parametrize(("modell", "feld", "fixture"), FAELLE)
def test_genannte_filterwerte_finden_zeilen(modell, feld, fixture):
    text = modell.model_fields[feld].description
    # Was nach «Abkürzungen wie» steht, ist ausdruecklich als Fehlgriff genannt;
    # response_format='json' ist kein Filterwert.
    text = text.split("Abkürzungen wie")[0].replace("response_format='json'", "")
    werte = set(re.findall(r"'([^']+)'", text))
    assert len(werte) >= 4, f"zu wenige Beispielwerte erkannt: {werte}"

    rows = _zeilen(fixture)
    ohne_treffer = {w for w in werte if not _filter_rows(rows, **{feld: w})}
    assert not ohne_treffer


def test_abkuerzungen_finden_tatsaechlich_nichts():
    rows = _zeilen("mittelschulen")
    assert not _filter_rows(rows, mittelschultyp="FMS")
    assert not _filter_rows(rows, mittelschultyp="HMS")
