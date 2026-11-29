---
name: log
description: "Direct changes to tasks and notes, typed as /log <words>, /log task <...> or /log note <...>: capture tasks and notes (in the Inbox unless a place is named, with dates and repeating routines), mark tasks done or skipped, postpone, move or reschedule them, edit them, append to a note, or break a task down into steps. Runs only when the user types /log."
disable-model-invocation: true
---

# /log: direct changes

Use the `tasks-and-notes` skill for every read and change in this command. Don't run any script yourself.

**Forms:** `/log <words>`, `/log task <…>`, `/log note <…>`. After `task` or `note`, everything captured is that kind.

If nothing follows `/log`, ask "What should I log?" and stop.

Work out which change the words describe, and make it. One `/log` can hold several changes ("paid the rent, and add call the bank"): make each in turn.

## Capture

1. **Split the words into Items.** Each separate thing to do becomes a Task, and a piece of information to keep becomes a Note. "buy milk and call the plumber about the boiler" is two Tasks.
2. **Placement:** the Inbox, unless the words name a Project or an existing parent ("for the house move…"). Then resolve it with `find --brief` and place the Item there with `--under` or `--project`.
3. **A plain date** ("tomorrow", "by Friday"): pass it as `--due` to `add task`.
4. **A repeating phrase** ("every 3 days", "on the 1st of each month"): add the Task, then give it a Recurrence with `recurrence <id> set '<rule-json>'`, within the supported patterns. Report the first Occurrence the Tool prints (`first: …`), and say so if `due` moved to match the rule.
5. **A Note:** when `/log note` names an existing Note ("boiler: serviced today" names "Boiler"), find it with `find --brief --kind note` and `append` the rest ("serviced today") to it. When no Note matches, create one with `add note`, using the name as its title and the rest as `--content`.
6. **Details:** short details go in the Task's `--content`. Anything long becomes a child Note.

## Complete and skip

1. Split the words into the Tasks they name: "paid rent and called mum" names two. Resolve each one with `find --brief --kind task`, using its key words ("rent", "mum").
2. Run `complete <id>` for each, or `skip <id>` when the words say to skip ("skip watering today"; recurring Tasks only).
3. When the user means an Occurrence other than the one in effect, pass `--date <its original date>`.
4. Complete the clear matches first, then ask about the ambiguous ones.

## Postpone, move and reschedule

Find the Task with `find --brief`.
- **A one-off Task to a new date:** `edit <id> --due <new date>`.
- **One Occurrence of a recurring Task (↻):** `reschedule <id> --date <its original date> --to <new date>`. The rest of the Series stays put. Use `edit <id> --due` on a recurring Task only when the user says to move the whole Series ("move the gym to Tuesdays from now on").
- **To another place:** `move <id> --under <parent id>` or `move <id> --project <slug>`.

## Edit

- Rename, retag or reprioritise with `edit`. Archive with `archive`; delete for good with `delete` only when the user says delete.
- Change a Task's content or a Note's body with `str-replace` for a small change, `append` to add at the end, or `view` then `insert` or `write` with `--expect`.

## Break a Task down

"Break down Move house into: book van, pack kitchen, change address": find the Task, then add each step as a child Task with `add task <step> --under <id>`, in the order given.
- **Steps the user lists** are created directly.
- **No steps given** ("break down Move house"): propose the steps as a tree of Item lines under the Task, and create them once the user agrees.

Planning a whole goal by interview, with questions and dates, is `/ritual plan`, not `/log`.

## Applying and confirming

Show 2 or more Items as Item lines (as the `tasks-and-notes` skill shows them), never as prose or a Markdown list.

A plainly requested change is applied directly, without proposing first. Changes to several Items the user didn't spell out, or reorganising (moving, archiving or deleting several Items), are shown first and made once they agree. A single named move or archive is a plain request.

- **Ambiguity:** when a name or place matches several Items, ask which one by title and path, and change nothing for it until the user answers. Changes to the clear ones are already made.
- **Confirms:** one short sentence, then the changed Items as Item lines when there are 2 or more ("Captured 2 Tasks in the Inbox:", then their lines). Say what was captured and where, the first date for each recurring Task, the next due date for a completed recurring Task ("Done: Gym, next due Mon 30 Nov."), and any new date ("Moved Dentist call to Fri 4 Dec.").
