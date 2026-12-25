# People Grouped by Person Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The People directory shows one card per person, and a right side bar lists the selected person's faces.

**Architecture:** The API groups and pages by person in SQLite (`GET /people/groups`) and can list one person's faces by exact name (`GET /people?exact_name=`). Studio adds a "Group by: Person | Face" switch; Face is today's directory unchanged.

**Tech Stack:** Python 3.10, Flask, SQLite, pytest; React 19, TypeScript, TanStack Query 5, Zustand 5, Tailwind 4, Vitest + MSW, Playwright.

**Spec:** `D:\deepface\docs\superpowers\specs\2026-12-25-people-by-person-design.md`. Wireframes: boards `People-Person-*` on the DeepFace Studio design canvas.

## Global Constraints

- Two repos. API: `D:\deepface`, branch `studio-api`. Studio: `D:\deepface-studio`, new branch `people-by-person` from `directory-grid` (PR 1 stays as it is).
- A person is everyone stored under exactly the same name, case-sensitive.
- No database migration. New routes use the same `container.auth_service.validate` check; unsupported databases answer 501.
- Page sizes 10, 20, 50, counting people in person view. Side bar is 380 px; below 768 px it is a sheet covering the page.
- Every delete asks for confirmation. Deletes and counts run under the app-wide request lock (`useJob`).
- Never delete from the owner's database while testing: e2e uses the throwaway API; manual checks on `:8080` open dialogs only and press Cancel.
- Studio files that have CRLF endings keep them.
- API tests: `.venv\Scripts\python.exe -m pytest tests/unit/test_sqlite_studio.py tests/unit/test_api_studio.py -q` (25 pass today).
- Studio checks: `npm test`, `npx tsc -b`, `npm run lint`, `npm run build`.

## Review Focus

1. Names containing `%`, `_`, `&` or non-ASCII letters: exact match, no neighbours (Task 1).
2. `Ann`, `ann` and `Annie` stored together: three cards, and each side bar lists only its own faces (Tasks 1, 4).
3. A person with more than 500 faces: the side bar says it shows the newest 500 of N (Task 4).
4. The open person drops out under "Only my current settings": the side bar closes, not an empty panel (Task 4).
5. Another job holds the lock when a card is clicked: the side bar shows "Loading…" and fills in afterwards, with no error (Task 4).

---

### Task 1: Database grouping and exact-name listing

**Files:**
- Modify: `D:\deepface\deepface\modules\database\types.py` (next to `list_embeddings`, ~line 156)
- Modify: `D:\deepface\deepface\modules\database\sqlite.py` (~line 418)
- Test: `D:\deepface\tests\unit\test_sqlite_studio.py`

**Interfaces:**
- Produces: `list_embeddings(filters, name_contains=None, limit=50, offset=0, name_exact: Optional[str] = None)`
- Produces: `list_people_groups(filters: EmbeddingFilters, name_contains: Optional[str] = None, limit: int = 50, offset: int = 0) -> Tuple[int, int, List[Dict[str, Any]]]` returning `(total_people, total_faces, groups)`; each group is `{img_name, face_count, cover_id, last_created_at}`, ordered by `cover_id` descending; `cover_id` is the person's highest id.

- [ ] **Step 1: Write the failing tests**

```python
def _named(*names):
    return [_record(i, img_name=n) for i, n in enumerate(names)]


def test_list_people_groups_counts_orders_and_pages(client):
    client.insert_embeddings(_named("Ann", "Bob", "Ann", "ann", "Annie"))
    people, faces, groups = client.list_people_groups({}, limit=50)
    assert (people, faces) == (4, 5)
    assert [(g["img_name"], g["face_count"]) for g in groups] == [
        ("Annie", 1), ("ann", 1), ("Ann", 2), ("Bob", 1)
    ]
    assert set(groups[0]) == {"img_name", "face_count", "cover_id", "last_created_at"}
    assert isinstance(groups[0]["last_created_at"], str)
    ann = client.list_embeddings({}, limit=None, name_exact="Ann")[1]
    assert groups[2]["cover_id"] == max(r["id"] for r in ann)
    people, faces, page = client.list_people_groups({}, limit=2, offset=2)
    assert (people, faces) == (4, 5) and [g["img_name"] for g in page] == ["Ann", "Bob"]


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
```

Also add `list_people_groups` to `test_base_database_methods_raise_not_implemented`, in the style of its `list_embeddings` assertion.

- [ ] **Step 2: Run the tests; expect FAIL** (`no attribute 'list_people_groups'`, unexpected `name_exact`)

- [ ] **Step 3: Implement** the two signatures. The base class raises `NotImplementedError` like its neighbours. In SQLite, build the WHERE clause once (share it between both methods: `_where(filters)`, the escaped `LIKE` for `name_contains`, `img_name = ?` when `name_exact is not None`) and group with `GROUP BY img_name`.

- [ ] **Step 4: Run the API tests; expect PASS**

- [ ] **Step 5: Commit** (spec and plan go with it)

```bash
git add deepface/modules/database tests/unit/test_sqlite_studio.py docs/superpowers
git commit -m "feat(database): group stored faces by person"
```

### Task 2: API routes

**Files:**
- Modify: `D:\deepface\deepface\api\src\modules\studio\service.py` (`list_people`, ~line 211)
- Modify: `D:\deepface\deepface\api\src\modules\studio\routes.py`
- Test: `D:\deepface\tests\unit\test_api_studio.py`

**Interfaces:**
- Consumes: Task 1's two methods.
- Produces: `GET /people/groups?img_name&model_name&detector_backend&aligned&l2_normalized&limit&offset` → `{total_people, total_faces, people: [{img_name, face_count, cover_id, last_created_at}]}`. `limit`/`offset` as `GET /people` (default 50, max 500), counting people.
- Produces: `GET /people` also takes `exact_name`.
- Produces: `service.list_people_groups(variables, args) -> Tuple[Any, int]`.

- [ ] **Step 1: Write the failing tests**

```python
def test_people_groups(api):
    body = api.get("/people/groups?limit=2").get_json()
    assert body["total_people"] == 3 and body["total_faces"] == 3 and len(body["people"]) == 2
    assert body["people"][0]["img_name"] == "img2.jpg" and body["people"][0]["face_count"] == 1
    assert api.get("/people/groups?img_name=mg1").get_json()["total_people"] == 1
    assert api.get("/people/groups?aligned=0").get_json() == {
        "total_people": 0, "total_faces": 0, "people": []
    }
    assert api.get("/people/groups?limit=501").status_code == 400
    assert api.get("/people/groups?aligned=yes").status_code == 400


def test_people_list_exact_name(api):
    assert api.get("/people?exact_name=img1.jpg").get_json()["total"] == 1
    assert api.get("/people?exact_name=img1").get_json()["total"] == 0
    assert api.get("/people?exact_name=").get_json()["total"] == 0
```

Add `("get", "/people/groups")` to `test_new_routes_require_auth`, and in `test_unsupported_database_returns_501` also patch `list_people_groups` and assert the same 501 body.

- [ ] **Step 2: Run; expect FAIL** (404 on `/people/groups`)

- [ ] **Step 3: Implement.** Route mirrors `list_people`; service uses `_run_with_db(variables, "grouping people", job)`. Pass `args.get("exact_name")` through unchanged so an empty value matches nothing.

- [ ] **Step 4: Run; expect PASS**

- [ ] **Step 5: Commit** `feat(api): list people grouped by name`

### Task 3: Studio data layer and shared delete logic

**Files:**
- Modify: `src/api/types.ts`, `src/api/endpoints.ts`, `src/test/handlers.ts`
- Create: `src/pages/people/FaceList.tsx` (today's `FaceItem` and its `<ul>`), `src/pages/people/useDeletes.tsx`
- Modify: `src/pages/people/Directory.tsx`
- Test: `src/api/endpoints.test.ts`, existing `src/pages/people/People.test.tsx`

**Interfaces:**
- Produces in `types.ts`: `PersonGroup { img_name: string; face_count: number; cover_id: number; last_created_at: string }`, `PeopleGroupsPage { total_people: number; total_faces: number; people: PersonGroup[] }`, `PeopleQuery.exact_name?: string`.
- Produces in `endpoints.ts`: `listPeopleGroups(q: Omit<PeopleQuery, 'exact_name'> = {}): Promise<PeopleGroupsPage>`, `qk.peopleGroups(q) = ['people', apiScope(), 'groups', q]` (so invalidating `['people']` refreshes it).
- Produces in `useDeletes.tsx`: `export type Filters` (moved from `Directory`) and

```ts
useDeletes({ filtered: boolean, current: Filters }): {
  locked: string | null                                   // LOCKED_HINT | DRAINING_HINT | null
  askDeleteFace(row: PeopleRow): void                     // today's confirm
  askDeletePanelFace(row: PeopleRow, shownTotal: number): void // adds the only-face wording
  askDeletePerson(name: string): void
  dialog: ReactNode
}
```

- [ ] **Step 1: Write the failing test** in `endpoints.test.ts`: `listPeopleGroups({ img_name: 'a', limit: 10, offset: 20 })` requests `/people/groups?img_name=a&limit=10&offset=20`.
- [ ] **Step 2: Run `npx vitest run src/api`; expect FAIL**
- [ ] **Step 3: Implement** the types, endpoint, query key and a default MSW handler for `/people/groups` (one group for the existing `person`, listed before `/people/:id` handlers).
- [ ] **Step 4: Move** `FaceItem` into `FaceList.tsx` and the pending/counter/remove/confirm code into `useDeletes.tsx`, with no behaviour change. The person count now calls `listPeople({ exact_name: name, limit: 1, ...filters })` and uses `total`, so the "at least" wording and `COUNT_LIMIT` go. Replace the "at least" test with: a name with 700 faces says `all 700 faces`.
- [ ] **Step 5: Implement `askDeletePanelFace`.** When not `filtered`, only-face is `shownTotal === 1`. When `filtered`, count without filters in the same "Counting faces" job first. Tests for it are in Task 4.
- [ ] **Step 6: Run `npm test`, `npx tsc -b`, `npm run lint`; expect PASS**
- [ ] **Step 7: Commit** `refactor(people): split the directory and count people by exact name`

### Task 4: Person view and side bar

**Files:**
- Create: `src/pages/people/PersonList.tsx`, `src/pages/people/PersonPanel.tsx`
- Modify: `src/pages/people/Directory.tsx`
- Test: Create `src/pages/people/PersonView.test.tsx`; modify `People.test.tsx`

**Interfaces:**
- Consumes: Task 3.
- Produces: `PersonList({ view: 'grid' | 'list', people: PersonGroup[], selected: string | null, locked: string | null, onSelect(name: string), onDeletePerson(name: string) })`
- Produces: `PersonPanel({ name: string, filters: Filters, locked: string | null, onClose(), onDeleteFace(row: PeopleRow, total: number), onDeletePerson(name: string) })`

**Behaviour and copy:**
- `Segmented label="Group by"`: `Person` (default) | `Face`, session key `/people:group`; switching resets the offset and closes the side bar.
- Person heading: `People`, a badge with `total_people`, then `{total_faces} faces`. Pager: `Showing 1–10 of 142 people`, `aria-label="People per page"`, same stored page size as Face view. Empty copy is unchanged.
- List `<ul aria-label="People">`; each `<li aria-label="{name}">`.
- Grid card: one button `Show faces of {name}` (`aria-pressed` and outlined when selected) holding the cover `Thumbnail size="fill"`, name and `1 face` / `N faces`.
- List row: thumbnail 56, name, `N faces · last enrolled {date}`, buttons `View faces` and `Delete person`.
- Side bar: `<aside aria-label="Faces of {name}">`, not a dialog. Name, count `· newest first`, `Close`; per face `Face {id}`, model · detector, `Enrolled {date}`, `Delete face` (`aria-label="Delete face {id}"`); `Delete person` at the bottom. Query `listPeople({ exact_name: name, limit: 500, ...filters })`, disabled while a job holds the lock. Over 500: `Showing the newest 500 of {total} faces.`
- Closes on `Close`, on Escape (ignored while a `dialog[open]` exists), and when a fresh answer has `total === 0`. It stays open across search and paging.
- Focus moves into it when it opens; on close, focus returns to the card or row that opened it, if still there.
- Classes: `fixed inset-y-0 right-0 z-40 w-[380px]`, and `max-md:w-full` so it covers the page on phones (jsdom has no layout, so the phone sheet is tested in Task 5's e2e rather than in Vitest).
- Only-face dialog: title `Delete {name}'s only face?`, body `Face {id} is the only face stored for {name}, so {name} will be removed from People. This can't be undone.`, button `Delete face`.

- [ ] **Step 1: Keep the old tests on Face view.** In `People.test.tsx`, add `beforeEach(() => setSessionValue('/people:group', 'face', 'person'))` inside `describe('directory')`. Run it; expect PASS.
- [ ] **Step 2: Write failing tests** in `PersonView.test.tsx` (stub `/people/groups` and `/people` as `stubPeople` does):

| Test name | Asserts |
|---|---|
| `shows one card per person with the newest face and the count` | names in server order; `3 faces`, `1 face`; heading shows people and faces |
| `opens a side bar with that person's faces, asked for by exact name` | request has `exact_name=Ann`; rows are Ann's ids; no `dialog` role |
| `swaps the side bar when another card is clicked` | only `Faces of Bob` remains; Bob's card `aria-pressed="true"` |
| `keeps Ann, ann and Annie apart` | three cards; `ann` panel asks `exact_name=ann` |
| `closes on Close and Escape and returns focus to the card` | aside gone; card has focus |
| `Escape in a confirm closes only the confirm` | dialog gone, aside still there |
| `confirms a face delete and deletes by id` | today's `Delete this face?` copy; `DELETE /people/11`; Cancel sends nothing |
| `warns when it is the person's only face` | only-face title and body |
| `with the settings filter on, checks the only face without filters` | one filtered face but two in all gives the ordinary wording; the count request has no `model_name` |
| `deletes a person after a confirm with the exact count` | `all 3 faces stored as Ann`; after deleting, aside closes and card is gone |
| `closes when the person drops out under the settings filter` | aside gone |
| `says when only the newest 500 faces are shown` | `Showing the newest 500 of 700 faces.` |
| `waits for a running job, then fills in` | `Loading…`, no `/people` request, no alert; faces appear after release |
| `list rows open the side bar with View faces and offer Delete person` | both work |
| `pages and searches by person` | `limit=10`, `offset=10` on Next, `img_name` after typing, `Showing 1–10 of 25 people` |
| `keeps the chosen grouping when the page is opened again` | Face stays selected |
| `disables deletes while another request holds the lock` | card list and side bar buttons disabled |

- [ ] **Step 3: Run `npx vitest run src/pages/people`; expect the new tests to FAIL**
- [ ] **Step 4: Implement** `PersonList`, `PersonPanel`, and in `Directory` the switch, the second query (only the shown view's query is enabled) and the selected name. The step-back-a-page effect uses the shown view's total.
- [ ] **Step 5: Run `npm test`, `npx tsc -b`, `npm run lint`, `npm run build`; expect PASS**
- [ ] **Step 6: Commit** `feat(people): one card per person with a faces side bar`

### Task 5: End to end, docs and containers

**Files:**
- Modify: `D:\deepface-studio\e2e\studio.spec.ts` (step 5, ~line 93; assertions at lines 71 and 95)
- Modify: `D:\deepface\docs\superpowers\specs\2026-11-07-deepface-studio-design.md` (People directory bullets ~line 157, endpoint table ~line 173)

- [ ] **Step 1: Update the e2e flow:** after enrolling, expect a listitem named `E2E Person`; delete by clicking `Show faces of E2E Person`, then `Delete person` in `Faces of E2E Person`, then in the dialog. Add at `375x812`: the side bar is as wide as the viewport and `Delete person` is in view (close it before continuing).
- [ ] **Step 2: Build the API image** (`docker compose build` in `D:\deepface`), then run `npm run e2e`; expect all tests PASS. It uses a throwaway container and volume.
- [ ] **Step 3: Update the original design doc:** the directory groups by person (link this spec), and add `GET /people/groups` and `exact_name` to the endpoint table. Commit in each repo.
- [ ] **Step 4: Rebuild both containers:** `docker compose up -d` in `D:\deepface`, `docker compose up -d --build` in `D:\deepface-studio`.
- [ ] **Step 5: Check `http://localhost:8080/people`:** cards, side bar, swapping people, both confirm dialogs (press **Cancel**), and 375 px width. Check `GET /people/groups` returns `total_faces` equal to `GET /people?limit=0`'s `total`.
