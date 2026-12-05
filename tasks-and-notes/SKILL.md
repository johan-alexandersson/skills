---
name: tasks-and-notes
description: "Tasks, todos, notes, reminders, today, capture. Manages this project's task and note store: a tree of Areas (Home, Work) holding Tasks (with due dates and repeating routines), Notes and Sections. Use for any request to add, find, change, complete, skip or schedule tasks and notes, such as 'remind me to buy milk tomorrow', 'what's on today?', 'add to my boiler note', 'did I finish the insurance renewal?', or 'water the plants every 3 days'. Also use at the start of a session when the project's instructions ask for today's agenda."
compatibility: Requires Python 3 (python3).
---

# Tasks and notes

This skill is the only way to read or change the task and note store. The package's task commands send every read and change through it.

## Running the Tool

The Tool is `scripts/tool.py` in **this skill's folder** (the folder containing this SKILL.md), not in the project.

1. Resolve `scripts/tool.py` against this skill's folder, giving an absolute path to the script.
2. Run it as `python3 "<that absolute path>" <command> …`. Never run it as `./tool.py` or execute it directly.
3. Run it from the project folder, your normal working directory. The Tool finds the Store (`tasks.json` and `notes/`) by walking up from there.

Below, `tool` stands for `python3 "<that absolute path>"`.

## Store location

Before the first Tool call of a session, check the project's instruction file (AGENTS.md, CLAUDE.md or similar) for lines starting `Task store:` or `Task notes:`, ignoring case:

```
Task store: planning/tasks.json
Task notes: docs/notes
```

- If one is there, pass `--store <path>` (and/or `--notes <path>`) on **every** Tool call this session, after the command name.
- If only one is there, pass only that flag. The Tool's default covers the other.
- If neither is there, pass no flags.

## First run

If the Tool fails with `no store found`, don't retry or guess. Tell the user there's no task store for this project yet, and offer to create one. Outside a store project, offer this only when the user asks about tasks or notes, never at session start. Run `init` only if they agree. Then:

1. Run `tool init`, or `tool init --store <path>` if they want another location.
2. **Offer** to add this line to the project's `AGENTS.md`, creating the file if there isn't one:
   > At the start of every session, use the tasks-and-notes skill to load today's agenda.

   If you used a non-default location, offer the `Task store:` / `Task notes:` lines too.
3. If `CLAUDE.md` exists in the project root, **offer** to add the line `@AGENTS.md` to it.
4. If `GEMINI.md` exists, **offer** to add the line `Also read AGENTS.md in this folder.`
5. If there's a `.gemini/` folder but no `GEMINI.md`, tell the user:
   > Gemini CLI reads AGENTS.md only if it's listed in "context.fileName" in .gemini/settings.json, for example ["AGENTS.md", "GEMINI.md"].

Make each change only after the user says yes. A declined offer leaves the file exactly as it was. Never create `CLAUDE.md` or `GEMINI.md`. Make these edits with your own file tools. The Tool never touches instruction files.

## Session start and "today"

Run `tool status` when the agenda line asks for it at session start, and when the user asks about today ("what's on today?", "good morning", "what's overdue?").

Present it as Item lines (see "Showing Items"), in one list ordered by date:
- Lead with anything overdue, then what's due today. Missed counts go in the status column, on overdue Tasks or on Tasks due today.
- After the list, mention the Inbox count in one sentence if there is one.
- Never read out ids or the Tool's raw lines.

Run `tool status --all` only when the user asks for everything.

## Talking about Items

- **Titles, not ids.** Refer to Items by title, and by path when that's needed to tell them apart ("Pay rent under Home › Bills"). Never show an id, read one out, or ask for one. Ids are only for your Tool calls.
- **Resolving names.** Every command that changes something takes an id. To get it, run `tool find --brief "<words>"`, adding `--kind` or `--tag` when it's obvious. Each result line is `id<TAB>title<TAB>parent title`.
  - **One clear match**, meaning exactly one result whose title equals the words (ignoring case), or exactly one result in total: use its id.
  - **Ambiguous**, meaning two or more results with the same title, or two or more results and none with an exact title: ask which one they mean, by title and path ("Pay rent under Home › Bills, or Pay rent under Work › Office?"). Change nothing until they answer. Never guess.
  - **No match:** say so, and offer to create it or to search more widely (other words, or `--archived`).
- **Confirming.** Every change prints the changed Item's line. Confirm in one short sentence based on that line ("Added Buy milk to the Inbox, due tomorrow."). When the changes touch 2 or more Items, follow the sentence with them as Item lines. Make no extra call to check.
- **Store upgrades.** If a change also prints `note: store upgraded from version 1 to 2` (on stderr with `--json`), tell the user once, in a short sentence after your confirmation, that their task store was updated to the new format. Reads never upgrade, so never mention it at session start.
- **Errors** are one line, `error: … (hint: …)`. Read the hint and act on it, for example by running `view` again after a stale fingerprint, or adding context when `str-replace` matched more than once. If the fix needs a decision, ask the user in plain words. Exit code 2 means the command line was malformed; fix the call.

## Placing Items

- **Where:** the Area or parent the user names, or the Inbox when they name none.
- **A new Area:** when the user names a lasting area of life or work that doesn't exist yet ("put it under Garden"), offer to make it with `area add`, with a short slug from the name (`garden`), then place the Item once they agree.
- **A goal that finishes** ("move house by March") is a parent Task due on the deadline, with child Tasks under it, in an Area they name or the Inbox. It never becomes a new Area. When it's done, complete it and archive it like any Task.

## Tags

- No tag has a special meaning. Use the tags the user says.
- When the user speaks of a state such as waiting-for or someday ("what am I waiting on?"), look for a `Ritual tags:` line in the project's `AGENTS.md` (`Ritual tags: waiting-for = @waiting, someday = later`) and use the tag it names. Otherwise ask which tag they mean, then offer to save the answer as that line; if they decline, ask again next time.
- Every Item with a tag: `tool find "" --tag <t>`, with a higher `--limit` when it ends in `+N more`.

## Showing Items

Whenever you show the user 2 or more Items, show them as **Item lines** inside a plain code block (three backticks, no language), never as prose, a Markdown list or a table. One Item named in passing gets a sentence instead; one Item shown on its own is its single Item line.

```
Home
  ▸ Bills
      [ ] Pay rent            Fri 27 Nov   overdue · missed 2   ↻
      [x] Insurance renewal   today
  [ ] Fix the fence
  [ ] Call the plumber        Tue 1 Dec
  📄  Boiler
```

- **Task:** `[ ]` open or `[x]` done, then the title, the date, the status, and `↻` last if it repeats.
- **Note:** `📄`, two spaces, the title. **Section:** `▸ ` and the title. **Area:** its name alone, at the top of a tree.
- **Date:** "today", "tomorrow" or "yesterday", otherwise like "Tue 1 Dec", adding the year only when it isn't this year. Write dates in sentences the same way. No date, no text. A Task done today shows "today"; a finished recurring Task shows `[x]` and no date.
- **Status:** only `overdue`, `due today` and `missed N`, joined by ` · `. Never write open, upcoming, done or finished: the box and the date say that.
- **Columns:** pad indentation plus title to the longest in the block, so dates line up across a tree's levels, and dates to the longest date, with at least two spaces between columns. Cut a title over 40 characters to 39 and `…`. `📄` is two columns wide, so it takes one space less than `[ ]`.
- **Flat list:** for views ordered by date (the agenda, a week, a review). When the Items come from more than one place, add the path (`Home › Bills`) as the last column.
- **Tree:** for structure ("what's in Home?", a plan's outline), or Items from several parents that aren't ordered by date. Indent two spaces per level, children under their parent, keep the date column aligned across levels, and draw no lines.
- **Groups** (done, skipped, missed) each get their own block, with the group's name as a plain line before it.
- Ids never appear.

## Output

The Tool's own output, for you to read, never to show as it is. One Item per line: `<id>  <marker> <title>  <path>  <date>  <status>`, with empty fields left out. Markers: ○ open Task, ✓ done Task, ¶ Note, § Section. Status is one of `open`, `upcoming`, `due today`, `overdue`, `done today`, `done` or `finished`, with ` (missed N)` for missed Occurrences and ` ↻` for a recurring Task. Paths join the Area and parents with ` › `. Add `--json` to any command for raw data.

Dates are `yyyy-MM-dd`. Work out "tomorrow" or "next Friday" from today's date (run `date +%F` if you don't know it).

## Commands

Every command takes `--store`, `--notes` and `--json`, written after the command (after the subcommand for `recurrence` and `area`): `tool status --store planning/tasks.json`. `<id>` is always an Item id from `find`; a `<slug>` names an Area (`inbox`, `home`).

**Store**
- `init` — create `tasks.json` (with the Inbox) and `notes/` here, or at `--store`

**Reading**
- `status [--all]` — today's agenda: overdue, due today, done today, the next 3 days (5 lines at most), Inbox count; 20 lines at most
- `agenda --days N` — overdue Tasks, then each day's Tasks from today for N days
- `tree [<id>] [--depth N] [--archived]` — the outline of every Area, or one subtree
- `show <id> [--children]` — one Item in full: tags, priority, repeats, next dates, completions, exceptions, content or Note body
- `find <text> [--tag t] [--kind task|note|section] [--archived] [--limit N] [--brief]` — search titles, Task content and Note bodies (default limit 10)

**Changing Items**
- `add task <title> [--under <id> | --area <slug>] [--due d] [--content md] [--tag t]… [--priority p]` — Inbox by default
- `add note <title> [--under <id> | --area <slug>] [--content md] [--tag t]…` — creates the Note's file
- `add section <title> [--under <id> | --area <slug>]`
- `edit <id> [--title t] [--due d | --due none] [--tag t]… | [--no-tags] [--priority p]` — repeated `--tag` sets the full list
- `move <id> (--under <id> | --area <slug>) [--position n]`
- `archive <id>` / `unarchive <id>`
- `delete <id> [--recursive]` — for good; refuses an Item with children unless `--recursive`
- `area add <slug> <name>` / `area rename <slug> <name>` — an Area is a lasting area of life or work; a slug never changes

Priority is `priority1` (highest), `priority2`, `priority3` or `standard`, for Tasks only.

**Occurrences**
- `complete <id> [--date d]` — the Occurrence in effect, or the one originally on `d` (`--date` for recurring Tasks only)
- `uncomplete <id> [--completion cid]` — remove the latest Completion, or the one `show` lists as `cid`
- `skip <id> [--date d]` — recurring Tasks only
- `reschedule <id> --date d --to d2` — move the one Occurrence originally on `d`; recurring Tasks only. Lines show the date an Occurrence is due now; if `show` lists an exception `o → <that date>`, its original date is `o`

**Recurrence**
- `recurrence <id> set '<rule-json>' [--after N | --until d]` — prints the Task, `due moved to …` if it moved, and `first: d`
- `recurrence <id> clear` — make it one-off again, keeping `due`
- `recurrence <id> show` — the rule in words and the next 5 dates

**Text** (a Note's body, or a Task's content)
- `view <id> [--range A B]` — numbered lines, then `fingerprint: …`
- `str-replace <id> --old <text> --new <text> [--all]` — `--old` must match exactly once, unless `--all`
- `insert <id> --line N --text <md> [--expect fp]` — after line N; 0 is the top
- `write <id> --text <md> [--expect fp]` — replace the whole text
- `append <id> <md>` — add at the end, on a new line

## Guidelines

**Where content goes.** Short details go in a Task's `--content`. Anything long, or worth editing by hand, becomes a child Note (`add note … --under <task id>`).

**Editing text.**
- Run `view` before `insert` or `write`, and pass its fingerprint as `--expect`.
- Use `str-replace` for small changes, with enough context to match exactly once.
- Use `append` to add to the end.
- Change Note bodies only through these commands, never by writing the file with your own tools. That keeps the frontmatter and the fingerprint guard intact. People may edit Note files anywhere.

**Recurrence.** Turn routines into Rule JSON. Weekdays are `mon tue wed thu fri sat sun`.

| Routine | Rule JSON |
|---|---|
| Every day / every 3 days | `{"frequency":"daily","interval":1}` / `{"frequency":"daily","interval":3}` |
| Every week, on `due`'s weekday | `{"frequency":"weekly","interval":1}` |
| Mon, Wed and Fri | `{"frequency":"weekly","interval":1,"weekdays":[{"weekday":"mon"},{"weekday":"wed"},{"weekday":"fri"}]}` |
| Every 2 weeks on Tuesday | `{"frequency":"weekly","interval":2,"weekdays":[{"weekday":"tue"}]}` |
| Every month, on `due`'s day | `{"frequency":"monthly","interval":1}` |
| The 1st and 15th | `{"frequency":"monthly","interval":1,"daysOfMonth":[1,15]}` |
| The last day of the month | `{"frequency":"monthly","interval":1,"daysOfMonth":[-1]}` |
| The 2nd Tuesday | `{"frequency":"monthly","interval":1,"weekdays":[{"weekday":"tue","position":2}]}` |
| The last Friday | `{"frequency":"monthly","interval":1,"weekdays":[{"weekday":"fri","position":-1}]}` |
| Every quarter, on the 1st | `{"frequency":"monthly","interval":3,"daysOfMonth":[1]}` |
| Every year, on `due`'s date | `{"frequency":"yearly","interval":1}` |
| Every March 15 | `{"frequency":"yearly","interval":1,"months":[3],"daysOfMonth":[15]}` |
| The 4th Thursday of November | `{"frequency":"yearly","interval":1,"months":[11],"weekdays":[{"weekday":"thu","position":4}]}` |

- `position` is 1–4 or -1 (last), and only with `monthly` or `yearly`. `daysOfMonth` can't be combined with `weekdays`.
- Ends: `--after N` for N Occurrences, `--until d` to end on a date. With neither, it never ends.
- Add the Task first, with `--due` set to the first date if the user named one, then `recurrence set`. A Task with no `due` starts today.
- When the Tool says `due moved to …`, tell the user the first date.
- Times of day, hourly rules, week numbers and days of the year aren't supported. When the Tool refuses a rule, explain in plain words and offer the nearest supported pattern.

**Completing, skipping, postponing.**
- "Done", "finished", "paid": `complete`. For a recurring Task this records the Occurrence in effect, and the Task moves on to its next one.
- "Skip it this time": `skip`, on recurring Tasks only.
- Postponing a one-off Task: `edit <id> --due <new date>`.
- Moving one Occurrence of a recurring Task: `reschedule <id> --date <its date> --to <new date>`. The rest of the Series stays put. Use `edit --due` on a recurring Task only to move the whole Series.
- `uncomplete` undoes a mistaken `complete`.
