---
name: ritual
description: "Run one guided Ritual over tasks and notes, typed as /ritual <name> [<words>]: today (plan the start of the day), review day or review week (close the day or the week), sort (the Inbox or an Area, one item at a time), look back (done, skipped, missed), check (stuck, loose ends, waiting, someday), look ahead (the coming days), focus (one task at a time), plan <goal> (plan a goal by interview), tidy (archive, merge, flag stale tasks), or a Ritual the project defines in AGENTS.md. /ritual set me up for GTD (or Building a Second Brain) copies that method's Rituals into AGENTS.md. Bare /ritual lists the Rituals. Runs only when the user types /ritual."
disable-model-invocation: true
---

# /ritual: guided Rituals

Use the `tasks-and-notes` skill for every read and change in this command. Don't run any script yourself.

**Form:** `/ritual <name> [<words>]`. The words refine the Ritual ("`/ritual today` I'm out after 3"), and may give it a scope ("`/ritual sort` Home", see "Scope").

## Finding the Ritual

1. **Read the project's `AGENTS.md`** (the instruction file in the project folder) if there is one. Each `## Ritual: <name>` section in it is a project Ritual: a numbered list of steps, running up to the next heading of level 1 or 2. Note its `Ritual tags:` line too, if it has one (see "Ritual tags").
2. **The bundled Rituals** are the `## Ritual: <name>` sections at the end of this file. A project Ritual with a bundled name replaces the bundled one, wherever it is run or called from: a project `review` replaces both forms, and a project `review day` or `review week` replaces only that form. Names match ignoring case.
3. **Match the name:** the longest Ritual name that the words after `/ritual` start with, ignoring case. The rest of the words refine it. `review` is one Ritual with two forms: `review day` and `review week`. `/ritual review` alone is `review day`.
4. **`capture` is an Ingredient:** it runs only as a step of another Ritual, never on its own, whether bundled or replaced in `AGENTS.md`, and it is never listed. Answer `/ritual capture` by saying it isn't a Ritual to run on its own and that `/log` captures directly, then list the runnable Rituals as for bare `/ritual`.
5. **Bare `/ritual`:** list the runnable Rituals by name, once each: the bundled ones (leaving out any a project Ritual replaces), then the project's, leaving out `capture` either way. Ask which to run. Don't pick one or start one.
6. **A method by name** ("`/ritual` set me up for GTD"): see "Method adaptations".
7. **An unknown name:** say there's no Ritual by that name, list the runnable Rituals as for bare `/ritual`, and stop.

## Running it

- **Showing Items:** whenever a step shows 2 or more Items (an agenda, a proposal, a review's lists, an outline, a summary), show them as Item lines (as the `tasks-and-notes` skill shows them). Say the rest in short sentences.
- Follow the Ritual's steps in order. Send every read and change through the `tasks-and-notes` skill. A step that needs no tasks or notes ("write three lines about yesterday") is just done in conversation.
- **Propose, then apply.** Changes to several Items, or any reorganising, are shown first and made only once the user agrees. A single, plainly asked change is made directly and confirmed in one sentence.
- **Ambiguity:** when a name matches several Items, ask which one by title and path, and change nothing for it until the user answers.
- A project Ritual ends with its own closing line if it has one, or with none.

### Calls to other Rituals

A step can run another Ritual by name: "Run `capture` into Work, one question: anything from this week's meetings?"

- **Words:** the words the step adds modify or extend that call only ("and also ask about the allotment", a scope, a span). Without words, the called Ritual runs as written.
- **Lookup:** find the called name exactly as a typed `/ritual <name>`, so a project Ritual that replaces a bundled one is the one that runs, even when a bundled Ritual calls it. Any Ritual can be called, `capture` included.
- **The chain:** keep track of which Rituals are running, outermost first. Calls nest to any depth. If a step calls a Ritual that is already running further up the chain, don't run it again: say so in one line ("`sort` is already running, so I'll go on.") and go on with the next step.
- **Returning:** a called Ritual ends without a closing line. When it ends, including when the user says "stop" during its one-at-a-time loop, go on with the caller's next step.
- **Ending the chain:** only "end the review", or the outermost Ritual's name ("end the review week"), ends every Ritual in the chain. Then skip to the outermost Ritual's closing line, if it has one.

### Scope

Every Ritual takes an optional scope in its words. Without one, it uses the default its section states, or everything when it states none.

- **The Inbox,** **an Area** ("Work"), **a subtree** ("under Move house", resolved with `find --brief`), or **a filter:** a tag, a kind, undated, overdue, or a due range ("due this week"). Scopes combine: "undated in Work" is the undated Tasks in Work.
- **Passing down:** a scope given to a Ritual passes to every Ritual it calls, unless the step names its own.
- **Applying it** (the Tool has no scope flag):
  - `status` and `agenda` lines: keep the lines whose path column is the Area's name, or starts with the subtree's path. For a tag, keep only the Items `find "" --tag <t>` lists.
  - `tree`: an Area's top-level Items are the ones listed under it; for a subtree, run `tree <id>`.
  - `tree --json`: keep only the Items inside the Area or subtree, then apply any filter.

### Ritual tags

No tag has a meaning of its own. A Ritual that needs a tag for a state, **waiting-for** or **someday**, finds it in this order:

1. **The words** of this run or call ("with waiting-for as `@wf`").
2. **The `Ritual tags:` line** in the project's `AGENTS.md`: `Ritual tags: waiting-for = @waiting, someday = later`.
3. **Asking.** Look through the tags on the Store's Items (from `tree --json`). If one plausibly fits, propose it ("You use `@waiting`; use that for waiting-for?"); otherwise suggest `waiting` or `someday`. Ask, and wait.

After the user answers a question, offer to save the line in `AGENTS.md`, adding to an existing `Ritual tags:` line, or creating the file only if they agree. Make the edit with your own file tools. If they decline, ask again on the next run. Within one chain of calls, ask about each state at most once, and use the answer for every Ritual in the chain.

### Direct changes during a Ritual

- **Capture:** each thing to do becomes a Task and each piece of information a Note, in the Inbox unless the words name a place (find it with `find --brief`, then `--under` or `--area`). Pass `--due` for a plain date; give a routine a Recurrence with `recurrence <id> set '<rule-json>'` and report the first Occurrence, and that `due` moved if it did. Information about an existing Note goes to it: find it with `find --brief --kind note` and `append`; otherwise `add note`.
- **Complete or skip:** resolve each named Task with `find --brief --kind task`, then `complete <id>` or `skip <id>` (recurring Tasks only). Pass `--date <its original date>` when the user means an Occurrence other than the one in effect.
- **Postpone:** a one-off Task with `edit <id> --due <new date>`; one Occurrence of a recurring Task (↻) with `reschedule <id> --date <its original date> --to <new date>`, leaving the rest of the Series in place.
- **Move:** `move <id> --under <parent id>` or `move <id> --area <slug>`.

## Method adaptations

Two methods ship as ready-made Rituals to copy into the project's `AGENTS.md`: [Getting Things Done](adaptations/gtd.md) and [Building a Second Brain](adaptations/basb.md). Each file is a short introduction mapping the method's words onto tasks and notes, then `## Ritual:` sections composed from the bundled Rituals.

When the user asks for one of these methods by name:

1. **Read its file,** and show the Rituals it would add, each by name with its steps, and the `Ritual tags:` line it suggests, if any. Say which would replace a project Ritual of the same name.
2. **Copy on agreement:** once the user agrees, add those `## Ritual:` sections to `AGENTS.md` as they are, creating the file only if they agree. Offer the suggested tags line as a separate question, adding to an existing `Ritual tags:` line. Make the edits with your own file tools.
3. Confirm which Rituals were added, and that `/ritual <name>` runs them.

An adaptation is never active until it's copied: don't run, call or list its Rituals from the file. For any other method, say that only these two ship, and offer to write a Ritual for it with the user.

## The closing line

A bundled rhythm Ritual (`today`, `review day`, `review week`) ends with exactly one closing line, after its last step:

> Next, &lt;when&gt;: `/ritual <name> [<args>]`

- `<when>` is the phrase the Ritual gives ("now", "this evening", "tomorrow morning"), or a concrete day worked out from today's date ("on Monday 30 November"). Run `date '+%F %A'` if you don't know today's date and weekday. The working days are Monday to Friday.
- The prompt is a complete `/ritual …` line the user can copy, in backticks.
- Write it exactly as the Ritual states it, as the very last line.
- Only the outermost Ritual of a chain closes. A called Ritual never prints its closing line.

The other bundled Rituals are blocks the rhythm is composed from, and end without a closing line. There is no `week` Ritual: `/ritual look ahead 7 days` spreads the coming days.

---

## Ritual: capture

Empty your head, by interview. An Ingredient (see "Finding the Ritual"): the calling step's scope says where captures land (the Inbox, an Area, or under a parent). It has no default scope.

1. Interview the user **one area of life at a time**, with one short question each, in this order:
   1. **Work:** "What's on your mind for work?"
   2. **Home:** "Anything at home that needs doing?"
   3. **People:** "Anyone you owe a reply, or something you promised someone?"
   4. **Errands:** "Any errands or things to buy?"
   5. **Someday:** "Anything for someday, when there's time?"

   The calling step may narrow this to its own questions ("one question: anything loose from today?"), or widen it ("with a full trigger list"). Ask one question, then wait for the answer.
2. **Capture each answer as it comes**, as in "Direct changes during a Ritual", into the scope's place: `--area <slug>` for an Area, `--under <id>` for a subtree, nothing for the Inbox. A place the answer names itself wins. Short details go in a Task's `--content`; anything long becomes a child Note. "Nothing" or "skip" moves on without capturing. Confirm briefly in one line, then ask the next question.
3. **Finish** with a summary of what was captured and where, as a tree of Item lines.

- **Ambiguity:** if a named place or Note matches several Items, ask which one by title and path, and capture nothing into it until the user answers.
- **Confirms:** a brief line after each capture, with the first date for each recurring Task, and the closing summary.

## Ritual: sort

One Item at a time. **Default scope:** the Inbox.

1. **List the scope's open top-level Items:** run `tree --depth 1` and read the ones under the Inbox or the scope's Area; for a subtree, `tree <id> --depth 1`; for a filter, the Items it keeps. Run `tree --depth 2` once too, to see the Areas and their top-level Items as destinations.
2. Take **one Item at a time**, in order. Show its title (and details from `show` if it has any), and propose one of:
   - **a place:** an Area, or a parent found with `find --brief` or in the tree; or a new Area, when it opens a lasting area of life or work
   - **a date**, or **a Recurrence** if it reads like a routine
   - **waiting-for** or **someday:** tag it (see "Ritual tags")
   - **do it now,** if it's quick: the user does it, then it's completed
   - **a next step,** if it's bigger than one step: break it into child Tasks under it, the first one dated if the user gives a date
   - **archive** it, if it looks done or no longer needed

   Ask the user to pick or adjust, then wait for the answer.
3. **Apply the choice:**
   - `move <id> --area <slug>` or `move <id> --under <parent id>`; `area add <slug> <name>` first for a new Area (a short lowercase slug from the name, such as `garden` for "Garden")
   - `edit <id> --due <date>`, or `recurrence <id> set '<rule-json>'`
   - `edit <id> --tag <t>`, repeating `--tag` for each tag the Item already has, since `--tag` sets the full list
   - `complete <id>`, once the user says it's done
   - `add task <title> --under <id> [--due <date>]` for each step
   - `archive <id>`

   Then go on to the next Item. An Item that stays in the Inbox after a tag, a date or a next step is still sorted: don't show it again in this run.
4. **Stop** when every Item in the scope has been sorted, or the user says stop. Report how many Items are left in the scope.

- **Ambiguity:** if a destination name matches several Items, ask which one by title and path before moving.
- **Confirms:** one line per sorted Item ("Moved Fix the fence to Garden, due Sat 5 Dec."), then the count left in the scope.

## Ritual: look back

What happened. `day` (the default) covers today; `week` covers the last 7 days including today. **Default scope:** everything.

1. **Gather the history** from `tree --json --archived`, which returns the raw Store with every Completion and Exception. Walk every Area's `items` and `archived` lists, and each Item's `children` and `archived`, recursively, keeping only the Items in scope.
   - **done:** each Completion whose `completedAt` falls in the period, with its Task's title
   - **skipped:** each Exception whose `type` is `{"skipped": true}` and whose `originalDate` falls in the period
2. **Gather the outstanding misses** from `status --all`, keeping the lines in scope: overdue Tasks, and the missed counts on Tasks that are overdue or due today. Misses that lapsed when a later Occurrence was resolved aren't reported; they need no action.
3. **Present** three groups of Item lines, each with its name on a line before it: done, skipped and missed. Say "nothing" for an empty group.
4. **Roll forward:** for each missed Task, offer to move it (as in "Postpone"), skip it (`skip <id>`, recurring Tasks only), or leave it. Apply only what the user chooses, and show the changed Tasks as Item lines.
5. **Save:** offer to save the review as a dated Note, "Review yyyy-MM-dd" for a day or "Week review yyyy-MM-dd" for a week (today's date), in the Inbox or in an Area the user names. If they accept, create it in one call, with the three groups and the roll-forward changes as its Markdown body, each group's Item lines in a code block: `add note "<title>" [--area <slug>] --content "<md>"`. Confirm its title.

- **Ambiguity:** none, since it works from what it gathered. Roll-forward choices refer to the lists it showed.
- **Confirms:** the roll-forward changes as Item lines, and the saved Note's title.

## Ritual: check

What needs a next step. **Default scope:** everything.

1. **Gather** from `tree --json`, which returns the raw Store: walk every Area's `items`, and each Item's `children`, recursively, leaving archived Items out, and keep only the Items in scope (see "Scope"). The JSON holds no status: read each Task's from its line in `tree` output, where `done`, `done today` and `finished` are done and every other status is open. Find the waiting-for and someday tags first (see "Ritual tags").
   - **stuck:** open Tasks with child Tasks, none of them open
   - **loose ends:** done Tasks with open child Tasks
   - **waiting:** open Tasks with the waiting-for tag, oldest `due` first, undated last
   - **someday:** open Tasks with the someday tag
2. **Present** the four groups in that order, each as Item lines with its name on a line before it. Say "nothing" for an empty group.
3. **Propose,** for each Item in a group:
   - **stuck:** add a next step (`add task <title> --under <id>`), or complete or archive the parent
   - **loose ends:** complete or archive the open children, or reopen the parent (`uncomplete <id>`)
   - **waiting:** a follow-up date (`edit <id> --due <date>`), or complete it
   - **someday:** start it by dating it and removing the tag (`edit <id> --due <date>` with `--tag` for each other tag, or `--no-tags` if it has none), or archive it
4. **Apply only what the user agrees to.**

- **Ambiguity:** none, because proposals name each Item by title and path.
- **Confirms:** the Items changed, as Item lines.

## Ritual: look ahead

The days to come. The span is `today` (the default), `tomorrow`, or a number of days ("7 days"). **Default scope:** everything.

1. **Read the agenda,** keeping the lines in scope: `status` for today; `agenda --days N` for N days; for tomorrow, the second day of `agenda --days 2`.
2. **Present** it by date as Item lines: anything overdue first, then each day's Tasks, with missed counts in the status column. For today with no scope, give the Inbox count in a sentence after it.
3. **Act on the words.** With none, propose a spread for a span of several days, or ask what to change for today.
   - **Replan or spread** ("what should I drop?", "I'm out after 3", "I'm travelling Thursday", "keep Friday light"): propose moves as Item lines ordered by date, each Task on its new date, made as in "Postpone". Change nothing until the user answers, and apply only the moves they agree to.
   - **A direct change** (capture, complete, skip, postpone): make it as in "Direct changes during a Ritual", and confirm it in one sentence.
4. **Pick the few,** only when the calling step or the words ask for it: the user chooses at most 6 Tasks for the day ahead (the span's first day, or tomorrow for `tomorrow`). Move any that aren't due that day to it, as in "Postpone", and show the few as Item lines.

- **Ambiguity:** if the words name a Task that matches several Items, ask which one by title and path before putting it in a proposal.
- **Confirms:** one sentence per direct change, with any new date ("Moved Dentist call to tomorrow, Mon 30 Nov."), and the final date-ordered Item lines after moves are applied, built from the agenda and the lines the Tool printed.

## Ritual: focus

One thing at a time. **Default scope:** everything.

1. Run `status --all`, keep the lines in scope, and pick the next Task in this order:
   1. the oldest overdue Task
   2. otherwise a Task due today, highest priority first
   3. otherwise the highest-priority upcoming Task that `status --all` lists (the next 3 days)

   Read each candidate's priority from `show`; a Task with none counts as lowest. Among equals, keep the order `status` gave. Skip Tasks already done today.
2. Show **only that Task**, as its one Item line, then its path and any details from `show`. Don't list the rest of the agenda.
3. When the user says it's done, run `complete <id>`, say "Done." in one line, and show the next Task picked the same way. When they ask for another ("next", "not now"), pick the next one in the same order without completing anything.
4. Keep showing one Task at a time until the user leaves focus or nothing is left. When nothing is left, say there's nothing overdue, due today or due in the next 3 days in the scope, and stop.

- **Ambiguity:** none, because focus picks the Task itself.
- **Confirms:** a one-line "Done.", then the next Task.

## Ritual: plan

Plan a goal by interview: `/ritual plan <goal>`, such as `/ritual plan move house by March`. Breaking one named Task into steps directly is `/log`, not this Ritual. If no goal follows, ask "What do you want to plan?" and stop. **No default scope:** the plan goes where the words or the caller's scope put it (an Area, or under a subtree's Item); otherwise step 2 asks.

1. **Check for existing work:** `find --brief "<goal words>"`. If the goal extends an existing Item, plan a subtree under it. Otherwise, plan a parent Task for the goal.
2. **Ask only what's needed,** in **at most two** questions: a deadline or a constraint, and, for a new parent Task with no place yet, which Area it belongs in (an Area they name, or the Inbox). Always ask for the Area in that case. Skip what the goal already says ("by March" is a deadline: the last day of March).
3. **Propose** the structure as a tree of Item lines with dates:
   - a **parent Task** named for the goal ("Move house"), due on the deadline, in the Area the user picked or the Inbox; or a subtree under the existing Item
   - Sections under it for the phases, if the goal has phases, and child Tasks in order, with due dates working back from the deadline and none in the past
   - a Note only for reference material worth keeping (checklists, contacts)

   Offer a new Area only when the goal opens a lasting area of life or work (as the `tasks-and-notes` skill places Items; "move house" finishes, so it doesn't), and include one only if the user asks for it.
4. **Change nothing until the user agrees.** Adjust the outline as they ask.
5. **Create it:**
   - a new Area, if the agreed outline has one: `area add <slug> <name>`
   - the parent Task: `add task <title> --due <deadline> [--area <slug>]`, leaving out `--area` for the Inbox; when extending, the existing Item takes its place
   - `add section <title> --under <id>` for each phase
   - `add task <title> --under <id> --due <date>`, where `<id>` is the parent Task's, a new Section's (from the lines the Tool printed) or the existing Item's
   - `add note <title> --under <id> --content <md>` where planned

- **Ambiguity:** if the goal names an existing Item that matches several, ask which one to extend, by title and path.
- **Confirms:** the created outline as a tree of Item lines, from the approved proposal and the line each `add` printed. Make no `tree` call to check.

## Ritual: tidy

Maintenance. **Default scope:** everything.

1. **Gather proposals** from `tree --json --archived`, which returns the raw Store. Walk every Area's `items`, and each Item's `children`, recursively, keeping only the Items in scope. Leave archived Items out of the proposals. Find the someday tag first (see "Ritual tags"). A Task's date is `schedule.due`, and it is recurring when it has `schedule.recurrence`. The JSON holds no status: read it from the Task's line in `tree` output (`status` leaves out finished Tasks).
   - **Archive:**
     - one-off Tasks done more than 30 days ago, judged by their latest `completedAt`
     - recurring Tasks whose status is `finished`
   - **Merge:** Items of the same kind with the same title, ignoring case, under the same parent.
   - **Review,** leaving out Tasks with the someday tag:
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

## Ritual: today

Start of day.

1. Run `look ahead` today, replanning if the words ask.
2. Close with: Next, this evening: `/ritual review day`

- **Ambiguity and confirms:** those of `look ahead`.

## Ritual: review

Two forms, `review day` (the default) and `review week`. Captures land in the Inbox, or in the review's Area or subtree when it has a scope.

**`review day`:** end of day.

1. Run `capture`, with one question: "Anything loose from today?"
2. Run `look back` day.
3. Run `look ahead` tomorrow, picking the few.
4. Close with:
   - on a Friday, the week's last working day: Next, now: `/ritual review week`
   - on any other day: Next, tomorrow morning: `/ritual today`

**`review week`:** the week behind and ahead.

1. Run `sort`.
2. Run `capture`.
3. Run `look back` week.
4. Run `check`.
5. Run `look ahead` 7 days, spreading the load.
6. Close with:
   - when tomorrow is a working day: Next, tomorrow morning: `/ritual today`
   - otherwise: Next, on Monday: `/ritual today`

- **Ambiguity and confirms:** those of the blocks each form calls, each in its turn.
