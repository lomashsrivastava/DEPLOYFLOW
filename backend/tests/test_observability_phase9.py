import uuid


def _register_and_login(client, prefix: str = "obs9"):
    email = f"{prefix}.{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": f"{prefix} User", "password": "Password123!"},
    ).json()
    tokens = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    ).json()
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}
    org_id = client.get("/api/v1/organizations", headers=hdr).json()[0]["id"]
    return reg, hdr, org_id


def test_metrics_prometheus_correlation_logs_alerts_and_slos(client):
    _, hdr_a, org_a = _register_and_login(client, "o9a")
    _, hdr_b, org_b = _register_and_login(client, "o9b")

    # Correlation header propagated
    m = client.get(
        f"/api/v1/observability/metrics?org_id={org_a}",
        headers={**hdr_a, "X-Correlation-ID": "corr-test-123"},
    )
    assert m.status_code == 200
    assert m.headers["X-Correlation-ID"] == "corr-test-123"
    assert "X-Trace-ID" in m.headers

    prom = client.get(f"/api/v1/observability/metrics/prometheus?org_id={org_a}", headers=hdr_a)
    assert prom.status_code == 200
    assert "deployflow_deployments_total" in prom.text

    # Ingest redacted log
    log_res = client.post(
        f"/api/v1/observability/logs?org_id={org_a}",
        json={
            "service_name": "deployflow-api",
            "severity": "error",
            "message": "Token failed: Bearer ghp_secret_token_value_999",
        },
        headers=hdr_a,
    )
    assert log_res.status_code == 201
    assert "ghp_secret_token_value_999" not in log_res.json()["message"]

    # Traces endpoint correlates by trace_id
    traces = client.get(f"/api/v1/observability/traces?org_id={org_a}", headers=hdr_a)
    assert traces.status_code == 200
    assert len(traces.json()) >= 1

    # Alert rule, firing, deduplication, ack, resolve
    rule = client.post(
        f"/api/v1/observability/alerts/rules?org_id={org_a}",
        json={
            "name": "Deploy Failure Alert",
            "event_type": "deployment_failure",
            "severity": "critical",
            "channel": "slack",
            "destination": "#ops-alerts",
        },
        headers=hdr_a,
    )
    assert rule.status_code == 201

    f1 = client.post(
        f"/api/v1/observability/alerts/fire?org_id={org_a}",
        json={
            "rule_id": rule.json()["id"],
            "event_type": "deployment_failure",
            "severity": "critical",
            "title": "Prod deploy failed",
            "summary": "Target health failed",
            "dedup_key": "dep-fail-prod-1",
        },
        headers=hdr_a,
    )
    assert f1.json()["deduplicated"] is False
    evt_id = f1.json()["event"]["id"]

    f2 = client.post(
        f"/api/v1/observability/alerts/fire?org_id={org_a}",
        json={
            "rule_id": rule.json()["id"],
            "event_type": "deployment_failure",
            "severity": "critical",
            "title": "Prod deploy failed",
            "summary": "Target health failed",
            "dedup_key": "dep-fail-prod-1",
        },
        headers=hdr_a,
    )
    assert f2.json()["deduplicated"] is True

    ack = client.post(f"/api/v1/observability/alerts/events/{evt_id}/acknowledge?org_id={org_a}", headers=hdr_a)
    assert ack.json()["status"] == "acknowledged"
    res = client.post(f"/api/v1/observability/alerts/events/{evt_id}/resolve?org_id={org_a}", headers=hdr_a)
    assert res.json()["status"] == "resolved"

    # Cross-tenant isolation on alert ack
    assert client.post(f"/api/v1/observability/alerts/events/{evt_id}/acknowledge?org_id={org_b}", headers=hdr_b).status_code == 404

    # SLO & error budget calculation
    slo = client.post(
        f"/api/v1/observability/slos?org_id={org_a}",
        json={
            "name": "Prod Deployment Reliability",
            "service_name": "deployflow-api",
            "sli_type": "deployment_success_rate",
            "target_percentage": 99.0,
            "window_days": 30,
            "good_events": 98,
            "total_events": 100,
        },
        headers=hdr_a,
    )
    assert slo.status_code == 201
    assert slo.json()["breached"] is True
    assert slo.json()["error_budget_remaining"] == 0.0
