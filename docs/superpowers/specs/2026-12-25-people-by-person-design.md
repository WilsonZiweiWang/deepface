# People grouped by person

Status: approved by the owner, with approach A (new API endpoint).
Wireframes: board "A · Right side bar" and its companions, under "People — one card per person" on the
DeepFace Studio design canvas.

**Changed by the owner after first use (supersedes the text below):** there is no Face view and no Group by
switch; the directory is people only. The side bar slides in over the page, which does not move or hide
anything, so cards under it are reached after closing it. It covers the whole window below 768 px.
A click anywhere outside it closes it (search and paging included); clicking another person switches to them.

## Intent

The People directory shows one tile per stored face, so a person with several faces is repeated and can
be split across pages. The owner wants one card per person, with that person's faces listed elsewhere.

## Goals

- One card per person: one face, the name and the face count.
- A right side bar lists the selected person's faces. Other cards stay clickable while it is open.
- Every delete asks for confirmation.

## Non-goals

- Recognising the same face stored under different names.
- Renaming, merging or moving faces between people.

## What a person is

Everyone stored under exactly the same name, case-sensitive, which is what "Delete person" uses today.
Two people who share a name appear as one.

## Page

- **Group by: Person | Face.** Person is the default. Face is today's directory, unchanged.
- **Grid and List** work in both. A list row has the face, name, count, last enrolled date,
  **View faces** and **Delete person**.
- **Cover face:** the person's newest face.
- **Order:** the person with the newest enrollment first.
- **Paging:** 10, 20 or 50 people per page. The heading shows people and faces.
- **Search and "Only my current settings"** apply to people, counts and the side bar's faces.

## Side bar

- About 380 px, over the right edge of the page. No dimming and no focus trap, so the page stays usable.
- Header: name, face count, **Close** (Escape also closes).
- One row per face, newest first: thumbnail, id, model and detector, date, **Delete face**.
- **Delete person** at the bottom.
- Clicking another card swaps the contents. The selected card is outlined.
- It stays open across search and page changes. It closes when its person has no faces left.
- On phones it is a bottom sheet that covers the page.

## Deleting

| Action | The dialog says |
|---|---|
| A face | which face of whom is deleted, and that it can't be undone |
| A person's only face | the same, and that the person will be removed from People |
| A person | how many faces are deleted (only those matching the settings filter, when it is on) |

"Only face" means only face under any settings, so it is checked without the filter.
Deleting keeps today's request lock, and refreshes the directory, side bar and index card.

## Approaches

| | How | Trade-off |
|---|---|---|
| **A. New API endpoint** (proposed) | SQLite groups and pages by person | Correct counts and stays fast as faces are added. Needs API changes and a container rebuild. |
| B. Studio only | The browser loads every face row and groups them | No API change. Already two requests for 850 faces, and slower as the database grows. |

## API

- `GET /people/groups`: query as `GET /people` (`img_name` substring, the four filters, `limit`, `offset`).
  Returns `{total_people, total_faces, people: [{img_name, face_count, cover_id, last_created_at}]}`.
  `limit` and `offset` count people.
- `DELETE /people?img_name=` takes `max_id` (Studio sends the newest counted face, so later enrollments
  survive), and the side bar lists 500 faces at a time with **Load more**.
- `GET /people` gains `exact_name`, matching one person's name exactly, for the side bar and the
  "only face" check. `img_name` stays a substring match.
- `Database` gains `list_people_groups`, implemented for SQLite; others answer 501.
- Same auth check as the other routes. No database migration.

## Tests

- pytest: grouping, case-sensitive names, filters, paging by person, `exact_name`, 501, auth.
- Vitest: cards, side bar open, swap and close, the three confirmations, search, paging, the phone sheet.
- Playwright: the enroll and delete flow goes through the side bar, on the throwaway API only.

## Delivery

API work goes on `studio-api`. Studio work goes on a new branch from `directory-grid`, so PR 1 stays as
it is. Both containers are rebuilt at the end.

## Left to the builder

Component names, the SQL, and exact spacing.
