# built-in dependencies
import sqlite3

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


def test_delete_by_name_up_to_max_id_spares_later_faces(client):
    client.insert_embeddings([_record(i, img_name="Ann") for i in range(3)])
    ids = [r["id"] for r in client.list_embeddings({}, limit=None)[1]]
    newest = ids[0]  # what the caller saw when it counted
    assert client.delete_embeddings(ids=[ids[1]]) == 1
    client.insert_embeddings([_record(7, img_name="Ann")])
    assert client.delete_embeddings(img_name="Ann", max_id=newest) == 2
    total, rows = client.list_embeddings({}, limit=None)
    assert total == 1 and rows[0]["id"] > newest
    assert client.delete_embeddings(img_name="Ann", max_id=0) == 0
    with pytest.raises(ValueError):
        client.delete_embeddings(ids=[1], max_id=1)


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
        db.list_people_groups({})
    with pytest.raises(NotImplementedError):
        db.delete_embeddings(ids=[1])
    with pytest.raises(NotImplementedError):
        db.fetch_face(1)
    with pytest.raises(NotImplementedError):
        db.get_index_info("Facenet", "opencv", True, False)


def _named(*names):
    return [_record(i, img_name=n) for i, n in enumerate(names)]


def test_list_people_groups_counts_orders_and_pages(client):
    client.insert_embeddings(_named("Ann", "Bob", "Ann", "ann", "Annie"))
    people, faces, groups = client.list_people_groups({}, limit=50)
    assert (people, faces) == (4, 5)
    assert [(g["img_name"], g["face_count"]) for g in groups] == [
        ("Annie", 1),
        ("ann", 1),
        ("Ann", 2),
        ("Bob", 1),
    ]
    assert set(groups[0]) == {"img_name", "face_count", "cover_id", "last_created_at"}
    assert isinstance(groups[0]["last_created_at"], str)
    ann = client.list_embeddings({}, limit=None, name_exact="Ann")[1]
    assert groups[2]["cover_id"] == max(r["id"] for r in ann)
    people, faces, page = client.list_people_groups({}, limit=2, offset=2)
    assert (people, faces) == (4, 5) and [g["img_name"] for g in page] == ["Ann", "Bob"]


def test_list_people_groups_dates_a_person_by_the_cover_face(client):
    client.insert_embeddings(_named("Ann", "Ann"))
    client.conn.execute("UPDATE embeddings SET created_at = '2030-01-01 00:00:00' WHERE id = 1")
    client.conn.execute("UPDATE embeddings SET created_at = '2020-01-01 00:00:00' WHERE id = 2")
    group = client.list_people_groups({})[2][0]
    assert (group["cover_id"], group["last_created_at"]) == (2, "2020-01-01 00:00:00")


def test_list_people_groups_filters_faces_and_search(client):
    client.insert_embeddings(
        _named("Ann", "Bob") + [_record(9, model_name="VGG-Face", img_name="Ann")]
    )
    people, faces, groups = client.list_people_groups({"model_name": "VGG-Face"})
    assert (people, faces, groups[0]["face_count"]) == (1, 1, 1)
    assert client.list_people_groups({}, name_contains="an")[:2] == (1, 2)
    assert client.list_people_groups({}, name_contains="zz") == (0, 0, [])


@pytest.mark.parametrize("name", ["50%", "a_b", "Tom & Jo", "Zoë"])
def test_name_exact_matches_only_that_name(client, name):
    client.insert_embeddings(_named(name, name + "x", "500", "axb", name.upper() + "!"))
    total, rows = client.list_embeddings({}, name_exact=name)
    assert total == 1 and rows[0]["img_name"] == name


@pytest.mark.parametrize(
    "read, between",
    [
        (lambda c: c.list_embeddings({}), "SELECT id, img_name"),
        (lambda c: c.list_people_groups({}), "SELECT g.img_name"),
    ],
)
def test_count_and_rows_come_from_one_snapshot(client, read, between):
    client.insert_embeddings(_named("Ann"))
    path = client.conn.execute("PRAGMA database_list").fetchone()[2]
    wrote = []

    def write_from_elsewhere(statement):
        if statement.startswith(between) and not wrote:
            other = sqlite3.connect(path, timeout=0)
            try:
                other.execute("UPDATE embeddings SET img_name = 'Bob'")
                other.commit()
                wrote.append(True)
            except sqlite3.OperationalError:
                wrote.append(False)
            finally:
                other.close()

    client.conn.set_trace_callback(write_from_elsewhere)
    read(client)
    client.conn.set_trace_callback(None)
    assert wrote == [False]
    assert not client.conn.in_transaction
