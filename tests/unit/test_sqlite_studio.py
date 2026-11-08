# 3rd party dependencies
import numpy as np
import pytest

# project dependencies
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


@pytest.fixture
def client(tmp_path):
    db_client = SqliteClient(connection_details=str(tmp_path / "deepface.db"))
    yield db_client
    db_client.close()


def test_list_embeddings_filters_and_pages(client):
    client.insert_embeddings([_record(i) for i in range(3)] + [_record(9, model_name="VGG-Face")])
    total, rows = client.list_embeddings({"model_name": "Facenet"}, limit=2, offset=0)
    assert total == 3
    assert [r["img_name"] for r in rows] == ["img2.jpg", "img1.jpg"]
    assert set(rows[0]) == {
        "id",
        "img_name",
        "model_name",
        "detector_backend",
        "aligned",
        "l2_normalized",
        "face_shape",
        "created_at",
    }
    assert rows[0]["aligned"] is True and rows[0]["face_shape"] == [8, 8, 3]
    assert isinstance(rows[0]["created_at"], str)
    total, rows = client.list_embeddings({"model_name": "Facenet"}, limit=2, offset=2)
    assert total == 3 and [r["img_name"] for r in rows] == ["img0.jpg"]
    assert client.list_embeddings({}, limit=None)[0] == 4
    assert len(client.list_embeddings({}, limit=None)[1]) == 4


def test_list_embeddings_name_contains_is_literal(client):
    client.insert_embeddings(
        [
            _record(1, img_name="50%_off"),
            _record(2, img_name="500 off"),
            _record(3, img_name="Zoë"),
        ]
    )

    def names(q):
        return sorted(r["img_name"] for r in client.list_embeddings({}, name_contains=q)[1])

    assert names("%") == ["50%_off"]
    assert names("_") == ["50%_off"]
    assert names("zo") == ["Zoë"]
    assert names("off") == ["50%_off", "500 off"]


def test_delete_embeddings_by_id_and_by_name(client):
    client.insert_embeddings(
        [_record(i) for i in range(3)] + [_record(5, img_name="img1.jpg", model_name="VGG-Face")]
    )
    _, rows = client.list_embeddings({}, limit=None)
    assert client.delete_embeddings(ids=[rows[-1]["id"]]) == 1
    assert client.delete_embeddings(img_name="img") == 0
    assert client.delete_embeddings(img_name="img1.jpg", filters={"model_name": "Facenet"}) == 1
    assert client.delete_embeddings(img_name="img1.jpg") == 1
    assert client.list_embeddings({}, limit=None)[0] == 1
    with pytest.raises(ValueError):
        client.delete_embeddings()
    with pytest.raises(ValueError):
        client.delete_embeddings(ids=[1], img_name="x")


def test_fetch_face_round_trip(client):
    record = _record(1)
    client.insert_embeddings([record])
    identity = client.list_embeddings({})[1][0]["id"]
    data, shape = client.fetch_face(identity)
    assert shape == [8, 8, 3]
    np.testing.assert_array_equal(
        np.frombuffer(data, dtype=np.float32).reshape(shape),
        record["face"].astype(np.float32),
    )
    assert client.fetch_face(999) is None


def test_get_index_info(client):
    assert client.get_index_info("Facenet", "opencv", True, False) is None
    client.upsert_embeddings_index("Facenet", "opencv", True, False, b"abc")
    info = client.get_index_info("Facenet", "opencv", True, False)
    assert info["index_data"] == b"abc" and isinstance(info["updated_at"], str)


def test_base_database_methods_raise_not_implemented():
    class MinimalDatabase(Database):
        def __init__(self, connection_details=None, connection=None):
            pass

        def initialize_database(self, **kwargs):
            pass

        def insert_embeddings(self, embeddings, batch_size=100):
            return 0

        def fetch_all_embeddings(
            self, model_name, detector_backend, aligned, l2_normalized, batch_size=1000
        ):
            return []

        def close(self):
            pass

    db = MinimalDatabase()
    with pytest.raises(NotImplementedError):
        db.list_embeddings({})
    with pytest.raises(NotImplementedError):
        db.delete_embeddings(ids=[1])
    with pytest.raises(NotImplementedError):
        db.fetch_face(1)
    with pytest.raises(NotImplementedError):
        db.get_index_info("Facenet", "opencv", True, False)
