# Burndown — work remaining

**What this is.** One page that shows how much work is left and whether it is
shrinking. It summarises two sources and holds no detail of its own:

- **Requirements:** [`PRODUCT_BACKLOG.md`](./PRODUCT_BACKLOG.md) is open work;
  [`PRODUCT_ARCHIVE.md`](./PRODUCT_ARCHIVE.md) is done work.
- **The current plan:**
  [`superpowers/plans/2026-12-04-workshop-journey-remediation.md`](./superpowers/plans/2026-12-04-workshop-journey-remediation.md),
  16 slices, each heading marked with its landing commit.

**As of 2027-01-02** (measured on `8a2d199` plus the commit that carries this
file). The charts are Mermaid `xychart-beta`, which GitHub renders. In a viewer
that does not, the History table holds the same numbers. Counts are **rows**, not effort: backlog rows carry no estimate, so a
P3 research row and a one-line fix each count 1.

---

## Chart 1 — backlog rows remaining

```mermaid
xychart-beta
    title "Backlog: rows remaining (bars) vs total scope (line)"
    x-axis ["07-18", "08-16", "08-17", "08-18", "08-19", "08-20", "08-24", "08-25", "11-23", "11-25", "12-05", "12-09", "12-10", "12-12", "12-20", "12-25", "12-27", "12-28", "12-29", "12-30", "01-01", "01-02"]
    y-axis "Rows" 0 --> 160
    bar [21, 16, 9, 8, 7, 6, 7, 5, 65, 47, 54, 59, 58, 61, 55, 57, 55, 59, 58, 57, 57, 57]
    line [21, 21, 21, 21, 21, 21, 23, 27, 88, 88, 98, 103, 107, 115, 121, 127, 135, 144, 147, 157, 157, 158]
```

**Bars** = rows in the backlog (left to do). **Line** = backlog + archive (all
work ever filed). A bar falling while the line stays flat is burn. A line that
rises is new scope. The jump on 2026-11-23 is the 2026-09-15 reviews' 60 rows
(PB-047 to PB-107). They were written in September and first committed that day,
and this history only sees commits.

## Chart 2 — plan slices remaining

```mermaid
xychart-beta
    title "Workshop journey remediation: slices remaining of 16"
    x-axis ["12-04", "12-05", "12-06", "12-07", "12-09", "12-10", "12-28"]
    y-axis "Slices" 0 --> 16
    line [16, 9, 5, 3, 2, 1, 0]
```

Written 2026-12-04 with 16 slices. The last, **S16**, "let a consultant add a
business concept", landed on 2026-12-28. The plan is complete.

---

## Where it stands

The check below generates this table from the sources. Paste its output
here; never edit it by hand.

<!-- burndown:status:begin -->
| Band | Status | Rows | IDs |
|------|--------|-----:|-----|
| P0 | In progress | 1 | PB-082 |
| P0 | Open | 2 | PB-111, PB-001 |
| P1 | In progress | 1 | PB-109 |
| P1 | Open | 13 | PB-052, PB-054, PB-056, PB-059, PB-080, PB-081, PB-083, PB-086, PB-087, PB-088, PB-089, PB-090, PB-091 |
| P2 | Decided | 1 | PB-099 |
| P2 | In progress | 2 | PB-104, PB-130 |
| P2 | Open | 33 | PB-112, PB-113, PB-114, PB-061, PB-065, PB-066, PB-067, PB-068, PB-069, PB-077, PB-078, PB-079, PB-092, PB-093, PB-094, PB-095, PB-096, PB-097, PB-098, PB-102, PB-103, PB-106, PB-107, PB-121, PB-145, PB-158, PB-159, PB-161, PB-162, PB-167, PB-168, PB-169, PB-177 |
| P3 | Open | 4 | PB-040, PB-041, PB-042, PB-043 |
| **All** | **in the backlog** | **57** | |
| | archived | 101 | |
| | plan slices landed | 16 of 16 | |
<!-- burndown:status:end -->

- **"Fixed on local main"** — none left. The five (PB-047, PB-048, PB-049,
  PB-050, PB-100) were archived on 2026-12-20 when GitHub's first fully green
  run (`791f4ed`: API suite 495 passed) was read. What they left unbuilt
  has landed: PB-139 (the participant screen) on 2026-12-28, PB-140 (pack clone) on 2026-12-30.
- **Waiting on the owner** (3). The check does not compute this list: it is
  judged, taken from `handoff.md` § 5 and the plan's
  [Open questions](./superpowers/plans/2026-12-04-workshop-journey-remediation.md#open-questions).
  Re-read it at each update.
  - PB-001: live credentials, an operator action.
  - PB-114: AgentSmith-side and paused since 2026-09-17, plus T-D1's approval
    (`agentsmith approve`).
  - PB-121: repository secrets the owner must create.
- **Decided by the owner on 2026-12-20** (none left to start; PB-109 and PB-130 in progress):
  PB-108 (the app inventory, Q4) landed in three slices, the last on 2027-01-02. PB-109, its verdict,
  has a design the owner approved on 2027-01-02 in seven slices; A landed the same day and B is next. PB-105 (step 7 hands off a
  document pack and a spreadsheet, Q5) landed on 2026-12-30. PB-129 (the e2e stub model) landed on
  2026-12-25, PB-126 (the curated alignments) and PB-110 (initiatives by hand) on 2026-12-28. PB-130
  (shrink the Docker VM / Fuseki heap) is **in progress**: the heap is capped
  at 1g, measured; the VM allotment is the owner's Docker Desktop setting.
- **Decided by the owner on 2026-12-28:** PB-155 (the data model survives a Fuseki
  restart) and PB-139 (the participant screen) landed the same day. PB-160 (hide
  people after 12 months) and PB-156 (remove a concept that nothing links to) landed on
  2026-12-29.
- **Decided by the owner on 2026-12-30:** PB-140 landed as an API only; PB-167, then PB-168,
  are the rest of step S7, and PB-169 is the upgrade of a clone. The seven problems
  found while recording the demo (PB-170 to PB-176) landed the same day.
- **Ready without a decision:** PB-145 (the manual script's § 4 names screens
  that are gone), found by PB-142; PB-158, PB-159, PB-161 and PB-162, found by PB-139; PB-177, found by PB-108; and the review passes the owner asked for
  on the four older records the history log flags (PB-075, PB-118, PB-049,
  PB-050).
---

## History

One row per day the counts changed, using the last commit of that day. Rows
before 2026-12-12 were measured from `git log -- docs/PRODUCT_BACKLOG.md
docs/PRODUCT_ARCHIVE.md`. Chart 1's arrays are this table's columns, in order.

| Date | Measured on | Open | Archived | Scope | What moved |
|------|-------------|-----:|---------:|------:|------------|
| 2026-07-18 | `c2c070f` | 21 | 0 | 21 | Backlog created: 21 rows, PB-001 to PB-043 |
| 2026-08-16 | `2ed69e1` | 16 | 5 | 21 | Archived PB-011, PB-012, PB-014, PB-031, PB-035 |
| 2026-08-17 | `c0b46c1` | 9 | 12 | 21 | Archived PB-010, PB-013, PB-020, PB-022, PB-023, PB-030, PB-033 |
| 2026-08-18 | `ab4e5d5` | 8 | 13 | 21 | Archived PB-021 |
| 2026-08-19 | `9f9df99` | 7 | 14 | 21 | Archived PB-032 |
| 2026-08-20 | `0873ee4` | 6 | 15 | 21 | Archived PB-002 |
| 2026-08-24 | `bd89e62` | 7 | 16 | 23 | Opened PB-036, PB-037; archived PB-034 |
| 2026-08-25 | `aa4a7b3` | 5 | 22 | 27 | Archived PB-036, PB-037, PB-038, PB-044, PB-045, PB-046 |
| 2026-11-23 | `18cfd06` | 65 | 23 | 88 | Opened 60 rows, PB-047 to PB-107, from the 2026-09-15 reviews; archived PB-101 |
| 2026-11-25 | `86cbf7b` | 47 | 41 | 88 | Archived 18 rows, PB-051 to PB-085 |
| 2026-12-05 | `5f0f8a0` | 54 | 44 | 98 | Opened PB-108 to PB-114 (UI review 2026-12-04); archived PB-115 to PB-117 |
| 2026-12-09 | `9232d48` | 59 | 44 | 103 | Opened PB-118 to PB-122 |
| 2026-12-10 | `d4747e0` | 58 | 49 | 107 | Opened PB-123, PB-126; archived PB-118, PB-119, PB-122, PB-125, PB-127 |
| 2026-12-12 | `c3604b5` + the burndown commit | 61 | 54 | 115 | Opened PB-129, PB-130, PB-134; archived PB-128, PB-131 to PB-133, and PB-124, which landed 2026-12-10 (`917d945`) without a row |
| 2026-12-20 | `8fd1580` + the PB-130 commit | 55 | 66 | 121 | Archived PB-120 (`7bfc965`), PB-134 (`21e4674`), PB-123 (`35bf1c7`); opened and archived PB-135 (the CI pin, `ed5e1ee`) PB-136 (4.1.2's outputs, `13bbfae`) PB-137 (the schema on an empty database, `2e37a12`, `2f80f98`) and PB-138 (the credential sweep reads the index, `791f4ed`); CI went fully green on `791f4ed`, so archived PB-047, PB-048, PB-049, PB-050 and PB-100, and opened PB-139 and PB-140 for what they leave unbuilt; PB-130 moved to In progress (Fuseki heap capped at 1g, measured); the owner decided PB-105, PB-108 to PB-110, PB-126, PB-129 and PB-130 |
| 2026-12-25 | `0da9728` + the PB-143 commit | 57 | 70 | 127 | Archived PB-129 (the e2e stub model and one live ollama test); opened PB-141 (the draft-teleology route is bound to a helper) and PB-142 (four e2e specs that assert what the product no longer does), both found by it; archived PB-141 the same day; opened PB-143 (a draft over existing objectives) and PB-144 (the editor opens on another stream's row), both found by it; archived PB-142 (e2e `chromium` has no failure) and opened PB-145 (the manual script's § 4 names screens that are gone); the owner decided PB-143 (a draft goes beside existing objectives) and it was archived, opening PB-146 (gaps, ambitions and themes are still replaced) |
| 2026-12-27 | `73db057` + the PB-154 commit | 55 | 80 | 135 | The owner decided PB-146 (gaps, ambitions and themes go beside too) and PB-147 (save the open edits first); both archived, with PB-144 (the editor on another stream's row). PB-148 (every other action saves first too) was opened, decided and archived; it opened PB-149 (leaving the page), and PB-150 (the banner is out of view), both decided and archived the same day. PB-151 (the sign-in tests) opened and archived; it opened PB-152 (a signed-out deep link), archived the same day. PB-153 (deploys attempted with nothing set up) and PB-154 (a deploy ignored the web CI) were opened and archived. PB-113 stays open with its type errors at 0 and the app building for production; 14 lint errors are left |
| 2026-12-28 | `1ab3479` + the PB-163 commit | 59 | 85 | 144 | Archived PB-126 (the curated APQC to eTOM alignments can be promoted, on screen too) and PB-110 (a consultant writes and edits an initiative); plan S16 landed (a consultant adds a business concept), opening PB-155 (the data model is lost when Fuseki restarts; the owner decided it is next) and PB-156 (remove a concept); archived PB-155 and PB-139 (the participant screen), which opened PB-157 to PB-162; opened and archived PB-163 (the tests write to databases of their own); the owner decided PB-156 and PB-160 |
| 2026-12-29 | `fefda49` + the PB-165 commit | 58 | 89 | 147 | Archived PB-160 (the picker hides people who have not signed in for 12 months) and PB-156 (a consultant removes a concept that nothing links to), which opened PB-164 (two first visits at once); archived PB-164, which opened PB-165 (the same collision in three writes); archived PB-165, which opened PB-166 (a step changed through another engagement's address) |
| 2026-12-30 | `93f4733` + the PB-171, PB-172, PB-175 and PB-176 commit | 57 | 100 | 157 | Archived PB-166 (a step, variable, method or actor is reached only through its own engagement), PB-157 (the demo users keep their ids when the Keycloak container is recreated) and PB-105 (step 7 signs off and hands off a document pack and a spreadsheet); archived PB-140 (a template pack is cloned into an engagement, API only), and the owner's scope opened PB-167 (the screens read it), PB-168 (existing engagements move onto it) and PB-169 (compare it with a newer version); recording the demo opened PB-170 to PB-176, all archived the same day: the pinned column, `&amp;` in step names, the provider's error on screen, diagrams in dark mode, the path above the title, the data model's audit trail and the origin of an initiative |
| 2027-01-01 | `12d7173` + the PB-108 slice A commit | 57 | 100 | 157 | No row moved in or out. PB-108 went from Decided to In progress: a client's applications have a list and a screen, and process steps name them (slice A of three) |
| 2027-01-02 | `8a2d199` + the PB-109 slice A commit | 57 | 101 | 158 | Archived PB-108: an initiative says which applications it replaces or changes (slice B, `6ae76e7`), and a client's platforms have a list that applications run on (slice C of three, `fc63a14`). Testing it opened PB-177 (the top of a workshop slide is out of reach in a low window). The owner approved PB-109's design in seven slices, and it went from Decided to In progress: there are seven business values, and a client's purpose is on Target State (slice A) |

## Plan slices

The plan's slice headings carry the same marks, and the check counts them there.

| Slice | Landed | Commit |
|-------|--------|--------|
| S1 · Write the design record | 2026-12-05 | `1ef143d` |
| S2 · Commit the rebuilt knowledge graph | 2026-12-05 | `e313128` |
| S3 · Tell the levers doc the truth about the gates | 2026-12-05 | `dbc7002` |
| S4 · Make `ci-python-fastapi.yml` loadable again | 2026-12-05 | `88868ae` |
| S5 · A frontend CI job that fails rather than skips | 2026-12-05 | `126db54` |
| S6 · Make the presenter and the standards comparison reachable | 2026-12-05 | `e8b7f77` |
| S7 · Pass the engagement's function directory to the review route | 2026-12-05 | `c43b0b3` |
| S8 · Name the headline score what it measures | 2026-12-06 | `3b962aa` |
| S9 · Confirm and rename the two unguarded destructive controls | 2026-12-06 | `5924dfe` |
| S10 · Give a dismissed initiative a way back, and make Dismiss confirm | 2026-12-06 | `cbf8c94` |
| S11 · Stop the Steps tab from flattening a diagram it cannot represent | 2026-12-06 | `1d05bfd` |
| S12 · Step 7: one name, and gated like its neighbours | 2026-12-07 | `d8130d6` |
| S13 · Presenter: keyboard keys back, and the stage its room | 2026-12-07 | `60daade` |
| S14 · Repair the e2e journey, and stop the wizard reviews over-claiming | 2026-12-09 | `1af620a` |
| S15 · One BPMN command, one save, and a precondition on the write | 2026-12-10 | `63ac173` |
| S16 · Let a consultant add a business concept | 2026-12-28 | `747bdb6` |

Each commit was matched to its slice by the files its review pass lists in
`.agent-rfc/reviews/workshop-journey-remediation.md`, not only by the commit
subject.

---

## Keeping it true

**Rule.** A commit that opens, closes or changes the status of a backlog row,
or lands a plan slice, updates this file in the same commit:

1. Make the change in the backlog, the archive or the plan heading
   (``— ✅ LANDED `sha` (date)``).
2. Run the check. If it reports drift, paste its table between the markers.
3. Update today's History row, or add one if the date is new. Then add the
   same values to Chart 1's `x-axis`, `bar` and `line`. Do the same for Chart 2
   when a slice lands.
4. Run the check again. It must print `burndown: MATCH`.

**Manual review, about two minutes:**

- run the check;
- skim the last History row's "What moved" against the commit's diff;
- confirm the owner-decision list is still true.

When a new plan replaces this one, give it its own Chart 2 and point
`PLAN` in the check at it.

```bash
python3 - <<'EOF'
import collections, re, sys
PLAN = "docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md"
STATUSES = ("Open", "In progress", "Fixed on local main", "Decided")
band, cells = None, collections.defaultdict(list)
for line in open("docs/PRODUCT_BACKLOG.md"):
    if line.startswith("## "):
        m = re.match(r"## (P\d)\b", line)
        band = m.group(1) if m else line[3:].strip()
    row = re.match(r"\|\s*(PB-\d+)\s*\|[^|]*\|\s*([^|]*?)\s*\|", line)
    if row:
        status = next((s for s in STATUSES if row.group(2).startswith(s)), row.group(2))
        cells[(band, status)].append(row.group(1))
archived = len(re.findall(r"^\|\s*PB-\d+\b", open("docs/PRODUCT_ARCHIVE.md").read(), re.M))
plan = open(PLAN).read()
slices = re.findall(r"^### S\d+ ·", plan, re.M)
landed = re.findall(r"^### S\d+ ·.*✅ LANDED `\w+` \((\d{4})-(\d\d-\d\d)\)", plan, re.M)
table = ["| Band | Status | Rows | IDs |", "|------|--------|-----:|-----|"]
for key in sorted(cells):
    table.append(f"| {key[0]} | {key[1]} | {len(cells[key])} | {', '.join(cells[key])} |")
open_rows = sum(map(len, cells.values()))
table += [f"| **All** | **in the backlog** | **{open_rows}** | |",
          f"| | archived | {archived} | |",
          f"| | plan slices landed | {len(landed)} of {len(slices)} | |"]
doc = open("docs/BURNDOWN.md").read()
drift = []
current = doc.split("<!-- burndown:status:begin -->\n")[1].split("<!-- burndown:status:end -->")[0].strip()
if current != "\n".join(table):
    drift.append("status table differs from the sources; paste this:\n" + "\n".join(table))
hist = re.findall(r"^\| (\d{4})-(\d\d-\d\d) \|[^|]*\| (\d+) \| (\d+) \| (\d+) \|", doc, re.M)
charts = re.findall(r"x-axis \[(.*?)\]\n.*?\n\s+(?:bar|line) \[(.*?)\](?:\n\s+line \[(.*?)\])?", doc, re.S)
nums = lambda s: [int(x) for x in s.split(",")]
x1, bars, line = charts[0]
if [h[1] for h in hist] != [x.strip(' "') for x in x1.split(",")]:
    drift.append("Chart 1 x-axis is not the History dates")
if nums(bars) != [int(h[2]) for h in hist] or nums(line) != [int(h[4]) for h in hist]:
    drift.append("Chart 1 bars/line are not the History Open/Scope columns")
for h in hist:
    if int(h[2]) + int(h[3]) != int(h[4]):
        drift.append(f"History {h[0]}-{h[1]}: Open + Archived != Scope")
if hist and (int(hist[-1][2]), int(hist[-1][3])) != (open_rows, archived):
    drift.append(f"last History row is not today's counts ({open_rows} open, {archived} archived)")
days = sorted({d for _, d in landed})
remaining = [len(slices)] + [len(slices) - sum(1 for _, d in landed if d <= day) for day in days]
x2, series2, _ = charts[1]
if nums(series2) != remaining or [x.strip(' "') for x in x2.split(",")][1:] != days:
    drift.append(f"Chart 2 is not the plan headings: expected {remaining} on {days}")
print("burndown: MATCH" if not drift else "burndown: DRIFT\n- " + "\n- ".join(drift))
sys.exit(1 if drift else 0)
EOF
```
