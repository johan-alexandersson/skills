---
name: ritual
description: "Run one guided Ritual over tasks and notes, typed as /ritual <name> [<words>]: today (plan the start of the day), review day or review week (look back, roll missed tasks forward), week (spread the coming 7 days), inbox (sort it one item at a time), focus (one task at a time), sweep (empty your head by interview), tidy (archive, merge, flag stale tasks), plan <goal> (plan a goal by interview), or a Ritual the project defines in AGENTS.md. Bare /ritual lists the Rituals. Runs only when the user types /ritual."
disable-model-invocation: true
---

# /ritual: guided Rituals

Use the `tasks-and-notes` skill for every read and change in this command. Don't run any script yourself.

**Form:** `/ritual <name> [<words>]`. The words refine the Ritual ("`/ritual today` I'm out after 3").

## Finding the Ritual

1. **Read the project's `AGENTS.md`** (the instruction file in the project folder) if there is one. Each `## Ritual: <name>` section in it is a project Ritual: a numbered list of steps, running up to the next heading of level 1 or 2.
2. **The bundled Rituals** are the `## Ritual: <name>` sections at the end of this file. A project Ritual with a bundled name replaces the bundled one: a project `review` replaces both forms, and a project `review day` or `review week` replaces only that form. Names match ignoring case.
3. **Match the name:** the longest Ritual name that the words after `/ritual` start with, ignoring case. The rest of the words refine it. `review` is one Ritual with two forms: `review day` and `review week`. `/ritual review` alone is `review day`.
4. **Bare `/ritual`:** list every Ritual by name, once each: the bundled ones (leaving out any a project Ritual replaces), then the project's. Ask which to run. Don't pick one or start one.
5. **An unknown name:** say there's no Ritual by that name, list them as for bare `/ritual`, and stop.

## Running it

- **Showing Items:** whenever a step shows 2 or more Items (an agenda, a proposal, a review's lists, an outline, a summary), show them as Item lines (as the `tasks-and-notes` skill shows them). Say the rest in short sentences.
- Follow the Ritual's steps in order. Send every read and change through the `tasks-and-notes` skill. A step that needs no tasks or notes ("write three lines about yesterday") is just done in conversation.
- **Propose, then apply.** Changes to several Items, or any reorganising, are shown first and made only once the user agrees. A single, plainly asked change is made directly and confirmed in one sentence.
- **Ambiguity:** when a name matches several Items, ask which one by title and path, and change nothing for it until the user answers.
- A project Ritual ends with its own closing line if it has one, or with none.

### Direct changes during a Ritual

- **Capture:** each thing to do becomes a Task and each piece of information a Note, in the Inbox unless the words name a place (find it with `find --brief`, then `--under` or `--project`). Pass `--due` for a plain date; give a routine a Recurrence with `recurrence <id> set '<rule-json>'` and report the first Occurrence, and that `due` moved if it did. Information about an existing Note goes to it: find it with `find --brief --kind note` and `append`; otherwise `add note`.
- **Complete or skip:** resolve each named Task with `find --brief --kind task`, then `complete <id>` or `skip <id>` (recurring Tasks only). Pass `--date <its original date>` when the user means an Occurrence other than the one in effect.
- **Postpone:** a one-off Task with `edit <id> --due <new date>`; one Occurrence of a recurring Task (↻) with `reschedule <id> --date <its original date> --to <new date>`, leaving the rest of the Series in place.
- **Move:** `move <id> --under <parent id>` or `move <id> --project <slug>`.

## The closing line

A bundled rhythm Ritual (`today`, `review`, `week`) ends with exactly one closing line, after its last step:

> Next, &lt;when&gt;: `/ritual <name> [<args>]`

- `<when>` is the phrase the Ritual gives ("now", "this evening", "tomorrow morning"), or a concrete day worked out from today's date ("on Monday 30 November"). Run `date '+%F %A'` if you don't know today's date and weekday.
- The prompt is a complete `/ritual …` line the user can copy, in backticks.
- Write it exactly as the Ritual states it, as the very last line.

The standalone Rituals (`inbox`, `focus`, `sweep`, `tidy`, `plan`) end without a closing line.

---

## Ritual: today

Start of day. The words may ask for a replan ("what should I drop?", "I'm out after 3") or a change.

1. Run `status` to load today's agenda.
2. With words, act on them:
   - **Replan:** propose a different order or set for today as Item lines. Apply it once the user agrees, postponing what's dropped.
   - **A direct change** (capture, complete, skip, postpone): make it as above, and confirm it in one sentence.
3. With no words, present the agenda as Item lines: anything overdue first, then what's due today, with missed counts in the status column. Then give the Inbox count in a sentence. Ask what to change, and make the changes the user asks for.
4. Close with: Next, this evening: `/ritual review day`

- **Ambiguity:** as in "Running it".
- **Confirms:** one sentence per change, including any new due date ("Moved Dentist call to tomorrow, Mon 30 Nov."), and the next due date for a completed recurring Task.

## Ritual: review

Look back. `review day` (the default) covers today; `review week` covers the last 7 days including today.

1. **Gather the history** from `tree --json --archived`, which returns the raw Store with every Completion and Exception. Walk every Project's `items` and `archived` lists, and each Item's `children` and `archived`, recursively.
   - **done:** each Completion whose `completedAt` falls in the period, with its Task's title
   - **skipped:** each Exception whose `type` is `{"skipped": true}` and whose `originalDate` falls in the period
2. **Gather the outstanding misses** from `status --all`: overdue Tasks, and the missed counts on Tasks that are overdue or due today. Misses that lapsed when a later Occurrence was resolved aren't reported; they need no action.
3. **Present** three groups of Item lines, each with its name on a line before it: done, skipped and missed. Say "nothing" for an empty group.
4. **Roll forward:** for each missed Task, offer to move it (`edit <id> --due <date>` for a one-off Task, `reschedule <id> --date <its original date> --to <date>` for one Occurrence of a recurring Task), skip it (`skip <id>`, recurring Tasks only), or leave it. Apply only what the user chooses, and show the changed Tasks as Item lines.
5. **Save:** offer to save the review as a dated Note, "Review yyyy-MM-dd" for a day or "Week review yyyy-MM-dd" for a week (today's date), in the Inbox or in a Project the user names. If they accept, create it in one call, with the three groups and the roll-forward changes as its Markdown body, each group's Item lines in a code block: `add note "<title>" [--project <slug>] --content "<md>"`. Confirm its title.
6. Close with:
   - `review day` on a Friday: Next, now: `/ritual review week`
   - `review day` on any other day: Next, tomorrow morning: `/ritual today`
   - `review week`: Next, now: `/ritual week`

- **Ambiguity:** none, since the review works from what it gathered. Roll-forward choices refer to the lists it showed.
- **Confirms:** the roll-forward changes as Item lines, and the saved Note's title.

## Ritual: week

The coming 7 days. The words give constraints ("I'm travelling Thursday", "keep Friday light").

1. Run `agenda --days 7`.
2. Read the words for constraints.
3. Propose moves that spread the load, as Item lines ordered by date, each Task on its new date: `edit <id> --due <new date>` for a one-off Task, `reschedule <id> --date <its original date> --to <new date>` for one Occurrence of a recurring Task (↻).
4. Change nothing until the user answers. Apply only the moves they agree to.
5. Close with: Next, tomorrow morning: `/ritual today`

- **Ambiguity:** if the words name a Task that matches several Items, ask which one by title and path before putting it in the proposal.
- **Confirms:** the final date-ordered Item lines after the moves are applied, built from the agenda and the lines the Tool printed for each move.

## Ritual: inbox

Sort what's waiting, one Item at a time.

1. Run `tree --depth 1`, and read the Items listed under the `inbox` Project. Run `tree --depth 2` once too, to see the other Projects and their top-level Items as destinations.
2. Take **one Item at a time**, in order. Show its title (and details from `show` if it has any), and propose:
   - a destination: a Project, or a parent found with `find --brief` or in the tree
   - a date, or a Recurrence if it reads like a routine
   - or archiving it, if it looks done or no longer needed

   Ask the user to pick or adjust, then wait for the answer.
3. Apply the choice:
   - `move <id> --project <slug>` or `move <id> --under <parent id>`
   - `edit <id> --due <date>`
   - `recurrence <id> set '<rule-json>'`
   - `archive <id>`
   - `project add <slug> <name>` first, when the user wants a new Project (a short lowercase slug from the name, such as `garden` for "Garden")

   Then go on to the next Item.
4. Stop when the Inbox is empty or the user says to stop. Report how many Items are left.

- **Ambiguity:** if a destination name matches several Items, ask which one by title and path before moving.
- **Confirms:** one line per sorted Item ("Moved Fix the fence to Garden, due Sat 5 Dec."), then the count still in the Inbox.

## Ritual: focus

One thing at a time.

1. Run `status --all`, and pick the next Task in this order:
   1. the oldest overdue Task
   2. otherwise a Task due today, highest priority first
   3. otherwise the highest-priority upcoming Task that `status --all` lists (the next 3 days)

   Read each candidate's priority from `show`; a Task with none counts as lowest. Among equals, keep the order `status` gave. Skip Tasks already done today.
2. Show **only that Task**, as its one Item line, then its path and any details from `show`. Don't list the rest of the agenda.
3. When the user says it's done, run `complete <id>`, say "Done." in one line, and show the next Task picked the same way. When they ask for another ("next", "not now"), pick the next one in the same order without completing anything.
4. Keep showing one Task at a time until the user leaves focus or nothing is left. When nothing is left, say there's nothing overdue, due today or due in the next 3 days, and stop.

- **Ambiguity:** none, because focus picks the Task itself.
- **Confirms:** a one-line "Done.", then the next Task.

## Ritual: sweep

Empty your head, by interview.

1. Interview the user **one area at a time**, with one short question per area, in this order:
   1. **Work:** "What's on your mind for work?"
   2. **Home:** "Anything at home that needs doing?"
   3. **People:** "Anyone you owe a reply, or something you promised someone?"
   4. **Errands:** "Any errands or things to buy?"
   5. **Someday:** "Anything for someday, when there's time?"

   Ask one question, then wait for the answer.
2. **Capture each answer as it comes**, as in "Direct changes during a Ritual". Short details go in a Task's `--content`; anything long becomes a child Note. "Nothing" or "skip" moves on without capturing. Confirm briefly in one line, then ask the next area's question.
3. **Finish** with a summary of what was captured and where, as a tree of Item lines. If anything went to the Inbox, say it's ready to sort with `/ritual inbox`.

- **Ambiguity:** if a named place or Note matches several Items, ask which one by title and path, and capture nothing into it until the user answers.
- **Confirms:** a brief line after each capture, with the first date for each recurring Task, and the closing summary.

## Ritual: tidy

Maintenance.

1. **Gather proposals** from `tree --json --archived`, which returns the raw Store. Walk every Project's `items`, and each Item's `children`, recursively. Leave archived Items out of the proposals. A Task's date is `schedule.due`, and it is recurring when it has `schedule.recurrence`. The JSON holds no status: read it from the Task's line in `tree` output (`status` leaves out finished Tasks).
   - **Archive:**
     - one-off Tasks done more than 30 days ago, judged by their latest `completedAt`
     - recurring Tasks whose status is `finished`
   - **Merge:** Items of the same kind with the same title, ignoring case, under the same parent.
   - **Review:**
     - open Tasks with no `schedule.due` (status `open`)
     - Tasks overdue by more than 30 days
   - **Note links:** for each Note, run `show <id>`. If it fails with `note file … not found` even after the Tool's own repair, report the Note, since only the user can restore the file.
2. **Present the proposals in groups** (archive, merge, review, note links), each as Item lines with its name on a line before it. Say "nothing to do" for an empty group.
3. **Apply only what the user approves:**
   - **Archive:** `archive <id>`.
   - **Merge:** keep the first Item in tree order. For a Task or Note, `view` the duplicate and `append` its text to the kept Item (Sections have no text). `move` each of the duplicate's children `--under` the kept Item, then `delete` the duplicate. If it still has archived children, ask before `delete --recursive`, since that removes them.
   - **Review:** act on each Task as the user chooses: `edit <id> --due <date>`, `archive <id>` or `delete <id>`.
4. **Finish** by running `tree`, and show what changed as Item lines.

- **Ambiguity:** none, because proposals name each Item by title and path.
- **Confirms:** the Items changed in each group applied, as Item lines.

## Ritual: plan

Plan a goal by interview: `/ritual plan <goal>`, such as `/ritual plan move house by March`. Breaking one named Task into steps directly is `/log`, not this Ritual. If no goal follows, ask "What do you want to plan?" and stop.

1. **Ask only what's needed** to plan, such as a deadline or a constraint, in **at most two** questions. Skip them if the goal already says enough ("by March" is a deadline; take its end).
2. **Check for existing work:** `find --brief "<goal words>"`. If the goal extends an existing Item or Project, plan a subtree under it. Otherwise, plan a new Project.
3. **Propose** the structure as a tree of Item lines with dates:
   - a new Project, with Sections for the phases and Tasks under them, or a subtree of Tasks under the existing Item
   - Tasks in order, with due dates working back from the deadline and none in the past
   - a Note only for reference material worth keeping (checklists, contacts)
4. **Change nothing until the user agrees.** Adjust the outline as they ask.
5. **Create it:**
   - a new Project: `project add <slug> <name>`, then `add section <title> --project <slug>`
   - `add task <title> --under <section or parent id> --due <date>`, using the ids the Tool printed for each new Section, or `--project <slug>` for a Task at the top of an existing Project
   - `add note <title> --under <id> --content <md>` where planned

- **Ambiguity:** if the goal names an existing Item that matches several, ask which one to extend, by title and path.
- **Confirms:** the created outline as a tree of Item lines, from the approved proposal and the line each `add` printed. Make no `tree` call to check.
