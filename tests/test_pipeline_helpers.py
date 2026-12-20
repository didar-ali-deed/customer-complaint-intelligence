import json
import sqlite3
from pathlib import Path

import pytest

from src.inspect_data import Cardinality
from src.clean_data import snake_case
import src.narrative_analysis as narrative


def test_cardinality_is_deterministic_after_hll_switch():
    values = [f"company-{index}" for index in range(10_000)]
    first = Cardinality(limit=10, p=10)
    second = Cardinality(limit=10, p=10)

    for value in values:
        first.add(value)
        second.add(value)

    estimate = first.count()
    assert estimate == second.count()
    assert estimate == pytest.approx(len(values), rel=0.15)


def test_snake_case_normalizes_source_headers():
    assert snake_case("Consumer consent provided?") == "consumer_consent_provided"
    assert snake_case("ZIP code") == "zip_code"


def _make_empty_text_database(path: Path, responses=None):
    con = sqlite3.connect(path)
    con.executescript(
        """
        CREATE TABLE fact_complaints (
            complaint_id TEXT,
            has_narrative INTEGER,
            company_public_response TEXT,
            product_id INTEGER,
            issue_id INTEGER,
            company_id INTEGER,
            year INTEGER
        );
        CREATE TABLE dim_product(product_id INTEGER, product TEXT);
        CREATE TABLE dim_issue(issue_id INTEGER, issue TEXT);
        CREATE TABLE dim_company(company_id INTEGER, company TEXT);
        """
    )
    for index, response in enumerate(responses or [], start=1):
        complaint_id = str(index * 67)
        con.execute(
            "INSERT INTO fact_complaints VALUES (?, 0, ?, NULL, NULL, NULL, 2026)",
            (complaint_id, response),
        )
    con.commit()
    con.close()


def test_narrative_analysis_skips_when_no_text_exists(tmp_path, monkeypatch):
    db_path = tmp_path / "empty.sqlite"
    _make_empty_text_database(db_path)
    monkeypatch.setattr(narrative, "ROOT", tmp_path)

    result = narrative.analyze_narratives(db_path)

    assert result["analysis_status"] == "skipped_insufficient_text"
    assert result["documents_analyzed"] == 0
    metadata = json.loads(
        (tmp_path / "outputs/reports/narrative_analysis_metadata.json").read_text()
    )
    assert metadata["analysis_status"] == "skipped_insufficient_text"
    assert (tmp_path / "outputs/tables/narrative_topics.csv").exists()


def test_narrative_analysis_skips_empty_vocabulary(tmp_path, monkeypatch):
    db_path = tmp_path / "stopwords.sqlite"
    _make_empty_text_database(db_path, ["the and", "the and", "the and", "the and", "the and"])
    monkeypatch.setattr(narrative, "ROOT", tmp_path)

    result = narrative.analyze_narratives(db_path)

    assert result["analysis_status"] == "skipped_empty_vocabulary"
    assert result["documents_analyzed"] == 5
