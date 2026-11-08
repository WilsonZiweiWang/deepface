# DeepFace Studio Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build DeepFace Studio, a React app at `D:\deepface-studio` that drives the local DeepFace API on every page of the Claude Design canvas, plus the API endpoints it needs on branch `studio-api` in `D:\deepface`.

**Architecture:** The backend part comes first: new `Database` methods implemented for SQLite, two fixes in `datastore.py`, a new Flask blueprint `studio` holding seven routes, and `faiss-cpu` added to the image. The frontend is a Vite single-page app. A typed `fetch` client, a Zustand settings store and an app-wide request lock sit under TanStack Query. Pages are built from 14 hand-made Tailwind components. Docker serves it from nginx on `127.0.0.1:8080`. Playwright runs against a throwaway API container on `127.0.0.1:5006`.

**Tech Stack:**
- Backend: Python (3.8 in the image, 3.10 in `.venv`), Flask, SQLite, faiss-cpu, OpenCV, pytest.
- Frontend: Vite, React 18, TypeScript strict, React Router 6, TanStack Query 5, Zustand 5, Tailwind CSS 4.
- Fonts: Fontsource.
- Tests: Vitest, React Testing Library, MSW 2 and Playwright.
- Hosting: nginx:alpine.

**Spec:** `D:\deepface\docs\superpowers\specs\2026-11-07-deepface-studio-design.md`. Read it before any task: the spec decides behaviour and the canvas decides look. API response shapes are in `D:\deepface-react-ui\DEEPFACE_API.md`.

**Canvas files** are the visual reference, read-only. The source is `C:\Users\wilso\AppData\Local\Temp\claude\94d3f062fb9cf2d3\60fe7dc5-40c0-4fa5-a806-2fefa5d129a0\scratchpad\artifact-files\06991348-27ff-46f5-8e09-529e26cc1ca8\project\`. Task F1 copies them into `D:\deepface-studio\design\`. They contain:
- one `.dc.html` file per artboard
- `studio.css`
- `ds/commons/tokens.json`
- `ds/commons/components/bundle.css`

## Global Constraints

**Repos and git**
- **Backend** work happens on branch `studio-api` in `D:\deepface`. Never push. `origin` is the owner's fork, and pushing happens only when the owner asks.
- **Frontend** work happens in a new git repo at `D:\deepface-studio`, branch `main`.
- **Commit trailers.** Every commit message ends with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

**Backend code**
- **Python 3.8 compatibility.** The API image is `python:3.8.12-slim`. Use `typing` generics (`List`, `Dict`, `Optional`, `Tuple`), with no `X | Y`, no `match` and no `list[int]`.
- **Lint.** Changed backend files keep pylint at 10/10 and pass mypy with the repo's `mypy.ini`.
- **Interpreter.** Run backend tests with `D:\deepface\.venv\Scripts\python.exe` from `D:\deepface\tests\unit`, as in `Makefile`.
- **Error bodies.** Errors use the existing shapes: `{"error": "<message>"}` for 400, 404, 500 and 501, and `{"message": "Invalid or missing authentication token"}` for 401.
- **501 text** is exactly `"<database_type> does not support this endpoint yet"`, for example `"sqlite does not support this endpoint yet"`.
- **No database migration.** Don't change the `embeddings` or `embeddings_index` tables.

**Frontend settings defaults**, stored in `localStorage` under the key `deepface-studio:settings`:

| Setting | Default |
|---|---|
| `apiUrl` | `http://localhost:5005` |
| `token` | `""` |
| `model` | `VGG-Face` |
| `detector` | `yunet` |
| `metric` | `cosine` |
| `align` | `true` |
| `enforceUpload` | `true` |
| `enforceWebcam` | `false` |
| `antiSpoofing` | `false` |
| `resize` | `true` |
| `maxEdge` | `1280` |
| `jpegQuality` | `0.9` |
| `showGender` | `true` |
| `showRace` | `false` |
| `theme` | `system` |

**Frontend behaviour**
- **`l2_normalize`** is always sent as `false`, and `l2_normalized=false` is used for index and people filters. Settings has no L2 option.
- **Booleans** go to the API as JSON `true`/`false`, never as strings. Every POST body is JSON.
- **Timings:**
  - Progress notices appear at **10 s** and **60 s**.
  - The health check is `GET /` every **30 s** with a **5 s** timeout.
  - The People directory loads **50** rows per page.
- **Copy** comes verbatim from the artboard files in `design/`, except where the spec changes it. The spec fixes these strings:
  - The status pill reads `Busy · <task> · m:ss`.
  - The Unreachable screen names `D:\deepface` and `docker compose up -d`.
  - The responsible-display label reads `Model estimates of appearance, not identity`.
- **Nothing loads from the internet at runtime.** Fonts come from `@fontsource*` packages and icons are inline SVG. There is no CDN, no Google Fonts and no icon library.
- **Line endings.** `.gitattributes` in `D:\deepface-studio` sets `* text=auto eol=lf`.
- **Docker publishing.** Containers publish on `127.0.0.1` only.
- **Old UI.** Leave `deepface_react_ui_container` (port 3000) alone.

## Review Focus

1. **Delete every face for a setting, then press Rebuild index.** Today `build_index` raises "No embeddings found", so the index stays stale forever. Expected: it writes an empty index, and the status reads not stale. Test in Task B2.
2. **Error bodies that aren't `{"error": ...}`.** Image-parsing failures return `{"exception": ...}`, a 401 returns `{"message": ...}`, and a crashed gunicorn returns HTML. Expected: each shows a plain message, never `[object Object]` or a blank panel. Test in Task F1.
3. **Names containing `%`, `_` or non-ASCII characters** in the People search. SQL `LIKE` treats `%` and `_` as wildcards. Expected: the search matches them literally. Test in Task B1.
4. **Boolean query strings** on `GET /people` and `GET /index/status` (`aligned=false`, `aligned=0`, `aligned=yes`). Python's `bool("false")` is `True`. Expected: `false` and `0` filter for not-aligned, and anything else returns 400. Test in Task B3.
5. **Deleting the only row on the last directory page.** Expected: the directory steps back one page instead of showing an empty page with no way back. Test in Task F9.

---

## File map

**Backend (`D:\deepface`)**

| File | Change |
|---|---|
| `deepface/modules/database/types.py` | Add `EmbeddingFilters` and four methods that raise `NotImplementedError` |
| `deepface/modules/database/sqlite.py` | Implement the four methods |
| `deepface/modules/datastore.py` | `build_index` full and empty rebuild; ANN search drops missing ids and keeps empty groups |
| `deepface/api/src/modules/studio/__init__.py` | New, empty |
| `deepface/api/src/modules/studio/routes.py` | New blueprint `studio_blueprint` with seven routes |
| `deepface/api/src/modules/studio/service.py` | New: database access, weights catalog, thumbnails, index status, extract_faces |
| `deepface/api/src/app.py` | Register `studio_blueprint` with the same `variables` and `container` injection |
| `requirements_local` | Uncomment `faiss-cpu==1.7.3` |
| `tests/unit/test_sqlite_studio.py` | New |
| `tests/unit/test_index_rebuild.py` | New |
| `tests/unit/test_faiss_missing_neighbours.py` | Add two tests |
| `tests/unit/test_api_studio.py` | New |

**Frontend (`D:\deepface-studio`), with tests next to the code they test (`*.test.ts(x)`)**

```
package.json  vite.config.ts  tsconfig.json  index.html  .gitattributes  .gitignore
Dockerfile  nginx.conf  compose.yaml  compose.e2e.yaml  playwright.config.ts
design/                         canvas copy (reference only, not imported)
e2e/  *.spec.ts  fixtures/{img1.jpg,img2.jpg,couple.jpg}  global-setup.ts  global-teardown.ts
src/main.tsx  src/App.tsx       router + providers
src/styles/index.css            tailwind import, @theme, .t-light/.t-dark variables, @fontsource imports
src/api/client.ts               apiRequest, ApiError
src/api/types.ts                request/response types
src/api/endpoints.ts            one function per endpoint
src/state/settings.ts           useSettings (persisted)
src/state/requestLock.ts        useRequestLock
src/state/health.ts             useHealth
src/state/useJob.ts             useJob (lock + timer + notices + cancel)
src/lib/errors.ts               fixesFor
src/lib/image.ts                fitWithin, cropRect, prepareImage, cropFace
src/lib/format.ts               formatElapsed, pct
src/components/icons.tsx
src/components/shell/{AppShell,Sidebar,TabBar,ApiStatusPill,Unreachable}.tsx
src/components/{ImageInput,FaceOverlay,FaceResultCard,VerdictBanner,DistanceGauge,ScoreBar,
  MatchRow,FaceGroup,AdvancedPanel,RunButton,ProgressNotice,ErrorPanel,RawResponseDrawer,
  Toast,Segmented,Thumbnail,ConfirmDialog}.tsx
src/pages/{Home,Analyze,Compare,Identify,Embeddings,Settings}.tsx
src/pages/people/{People,EnrollCard,Directory,IndexCard}.tsx
src/test/{setup.ts,server.ts,handlers.ts,render.tsx}
```

---

## Part 1: Backend (`D:\deepface`, branch `studio-api`)

### Task B1: Database methods for listing, deleting, faces and index info

**Files:**
- Modify: `deepface/modules/database/types.py`, appending after `upsert_embeddings_index`
- Modify: `deepface/modules/database/sqlite.py`, appending to `SqliteClient`
- Test: `tests/unit/test_sqlite_studio.py`

**Interfaces:**
- Produces, in `types.py`:
  ```python
  class EmbeddingFilters(TypedDict, total=False):
      model_name: str
      detector_backend: str
      aligned: bool
      l2_normalized: bool

  # methods on Database, each raising NotImplementedError(f"{self.__class__.__name__} ...")
  def list_embeddings(self, filters: EmbeddingFilters, name_contains: Optional[str] = None,
                      limit: Optional[int] = 50, offset: int = 0) -> Tuple[int, List[Dict[str, Any]]]
  def delete_embeddings(self, ids: Optional[List[int]] = None, img_name: Optional[str] = None,
                        filters: Optional[EmbeddingFilters] = None) -> int
  def fetch_face(self, identity_id: int) -> Optional[Tuple[bytes, List[int]]]
  def get_index_info(self, model_name: str, detector_backend: str, aligned: bool,
                     l2_normalized: bool) -> Optional[Dict[str, Any]]
  ```
- **`list_embeddings`** returns `(total, rows)`, newest first (`ORDER BY id DESC`). `limit=None` returns every row. Each row has exactly the keys `id`, `img_name`, `model_name`, `detector_backend`, `aligned` (bool), `l2_normalized` (bool), `face_shape` (`List[int]`, parsed from JSON) and `created_at` (str).
- **`name_contains`** is a case-insensitive substring match: `LIKE ? ESCAPE '\'`, with `\`, `%` and `_` escaped in the value.
- **`delete_embeddings`** takes exactly one of `ids` or `img_name`, otherwise it raises `ValueError("Provide exactly one of ids or img_name")`. `img_name` is an exact match, and `filters` narrows it further. It returns the number of rows deleted.
- **`fetch_face`** returns `(float32 bytes, shape)`, or `None` if the id doesn't exist.
- **`get_index_info`** returns `{"index_data": bytes, "updated_at": str}`, or `None` if there is no index.

- [ ] **Step 1: Prepare the venv.** Run `D:\deepface\.venv\Scripts\python.exe -m pip install pytest faiss-cpu`. The venv has numpy 2.2.6, so pip picks a faiss-cpu build that supports numpy 2. Expected: `python -c "import faiss, pytest"` exits with code 0.

- [ ] **Step 2: Write the failing tests** in `tests/unit/test_sqlite_studio.py`. Use the `_record(seed, model_name="Facenet", img_name=None)` helper pattern from `test_sqlite_database.py`, with `face = rng.random((8, 8, 3))`, and a `client` fixture on `tmp_path / "deepface.db"`.

```python
def test_list_embeddings_filters_and_pages(client):
    client.insert_embeddings([_record(i) for i in range(3)] + [_record(9, model_name="VGG-Face")])
    total, rows = client.list_embeddings({"model_name": "Facenet"}, limit=2, offset=0)
    assert total == 3
    assert [r["img_name"] for r in rows] == ["img2.jpg", "img1.jpg"]
    assert set(rows[0]) == {"id", "img_name", "model_name", "detector_backend", "aligned",
                            "l2_normalized", "face_shape", "created_at"}
    assert rows[0]["aligned"] is True and rows[0]["face_shape"] == [8, 8, 3]
    total, rows = client.list_embeddings({"model_name": "Facenet"}, limit=2, offset=2)
    assert total == 3 and [r["img_name"] for r in rows] == ["img0.jpg"]
    assert client.list_embeddings({}, limit=None)[0] == 4 and len(client.list_embeddings({}, limit=None)[1]) == 4

def test_list_embeddings_name_contains_is_literal(client):
    client.insert_embeddings([_record(1, img_name="50%_off"), _record(2, img_name="500 off"),
                              _record(3, img_name="Zoë")])
    names = lambda q: sorted(r["img_name"] for r in client.list_embeddings({}, name_contains=q)[1])
    assert names("%") == ["50%_off"]
    assert names("_") == ["50%_off"]
    assert names("zo") == ["Zoë"]
    assert names("off") == ["50%_off", "500 off"]

def test_delete_embeddings_by_id_and_by_name(client):
    client.insert_embeddings([_record(i) for i in range(3)] + [_record(5, img_name="img1.jpg", model_name="VGG-Face")])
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
    np.testing.assert_array_equal(np.frombuffer(data, dtype=np.float32).reshape(shape),
                                  record["face"].astype(np.float32))
    assert client.fetch_face(999) is None

def test_get_index_info(client):
    assert client.get_index_info("Facenet", "opencv", True, False) is None
    client.upsert_embeddings_index("Facenet", "opencv", True, False, b"abc")
    info = client.get_index_info("Facenet", "opencv", True, False)
    assert info["index_data"] == b"abc" and isinstance(info["updated_at"], str)

def test_base_database_methods_raise_not_implemented():
    # a minimal Database subclass implementing only the abstract methods
    ...  # call each of the four new methods and assert pytest.raises(NotImplementedError)
```

- [ ] **Step 3: Run the tests to verify they fail.** Run `cd tests/unit && ../../.venv/Scripts/python.exe -m pytest test_sqlite_studio.py -v`. Expected: FAIL with `AttributeError: 'SqliteClient' object has no attribute 'list_embeddings'`.

- [ ] **Step 4: Implement** `EmbeddingFilters`, the four ABC methods and the four `SqliteClient` methods with the signatures above. Build the `WHERE` clause from a single private helper, `_where(filters) -> Tuple[str, List[Any]]`, that the list and delete methods share. Booleans are stored as `int`.

- [ ] **Step 5: Run the tests to verify they pass.** Run the same command, plus `test_sqlite_database.py`. Expected: all PASS.

- [ ] **Step 6: Commit.**
```bash
git add deepface/modules/database/types.py deepface/modules/database/sqlite.py tests/unit/test_sqlite_studio.py
git commit -m "feat(db): list, delete, fetch_face and index info for SQLite"
```

### Task B2: Index rebuilds after deletes; Fast search drops deleted ids and keeps unmatched faces

**Files:**
- Modify: `deepface/modules/datastore.py`, in `build_index` (~lines 840–997) and the ANN branch of `search` (~lines 382–447)
- Test: `tests/unit/test_index_rebuild.py`, plus additions to `tests/unit/test_faiss_missing_neighbours.py`

**Interfaces:**
- Consumes: `SqliteClient.delete_embeddings`, `list_embeddings` (Task B1)
- Produces: no new names. The `build_index(...)` and `search(...)` signatures don't change.

**Behaviour to implement:**
- **Deleted ids in the index.** In `build_index`, an existing index may hold ids that aren't in `source_embeddings` (`indexed_ids - stored_ids` is not empty). In that case, throw the index away and rebuild from all source embeddings (`index = None`, `indexed_embeddings = set()`).
- **No stored embeddings.** If `source_embeddings` is empty and an index exists, upsert an empty `IndexIDMap(IndexHNSWFlat(index.d, max_neighbors_per_node))` and return. If there's no index, keep raising the current `ValueError`.
- **ANN search.** After `search_by_id`, drop instances whose id isn't in the returned mapping.
- **Unmatched faces.** Replace `if len(instances) == 0: continue` with appending an empty list. Call `search_by_id` only when `instances` isn't empty.
- **Columns for empty results.** Define `columns` for the ANN branch too, so empty DataFrames keep their columns: the instance keys plus `img_name`. Today `columns` is defined only in the exact branch.

- [ ] **Step 1: Write the failing tests.**

`tests/unit/test_index_rebuild.py` (`faiss = pytest.importorskip("faiss")`). Use a real `SqliteClient` on `tmp_path`, call `datastore.build_index(model_name="Facenet", detector_backend="opencv", database_type="sqlite", connection_details=path)`, and read the index back with `faiss.deserialize_index(np.frombuffer(client.get_embeddings_index(...), dtype=np.uint8))`.

```python
def test_build_index_after_delete_rebuilds_from_scratch(db_path, client):
    client.insert_embeddings([_record(i) for i in range(3)])
    build(db_path)
    first_id = client.list_embeddings({}, limit=None)[1][-1]["id"]
    client.delete_embeddings(ids=[first_id])
    build(db_path)
    index = load_index(client)
    assert index.ntotal == 2
    assert set(faiss.vector_to_array(index.id_map)) == {r["id"] for r in client.list_embeddings({}, limit=None)[1]}

def test_build_index_after_deleting_everything_writes_empty_index(db_path, client):
    client.insert_embeddings([_record(i) for i in range(2)])
    build(db_path)
    client.delete_embeddings(img_name="img0.jpg"); client.delete_embeddings(img_name="img1.jpg")
    build(db_path)                       # must not raise
    assert load_index(client).ntotal == 0

def test_build_index_with_no_index_and_no_embeddings_still_raises(db_path):
    with pytest.raises(ValueError, match="No embeddings found"):
        build(db_path)
```

Add to `test_faiss_missing_neighbours.py`, reusing its MagicMock storage setup:

```python
def test_ann_search_drops_ids_missing_from_database(monkeypatch):
    # index holds 42 and 7; storage.search_by_id returns only id 42
    # similarity_search=True, k=None, return_type="dict"
    assert [m["id"] for m in results[0]] == [42]

def test_ann_search_keeps_empty_group_for_unmatched_face(monkeypatch):
    # represent returns two faces: [1.0, 0.0] (matches 42) and [-1.0, 0.0] (matches nothing)
    # similarity_search=False, default return type (DataFrames)
    assert len(frames) == 2
    assert frames[0]["id"].tolist() == [42]
    assert frames[1].empty and "distance" in frames[1].columns
```

- [ ] **Step 2: Run the tests to verify they fail.** Run `../../.venv/Scripts/python.exe -m pytest test_index_rebuild.py test_faiss_missing_neighbours.py -v`. Expected:
  - `ntotal == 3` fails, because deleted ids are kept.
  - The empty-index test fails with "No embeddings found".
  - The ANN tests fail: `len(frames) == 1`, and the stale id comes back with `img_name` None.

- [ ] **Step 3: Implement** the behaviour above in `datastore.py`.

- [ ] **Step 4: Run the tests to verify they pass.** Run the same command, plus `test_sqlite_database.py test_find.py -k "not api"`. Expected: all PASS, and the existing `test_ann_search_omits_missing_neighbours` still passes.

- [ ] **Step 5: Commit.**
```bash
git add deepface/modules/datastore.py tests/unit/test_index_rebuild.py tests/unit/test_faiss_missing_neighbours.py
git commit -m "fix(index): rebuild after deletes, keep unmatched faces in fast search"
```

### Task B3: Studio API routes

**Files:**
- Create: `deepface/api/src/modules/studio/__init__.py`, `routes.py`, `service.py`
- Modify: `deepface/api/src/app.py`, importing `studio_blueprint`, injecting `variables` and `container` the same way, and `app.register_blueprint(studio_blueprint)`
- Test: `tests/unit/test_api_studio.py`

**Interfaces:**
- Consumes: the Task B1 methods; `folder_utils.get_deepface_home()`; `backend_utils.get_backend_engine()`; `DeepFace.extract_faces`; `service.to_native` from `core/service.py`.
- Produces: the HTTP contract in the spec's "New API endpoints" table, with these refinements:
  - **`GET /index/status`** returns `{exists, built_at, indexed_count, stored_count, stale, changes}`.
    - `changes` is the size of the symmetric difference between the indexed ids (`faiss.vector_to_array(index.id_map)`) and the stored ids.
    - `stale` is `changes > 0`.
    - This is my call: the spec's count comparison misses "delete one, enroll one", where the counts match but the index is stale.
    - With no index: `exists=False`, `built_at=None`, `indexed_count=0`, and `stale` is true when anything is stored.
  - **Query booleans** are parsed by `parse_bool_arg(value: Optional[str], name: str) -> Optional[bool]`. It accepts `true`, `false`, `1` and `0`, case-insensitive. Anything else returns 400 `{"error": "<name> must be true or false"}`.
  - **`limit`** must be an integer from 0 to 500 and **`offset`** must be 0 or more; anything else returns 400.
  - **`GET /people/<int:id>/thumbnail`:**
    - Scaling: a face with values within [0, 1] is multiplied by 255; any other range is min–max scaled. The result is clipped and cast to `uint8`.
    - Encoding: `cv2.imencode(".png", ...)` with no channel swap, since stored faces are already BGR.
    - Response: `Response(bytes, mimetype="image/png")` with `Cache-Control: private, max-age=86400`.
  - **`GET /config`.** `models_downloaded` lists catalog names whose weight file exists in `<get_deepface_home()>/.deepface/weights`, in catalog order. The catalog is `WEIGHTS_CATALOG: List[Tuple[str, str]]` in `service.py`, mapping display name to file-name prefix. It covers at least:
    - `("VGG-Face","vgg_face_weights")`, `("Facenet","facenet_weights")`, `("Facenet512","facenet512_weights")` and `("ArcFace","arcface_weights")`
    - `("yunet","face_detection_yunet")` and `("opencv","haarcascade_frontalface_default")`
    - `("Age","age_model_weights")`, `("Gender","gender_model_weights")`, `("Emotion","facial_expression_model_weights")` and `("Race","race_model_single_batch")`
    - the other models and detectors, with prefixes read from their loader modules in `deepface/models/`
  - **`POST /extract_faces`** returns each face without its `face` key, passed through `to_native`.
  - **501.** Each route catches `NotImplementedError` and returns 501 with the Global Constraints text. Other exceptions follow the existing pattern: 400 `{"error": f"... {err} - {traceback}"}`.
  - **Database clients** are opened per request with `database_inventory[variables.database_type]["client"](connection_details=variables.conection_details)` and closed in `finally`.

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_api_studio.py`.
  - Skip the module if flask isn't installed (`pytest.importorskip("flask")`).
  - Use an `api` fixture with `monkeypatch`:
    - Set `DEEPFACE_DATABASE_TYPE=sqlite`, `DEEPFACE_SQLITE_PATH=<tmp>/faces.db` and `DEEPFACE_HOME=<tmp>/home`.
    - Create the fake weight files `vgg_face_weights.onnx` and `face_detection_yunet_2023mar.onnx`.
    - Delete `DEEPFACE_AUTH_TOKEN` and `DEEPFACE_CONNECTION_DETAILS`.
    - Return `create_app().test_client()`, plus `seed_client`, a `SqliteClient` on the same file that seeds three `Facenet`/`opencv` records with the `_record` helper from Task B1.

```python
def test_config(api):
    body = api.get("/config").get_json()
    assert set(body) == {"version", "backend_engine", "database_type", "auth_enabled", "models_downloaded"}
    assert body["database_type"] == "sqlite" and body["auth_enabled"] is False
    assert body["models_downloaded"] == ["VGG-Face", "yunet"]
    assert "faces.db" not in api.get("/config").get_data(as_text=True)

def test_people_list(api):
    body = api.get("/people?limit=2").get_json()
    assert body["total"] == 3 and len(body["people"]) == 2
    assert api.get("/people?aligned=0").get_json()["total"] == 0
    assert api.get("/people?aligned=TRUE&model_name=Facenet").get_json()["total"] == 3
    r = api.get("/people?aligned=yes"); assert r.status_code == 400
    assert r.get_json() == {"error": "aligned must be true or false"}
    assert api.get("/people?limit=-1").status_code == 400

def test_delete_face_and_person(api):
    ids = [p["id"] for p in api.get("/people").get_json()["people"]]
    assert api.delete(f"/people/{ids[0]}").get_json() == {"deleted": 1}
    assert api.delete(f"/people/{ids[0]}").status_code == 404
    assert api.delete("/people?img_name=img1.jpg").get_json() == {"deleted": 1}
    assert api.delete("/people").status_code == 400

def test_thumbnail(api):
    identity = api.get("/people").get_json()["people"][0]["id"]
    r = api.get(f"/people/{identity}/thumbnail")
    assert r.status_code == 200 and r.mimetype == "image/png"
    img = cv2.imdecode(np.frombuffer(r.data, np.uint8), cv2.IMREAD_UNCHANGED)
    assert img.shape == (8, 8, 3) and img.dtype == np.uint8
    assert api.get("/people/99999/thumbnail").status_code == 404

def test_index_status_lifecycle(api):        # pytest.importorskip("faiss") inside
    q = "/index/status?model_name=Facenet&detector_backend=opencv&aligned=true&l2_normalized=false"
    s = api.get(q).get_json()
    assert s == {"exists": False, "built_at": None, "indexed_count": 0, "stored_count": 3, "stale": True, "changes": 3}
    build = {"model_name": "Facenet", "detector_backend": "opencv", "align": True, "l2_normalize": False}
    assert api.post("/build/index", json=build).status_code == 200
    s = api.get(q).get_json(); assert s["exists"] and not s["stale"] and s["indexed_count"] == 3
    api.delete("/people?img_name=img0.jpg"); seed_client.insert_embeddings([_record(7)])   # counts equal again
    s = api.get(q).get_json(); assert s["stale"] and s["changes"] == 2
    api.post("/build/index", json=build)
    assert api.get(q).get_json()["stale"] is False

def test_extract_faces_strips_pixels(api, monkeypatch):
    calls = {}
    def fake(**kw):
        calls.update(kw)
        return [{"face": np.zeros((2, 2, 3)), "facial_area": {"x": 1, "y": 2, "w": 3, "h": 4}, "confidence": 0.9}]
    monkeypatch.setattr(studio_service.DeepFace, "extract_faces", fake)
    body = api.post("/extract_faces", json={"img": "x", "detector_backend": "yunet", "enforce_detection": False}).get_json()
    assert body == {"results": [{"facial_area": {"x": 1, "y": 2, "w": 3, "h": 4}, "confidence": 0.9}]}
    assert calls["enforce_detection"] is False and calls["detector_backend"] == "yunet"

@pytest.mark.parametrize("method,path", [("get", "/config"), ("get", "/people"), ("delete", "/people/1"),
    ("delete", "/people?img_name=a"), ("get", "/people/1/thumbnail"), ("get", "/index/status"),
    ("post", "/extract_faces")])
def test_new_routes_require_auth(auth_api, method, path):     # auth_api: same, DEEPFACE_AUTH_TOKEN=secret
    assert getattr(auth_api, method)(path).status_code == 401
    assert getattr(auth_api, method)(path, headers={"Authorization": "Bearer secret"}).status_code != 401

def test_unsupported_database_returns_501(api, monkeypatch):
    monkeypatch.setattr(SqliteClient, "list_embeddings", lambda *a, **k: (_ for _ in ()).throw(NotImplementedError()))
    r = api.get("/people")
    assert r.status_code == 501 and r.get_json() == {"error": "sqlite does not support this endpoint yet"}
```

- [ ] **Step 2: Run the tests to verify they fail.** Run `../../.venv/Scripts/python.exe -m pytest test_api_studio.py -v`. Expected: 404s from Flask on every new route.

- [ ] **Step 3: Implement** `service.py` (the functions behind each route, plus `WEIGHTS_CATALOG` and `parse_bool_arg`), then `routes.py` (thin handlers that check auth first) and register the blueprint in `app.py`.

- [ ] **Step 4: Run the tests to verify they pass.** Run the same command, plus `test_api.py -k "register or search or build"` to check the existing routes. Expected: all PASS.

- [ ] **Step 5: Lint.** Run `../../.venv/Scripts/python.exe -m pip install pylint mypy`, then from the repo root `.venv/Scripts/python.exe -m pylint deepface/api/src/modules/studio deepface/modules/database/sqlite.py deepface/modules/database/types.py deepface/modules/datastore.py` and `.venv/Scripts/python.exe -m mypy deepface/api/src/modules/studio deepface/modules/database`. Expected: pylint 10.00/10, and mypy reports no new errors in these files.

- [ ] **Step 6: Commit.**
```bash
git add deepface/api/src/modules/studio deepface/api/src/app.py tests/unit/test_api_studio.py
git commit -m "feat(api): people, thumbnail, index status, config and extract_faces routes"
```

### Task B4: faiss in the image; rebuild and smoke-test the live API

**Files:**
- Modify: `requirements_local`, changing `# faiss-cpu==1.7.3` to `faiss-cpu==1.7.3`. Version 1.7.3 has Python 3.8 wheels and works with the image's numpy 1.22.3.

- [ ] **Step 1: Uncomment the line.**
- [ ] **Step 2: Rebuild and restart the API.** Run `cd /d/deepface && docker compose build deepface && docker compose up -d deepface` in the background; it takes several minutes. Expected: the container `deepface` is `Up`.
- [ ] **Step 3: Smoke-test against the live data.** These calls only read:
  - `curl -s 127.0.0.1:5005/config` shows `"database_type": "sqlite"` and includes `"VGG-Face"` and `"yunet"`.
  - `curl -s "127.0.0.1:5005/people?limit=1"` shows `"total": 303`.
  - `curl -s "127.0.0.1:5005/index/status?model_name=VGG-Face&detector_backend=yunet&aligned=true&l2_normalized=false"` shows `"exists": false` and `"stored_count": 303`.
  - `docker exec deepface python -c "import faiss; print(faiss.__version__)"` prints `1.7.3`.
  - Don't call `/build/index` or any DELETE on the live API.
- [ ] **Step 4: Commit.**
```bash
git add requirements_local
git commit -m "build: install faiss-cpu in the API image"
```

---

## Part 2: Frontend (`D:\deepface-studio`)

### Task F1: Scaffold, test harness and API client

**Files:**
- Create: `package.json`, `vite.config.ts`, `tsconfig.json`, `index.html`, `.gitattributes`, `.gitignore`, `design/` (copied from the canvas source), `e2e/fixtures/` (copied from `D:\deepface\tests\unit\dataset\{img1.jpg,img2.jpg,couple.jpg}`)
- Create: `src/main.tsx`, `src/App.tsx` (placeholder routes), `src/api/client.ts`, `src/api/types.ts`, `src/api/endpoints.ts`, `src/state/settings.ts`, `src/test/{setup.ts,server.ts,handlers.ts,render.tsx}`
- Test: `src/api/client.test.ts`, `src/state/settings.test.ts`

**Interfaces:**
- Produces:
  ```ts
  // settings.ts: Settings has the fields and defaults in Global Constraints
  export type ModelName = 'VGG-Face'|'Facenet'|'Facenet512'|'OpenFace'|'DeepFace'|'DeepID'|'ArcFace'|'Dlib'|'SFace'|'GhostFaceNet'|'Buffalo_L';
  export type DetectorName = 'opencv'|'retinaface'|'mtcnn'|'ssd'|'dlib'|'mediapipe'|'yolov8n'|'yolov11n'|'yunet'|'centerface'|'skip';
  export const DEFAULT_SETTINGS: Settings;
  export const useSettings: UseBoundStore<...>;      // state & { update(p: Partial<Settings>): void; reset(): void }
  export function getSettings(): Settings;           // useSettings.getState() for non-React code

  // client.ts
  export type ApiErrorKind = 'http' | 'network' | 'timeout' | 'aborted';
  export class ApiError extends Error { status: number; kind: ApiErrorKind; detail: string }  // message = plain text
  export function apiRequest<T>(path: string, opts?: {
    method?: 'GET'|'POST'|'DELETE'; body?: unknown; query?: Record<string, string|number|boolean|undefined>;
    signal?: AbortSignal; timeoutMs?: number; as?: 'json'|'blob'|'text' }): Promise<T>;

  // endpoints.ts, each returning Promise<typed response from types.ts>
  health(signal?), getConfig(), analyze(body, signal), verify(body, signal), represent(body, signal),
  register(body, signal), search(body, signal), buildIndex(body, signal), extractFaces(body, signal),
  listPeople(q), deletePerson(id), deletePeopleByName(name, filters), getThumbnail(id) /* Blob */, indexStatus(q)
  ```
- **Base URL and token.** `apiRequest` reads `apiUrl` and `token` from `getSettings()`, trims trailing `/` from the URL, and sends `Authorization: Bearer <token>` only when the token isn't empty.
- **Error messages.** For an HTTP error, `message` is the first of `body.error`, `body.exception` and `body.message` that is a string, cut at the first `" - "`. If there's none, or the body isn't JSON, `message` is `"The API returned <status> <statusText>"` and `detail` is the raw text.
- **Error kinds:**
  - `TypeError` from `fetch` is `network`, with status 0.
  - The `timeoutMs` abort is `timeout`.
  - The caller's own abort is `aborted`.
- **Types.** `types.ts` follows `DEEPFACE_API.md` and the spec's new-endpoint table: `FacialArea`, `AnalyzeFace`, `VerifyResponse`, `SearchMatch`, `RepresentFace`, `PeopleRow`, `PeoplePage`, `IndexStatus`, `ApiConfig` and `ExtractedFace`, plus the query types `PeopleQuery` (`model_name?`, `detector_backend?`, `aligned?`, `l2_normalized?`, `img_name?`, `limit?`, `offset?`) and `IndexQuery` (`model_name`, `detector_backend`, `aligned`, `l2_normalized`).
- **Test helpers.** `src/test/render.tsx` exports `renderWithProviders(ui, { route?: string })`, which wraps a fresh `QueryClient` (retry off) and `MemoryRouter`. `handlers.ts` exports default MSW handlers for every endpoint at `http://localhost:5005`.

- [ ] **Step 1: Scaffold.**
  - Run `git init -b main`.
  - Run `npm create vite@latest . -- --template react-ts` (into the empty folder).
  - Install the runtime packages: `react-router-dom@6 @tanstack/react-query@5 zustand@5 @fontsource/source-sans-3 @fontsource/ibm-plex-mono @fontsource-variable/mona-sans`. If `npm view` finds no Mona Sans package, use the canvas font stack's fallback and note it in the commit.
  - Install the dev packages: `tailwindcss@4 @tailwindcss/vite@4 vitest @vitest/coverage-v8 jsdom @testing-library/react @testing-library/user-event @testing-library/jest-dom msw@2 @playwright/test`.
  - Turn on `"strict": true`.
  - Set `vite.config.ts` `test: { environment: 'jsdom', setupFiles: 'src/test/setup.ts' }`. `setup.ts` starts the MSW server with `onUnhandledRequest: 'error'` and clears `localStorage` after each test.
  - Add the scripts `test` (`vitest run`), `e2e` (`playwright test`), `build` and `preview`.

- [ ] **Step 2: Write the failing tests.**

```ts
// client.test.ts
it('sends JSON booleans and the bearer token', async () => {
  useSettings.getState().update({ token: 'abc' });
  let seen: any; server.use(http.post('http://localhost:5005/analyze', async ({ request }) => {
    seen = { auth: request.headers.get('authorization'), body: await request.json() }; return HttpResponse.json({ results: [] }); }));
  await apiRequest('/analyze', { method: 'POST', body: { align: false } });
  expect(seen).toEqual({ auth: 'Bearer abc', body: { align: false } });
});
it.each([
  [{ error: 'Face could not be detected. - Traceback ...' }, 'Face could not be detected.'],
  [{ exception: "'img' not found in request" }, "'img' not found in request"],
  [{ message: 'Invalid or missing authentication token' }, 'Invalid or missing authentication token'],
])('parses %o', async (body, message) => { /* 400 → rejects with ApiError { kind: 'http', status: 400, message } */ });
it('handles a non-JSON error page', async () => { /* 502 text/html → message 'The API returned 502 Bad Gateway', detail = html */ });
it('classifies network failure, timeout and caller abort', async () => {
  /* HttpResponse.error() → kind 'network', status 0; delay('infinite') + timeoutMs 50 → 'timeout'; controller.abort() → 'aborted' */ });
it('omits Authorization when the token is empty', ...);

// settings.test.ts
it('defaults match the spec', () => expect(getSettings()).toEqual({ apiUrl: 'http://localhost:5005', token: '', model: 'VGG-Face',
  detector: 'yunet', metric: 'cosine', align: true, enforceUpload: true, enforceWebcam: false, antiSpoofing: false,
  resize: true, maxEdge: 1280, jpegQuality: 0.9, showGender: true, showRace: false, theme: 'system' }));
it('persists to localStorage key deepface-studio:settings', ...);
```

- [ ] **Step 3: Run the tests to verify they fail.** Run `npm test`. Expected: FAIL, because the modules can't be resolved.
- [ ] **Step 4: Implement** `settings.ts` (Zustand `persist`), `client.ts`, `types.ts` and `endpoints.ts`.
- [ ] **Step 5: Run the tests to verify they pass.** Run `npm test && npx tsc --noEmit`. Expected: all PASS, 0 type errors.
- [ ] **Step 6: Commit.** Run `git add -A && git commit -m "feat: scaffold Studio with typed API client and settings store"`.

### Task F2: Request lock, jobs and health check

**Files:**
- Create: `src/state/requestLock.ts`, `src/state/useJob.ts`, `src/state/health.ts`, `src/lib/format.ts`
- Test: `src/state/useJob.test.tsx`, `src/state/health.test.tsx`, `src/lib/format.test.ts`

**Interfaces:**
- Consumes: `apiRequest`, `ApiError`, `health()` (Task F1)
- Produces:
  ```ts
  export interface Job { id: string; task: string; route: string; startedAt: number }
  export const useRequestLock: { job: Job|null; draining: boolean;
    acquire(task: string, route: string): string|null;   // null when held or draining
    release(id: string, opts?: { cancelled?: boolean }): void;   // cancelled → draining = true
    clearDraining(): void };
  export function useJob<A, R>(task: string, route: string, fn: (args: A, signal: AbortSignal) => Promise<R>): {
    run(args: A): Promise<void>; cancel(): void;
    status: 'idle'|'running'|'success'|'error'; result: R|undefined; error: ApiError|undefined;
    elapsedMs: number; notice: null|'slow'|'first-run';
    blockedBy: Job|null;          // another page's job, or draining after a cancel
  };
  export type HealthState = 'checking'|'connected'|'busy'|'unreachable';
  export function useHealth(): { state: HealthState; version?: string; retry(): void };  // one poller, mounted in AppShell
  export function formatElapsed(ms: number): string;   // 0 → "0:00", 65_000 → "1:05"
  ```
- **Notices:** `notice` becomes `'slow'` at 10 000 ms and `'first-run'` at 60 000 ms.
- **Cancel** aborts the fetch and releases with `cancelled: true`. The app stays Busy, with `draining` set, until a health check succeeds.
- **Health polling.** `useHealth` polls every 30 000 ms with a 5 000 ms timeout and skips the poll while `job` is held.
  - `timeout` means `busy`, and `network` means `unreachable`.
  - The first check runs on mount.
  - While `draining`, the poll runs every 5 000 ms, and a success calls `clearDraining()`.
  - The version is parsed from the welcome HTML, `v(\d[\w.]*)`.

- [ ] **Step 1: Write the failing tests** (`vi.useFakeTimers({ shouldAdvanceTime: true })`, MSW `delay`).

```ts
it('shows the slow notice at 10 s and the first-run notice at 60 s', async () => {
  /* fn never resolves; advance 9_999 → notice null; 10_000 → 'slow'; 60_000 → 'first-run'; elapsedMs ≈ 60_000 */ });
it('blocks a second job while one runs, then frees it', async () => {
  /* job A on /analyze running → job B (/compare) blockedBy.task === 'Analyze', run() is a no-op; A resolves → B.blockedBy null */ });
it('cancel keeps the app busy until the health check succeeds', async () => {
  /* run, cancel → status 'idle', lock.draining true, B.blockedBy not null; GET / answers → draining false */ });
it('health: timeout → busy, network error → unreachable, 200 → connected with version', ...);
it('health: no poll while a job holds the lock', ...);
it('formatElapsed', () => { expect(formatElapsed(0)).toBe('0:00'); expect(formatElapsed(65_000)).toBe('1:05'); expect(formatElapsed(3_600_000)).toBe('60:00'); });
```

- [ ] **Step 2: Run the tests to verify they fail.** Run `npm test -- src/state src/lib`. Expected: FAIL, because the modules are missing.
- [ ] **Step 3: Implement** the four files with the interfaces above.
- [ ] **Step 4: Run the tests to verify they pass.** Run the same command. Expected: PASS.
- [ ] **Step 5: Commit.** Run `git add -A && git commit -m "feat: app-wide request lock, job timer and health check"`.

### Task F3: Theme, icons, app shell, phone tab bar and Unreachable screen

**Files:**
- Create: `src/styles/index.css`, `src/components/icons.tsx`, `src/components/shell/{AppShell,Sidebar,TabBar,ApiStatusPill,Unreachable}.tsx`
- Modify: `src/App.tsx`, with routes `/`, `/analyze`, `/compare`, `/identify`, `/people`, `/embeddings`, `/settings` inside `AppShell`. Each page is a placeholder `<h1>` until its task.
- Test: `src/components/shell/AppShell.test.tsx`

**Interfaces:**
- Consumes: `useHealth`, `useRequestLock`, `useSettings`, `formatElapsed`
- Produces:
  - `AppShell`, which renders `<Outlet/>`.
  - `Icon` components named after the canvas icons (`IconAnalyze`, `IconCompare`, `IconIdentify`, `IconPeople`, `IconEmbeddings`, `IconSettings`, `IconHome` and the rest the artboards use), each taking `{ size?: 16|20, className? }`.
  - `ApiStatusPill`.
  - `useMediaQuery(query: string): boolean` in `src/lib/useMediaQuery.ts`.

**Look:**
- **Tokens.** `index.css` has `@import "tailwindcss";` and copies the `:root,.t-light` and `.t-dark` variable blocks from `design/studio.css` lines 2–23 verbatim. An `@theme inline` maps them to Tailwind names: `--color-canvas: var(--canvas)` and so on for every colour, `--color-f1…f8`, `--font-display`, `--font-sans`, `--font-mono`, `--radius-sm`, `--radius-lg` and `--shadow-sm`/`--shadow-md`. The Fontsource imports go here too.
- **Theme.** It's applied by putting `t-light` or `t-dark` on `<html>`. `system` follows `prefers-color-scheme` and updates live.
- **Shell.** Sidebar width, nav, `Tools` divider, side-foot, topbar, page padding and max width follow `studio.css` `.shell`, `.side`, `.nav`, `.topbar` and `.page`, rebuilt as Tailwind classes.
- **Under 768 px** the sidebar is hidden and `TabBar` shows Analyze, Compare, Identify, People and More, as in `design/Phone-*.dc.html`. **More** opens a sheet with Home, Embeddings and Settings.
- **Unreachable** (`design/Unreachable.dc.html`) replaces the whole shell when health is `unreachable`. Its copy names `D:\deepface` and `docker compose up -d`, and it has Retry and an API URL field that saves to settings.

- [ ] **Step 1: Write the failing tests.**

```ts
it('renders the nav with Tools divider and marks the current page', /* route '/compare' → link 'Compare' aria-current="page"; 'Embeddings' and 'Settings' come after the 'Tools' caption */);
it('status pill: Connected · v<version>', ...);
it('status pill while a job runs: Busy · Analyze · 0:12, with a spinner on the Analyze nav item', ...);
it('shows the Unreachable screen with the D:\\deepface instructions when the API refuses connections', async () => {
  server.use(http.get('http://localhost:5005/', () => HttpResponse.error()));
  renderWithProviders(<App />);
  expect(await screen.findByText(/D:\\deepface/)).toBeInTheDocument();
  expect(screen.getByText(/docker compose up -d/)).toBeInTheDocument();
  expect(screen.queryByRole('navigation')).not.toBeInTheDocument();
});
it('Retry returns to the app once the API answers', ...);
it('under 768 px shows the tab bar; More opens Home, Embeddings and Settings', /* mock matchMedia */);
it('theme: dark puts t-dark on <html>', ...);
```

- [ ] **Step 2: Run the tests to verify they fail.** Run `npm test -- src/components/shell`. Expected: FAIL.
- [ ] **Step 3: Implement** to the canvas. Check it visually with `npm run dev` against `design/Main.dc.html`, side by side, at 1440 px and 390 px.
- [ ] **Step 4: Run the tests to verify they pass.** Run `npm test && npx tsc --noEmit`. Expected: PASS.
- [ ] **Step 5: Commit** with the message "feat: themed app shell, phone tab bar and unreachable screen".

### Task F4: Shared feedback components

**Files:**
- Create: `src/components/{RunButton,ProgressNotice,ErrorPanel,RawResponseDrawer,Toast,AdvancedPanel,Segmented,ScoreBar,ConfirmDialog}.tsx`, `src/lib/errors.ts`
- Test: `src/lib/errors.test.ts`, `src/components/feedback.test.tsx`

**Interfaces:**
- Consumes: the `useJob` return value, `ApiError`
- Produces:
  ```ts
  RunButton({ job, label, disabledReason?: string })   // shows label | spinner + "Running · m:ss" | blockedBy reason; Cancel while running
  ProgressNotice({ notice })                            // null | 'slow' | 'first-run', copy from design/Analyze-Loading.dc.html
  ErrorPanel({ error: ApiError, onAction?(a: FixAction): void })  // message, ≤3 fixes, "Technical details" <details> with error.detail
  RawResponseDrawer({ data: unknown, open, onClose })   // pretty JSON + Copy
  useToast(): { show(t: { kind: 'ok'|'warn'|'err'; text: string }) }   // err stays until dismissed, others 5 s
  AdvancedPanel({ children, modified: boolean })        // collapsed by default, "modified" dot as on the component sheet
  Segmented<T extends string>({ value, options: {value: T; label: string; disabled?: boolean; title?: string}[], onChange })
  ScoreBar({ label, value /* 0–100 */, dominant?: boolean })
  ConfirmDialog({ title, body, confirmLabel, onConfirm, onCancel })   // native <dialog>, focus trapped, Esc cancels
  // errors.ts
  export type FixAction = { kind: 'route'; to: string } | { kind: 'setting'; patch: Partial<Settings> } | { kind: 'retry' };
  export interface Fix { label: string; action?: FixAction }
  export function fixesFor(err: ApiError): Fix[];
  ```
- **`fixesFor` rules**, checked in order and matched case-insensitively:

  | Condition | Fixes |
  |---|---|
  | `status === 401` | "Set the API token in Settings" (route `/settings`) |
  | `/face could not be detected/` | "Try the retinaface detector" (setting `detector: 'retinaface'`); "Turn off Require a face" (setting `enforceUpload: false`); "Use a clearer, front-facing photo" |
  | `/spoof/` | "The photo looks like a spoof (a photo of a photo or a screen). Use a live photo." |
  | `/no embeddings found/` | "Enroll people first" (route `/people`) |
  | `/no embeddings index found\|must run build_index/` | "Build the fast search index on People" (route `/people`) |
  | `/faiss is not installed/` | "Rebuild the API image in D:\deepface" |
  | `status === 501` | "This database type doesn't support this yet" |
  | `kind === 'network'` | "Check the API is running" (retry) |
  | `kind === 'timeout'` | "The server is busy with another request" (retry) |
  | anything else | `[]` |

- [ ] **Step 1: Write the failing tests:**
  - one `it` per `fixesFor` rule, with the exact labels
  - RunButton shows `disabledReason` and is disabled
  - RunButton running shows `0:12` and a Cancel button
  - ProgressNotice copy for each state
  - ErrorPanel hides the detail until "Technical details" is opened
  - ErrorPanel fix buttons call `onAction`
  - ConfirmDialog: Esc calls `onCancel`
  - error toast stays after 10 s; an ok toast is gone after 5 s
- [ ] **Step 2: Run the tests to verify they fail.** Run `npm test -- src/lib/errors src/components/feedback`. Expected: FAIL.
- [ ] **Step 3: Implement.** Styles follow `.run`, `.prog`, `.err`, `.adv`, `.seg`, `.sbar`, `.toast` and `.drawer` in `design/studio.css` and the Components artboard.
- [ ] **Step 4: Run the tests to verify they pass.** Run the same command. Expected: PASS.
- [ ] **Step 5: Commit** with the message "feat: run button, progress, error panel and shared controls".

### Task F5: ImageInput and image utilities

**Files:**
- Create: `src/lib/image.ts`, `src/components/ImageInput.tsx`
- Test: `src/lib/image.test.ts`, `src/components/ImageInput.test.tsx`

**Interfaces:**
- Consumes: `useSettings` (`resize`, `maxEdge`, `jpegQuality`)
- Produces:
  ```ts
  export interface PreparedImage { src: string /* data URL, or the http(s) URL for URL input */; kind: 'data'|'url';
    name: string; sentWidth: number; sentHeight: number; displayUrl: string }
  export function fitWithin(w: number, h: number, maxEdge: number): { w: number; h: number };   // never upscales
  export function cropRect(area: FacialArea, imgW: number, imgH: number, margin = 0.25): { x: number; y: number; w: number; h: number };
  export async function prepareImage(source: Blob, opts: { resize: boolean; maxEdge: number; quality: number; name: string }): Promise<PreparedImage>;
  export async function cropFace(img: PreparedImage, area: FacialArea, margin?: number): Promise<PreparedImage>;
  export function ImageInput(props: { label: string; value: PreparedImage|null; onChange(v: PreparedImage|null): void;
    source?: 'webcam-allowed'|'upload-only'; slotTag?: string }): JSX.Element;
  ```
- **`prepareImage`** decodes with `createImageBitmap(blob, { imageOrientation: 'from-image' })`, so phone photos aren't sideways. It draws to a canvas at `fitWithin` size and encodes `image/jpeg` at `quality`. With `resize: false` it sends the original size, re-encoded.
- **URL input.** `sentWidth` and `sentHeight` come from loading the URL into an `Image`. If it can't be loaded, they are 0, and overlays are hidden.
- **ImageInput modes.** The Upload, Webcam and URL switch (`design/Components.dc.html` §1) covers every state on the sheet: empty, dragging over, invalid file, URL, webcam live, captured, camera blocked, and loaded.
- **Upload sources:** click, drag-drop, and paste anywhere on the page while the input is the most recently focused one.
- **Accepted types:** `image/jpeg`, `image/png`, `image/webp` and `image/bmp`. Anything else shows the invalid-file state with its name.
- **Webcam:** `getUserMedia({ video: true })`, with one frame on Capture. Stop the stream on capture and on unmount.

- [ ] **Step 1: Write the failing tests.**

```ts
it('fitWithin never upscales and keeps the aspect ratio', () => {
  expect(fitWithin(800, 600, 1280)).toEqual({ w: 800, h: 600 });
  expect(fitWithin(4000, 3000, 1280)).toEqual({ w: 1280, h: 960 });
  expect(fitWithin(3000, 4000, 1280)).toEqual({ w: 960, h: 1280 });
});
it('cropRect adds margin and clamps to the image', () => {
  expect(cropRect({ x: 100, y: 100, w: 100, h: 100 }, 1000, 1000)).toEqual({ x: 75, y: 75, w: 150, h: 150 });
  expect(cropRect({ x: 0, y: 0, w: 100, h: 100 }, 120, 120)).toEqual({ x: 0, y: 0, w: 120, h: 120 });
});
it('rejects a non-image file with the invalid state', /* upload text/plain → text from the "Invalid file" state */);
it('accepts a dropped JPEG and calls onChange', /* stub prepareImage via vi.mock */);
it('shows the camera-blocked state when getUserMedia rejects', ...);
it('URL mode passes the URL through as kind "url"', ...);
```

- [ ] **Step 2: Run the tests to verify they fail.** Run `npm test -- src/lib/image src/components/ImageInput`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run the tests to verify they pass.** Run the same command. Expected: PASS.
- [ ] **Step 5: Commit** with the message "feat: image input with resize, crop, webcam and URL".

### Task F6: Analyze page

**Files:**
- Create: `src/components/FaceOverlay.tsx`, `src/components/FaceResultCard.tsx`, `src/pages/Analyze.tsx`
- Test: `src/pages/Analyze.test.tsx`

**Interfaces:**
- Consumes: `ImageInput`, `prepareImage` output, `useJob`, `RunButton`, `ProgressNotice`, `ErrorPanel`, `AdvancedPanel`, `ScoreBar`, `RawResponseDrawer`, `endpoints.analyze`
- Produces:
  ```ts
  FaceOverlay({ image: PreparedImage; faces: { area: FacialArea; label: string }[]; activeIndex: number|null;
    onActivate(i: number|null): void })   // boxes scaled by displayed/sent size, colour var(--f{n}) cycling 1–8, eye points, Tab-focusable boxes
  FaceResultCard({ index: number; face: AnalyzeFace; active: boolean; showGender: boolean; showRace: boolean; onHover(i|null) })
  ```
- **Request body:**
  ```
  { img, actions, detector_backend: settings.detector,
    enforce_detection: kind === 'webcam' ? settings.enforceWebcam : settings.enforceUpload,
    align, anti_spoofing }
  ```
- **The Estimate checkboxes** (Age, Gender, Emotion, Race) set `actions`. Race is unchecked and hidden unless `showRace` is on. Gender is hidden unless `showGender` is on.
- **Responsible display.** Gender and race blocks carry the label `Model estimates of appearance, not identity` and always show percentages.
- **Results** stay until the next run succeeds or fails. Copy JSON and View raw open the drawer.
- **Advanced** overrides the detector, require-a-face, align and anti-spoofing for this page only, without saving to Settings.

- [ ] **Step 1: Write the failing tests** against the MSW handler. The `analyze` fixture has two faces: `region` `{x:100,y:80,w:120,h:150}` and `{x:400,y:90,w:110,h:140}`, sent at 1280×960.
  - It shows two numbered cards with the age and dominant emotion as percentages.
  - Race isn't requested or shown by default. Assert that the request body's `actions` doesn't contain `"race"`.
  - Turning on `showRace` shows the race bars with the responsible-display label.
  - Hovering card 2 gives box 2 the active state.
  - A box's left position is `100 * displayedWidth / 1280` px. Use a container of known width and the `--scale` style or computed `left`.
  - The no-face error (`design/Analyze-NoFace.dc.html`) shows the three fixes, and "Try the retinaface detector" switches the detector.
  - The 60 s first-run notice appears, using fake timers.
  - While another page's job holds the lock, Run is disabled with the reason.
- [ ] **Step 2: Run the tests to verify they fail.** Run `npm test -- src/pages/Analyze`. Expected: FAIL.
- [ ] **Step 3: Implement** to `design/Analyze.dc.html`, `Analyze-Loading.dc.html`, `Analyze-NoFace.dc.html` and `Phone-Analyze.dc.html`.
- [ ] **Step 4: Run the tests to verify they pass.** Run the same command. Expected: PASS.
- [ ] **Step 5: Commit** with the message "feat: Analyze page with face overlay and result cards".

### Task F7: Compare page

**Files:**
- Create: `src/components/VerdictBanner.tsx`, `src/components/DistanceGauge.tsx`, `src/pages/Compare.tsx`
- Test: `src/pages/Compare.test.tsx`, `src/components/DistanceGauge.test.tsx`

**Interfaces:**
- Consumes: as in Task F6, plus `endpoints.verify`
- Produces:
  ```ts
  DistanceGauge({ distance: number; threshold: number })   // track 0 → 2×threshold, marker clamped to the end, threshold tick at 50 %
  VerdictBanner({ result: VerifyResponse } | { spoof: true })   // 'Same person' | 'Different people' | spoof verdict, confidence %
  ```
- **Request body:** `{ img1, img2, model_name, detector_backend, distance_metric, align, enforce_detection, anti_spoofing }`.
- **Swap** exchanges slots A and B.
- **Face boxes** come from `facial_areas.img1` and `facial_areas.img2`.
- **A spoof error** (a 400 whose message matches `/spoof/i`) shows the spoof verdict banner instead of the ErrorPanel, as on the component sheet.
- **Busy state** follows `design/Compare-Busy.dc.html`.

- [ ] **Step 1: Write the failing tests:**
  - The gauge marker is at 25 % for distance 0.2 with threshold 0.4, and at 100 % for distance 1.5.
  - verified=true shows "Same person" with its confidence.
  - verified=false shows "Different people".
  - A spoof 400 shows the spoof verdict.
  - Run is disabled until both slots are filled.
  - Swap exchanges the slot names.
  - The busy lock disables Run with the reason.
- [ ] **Step 2: Run the tests to verify they fail.** Expected: FAIL.
- [ ] **Step 3: Implement** to `design/Compare.dc.html`, `Compare-Busy.dc.html` and `Phone-Compare.dc.html`.
- [ ] **Step 4: Run the tests to verify they pass.** Expected: PASS.
- [ ] **Step 5: Commit** with the message "feat: Compare page with verdict and distance gauge".

### Task F8: Identify page

**Files:**
- Create: `src/components/MatchRow.tsx`, `src/components/FaceGroup.tsx`, `src/components/Thumbnail.tsx`, `src/pages/Identify.tsx`
- Test: `src/pages/Identify.test.tsx`, `src/components/Thumbnail.test.tsx`

**Interfaces:**
- Consumes: `endpoints.search`, `listPeople`, `indexStatus`, `getThumbnail`, `useRequestLock`
- Produces:
  ```ts
  Thumbnail({ id: number; size?: 40|56 })   // fetch → blob → object URL (revoked on unmount); fetches only when in view
                                             // (IntersectionObserver) and no job holds the lock; placeholder otherwise
  MatchRow({ match: SearchMatch; rank: number })   // thumbnail, img_name, distance bar vs threshold, confidence
  FaceGroup({ index: number; matches: SearchMatch[]; onShowLookAlikes(): void; onEnroll(): void })
  // query keys shared with People:
  export const qk = { people: (q: PeopleQuery) => ['people', q], indexStatus: (q: IndexQuery) => ['index-status', q],
    thumb: (id: number) => ['thumb', id], config: ['config'] } as const;   // in src/api/endpoints.ts
  ```
- **Thumbnails are fetched, not linked.** An `<img src>` can't send the bearer token, so thumbnails go through `fetch`.
- **Mode and search controls:**
  - The mode `Segmented` switches between Identify (`similarity_search: false`) and Look-alikes (`true`).
  - Top-k is 1–20, default 5.
  - Exact/Fast sets `search_method` to `exact` or `ann`. Fast is disabled, with the title "Build the fast search index on People first", unless `indexStatus` for the current settings reports `exists`.
- **Request body:**
  ```
  { img, model_name, detector_backend, distance_metric, align, l2_normalize: false,
    enforce_detection, anti_spoofing, similarity_search, k, search_method }
  ```
- **Results:**
  - Groups follow the order of `results`, and each group's matches are sorted by distance.
  - An empty group shows the no-match card. "Show look-alikes" switches the mode and re-runs. "Enroll this face" navigates to `/people` and passes the cropped face through router state.
- **The context chip** shows the active model and detector next to Run.
- **Empty state.** When `listPeople({model_name, detector_backend, aligned, l2_normalized: false, limit: 1})` returns `total === 0`, show `design/Identify-Empty.dc.html` instead of the form.

- [ ] **Step 1: Write the failing tests:**
  - Two groups, one with two matches and one empty, render the matches best first, and the empty group shows "Show look-alikes" and "Enroll this face".
  - Clicking "Show look-alikes" re-runs with `similarity_search: true`.
  - Fast is disabled when `exists: false` and enabled when `exists: true`.
  - The empty state shows when `total: 0`.
  - Thumbnail makes no request while a job holds the lock, and fetches once the lock is released. Use `IntersectionObserver` mocked as always visible.
- [ ] **Step 2: Run the tests to verify they fail.** Expected: FAIL.
- [ ] **Step 3: Implement** to `design/Identify.dc.html` and `Identify-Empty.dc.html`.
- [ ] **Step 4: Run the tests to verify they pass.** Expected: PASS.
- [ ] **Step 5: Commit** with the message "feat: Identify page with grouped matches and lazy thumbnails".

### Task F9: People page (enroll, directory, index card)

**Files:**
- Create: `src/pages/people/{People,EnrollCard,Directory,IndexCard}.tsx`
- Test: `src/pages/people/People.test.tsx`

**Interfaces:**
- Consumes: `ImageInput`, `prepareImage`, `cropFace`, `extractFaces`, `register`, `listPeople`, `deletePerson`, `deletePeopleByName`, `indexStatus`, `buildIndex`, `Thumbnail`, `ConfirmDialog`, `useJob`, `qk`
- Produces: the page only.

**EnrollCard**
- It takes a name (required, trimmed) and adds photos one at a time.
- **Checking each photo.** Each photo added is checked with `extractFaces({ img, detector_backend, enforce_detection: true, align, anti_spoofing })` under the lock, as the task "Checking photo".
  - 1 face: ready.
  - 0 faces (an error): flagged "No face found" with Remove.
  - More than 1: flagged "N faces found". The owner picks one on the image with `FaceOverlay`, which calls `cropFace` and replaces the photo, or removes it.
- **Enroll** is enabled when the name is set and every photo is ready. It runs one `register({ img, img_name: name, model_name, detector_backend, enforce_detection, align, l2_normalize: false, anti_spoofing })` per photo, in sequence, as one job "Enrolling <name> (i/n)".
- **After enrolling,** it shows a success toast with the count, and invalidates `['people']` and `['index-status']`.
- **Router state.** Faces passed in router state from Identify arrive pre-filled.

**Directory**
- **Query:** `listPeople({ img_name: search, limit: 50, offset, ...(onlyCurrent ? currentFilters : {}) })`.
- **Grouping.** Rows are grouped by `img_name` in returned order. Each group shows a thumbnail, face count, model and detector chips, and the enrolled date.
- **Delete face** removes one id and **Delete person** removes everything with that `img_name` (with the same filters when "only my current settings" is on). Each goes through a `ConfirmDialog` that states what will go. Both invalidate `['people']` and `['index-status']`.
- **Paging:** "Showing a–b of total", with Previous and Next buttons. If `offset >= total && offset > 0` after a refetch, set `offset -= 50`.
- **Search** is debounced by 300 ms and resets `offset` to 0.

**IndexCard**
- It shows `indexStatus` for the current settings: no index yet; built at `<built_at>` with `indexed/stored`; or "N changes since last build" when `stale`.
- **Rebuild index** runs `buildIndex({ model_name, detector_backend, align, l2_normalize: false })` as the job "Building index", then invalidates `['index-status']`.

- [ ] **Step 1: Write the failing tests:**
  - **multi-face photo:** an `extract_faces` handler returning two faces flags "2 faces found". Picking face 2 calls `cropFace` (mocked) with face 2's area, and the photo becomes ready.
  - **no-face photo:** flagged, Remove works, and Enroll stays disabled while it's present.
  - **enroll two photos:** two `/register` calls in order with `img_name` equal to the trimmed name and `l2_normalize: false`, and a success toast.
  - **directory:** `total: 120` shows "Showing 1–50 of 120", and Next requests `offset=50`.
  - **only my current settings:** adds `model_name=VGG-Face&detector_backend=yunet&aligned=true&l2_normalized=false` to the query.
  - **delete person:** the confirm dialog names the person and the face count. Confirming calls `DELETE /people?img_name=<name>` URL-encoded (use the name `Zoë & co`) and refetches.
  - **last-row delete (Review Focus 5):** at `offset=100` with `total` going from 101 to 100 after the delete, the next request has `offset=50`.
  - **index card:** `stale: true, changes: 3` shows "3 changes since last build". Rebuild posts `/build/index` and refetches the status.
- [ ] **Step 2: Run the tests to verify they fail.** Expected: FAIL.
- [ ] **Step 3: Implement** to `design/People.dc.html`. Leave out the "Enrolled from this browser" log, as decided in the spec.
- [ ] **Step 4: Run the tests to verify they pass.** Expected: PASS.
- [ ] **Step 5: Commit** with the message "feat: People page with multi-face check, directory and index card".

### Task F10: Embeddings, Home and Settings pages

**Files:**
- Create: `src/pages/Embeddings.tsx`, `src/pages/Home.tsx`, `src/pages/Settings.tsx`
- Test: `src/pages/Embeddings.test.tsx`, `src/pages/Home.test.tsx`, `src/pages/Settings.test.tsx`

**Interfaces:**
- Consumes: `endpoints.represent`, `getConfig`, `listPeople`, `useSettings`, `useHealth`, `qk.config`
- Produces: the pages only.

**Embeddings** (`design/Embeddings.dc.html`)
- **Controls:** model, max faces (blank means all), detector and align.
- **Request body:** `{ img, model_name, detector_backend, enforce_detection, align, anti_spoofing, max_faces }`.
- **Per face:**
  - a heat strip, one cell per dimension, coloured on a diverging scale from min to max
  - min, max, L2 norm and `face_confidence` to 4 decimals
  - the first 8 values as a JSON excerpt
  - Copy vector, which puts the JSON array on the clipboard
  - Download JSON, a file named `embedding-<model>-<n>.json`

**Home** (`design/Main.dc.html`)
- four task cards linking to their pages, and Quick start
- **API status card:** health, version and token on/off, plus `database_type`, `backend_engine` and the `models_downloaded` chips from `GET /config`
- **App defaults chips** link to `/settings`

**Settings** (`design/Settings.dc.html`)
- **Fields:** every setting in Global Constraints, saved on change.
- **The token field** is a password input with a show toggle.
- **Model change warning.** Changing model, detector or align shows a warning with the count from `listPeople({ model_name: old, detector_backend: old, aligned: old, l2_normalized: false, limit: 0 }).total`: "N people enrolled with <old> won't be found with <new>".
- **"Data in this browser"** has Reset settings only, with a confirm.
- **Test connection** runs a health check now.

- [ ] **Step 1: Write the failing tests:**
  - **Embeddings:** a 4-dim fixture `[3, -4, 0, 0]` shows L2 norm `5.0000`, min `-4.0000` and max `3.0000`. Download creates a Blob with that JSON; spy on `URL.createObjectURL`.
  - **Home:** shows `sqlite`, `onnx`, and chips `VGG-Face` and `yunet` from the config fixture.
  - **Settings:**
    - Changing the model from VGG-Face to Facenet with `total: 303` shows "303 people enrolled with VGG-Face won't be found with Facenet".
    - Reset restores the defaults.
    - Show Race persists to localStorage.
- [ ] **Step 2: Run the tests to verify they fail.** Expected: FAIL.
- [ ] **Step 3: Implement** to the artboards.
- [ ] **Step 4: Run the tests to verify they pass.** Run `npm test && npx tsc --noEmit && npm run build`. Expected: PASS, and the build writes `dist/`.
- [ ] **Step 5: Commit** with the message "feat: Embeddings, Home and Settings pages".

### Task F11: Docker and end-to-end tests

**Files:**
- Create: `Dockerfile`, `nginx.conf`, `compose.yaml`, `compose.e2e.yaml`, `.dockerignore`, `playwright.config.ts`, `e2e/global-setup.ts`, `e2e/global-teardown.ts`, `e2e/studio.spec.ts`, `README.md` (how to run, test and e2e)
- Test: `e2e/studio.spec.ts`

**Docker:**
- **`Dockerfile`** has two stages.
  - Build stage: `node:22-alpine`, `npm ci`, `npm run build`.
  - Serve stage: `nginx:alpine`, copying `nginx.conf` to `/etc/nginx/conf.d/default.conf` and `dist` to `/usr/share/nginx/html`.
- **`nginx.conf`** serves on `listen 80` with `try_files $uri $uri/ /index.html`. `index.html` gets `Cache-Control: no-cache`, and `/assets/` gets a long cache.
- **`.dockerignore`** excludes `node_modules`, `dist`, `design`, `e2e` and `test-results`.
- **`compose.yaml`** defines the service `studio`: `build: .`, `image: deepface-studio:latest`, `container_name: deepface-studio`, `ports: ["127.0.0.1:8080:80"]`, `restart: unless-stopped`.
- **`compose.e2e.yaml`** defines the service `deepface-e2e`:
  - `image: deepface:latest`, the image Task B4 builds.
  - `container_name: deepface-e2e`.
  - The same gunicorn `entrypoint` list as `D:\deepface\compose.yaml`.
  - `ports: ["127.0.0.1:5006:5000"]`.
  - Environment: `DEEPFACE_DATABASE_TYPE: sqlite`, `DEEPFACE_SQLITE_PATH: /data/faces.db` and `yunet_score_threshold: "0.85"`.
  - Volumes: `e2e-db:/data` and `../deepface/.deepface:/root/.deepface:ro`.
  - A healthcheck: `python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/', timeout=5)"`, every 5 s, 60 retries.
  - The volume is named `deepface-e2e-db`.

**Playwright:**
- **Global setup** runs `docker compose -f compose.e2e.yaml up -d --wait`, and teardown runs `docker compose -f compose.e2e.yaml down -v`.
- **The web server** is `npm run build && npm run preview -- --port 4173 --strictPort`, with `baseURL: http://127.0.0.1:4173`.
- **Each test** uses `page.addInitScript` to write `deepface-studio:settings` with `{ state: { ...defaults, apiUrl: 'http://127.0.0.1:5006' }, version: 0 }`. Match the persist format from Task F1.
- **Limits:** a 5-minute timeout per test, and `workers: 1`, because the server is single-worker.

- [ ] **Step 1: Write the e2e tests** in `e2e/studio.spec.ts`:
  - **analyze:** upload `fixtures/img1.jpg`, then Run. One face card shows, and its Age bar is visible.
  - **compare:** load `img1.jpg` into slot A and `img2.jpg` into slot B, then Run. "Same person" is visible.
  - **people lifecycle:**
    1. Enroll "E2E Person" with `img1.jpg`. The directory shows "E2E Person".
    2. Add `couple.jpg`; it's flagged "2 faces found". Remove it.
    3. On Identify, search `img2.jpg`. A match row "E2E Person" shows.
    4. On People, Rebuild index, and Identify's Fast option becomes enabled.
    5. Delete "E2E Person" and confirm. The index card shows "1 change since last build".
    6. Rebuild index. The card shows no changes, and the directory is empty.
  - **unreachable:** with the settings `apiUrl` set to `http://127.0.0.1:5999`, the text `D:\deepface` and `docker compose up -d` are visible.
- [ ] **Step 2: Run them to verify they fail before the Docker files exist.** Run `npx playwright install chromium && npm run e2e`. Expected: FAIL in global setup, because `compose.e2e.yaml` is missing. If the frontend is done, these fail only on missing infrastructure.
- [ ] **Step 3: Write the Docker and Playwright files.**
- [ ] **Step 4: Run the e2e tests.** Run `npm run e2e` in the background, since the first run downloads nothing but warms the models. Expected: 4 passed. Afterwards `docker volume ls` shows no `deepface-e2e-db`, and `curl -s "127.0.0.1:5005/people?limit=1"` still reports `"total": 303`.
- [ ] **Step 5: Build and start Studio.** Run `docker compose up -d --build`. Expected: `curl -s -o /dev/null -w "%{http_code}" 127.0.0.1:8080/people` returns `200`, served by the SPA fallback.
- [ ] **Step 6: Commit** with the message "build: Docker image, compose and Playwright end-to-end tests".

---

## Finish

- [ ] Run everything once more:
  - **Backend:** from `D:\deepface\tests\unit`, run `../../.venv/Scripts/python.exe -m pytest test_sqlite_studio.py test_index_rebuild.py test_faiss_missing_neighbours.py test_api_studio.py test_sqlite_database.py -v`.
  - **Frontend:** `npm test && npx tsc --noEmit && npm run build && npm run e2e`.
- [ ] Open `http://127.0.0.1:8080` and compare each page with its artboard at 1440 px and at 390 px in both themes. Fix any noticeable drift.
- [ ] Don't push either repo, and don't stop the old container on port 3000. Report both to the owner as next steps.
