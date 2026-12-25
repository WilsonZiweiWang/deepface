# DeepFace Studio — design

Date: 2026-11-07 · Status: draft for approval

## Intent

A browser app for one person, the owner, to use their local DeepFace API without writing code:
analyze a photo, compare two photos, enroll people and identify them later, and inspect embeddings.
It replaces the one-file `deepface-react-ui` clone, whose buttons fail silently.

The look and the screens come from the Claude Design canvas **DeepFace Studio**
(https://claude.ai/artifact/1pFo9Vax5JLvQRqWyXr3W7, 16 artboards). The behaviour comes from the
UI/UX spec (https://claude.ai/artifact/WSQrAHriUDTX74og2XHdpo). This document already carries
every behaviour from that spec that is in scope. The spec is background, and where the two differ,
this document wins. On look, the canvas wins.

The work also adds the API endpoints that the canvas marks "needs API", so those parts are
built for real rather than shown as gaps.

## Goals

- Every page and state on the canvas works against the real API:
  - the 7 desktop pages
  - the 5 state screens: first-run loading, no face, server busy, empty Identify, unreachable
  - the 3 phone layouts
  - the 14-component set
- No silent failures. Every request ends in a result or in an error message with a next step.
- Honest about the server. It handles one request at a time, and a first run can take minutes. The UI shows both instead of looking frozen.
- New backend endpoints for people, thumbnails, index status, config and face extraction, on SQLite.
- Tests on both sides, and Docker for both.

## Non-goals

- Sending the backend changes upstream to serengil/deepface. They stay in the owner's copy.
- Databases other than SQLite. The other 14 backends answer the new endpoints with 501.
- Multiple users, accounts, or hosting beyond this computer.
- Cancelling a request on the server. Cancel stops the UI waiting; the server finishes the job anyway.
- A component library. Components are hand-built with Tailwind.

## Anti-goals (failure even if it "works")

- Showing age, gender, emotion or race as facts about a person rather than as model estimates.
- Sending photos or loading fonts and scripts from anywhere other than the local API and the app itself.
- A button that does nothing visible, which is the old app's failure.
- A layout that drifts noticeably from the canvas.

## Constraints

- **API behaviour.** The full reference is `D:\deepface-react-ui\DEEPFACE_API.md`. The points that shape the UI:
  - One sync gunicorn worker with a 3600 s timeout. While any request runs, even `GET /` waits.
  - CORS is open, and auth is an optional bearer token (`DEEPFACE_AUTH_TOKEN`).
  - Booleans must be sent as JSON `true`/`false`. A form-data `"false"` is read as true.
  - Errors are `{"error": "<message> - <traceback>"}` with status 400. Show only the text before ` - `.
- **Face boxes.** `region` and `facial_area` are pixels of the image *as sent*, so overlays scale from the sent size.
- **Deployment.** The API runs from `D:\deepface\compose.yaml` (container `deepface`, `127.0.0.1:5005`). It uses SQLite at `/data/faces.db` on the volume `deepface-faces-db`, and model weights are mounted from `D:\deepface\.deepface`.
- **Model weights.** These are already downloaded: VGG-Face, Facenet, Facenet512, ArcFace, yunet and the age/gender/emotion/race models. Any other model or detector downloads on first use, which is the "past 60 s" case.
- **Existing data.** The live database holds 303 faces with 303 different names. All were stored with VGG-Face, yunet, align on and L2 off, and there is no faiss index yet.
- **faiss.** The API image doesn't install it, so `/build/index` and Fast search fail today. This work adds `faiss-cpu` to the image.
- **Host.** Windows, Docker Desktop and Git Bash. The API compose file already avoids `entrypoint.sh` because of CRLF line endings; the new app's Docker files must avoid the same trap.

## Approaches considered

| | Approach | Trade-off | Outcome |
|---|---|---|---|
| A | Fresh Vite + React + TypeScript app, styled to the canvas | Most of the work is rebuilding the canvas's CSS faithfully | **Chosen, with Tailwind** |
| B | Same app, restyled with a component library (MUI, shadcn) | Faster widgets, but the look drifts from the canvas's Commons design system | Rejected |
| C | Build on the existing Create React App project | Create React App is deprecated, its image uses Node 14, and only one file would survive | Rejected |

The owner chose A, with **Tailwind CSS instead of importing the canvas CSS**, and no component library for now.

## Decided

### Stack and placement

- **Frontend.** A new git repository at `D:\deepface-studio`.
  - Vite, React 18, TypeScript (strict).
  - React Router, with one route per page: `/`, `/analyze`, `/compare`, `/identify`, `/people`, `/embeddings`, `/settings`.
  - TanStack Query for API calls.
  - Zustand for settings, persisted to `localStorage`, and for the request lock.
  - Tailwind CSS v4.
- **Backend.** A branch `studio-api` in `D:\deepface`, which holds this document.
  - The owner's fork `git@github.com:WilsonZiweiWang/deepface.git` is the `origin` remote; serengil's repo is `upstream`.
  - Work is pushed to the fork only, and only when the owner asks.
- **Tests:**
  - Vitest, React Testing Library and MSW for the frontend.
  - Playwright for end-to-end smoke tests against the real API.
  - pytest for the backend.

### Look

- **Tokens.** The canvas tokens become Tailwind v4 `@theme` values backed by CSS variables, with light and dark sets. They come from the canvas's `project/studio.css` and `project/ds/commons/tokens.json`: colours, `--f1…--f8` face colours, fonts, spacing, radii and shadows.
- **Theme.** Light, Dark or System, chosen in Settings and applied with a class on the root element, as on the canvas (`t-light` / `t-dark`).
- **Components.** The canvas's classes are rebuilt as Tailwind utilities inside components; their CSS isn't imported:
  - `fcard`, `verdict`, `gauge`, `imgin`, `fbox`, `sbar`, `mrow`, `fgroup`
  - `pill`, `run`, `prog`, `err`, `adv`, `seg`
  - `cm-btn`, `cm-switch`, `cm-banner`, `cm-code`
- **Source files.** The canvas source files are copied into `D:\deepface-studio\design\` as the visual reference.
- **Fonts.** Mona Sans, Source Sans 3 and IBM Plex Mono are self-hosted (Fontsource packages). No Google Fonts request at runtime.
- **Icons.** The canvas's inline 16 px stroke SVGs are ported as small React icon components. No icon library.
- **Phone.** Under 768 px the sidebar becomes the bottom tab bar from the phone artboards: Analyze, Compare, Identify, People, More. Pages stack into one column.
  - This is a layout for narrow windows on this computer only. The app is never served to other devices, and the phone artboard's `192.168.1.20` address isn't used.

### Behaviour across the app

- **API client.** One typed `fetch` wrapper that reads the base URL and token from settings.
  - It always sends JSON, with booleans as real booleans.
  - It parses errors into `{status, message, detail}`: `message` is the text before ` - `, and `detail` is the full body.
- **Request lock.** One request at a time across the app, because the server is single-worker.
  - While a job runs, the status pill shows **Busy · <task> · m:ss**. The nav item of the running page shows a spinner.
  - Every other run button is disabled with the reason shown, as on the Compare-Busy artboard.
  - Inputs on other pages stay editable.
- **Progress.** The running button shows elapsed time.
  - At 10 s a notice says it's taking longer than usual.
  - At 60 s it says the model may be downloading for the first time (Analyze-Loading artboard).
  - **Cancel** aborts the client wait only. The app stays Busy until the server is reachable again, which the health check detects.
- **Health check.** `GET /` every 30 s with a 5 s timeout, skipped while the app's own job runs.
  - **Connected:** the check answered.
  - **Busy (server):** it timed out, meaning something else holds the worker.
  - **Unreachable:** the connection was refused or failed fast. The Unreachable screen replaces the whole app until a retry succeeds; its copy names `D:\deepface` as the folder for `docker compose up -d`.
- **Errors.** The ErrorPanel shows the plain message and one to three fixes chosen from the error, with the raw response under "Technical details". Examples:
  - **No face:** try retinaface, turn off "Require a face", or use another photo.
  - **Spoof detected:** say so plainly.
  - **401:** open Settings to set the token.
- **Images:**
  - **Sources.** Upload (click, drag-drop, paste), webcam (`getUserMedia`, one frame on Capture), or URL (sent to the server as a URL string).
  - **Resize.** Uploads and webcam frames are resized client-side to the longest edge from Settings (1280 px by default) and sent as JPEG at the configured quality (0.9 by default). The sent size is kept so face boxes can be scaled to the displayed image.
  - **Webcam frames** use the separate setting "Require a face in webcam frames", which is off by default.
- **Settings.** All saved in `localStorage`:
  - API URL (default `http://127.0.0.1:5005`: Chrome tries `::1` first for `localhost`, and Docker publishes the API on IPv4 only) and token
  - model (default **VGG-Face**), detector (**yunet**) and metric (cosine). These match the 303 faces already stored; the canvas shows Facenet and opencv.
  - align (on), require a face for uploads (on) and for webcam frames (off), anti-spoofing (off)
  - resize (on, 1280 px, 0.9 quality)
  - show gender (on), show race (**off**)
  - theme (System)
- **Model change warning.** Changing the model, detector or align warns that people enrolled with the old settings won't be found (Settings artboard). With `GET /people` the warning counts real server rows instead of a browser log.
- **Responsible display.** Gender and race are labelled "Model estimates of appearance, not identity" and always show percentages. Race is hidden unless turned on.

### Pages

- **Home.** Four task cards, Quick start, and an API status card. The card shows the server, version and token on/off, and from `GET /config` the database type, backend engine and which models are downloaded. "App defaults" chips link to Settings.
- **Analyze.** ImageInput, the "Estimate" checkboxes that set `actions`, Advanced (detector, require a face, align, anti-spoofing), and a Run button.
  - Results: one card per face; boxes and eye points are numbered and coloured by face.
  - Hovering a card highlights its face, and Tab moves through the boxes.
  - Copy JSON and View raw. Earlier results stay until the next run.
- **Compare.** Photo slots A and B with a swap button, Advanced, and Run.
  - The verdict banner shows Same person or Different people, confidence, and a distance gauge with the threshold marked; the gauge runs from 0 to 2× threshold.
  - A spoof result shows its own verdict, as on the component sheet.
- **Identify.** Mode switch Identify / Look-alikes (`similarity_search` false/true), Top-k, and Exact / Fast (`search_method`).
  - Fast is disabled until `GET /index/status` reports an index for the current settings.
  - Results are grouped per detected face, best match first, with a distance bar and confidence.
  - Thumbnails come from `GET /people/{id}/thumbnail`.
  - A face with no match offers "Show look-alikes" and "Enroll this face".
  - The empty state (Identify-Empty artboard) shows when `GET /people` returns no rows for the current settings.
- **People:**
  - **Enroll.** Name, several photos, then one `/register` per photo, in sequence.
  - **Multi-face check.** Each added photo is checked with `POST /extract_faces`. A photo with more than one face is flagged, and the owner either removes it or picks one face; the app then crops that face client-side, with some margin, and enrolls the crop.
  - **Directory.** Covers every stored face, including the 303 already in the database, whatever model or detector stored them.
    - It groups by person by default, one card per exact name, with that person's faces in a right side bar; see [People grouped by person](2026-12-25-people-by-person-design.md). It uses `GET /people/groups` for the cards and `GET /people?exact_name=` for the side bar.
    - **Group by: Face** uses `GET /people` and shows one tile per stored face: thumbnail, name, model and detector, and enrolled date.
    - Pages hold 10, 20 or 50 people or faces (10 by default, kept until a reload), with a search by name and a filter for "only my current settings".
    - Delete a single face (`DELETE /people/{id}`) or a whole person (`DELETE /people?img_name=`), each after a confirm.
    - It replaces the canvas's "Enrolled from this browser" log; see "Calls made here".
  - **Fast search index card.** Shows `GET /index/status`: whether an index exists, when it was built, and indexed vs stored faces as "N changes since last build". **Rebuild index** calls `/build/index` and takes the request lock.
- **Embeddings.** Model, max faces, detector, align. Results: a vector heat strip, min / max / L2 norm / face_confidence, a JSON excerpt, Copy vector, and Download JSON.
- **Settings.** As listed above, laid out as on the Settings artboard. "Data in this browser" keeps **Reset settings** only, since there's no browser log any more.

### New API endpoints (backend, SQLite)

All new routes go behind the same `container.auth_service.validate` check as the existing ones, and all return JSON unless noted.

| Endpoint | Request | Response |
|---|---|---|
| `GET /config` | none | `{version, backend_engine, database_type, auth_enabled, models_downloaded: [names]}`. `models_downloaded` comes from the weight files present in the weights folder. Never returns the token or connection details. |
| `GET /people` | optional query: `model_name`, `detector_backend`, `aligned`, `l2_normalized`, `img_name` (substring match), `exact_name` (exact, case-sensitive match), `limit` (default 50), `offset` | `{total, people: [{id, img_name, model_name, detector_backend, aligned, l2_normalized, face_shape, created_at}]}`, newest first |
| `GET /people/groups` | the four filters, `img_name` (substring match), `limit` (default 50) and `offset`, both counting people | `{total_people, total_faces, people: [{img_name, face_count, cover_id, last_created_at}]}`, newest enrollment first |
| `DELETE /people/<id>` | none | `{deleted: 1}`, or 404 if the id doesn't exist |
| `DELETE /people?img_name=<name>` | `img_name` required; the same optional filters as GET | `{deleted: n}` |
| `GET /people/<id>/thumbnail` | none | `image/png` of the stored face crop (the aligned crop at model input size), or 404 |
| `GET /index/status` | query: `model_name`, `detector_backend`, `aligned`, `l2_normalized` | `{exists, built_at, indexed_count, stored_count, stale, changes}`. `changes` counts ids that are in the index but not stored, or stored but not indexed; `stale` means `changes > 0`. Comparing counts alone would miss "delete one, enroll one". |
| `POST /extract_faces` | `img`, `detector_backend`, `enforce_detection`, `align`, `expand_percentage`, `anti_spoofing` | `{results: [{facial_area, confidence, is_real?, antispoof_score?}]}`, without face pixels |

Implementation shape:

- **`Database` ABC** (`deepface/modules/database/types.py`) gains these methods, each raising `NotImplementedError` by default:
  - `list_embeddings(filters)`
  - `delete_embeddings(ids=None, img_name=None, filters)`
  - `fetch_face(id)`, returning the face bytes and shape
  - `get_index_info(model_name, detector_backend, aligned, l2_normalized)`, returning `exists`, `updated_at` and the index blob
- **SQLite.** `SqliteClient` implements them. Routes turn `NotImplementedError` into **501** `{"error": "<db type> does not support this endpoint yet"}`.
- **Index counts.** `indexed_count` is read by deserializing the stored faiss index (`ntotal`). `stored_count` is a `COUNT(*)` with the same filters.
- **Thumbnail bytes.** The stored face is float32. The thumbnail endpoint scales it to 0–255 `uint8` and encodes a PNG with OpenCV, with colour order and value range matching what `represent(return_face=True)` produces.
- **No database migration.** The existing `embeddings` and `embeddings_index` tables hold everything needed.
- **faiss.** `faiss-cpu` is added to the API image so `/build/index` and Fast search work. The image is rebuilt with the existing compose file.

Changes to existing code. This is the owner's copy, so existing behaviour may change where the new endpoints need it:

- **`build_index`** (`deepface/modules/datastore.py`) only adds ids it hasn't indexed yet, and the HNSW index can't remove ids. After a delete it therefore keeps deleted ids for good.
  - Fix: when the index holds ids that are no longer stored, `build_index` rebuilds it from scratch rather than adding to it.
  - With that fix, "Rebuild index" clears `stale`.
- **Fast search (`search_method: "ann"`):**
  - It drops ids that are missing from the database, so deleted faces never come back with `img_name: null`.
  - For a query face with no matches, it adds an empty list instead of skipping the face, matching exact search. That keeps the per-face grouping and "no match" cards working in Fast mode.
- **Directory size.** `GET /people` takes `limit` (default 50) and `offset`, and returns `total`.
  - The People directory pages through the results.
  - It fetches thumbnails only for rows on screen, and only while no job holds the request lock.

### Docker

- **Studio image.** `D:\deepface-studio\Dockerfile`: a multi-stage build that builds with `node:22-alpine` and serves `dist/` from `nginx:alpine`, falling back to `index.html` for client-side routes.
- **Studio compose.** `compose.yaml` publishes it on `127.0.0.1:8080`. The API URL is a runtime setting, so the image needs no build-time API address.
- **API.** It still runs from `D:\deepface\compose.yaml`. The image is rebuilt with the new endpoints and faiss.
- **Old UI container.** `deepface_react_ui_container` on port 3000 is left alone. Retiring it is a separate step, done with the owner's OK.
- **Line endings.** A `.gitattributes` keeps shell and Docker files LF.

### Tests

- **Frontend unit and component tests** (Vitest, React Testing Library, MSW). Every page's states:
  - success, the 10 s and 60 s notices (fake timers), and error messages with their fixes
  - the busy lock across pages, unreachable vs busy, and the multi-face enroll check
  - Race hidden by default
- **Frontend end-to-end** (Playwright). The tests never touch the owner's database: they run against a throwaway API container.
  - `compose.e2e.yaml` in `D:\deepface-studio` starts its own `deepface-e2e` container on `127.0.0.1:5006`, built from the same image.
  - The container gets a fresh SQLite volume, which is removed after the run, and reads the existing weights folder read-only.
  - The run covers:
    - Analyze the bundled test photo.
    - Compare two photos.
    - Enroll a person, identify them, delete them, then rebuild the index and check it isn't stale.
    - The unreachable screen, with the API URL pointed at a closed port.
- **Backend** (pytest, in `tests/unit`, on a temporary SQLite file and Flask `test_client`):
  - each new client method and route
  - 404s, and 501 for an unsupported database (mocked)
  - auth enforced on the new routes
  - the thumbnail's shape and type
  - index status before and after a build and after a delete

## Calls made here (owner to check)

1. **The browser enrollment log is dropped.** It was the canvas's workaround for the missing `GET /people`. With the real endpoint, People shows the server's directory and Settings loses "Clear enrollment log".
2. **Multi-face photos.** When enrolling, the owner can crop to one face using `/extract_faces`, as well as remove the photo.
3. **Deleting** works per face and per person (by name), each behind a confirm.
4. **Ports.** Studio runs on `127.0.0.1:8080`. The old UI on port 3000 is left running until the owner retires it.
5. **The e2e tests run against a throwaway API container** on port 5006 with its own volume, so a test run never touches your 303 faces.
6. **Health check.** A timeout means "server busy"; a refused connection means "unreachable".
7. **Unreachable screen copy** points at `D:\deepface` (the API's compose file) rather than the canvas's "deepface-react-ui folder".
8. **Existing search and index code is changed**: deletes, rebuilds and Fast search are fixed, as listed under the new API endpoints.
9. **The People directory pages** through 50 rows at a time, and thumbnails load only for rows on screen.
10. **Defaults are VGG-Face and yunet**, matching the stored faces, instead of the canvas's Facenet and opencv. (Owner agreed.)
11. **Only this computer.** Both containers stay on `127.0.0.1`; the phone layout is for narrow windows. (Owner confirmed.)

## Left to the builder

- Folder structure, component boundaries beyond the 14 named on the component sheet, and how Tailwind classes are composed.
- TanStack Query keys and cache policy. Polling only for health; nothing else needs refetching on focus.
- How the faiss `ntotal` read is cached, if at all.
- The exact fix suggestions mapped from each known error message.
- The webcam capture UI details beyond the canvas's Upload / Webcam / URL switch.
