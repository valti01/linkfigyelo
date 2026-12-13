def test_health_endpoints(client):
    assert client.get("/healthz").json()["status"] == "ok"
    assert client.get("/readyz").json() == {"status": "ready"}


def test_create_and_get_target(client):
    r = client.post("/targets", json={"url": "https://example.org/", "interval_s": 30})
    assert r.status_code == 201
    body = r.json()
    assert body["name"] == "example.org"
    assert body["status"] == "unknown"

    detail = client.get(f"/targets/{body['id']}").json()
    assert detail["uptime_24h"] is None
    assert detail["open_incident_id"] is None


def test_duplicate_target_is_rejected(client):
    client.post("/targets", json={"url": "https://example.org/"})
    assert client.post("/targets", json={"url": "https://example.org/"}).status_code == 409


def test_validation(client):
    assert client.post("/targets", json={"url": "ftp://example.org"}).status_code == 422
    assert client.post("/targets", json={"url": "https://a.b", "interval_s": 1}).status_code == 422
    assert client.get("/targets?status=broken").status_code == 422


def test_missing_target(client):
    assert client.get("/targets/999").status_code == 404
    assert client.get("/targets/999/checks").status_code == 404
    assert client.delete("/targets/999").status_code == 404


def test_delete_target(client):
    tid = client.post("/targets", json={"url": "https://example.org/"}).json()["id"]
    assert client.delete(f"/targets/{tid}").status_code == 204
    assert client.get(f"/targets/{tid}").status_code == 404


def test_metrics_exposed(client):
    client.get("/targets")
    text = client.get("/metrics").text
    assert 'linkfigyelo_http_requests_total{method="GET",route="/targets",status="200"}' in text


def test_web_ui_served(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    assert "<title>Linkfigyelő</title>" in r.text
    assert 'fetch(path' in r.text
