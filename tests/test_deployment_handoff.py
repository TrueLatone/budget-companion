from email.message import Message
import json
import ssl
from unittest.mock import Mock
from urllib.error import URLError

import pytest

from tools.deployment import smoke, staging_db


def response(body, mime="application/json"):
    headers = Message()
    headers["Content-Type"] = mime
    return body, headers


@pytest.fixture
def clock(monkeypatch):
    current = 0

    def tick(seconds):
        nonlocal current
        current += seconds

    monkeypatch.setattr(smoke, "monotonic", lambda: current)
    monkeypatch.setattr(smoke, "sleep", tick)


def test_cold_start_retries_only_liveness_until_the_application_is_ready(clock):
    client = Mock()
    client.request.side_effect = [
        smoke.UnexpectedStatus(503, 200),
        response("<html>Loading</html>", "text/html"),
        URLError(TimeoutError()),
        response(json.dumps(smoke.LIVENESS)),
    ]
    smoke.wait_for_liveness(client, 12)
    assert [call.args for call in client.request.call_args_list] == [("/api/health",)] * 4


def test_cold_start_reports_a_bounded_failure(clock):
    client = Mock()
    client.request.side_effect = smoke.UnexpectedStatus(502, 200)
    with pytest.raises(smoke.SmokeFailure, match=r"within 4s \(HTTP 502\)"):
        smoke.wait_for_liveness(client, 4)


@pytest.mark.parametrize("failure", [
    smoke.UnexpectedStatus(500, 200),
    smoke.UnexpectedStatus(404, 200),
    URLError(ssl.SSLCertVerificationError()),
])
def test_unexpected_http_and_tls_failures_are_not_retried(clock, failure):
    client = Mock()
    client.request.side_effect = failure
    with pytest.raises(type(failure)):
        smoke.wait_for_liveness(client, 180)
    assert client.request.call_count == 1


def test_wrong_application_payload_fails_immediately(clock):
    client = Mock()
    client.request.return_value = response('{"status": "ok", "service": "another-service"}')
    with pytest.raises(smoke.SmokeFailure, match="Unexpected liveness payload"):
        smoke.wait_for_liveness(client, 180)
    assert client.request.call_count == 1


def test_database_readiness_is_not_retried():
    workflow = object.__new__(smoke.Workflow)
    workflow.owner = Mock()
    workflow.owner.get.side_effect = smoke.UnexpectedStatus(503, 200)
    with pytest.raises(smoke.UnexpectedStatus, match="503"):
        workflow.readiness()
    workflow.owner.get.assert_called_once_with("/api/health/database")


def test_staging_config_requires_matching_reference_and_session_pooler(tmp_path):
    config = tmp_path / "config.json"
    certificate = tmp_path / "ca.crt"
    certificate.touch()
    reference = "a" * 20
    data = {"project_name": staging_db.PROJECT_NAME, "project_ref": reference,
            "pooler_hostname": "aws-0-us-east-1.pooler.supabase.com", "ca_file": certificate.name}
    config.write_text(json.dumps(data), encoding="utf-8")
    assert staging_db.settings(config, reference) == (reference, data["pooler_hostname"], certificate)
    with pytest.raises(staging_db.StagingError, match="project reference"):
        staging_db.settings(config, "b" * 20)
    data["pooler_hostname"] = "127.0.0.1"
    config.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(staging_db.StagingError, match="Session pooler"):
        staging_db.settings(config, reference)
