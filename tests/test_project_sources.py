from datetime import datetime, timedelta, timezone
import pytest

from app.project_sources import ProjectSourceError, normalize_snapshot, validate_endpoint


NOW = datetime(2026, 11, 8, 12, 0, tzinfo=timezone.utc)
SHA = "a" * 40


def snapshot(**changes):
    data = {
        "schema": 1,
        "generated_at": (NOW - timedelta(minutes=2)).isoformat(),
        "environment": "integration",
        "projects": [{"id": "sample-app", "manifest": "valid", "deployed_commit": SHA}],
    }
    data.update(changes)
    return data


def test_https_source_is_generic():
    assert validate_endpoint("https://orchestrator.example/api/projects") == "https://orchestrator.example/api/projects"
    assert validate_endpoint("https://orchestrator.example") == "https://orchestrator.example/api/projects"


@pytest.mark.parametrize("url", [
    "http://orchestrator.example/api/projects",
    "https://user:pass@orchestrator.example",
    "https://orchestrator.example/api/projects?token=secret",
    "https://orchestrator.example/other",
])
def test_rejects_insecure_or_unexpected_urls(url):
    with pytest.raises(ValueError):
        validate_endpoint(url)


def test_valid_snapshot_and_freshness():
    result = normalize_snapshot(snapshot(), now=NOW)
    assert result["projects"][0]["id"] == "sample-app"
    assert result["stale"] is False
    assert normalize_snapshot(snapshot(), now=NOW + timedelta(hours=1))["stale"] is True


def test_unvalidated_is_not_equivalent_to_validated():
    result = normalize_snapshot(snapshot(), now=NOW)
    assert "validated_commit" not in result["projects"][0]


@pytest.mark.parametrize("changes", [
    {"schema": 2},
    {"projects": [{"id": "bad id"}]},
    {"projects": [{"id": "duplicate"}, {"id": "duplicate"}]},
    {"projects": [{"id": "sample", "deployed_commit": "invalid"}]},
    {"generated_at": "not-a-date"},
])
def test_rejects_invalid_snapshots(changes):
    with pytest.raises(ProjectSourceError):
        normalize_snapshot(snapshot(**changes), now=NOW)
