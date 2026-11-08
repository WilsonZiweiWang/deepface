# 3rd party dependencies
import numpy as np
import pytest

faiss = pytest.importorskip("faiss")

# project dependencies
from deepface.modules import datastore
from deepface.modules.database.sqlite import SqliteClient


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
def db_path(tmp_path):
    return str(tmp_path / "deepface.db")


@pytest.fixture
def client(db_path):
    db_client = SqliteClient(connection_details=db_path)
    yield db_client
    db_client.close()


def build(db_path):
    datastore.build_index(
        model_name="Facenet",
        detector_backend="opencv",
        database_type="sqlite",
        connection_details=db_path,
    )


def load_index(client):
    index_bytes = client.get_embeddings_index(
        model_name="Facenet", detector_backend="opencv", aligned=True, l2_normalized=False
    )
    return faiss.deserialize_index(np.frombuffer(index_bytes, dtype=np.uint8))


def test_build_index_after_delete_rebuilds_from_scratch(db_path, client):
    client.insert_embeddings([_record(i) for i in range(3)])
    build(db_path)
    first_id = client.list_embeddings({}, limit=None)[1][-1]["id"]
    client.delete_embeddings(ids=[first_id])
    build(db_path)
    index = load_index(client)
    assert index.ntotal == 2
    stored_ids = {r["id"] for r in client.list_embeddings({}, limit=None)[1]}
    assert set(faiss.vector_to_array(index.id_map)) == stored_ids


def test_build_index_after_deleting_everything_writes_empty_index(db_path, client):
    client.insert_embeddings([_record(i) for i in range(2)])
    build(db_path)
    client.delete_embeddings(img_name="img0.jpg")
    client.delete_embeddings(img_name="img1.jpg")
    build(db_path)  # must not raise
    assert load_index(client).ntotal == 0


def test_build_index_with_no_index_and_no_embeddings_still_raises(db_path):
    with pytest.raises(ValueError, match="No embeddings found"):
        build(db_path)
