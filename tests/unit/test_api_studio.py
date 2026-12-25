# 3rd party dependencies
import cv2
import numpy as np
import pytest

# the api is an optional extra, skip these tests when it is not installed
pytest.importorskip("flask", reason="the api extra is not installed")
pytest.importorskip("flask_cors", reason="the api extra is not installed")

# project dependencies
# pylint: disable=wrong-import-position
from deepface.api.src.app import create_app
from deepface.api.src.modules.studio import service as studio_service
from deepface.modules.database.sqlite import SqliteClient
from deepface.modules.database.types import Database


def _record(seed: int, model_name: str = "Facenet", img_name: str = None) -> dict:
    rng = np.random.default_rng(seed)
    return {
        "img_name": img_name if img_name is not None else f"img{seed}.jpg",
        "face": rng.random((8, 8, 3)),
        "model_name": model_name,
        "detector_backend": "opencv",
        "aligned": True,
        "l2_normalized": False,
        "embedding": rng.standard_normal(128).tolist(),
    }


def _make_client(monkeypatch, tmp_path, token=None):
    db_path = tmp_path / "faces.db"
    home = tmp_path / "home"
    weights = home / ".deepface" / "weights"
    weights.mkdir(parents=True)
    (weights / "vgg_face_weights.onnx").write_bytes(b"x")
    (weights / "face_detection_yunet_2023mar.onnx").write_bytes(b"x")
    (weights / "buffalo_l").mkdir()
    (weights / "buffalo_l" / "webface_r50.onnx").write_bytes(b"x")

    monkeypatch.setenv("DEEPFACE_DATABASE_TYPE", "sqlite")
    monkeypatch.setenv("DEEPFACE_SQLITE_PATH", str(db_path))
    monkeypatch.setenv("DEEPFACE_HOME", str(home))
    monkeypatch.delenv("DEEPFACE_CONNECTION_DETAILS", raising=False)
    if token is None:
        monkeypatch.delenv("DEEPFACE_AUTH_TOKEN", raising=False)
    else:
        monkeypatch.setenv("DEEPFACE_AUTH_TOKEN", token)

    seeder = SqliteClient(connection_details=str(db_path))
    try:
        seeder.insert_embeddings([_record(i) for i in range(3)])
    finally:
        seeder.close()

    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


@pytest.fixture
def api(monkeypatch, tmp_path):
    return _make_client(monkeypatch, tmp_path)


@pytest.fixture
def auth_api(monkeypatch, tmp_path):
    return _make_client(monkeypatch, tmp_path, token="secret")


@pytest.fixture
def seed_client(api, tmp_path):  # pylint: disable=unused-argument
    client = SqliteClient(connection_details=str(tmp_path / "faces.db"))
    yield client
    client.close()


def test_config(api):
    body = api.get("/config").get_json()
    assert set(body) == {
        "version",
        "backend_engine",
        "database_type",
        "auth_enabled",
        "models_downloaded",
    }
    assert body["database_type"] == "sqlite" and body["auth_enabled"] is False
    assert body["models_downloaded"] == ["VGG-Face", "Buffalo_L", "yunet"]
    assert "faces.db" not in api.get("/config").get_data(as_text=True)


def test_people_list(api):
    body = api.get("/people?limit=2").get_json()
    assert body["total"] == 3 and len(body["people"]) == 2
    assert api.get("/people?aligned=0").get_json()["total"] == 0
    assert api.get("/people?aligned=TRUE&model_name=Facenet").get_json()["total"] == 3
    r = api.get("/people?aligned=yes")
    assert r.status_code == 400
    assert r.get_json() == {"error": "aligned must be true or false"}
    assert api.get("/people?limit=-1").status_code == 400
    assert api.get("/people?limit=501").status_code == 400
    assert api.get("/people?limit=abc").status_code == 400
    assert api.get("/people?offset=-1").status_code == 400


def test_people_list_name_is_substring(api):
    body = api.get("/people?img_name=mg1").get_json()
    assert body["total"] == 1 and body["people"][0]["img_name"] == "img1.jpg"


def test_people_groups(api):
    body = api.get("/people/groups?limit=2").get_json()
    assert body["total_people"] == 3 and body["total_faces"] == 3 and len(body["people"]) == 2
    assert body["people"][0]["img_name"] == "img2.jpg" and body["people"][0]["face_count"] == 1
    assert set(body) == {"total_people", "total_faces", "people"}
    assert set(body["people"][0]) == {"img_name", "face_count", "cover_id", "last_created_at"}
    rest = api.get("/people/groups?limit=2&offset=2").get_json()
    assert rest["total_people"] == 3 and [p["img_name"] for p in rest["people"]] == ["img0.jpg"]
    assert api.get("/people/groups?img_name=mg1").get_json()["total_people"] == 1
    assert api.get("/people/groups?aligned=0").get_json() == {
        "total_people": 0,
        "total_faces": 0,
        "people": [],
    }
    assert api.get("/people/groups?limit=501").status_code == 400
    assert api.get("/people/groups?aligned=yes").status_code == 400


def test_people_list_exact_name(api):
    assert api.get("/people?exact_name=img1.jpg").get_json()["total"] == 1
    assert api.get("/people?exact_name=img1").get_json()["total"] == 0
    assert api.get("/people?exact_name=").get_json()["total"] == 0


def test_delete_face_and_person(api):
    ids = [p["id"] for p in api.get("/people").get_json()["people"]]
    assert api.delete(f"/people/{ids[0]}").get_json() == {"deleted": 1}
    assert api.delete(f"/people/{ids[0]}").status_code == 404
    assert api.delete("/people?img_name=img1.jpg").get_json() == {"deleted": 1}
    assert api.delete("/people").status_code == 400


def test_delete_person_is_exact_match_and_honours_filters(api):
    assert api.delete("/people?img_name=img").get_json() == {"deleted": 0}
    assert api.delete("/people?img_name=img1.jpg&model_name=VGG-Face").get_json() == {"deleted": 0}
    assert api.delete("/people?img_name=img1.jpg&aligned=maybe").status_code == 400
    assert api.get("/people").get_json()["total"] == 3


def test_delete_person_up_to_max_id(api, seed_client):
    seed_client.insert_embeddings([_record(5, img_name="img1.jpg")])
    counted = api.get("/people?exact_name=img1.jpg").get_json()
    assert counted["total"] == 2
    newest, older = [p["id"] for p in counted["people"]]
    assert api.delete(f"/people/{older}").status_code == 200
    seed_client.insert_embeddings([_record(6, img_name="img1.jpg")])
    r = api.delete(f"/people?img_name=img1.jpg&max_id={newest}")
    assert r.get_json() == {"deleted": 1}
    left = api.get("/people?exact_name=img1.jpg").get_json()
    assert left["total"] == 1 and left["people"][0]["id"] > newest


@pytest.mark.parametrize("junk", ["abc", "", "1.5", "-1", "99999999999999999999"])
def test_delete_person_rejects_a_bad_max_id(api, junk):
    r = api.delete(f"/people?img_name=img1.jpg&max_id={junk}")
    assert r.status_code == 400
    assert r.get_json()["error"].startswith("max_id must be an integer")
    assert api.get("/people").get_json()["total"] == 3


def test_thumbnail(api):
    identity = api.get("/people").get_json()["people"][0]["id"]
    r = api.get(f"/people/{identity}/thumbnail")
    assert r.status_code == 200 and r.mimetype == "image/png"
    assert r.headers["Cache-Control"] == "private, max-age=86400"
    img = cv2.imdecode(np.frombuffer(r.data, np.uint8), cv2.IMREAD_UNCHANGED)
    assert img.shape == (8, 8, 3) and img.dtype == np.uint8
    assert api.get("/people/99999/thumbnail").status_code == 404


def test_thumbnail_scaling():
    unit = np.array([[0.0, 0.5, 1.0]], dtype=np.float32)
    assert studio_service.to_uint8(unit).tolist() == [[0, 127, 255]]
    wide = np.array([[-1.0, 0.0, 3.0]], dtype=np.float32)
    assert studio_service.to_uint8(wide).tolist() == [[0, 63, 255]]
    assert studio_service.to_uint8(np.full((2, 2), 7.0, dtype=np.float32)).max() == 0


def test_index_status_lifecycle(api, seed_client):
    pytest.importorskip("faiss")
    q = "/index/status?model_name=Facenet&detector_backend=opencv&aligned=true&l2_normalized=false"
    s = api.get(q).get_json()
    assert s == {
        "exists": False,
        "built_at": None,
        "indexed_count": 0,
        "stored_count": 3,
        "stale": True,
        "changes": 3,
    }
    build = {
        "model_name": "Facenet",
        "detector_backend": "opencv",
        "align": True,
        "l2_normalize": False,
    }
    assert api.post("/build/index", json=build).status_code == 200
    s = api.get(q).get_json()
    assert s["exists"] and not s["stale"] and s["indexed_count"] == 3
    assert isinstance(s["built_at"], str)
    api.delete("/people?img_name=img0.jpg")
    seed_client.insert_embeddings([_record(7)])  # counts equal again
    s = api.get(q).get_json()
    assert s["stale"] and s["changes"] == 2
    api.post("/build/index", json=build)
    assert api.get(q).get_json()["stale"] is False


def test_index_status_rejects_bad_boolean(api):
    r = api.get("/index/status?l2_normalized=nope")
    assert r.status_code == 400
    assert r.get_json() == {"error": "l2_normalized must be true or false"}


def test_extract_faces_strips_pixels(api, monkeypatch):
    calls = {}

    def fake(**kw):
        calls.update(kw)
        return [
            {
                "face": np.zeros((2, 2, 3)),
                "facial_area": {"x": 1, "y": 2, "w": 3, "h": 4},
                "confidence": 0.9,
            }
        ]

    monkeypatch.setattr(studio_service.DeepFace, "extract_faces", fake)
    body = api.post(
        "/extract_faces",
        json={"img": "x", "detector_backend": "yunet", "enforce_detection": False},
    ).get_json()
    assert body == {
        "results": [{"facial_area": {"x": 1, "y": 2, "w": 3, "h": 4}, "confidence": 0.9}]
    }
    assert calls["enforce_detection"] is False and calls["detector_backend"] == "yunet"


def test_extract_faces_errors_use_error_key(api):
    r = api.post("/extract_faces", json={})
    assert r.status_code == 400 and "error" in r.get_json()


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "/config"),
        ("get", "/people"),
        ("get", "/people/groups"),
        ("delete", "/people/1"),
        ("delete", "/people?img_name=a"),
        ("get", "/people/1/thumbnail"),
        ("get", "/index/status"),
        ("post", "/extract_faces"),
    ],
)
def test_new_routes_require_auth(auth_api, method, path):
    assert getattr(auth_api, method)(path).status_code == 401
    assert (
        getattr(auth_api, method)(path, headers={"Authorization": "Bearer secret"}).status_code
        != 401
    )


def test_unsupported_database_returns_501(api, monkeypatch):
    def unsupported(*args, **kwargs):
        raise NotImplementedError()

    monkeypatch.setattr(SqliteClient, "list_embeddings", unsupported)
    r = api.get("/people")
    assert r.status_code == 501
    assert r.get_json() == {"error": "sqlite does not support this endpoint yet"}

    monkeypatch.setattr(SqliteClient, "list_people_groups", unsupported)
    r = api.get("/people/groups")
    assert r.status_code == 501
    assert r.get_json() == {"error": "sqlite does not support this endpoint yet"}

    # a database without its own delete answers through the base class, max_id and all
    monkeypatch.setattr(SqliteClient, "delete_embeddings", Database.delete_embeddings)
    r = api.delete("/people?img_name=img1.jpg&max_id=9")
    assert r.status_code == 501
