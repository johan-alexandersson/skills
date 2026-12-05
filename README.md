# Skills

Agent skills I use in my workflow. They fall into two groups. The pathfinder skills work together to take a large, vague problem through to built code. The tasks-and-notes skills keep track of my own tasks, routines and notes, in a form I can read myself. Each skill's folder holds its own `SKILL.md`. Any templates and references a skill needs live in the same folder.

## Install

Clone the repo and link the skills you want into `~/.claude/skills`:

## Working with pathfinder

`/pathfinder` is the way in when a problem is too big or too vague to start on. It grows a **design tree** of the smaller questions between you and the finished result, and you answer one per session.

1. **Plant.** Run `/pathfinder` with the problem. It writes `DESIGN-TREE.md` and `GLOSSARY.md`, then stops.
2. **Grow.** Run it again each session. It picks the next task and hands it to `/research`, `/ideation`, `/prototype` or `/critique`. Decisions go into `DECISIONS.md`.
3. **Prune.** Once the files pass about 600 lines, run `/pruning`.
4. **Build.** `/define` turns the settled design into a spec and tickets, and `/implement` builds them.

## Working with tasks and notes

`tasks-and-notes` is a task manager for the things *you* need to do, not a queue of work for the agent. The store is a `tasks.json` and a `notes/` folder of Markdown files you can edit yourself. Areas (Home, Work) hold Tasks, Notes and Sections, and the Inbox catches everything else. Items are always shown as aligned lines you can read at a glance.

- **Just ask:** "remind me to buy milk tomorrow", "water the plants every 3 days", "what's on today?".
- **`/log`** makes changes in one line: `/log paid the rent, and add call the bank`.
- **`/ritual`** runs a guided routine. `today`, `review day` and `review week` form a daily and weekly rhythm. They're built from smaller Rituals you can also run alone: `sort`, `look back`, `check`, `look ahead`, `focus`, `plan <goal>` and `tidy`. Any of them can be limited to an Area or a subtree (`/ritual sort Home`).

You can add or replace Rituals with `## Ritual: <name>` sections in a project's `AGENTS.md`. `/ritual set me up for GTD` (or Building a Second Brain) copies a ready-made set of Rituals there. `/log` and `/ritual` only run when you type them, and the skill needs Python 3.

## Skills

| Skill | What it's for | Source |
|---|---|---|
| [pathfinder](pathfinder/) | Grow a design tree of session-sized tasks for a large or vague problem | Original |
| [research](research/) | Investigate a question against primary sources and save cited notes | Original |
| [ideation](ideation/) | Diverge and converge on a user-facing design question | Original |
| [prototype](prototype/) | Build a throwaway artifact to answer a design or logic question | Original |
| [critique](critique/) | Pressure-test a design one hard question at a time and record the decisions | Adapted from Matt Pocock's [grill-me](https://github.com/mattpocock/skills) |
| [pruning](pruning/) | Keep a design tree and its decisions small enough to load in full | Original |
| [define](define/) | Turn a settled design into a spec and agent-ready tickets | Original |
| [implement](implement/) | Build tickets test-first, reviewed and committed one at a time | Original |
| [idea-to-design-tree](idea-to-design-tree/) | One-off migration from pathfinder's older `IDEA-TREE.md` format | Original |
| [tasks-and-notes](tasks-and-notes/) | Keep your own tasks, routines and notes in a store you can read and edit | Original |
| [log](log/) | `/log`: capture and change tasks and notes in one line | Original |
| [ritual](ritual/) | `/ritual`: guided daily and weekly routines over your tasks, with GTD and BASB adaptations | Original |
| [improve-codebase-architecture](improve-codebase-architecture/) | Find opportunities to deepen a codebase's architecture and critique the one you pick | From [mattpocock/skills](https://github.com/mattpocock/skills) |
| [teach](teach/) | Teach a topic over several sessions as interactive HTML lessons | From [mattpocock/skills](https://github.com/mattpocock/skills) |
| [teach-md](teach-md/) | Teach a topic from a prewritten Markdown-only curriculum | Markdown variant of teach |
| [unslop](unslop/) | Cut AI tells from writing | Adapted from poteto's [pstack](https://github.com/cursor/plugins/tree/main/pstack) |
| [swiftui-expert-skill](swiftui-expert-skill/) | SwiftUI guidance on state, composition, performance and modern APIs | From [AvdLee/SwiftUI-Agent-Skill](https://github.com/AvdLee/SwiftUI-Agent-Skill) |

## Credits

- [Matt Pocock's skills](https://github.com/mattpocock/skills): `improve-codebase-architecture` and `teach` come from there. `critique` grew out of his `grill-me`, and its one-question-at-a-time interview with a recommended answer started as his.
- [Antoine van der Lee's SwiftUI Agent Skill](https://github.com/AvdLee/SwiftUI-Agent-Skill): `swiftui-expert-skill` is vendored from there.
- [Lauren Tan's (poteto) pstack](https://github.com/cursor/plugins/tree/main/pstack): `unslop` comes from there, with small modifications.
- Pathfinder's design tree takes its name and idea from Frederick P. Brooks's *The Design of Design*.
- `/ritual`'s method adaptations follow David Allen's *Getting Things Done* and Tiago Forte's *Building a Second Brain*.

## License

MIT, see [LICENSE](LICENSE). The skills that come from other repos are also MIT and keep their original copyright notice in a `LICENSE` file inside their own folder.
