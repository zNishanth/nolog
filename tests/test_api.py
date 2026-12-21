from pathlib import Path
from fastapi.testclient import TestClient
from nolog.api import create_app


def test_api_triage_and_history(tmp_path: Path):
    app = create_app(db_path=tmp_path / "test.db")
    client = TestClient(app)

    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200

    res = client.post(
        "/triage",
        json={
            "logs": "2026-12-21T10:15:02Z api ERROR connection pool exhausted\n2026-12-21T10:15:03Z gateway ERROR upstream 502"
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["root"] == "db"
    assert data["fault"] == "pool_exhausted"
    inc_id = data["id"]

    hist = client.get("/incidents").json()
    assert len(hist["items"]) == 1

    fb = client.post(
        f"/incidents/{inc_id}/feedback",
        json={"correct_root": "db", "correct_fault": "pool_exhausted", "note": "confirmed"},
    )
    assert fb.status_code == 200

    rep = client.get(f"/incidents/{inc_id}/report")
    assert rep.status_code == 200
    assert "pool_exhausted" in rep.text
