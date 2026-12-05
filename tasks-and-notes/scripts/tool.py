#!/usr/bin/env python3
"""The tasks-and-notes Tool: the only reader and writer of a Store.

Contract: docs/tool/SPEC.md. Standard library only, Python 3.8+.
"""
import argparse
import bisect
import calendar
import collections
import datetime
import hashlib
import itertools
import json
import os
import re
import secrets
import sys

STORE_FILE = "tasks.json"
NOTES_DIR = "notes"
VERSION = 2
ID_ALPHABET = "0123456789abcdefghjkmnpqrstvwxyz"  # Crockford base32, lowercase (SPEC §1.4)
ID_LENGTH = 6
SLUG_PATTERN = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*\Z")  # SPEC §1.2
PRIORITIES = ["standard", "priority3", "priority2", "priority1"]  # navi's enum, 1 is highest


class ToolError(Exception):
    """A refused operation: one line on stderr, exit code 1 (SPEC §6.2)."""

    def __init__(self, what, hint=None):
        super().__init__(what)
        self.what = what
        self.hint = hint

    def __str__(self):
        return "error: %s (hint: %s)" % (self.what, self.hint) if self.hint else "error: " + self.what


# --- Dates (SPEC §1.3) --------------------------------------------------------
# Dates are naive local days, kept as yyyy-MM-dd strings, which sort as dates.

DATE_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}\Z")


def check_date(text):
    if DATE_PATTERN.match(text):
        try:
            datetime.date.fromisoformat(text)
            return text
        except ValueError:
            pass
    raise ToolError("invalid date '%s'" % text, "use yyyy-MM-dd")


def add_days(day, n):
    return (datetime.date.fromisoformat(day) + datetime.timedelta(days=n)).isoformat()


def today():
    """The local date, or TASKS_AND_NOTES_TODAY (a hidden override for tests)."""
    override = os.environ.get("TASKS_AND_NOTES_TODAY")
    return check_date(override) if override else datetime.date.today().isoformat()


# --- Store -------------------------------------------------------------------

def store_path_from_flag(flag):
    """--store names tasks.json itself (any path ending in .json) or a folder holding it."""
    path = os.path.abspath(flag)
    return path if path.endswith(".json") and not os.path.isdir(path) else os.path.join(path, STORE_FILE)


def notes_dir(args, store_path):
    """SPEC §2.3: notes/ beside tasks.json, unless --notes (relative to the working directory)."""
    return os.path.abspath(args.notes) if args.notes else os.path.join(os.path.dirname(store_path), NOTES_DIR)


def find_store(args):
    """SPEC §2: --store, else walk up from the working directory."""
    if args.store:
        path = store_path_from_flag(args.store)
        if not os.path.isfile(path):
            raise ToolError("no store at %s" % path,
                            "run 'init --store %s' to create one, or check the path" % args.store)
        return path
    folder = os.getcwd()
    while True:
        candidate = os.path.join(folder, STORE_FILE)
        if os.path.isfile(candidate):
            return candidate
        parent = os.path.dirname(folder)
        if parent == folder:
            raise ToolError("no store found from %s" % os.getcwd(),
                            "run 'init' to create one here, or pass --store")
        folder = parent


def _migrate_1_to_2(data):
    """[0017]: `projects` became `areas`; nothing else changes."""
    data["areas"] = data.pop("projects")


# SPEC §1.5: one migration per version step, applied in order on load.
MIGRATIONS = {1: _migrate_1_to_2}

# Lines printed after a command's own output (SPEC §1.5); on stderr with --json.
NOTICES = []


class Store:
    """A loaded tasks.json plus where its notes live."""

    def __init__(self, args):
        self.path = find_store(args)
        self.notes = notes_dir(args, self.path)
        try:
            with open(self.path, encoding="utf-8") as f:
                self.data = json.load(f)
        except (OSError, ValueError) as e:
            raise ToolError("could not read %s: %s" % (self.path, e))
        version = self.data.get("version") if isinstance(self.data, dict) else None
        if type(version) is int and version > VERSION:
            raise ToolError("store version %d in %s is newer than this Tool" % (version, self.path),
                            "update the tasks-and-notes package")
        if type(version) is not int or version < 1:
            raise ToolError("unsupported store version %s in %s" % (json.dumps(version), self.path),
                            "this Tool reads versions 1 to %d" % VERSION)
        self.upgraded_from = version if version < VERSION else None
        self.repaired = False
        for step in range(version, VERSION):
            MIGRATIONS[step](self.data)
            self.data["version"] = step + 1

    def save(self):
        """Writes the Store in the current version. Saving a Store loaded from an
        older version queues the upgrade notice (SPEC §1.5)."""
        save(self.path, self.data)
        if self.upgraded_from is not None:
            NOTICES.append("note: store upgraded from version %d to %d" % (self.upgraded_from, VERSION))
            self.upgraded_from = None
        self.repaired = False

    def save_repair(self):
        """A repaired `contentRef` (SPEC §3) is saved at once, except in a Store loaded
        from an older version: reads never write it (§1.5), so it waits for the next change."""
        if self.upgraded_from is None:
            self.save()
        else:
            self.repaired = True

    @property
    def areas(self):
        return self.data["areas"]

    def area(self, slug):
        for area in self.areas:
            if area["id"] == slug:
                return area
        raise ToolError("no area '%s'" % slug, "'area add %s <name>'" % slug)

    def locate(self, item_id):
        """Returns a Location for the Item with this id, or fails naming 'find'."""
        for area in self.areas:
            found = _locate(item_id, area, area, [])
            if found:
                return found
        raise ToolError("unknown id '%s'" % item_id, "use 'find' to look it up")

    def locations(self, archived):
        """A Location for every Item in tree order; archived subtrees only if asked."""
        for area in self.areas:
            yield from _locations(area, area, [], archived)

    def new_id(self):
        """SPEC §1.4: checked against every id in the Store, archived Items included."""
        taken = set()
        for area in self.areas:
            for item in walk(area["items"] + area["archived"]):
                taken.add(item["id"])
                taken.update(r["id"] for r in item.get("completions", []) + item.get("exceptions", []))
        while True:
            candidate = "".join(secrets.choice(ID_ALPHABET) for _ in range(ID_LENGTH))
            if candidate not in taken:
                return candidate


def active_key(owner, area):
    """The key of an owner's live child list: an Area's `items`, an Item's `children`."""
    return "items" if owner is area else "children"


class Location:
    """Where an Item sits: its Area, its ancestors (outermost first), and its owner,
    the Area or parent Item whose `items`/`children` or `archived` list holds it."""

    def __init__(self, item, area, ancestors, owner, archived):
        self.item, self.area, self.ancestors = item, area, ancestors
        self.owner, self.archived = owner, archived

    def owner_list(self, archived):
        key = "archived" if archived else active_key(self.owner, self.area)
        return self.owner.setdefault(key, [])

    @property
    def siblings(self):
        return self.owner_list(self.archived)

    @property
    def path(self):
        return join_path(self.area, self.ancestors)

    @property
    def parent_title(self):
        """The parent Item's title, or the Area's name for a top-level Item."""
        return self.ancestors[-1]["title"] if self.ancestors else self.area["name"]

    @property
    def child_path(self):
        """The path of this Item's children."""
        return join_path(self.area, self.ancestors + [self.item])


def join_path(area, ancestors):
    return " › ".join([area["name"]] + [a["title"] for a in ancestors])


def child_items(owner, area, archived=True):
    """(item, is_archived) for an owner's live children, then its archived ones."""
    for item in owner.get(active_key(owner, area), []):
        yield item, False
    if archived:
        for item in owner.get("archived", []):
            yield item, True


def _locations(owner, area, ancestors, archived):
    for item, is_archived in child_items(owner, area, archived):
        yield Location(item, area, ancestors, owner, is_archived)
        yield from _locations(item, area, ancestors + [item], archived)


def _locate(item_id, owner, area, ancestors):
    for item, archived in child_items(owner, area):
        if item["id"] == item_id:
            return Location(item, area, ancestors, owner, archived)
        found = _locate(item_id, item, area, ancestors + [item])
        if found:
            return found
    return None


def walk(items):
    """Every Item in these lists and below, archived children included."""
    for item in items:
        yield item
        yield from walk(item.get("children", []) + item.get("archived", []))


def save(path, data):
    """tasks.json, pretty-printed and written atomically (SPEC §1.1)."""
    write_atomic(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def write_atomic(path, text):
    """Temp file in the same folder, then os.replace: a crash never leaves a partial file."""
    folder = os.path.dirname(path)
    tmp = os.path.join(folder, ".%s.%d.tmp" % (os.path.basename(path), os.getpid()))
    try:
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except OSError as e:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise ToolError("could not write %s: %s" % (path, e.strerror))


# --- Output (SPEC §6) --------------------------------------------------------

MARKERS = {"note": "¶", "section": "§"}


def task_due(task):
    return task.get("schedule", {}).get("due")


def is_recurring(task):
    return "recurrence" in task.get("schedule", {})


class Status(collections.namedtuple("Status", "word marker date missed recurring")):
    """A Task's computed status (SPEC §4.2): the status word, marker and date shown."""

    @property
    def text(self):
        """The status column: the word, any missed count, and ↻ for recurring Tasks."""
        return (self.word + (" (missed %d)" % self.missed if self.missed else "")
                + (" ↻" if self.recurring else ""))


def task_status(item):
    return recurring_status(item) if is_recurring(item) else one_off_status(item)


def one_off_status(item):
    """SPEC §4.2 rows 1–6."""
    now = today()
    due = task_due(item)
    completions = item.get("completions", [])
    if any(c["completedAt"] == now for c in completions):
        word, marker = "done today", "✓"
    elif completions:
        word, marker = "done", "✓"
    elif due is None:
        word, marker = "open", "○"
    else:
        word, marker = due_word(due, now), "○"
    return Status(word, marker, due, 0, False)


def due_word(date, now):
    """SPEC §4.2: an unresolved date is overdue, due today or upcoming."""
    return "overdue" if date < now else "due today" if date == now else "upcoming"


def recurring_status(item):
    """SPEC §4.2 rows 7–11."""
    now = today()
    state = occurrence_state(item)
    if state.held:
        return Status("done today", "✓", now, 0, True)
    if state.in_effect is None:
        return Status("finished", "✓", None, 0, True)
    e = state.in_effect.effective
    return Status(due_word(e, now), "○", e, state.missed, True)


def item_status(item):
    """The status column of a Task, or None for other kinds."""
    return task_status(item).text if item["kind"] == "task" else None


def item_line(item, path=None, status=None):
    """SPEC §6.1. `status` overrides a Task's computed one, for agenda's later days."""
    if item["kind"] == "task":
        status = status or task_status(item)
        marker, date, text = status.marker, status.date, status.text
    else:
        marker, date, text = MARKERS[item["kind"]], item.get("contentRef"), None
    fields = [item["id"], "%s %s" % (marker, item["title"]), path, date, text]
    return "  ".join(f for f in fields if f)


def print_json(value):
    print(json.dumps(value, indent=2, ensure_ascii=False))


def print_item(args, item, path, **extra):
    """A single-Item result: its line, or {"item", "path"} with --json (SPEC §6.2).
    `extra` keys join the JSON only; text output prints them itself."""
    if args.json:
        print_json(dict({"item": item, "path": path}, **extra))
    else:
        print(item_line(item, path))


# --- Notes (SPEC §3) -----------------------------------------------------------
# A Note's body lives in a Markdown file under the notes folder, which people own.
# `contentRef` is its path relative to that folder; frontmatter links it back by id.

def note_body(text):
    """A Note body as the Tool writes it: ending in a newline unless it is empty."""
    return text if not text or text.endswith("\n") else text + "\n"


ILLEGAL_IN_NAMES = re.compile(r'[/\\:*?"<>|\x00-\x1f\x7f-\x9f]')
NAME_CAP = 120


def note_stem(title, item_id):
    """The file name a title gives, before `.md`: illegal and control characters become
    `-`, whitespace is collapsed, spaces and dots are trimmed, and the length is capped."""
    stem = " ".join(ILLEGAL_IN_NAMES.sub("-", title).split()).strip(" .")
    return stem[:NAME_CAP].rstrip(" .") or item_id


def free_name(folder, stem, current_file=None):
    """`stem.md`, or `stem 1.md`, `stem 2.md`, … if that is taken in `folder` by a
    file other than `current_file` (the Note's own file, when renaming it)."""
    for n in itertools.count():
        name = stem + (" %d" % n if n else "") + ".md"
        path = os.path.join(folder, name)
        if not os.path.exists(path) or (current_file and os.path.samefile(path, current_file)):
            return name


def split_frontmatter(raw):
    """(frontmatter lines, body). The frontmatter is a first line `---` closed by a
    later `---` line; a file without one has None and is all body."""
    lines = raw.split("\n")
    if lines[0].rstrip("\r") == "---":
        for i in range(1, len(lines)):
            if lines[i].rstrip("\r") == "---":
                return lines[1:i], "\n".join(lines[i + 1:])
    return None, raw


FRONTMATTER_ID = re.compile(r"id:\s*(.*?)\s*\Z")


def frontmatter_id(frontmatter):
    """The value of the frontmatter's `id:` line, or None. Only that line is parsed."""
    for line in frontmatter or []:
        match = FRONTMATTER_ID.match(line)
        if match:
            return match.group(1).strip("\"'")
    return None


def frontmatter_text(frontmatter, item_id):
    """The frontmatter block, with an `id:` line first if it has none."""
    lines = frontmatter or []
    if frontmatter_id(lines) is None:
        lines = ["id: " + item_id] + lines
    return "---\n" + "".join(line + "\n" for line in lines) + "---\n"


def read_text(path):
    """A file's text exactly as stored: UTF-8, line endings untranslated."""
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def scan_notes(folder, item_id):
    """The first `.md` file under `folder`, in name order, whose frontmatter id is `item_id`."""
    for root, dirs, files in os.walk(folder):
        dirs.sort()
        for name in sorted(files):
            if not name.endswith(".md"):
                continue
            path = os.path.join(root, name)
            try:
                frontmatter, _ = split_frontmatter(read_text(path))
            except (OSError, UnicodeDecodeError):
                continue
            if frontmatter_id(frontmatter) == item_id:
                return path
    return None


class NoteFile:
    """A Note's file: its path, frontmatter lines and body. When `contentRef` doesn't
    resolve, the file is found by its frontmatter id and the ref is repaired and saved."""

    def __init__(self, store, item):
        self.path = os.path.join(store.notes, *item.get("contentRef", "").split("/"))
        if not os.path.isfile(self.path):
            self.path = scan_notes(store.notes, item["id"])
            if self.path is None:
                raise ToolError("note file for %s not found" % item["id"],
                                "restore the file or recreate the note")
            set_content_ref(store, item, self.path)
            store.save_repair()
        self.item_id = item["id"]
        try:
            self.frontmatter, self.body = split_frontmatter(read_text(self.path))
        except (OSError, UnicodeDecodeError) as e:
            raise ToolError("could not read note file %s: %s" % (item["contentRef"], e),
                            "check the file is readable UTF-8 text")
        found = frontmatter_id(self.frontmatter)
        if found is not None and found != self.item_id:
            raise ToolError("note file %s carries id '%s', not '%s'" % (item["contentRef"], found, self.item_id),
                            "fix its id: line, or restore the note's own file")

    def write(self, body):
        """Writes `body` as given under the frontmatter, merging in the `id:` line if it
        is missing. Every other frontmatter line is kept exactly as it was (SPEC §3)."""
        write_atomic(self.path, frontmatter_text(self.frontmatter, self.item_id) + body)
        self.body = body

    def rename(self, store, item):
        """Renames the file after the Item's title, in the folder it is in now."""
        folder = os.path.dirname(self.path)
        target = os.path.join(folder, free_name(folder, note_stem(item["title"], item["id"]), self.path))
        if target != self.path:
            os.rename(self.path, target)
            self.path = target
        set_content_ref(store, item, self.path)
        if frontmatter_id(self.frontmatter) is None:
            self.write(self.body)


class Text:
    """An Item's text (SPEC §7.6): a Note's body, or a Task's `content`, read once so
    that a change is checked and written against the same reading."""

    def __init__(self, store, item):
        if item["kind"] == "section":
            raise ToolError("a section has no text")
        self.store, self.item = store, item
        self.note = NoteFile(store, item) if item["kind"] == "note" else None
        self.value = self.note.body if self.note else item.get("content", "")

    def expect(self, expected):
        """The stale-text guard: fails unless the text still has the viewed fingerprint."""
        if expected is not None and expected != fingerprint(self.value):
            raise ToolError("text changed since it was viewed", "view again")

    def write(self, value):
        """Writes the new text: into the Note's file, ending in a newline like every
        body the Tool writes, or into the Task's `content`, dropped when empty."""
        if self.note:
            self.note.write(note_body(value))
            if self.store.repaired:
                self.store.save()
        else:
            if value:
                self.item["content"] = value
            else:
                self.item.pop("content", None)
            self.store.save()
        self.value = value


def own_note_file(store, item):
    """The path of a Note's own file, or None for other kinds, or when its file is
    missing or carries another id (a file the Tool must not touch)."""
    if item["kind"] != "note":
        return None
    try:
        return NoteFile(store, item).path
    except ToolError:
        return None


def set_content_ref(store, item, path):
    item["contentRef"] = os.path.relpath(path, store.notes).replace(os.sep, "/")


def create_note_file(store, item, body):
    """Creates the Note's file, with frontmatter and `body`, and records `contentRef`."""
    os.makedirs(store.notes, exist_ok=True)
    path = os.path.join(store.notes, free_name(store.notes, note_stem(item["title"], item["id"])))
    write_atomic(path, frontmatter_text(None, item["id"]) + note_body(body))
    set_content_ref(store, item, path)


# --- Commands ----------------------------------------------------------------

def clean_title(title):
    title = " ".join(title.split())
    if not title:
        raise ToolError("title is empty", "give the Item a title")
    return title


def check_priority(priority):
    if priority not in PRIORITIES:
        raise ToolError("invalid priority '%s'" % priority,
                        "use %s or %s" % (", ".join(PRIORITIES[:-1]), PRIORITIES[-1]))
    return priority


# SPEC §1.3: which kinds of Item may carry each optional field.
FIELD_KINDS = {"tag": {"task", "note"}, "priority": {"task"}, "content": {"task", "note"},
               "due": {"task"}}


def refuse_fields(kind, **given):
    """Fails on the first given flag that the kind can't carry."""
    for name, value in given.items():
        if value and kind not in FIELD_KINDS[name]:
            raise ToolError("--%s doesn't apply to a %s" % (name, kind))


def destination(store, args):
    """The sibling list and path that --under or --area (default: the Inbox) names."""
    if args.under:
        parent = store.locate(args.under)
        return parent, parent.item.setdefault("children", []), parent.child_path
    area = store.area(args.area or "inbox")
    return None, area["items"], area["name"]


def cmd_add(args):
    store = Store(args)
    _, siblings, path = destination(store, args)
    refuse_fields(args.kind, tag=args.tag, priority=args.priority, content=args.content,
                  due=args.due)
    item = {"id": store.new_id(), "kind": args.kind, "title": clean_title(args.title)}
    if args.tag:
        item["tags"] = args.tag
    if args.priority:
        item["priority"] = check_priority(args.priority)
    if args.kind == "note":
        create_note_file(store, item, args.content or "")
    elif args.content:
        item["content"] = args.content
    if args.due:
        item["schedule"] = {"due": check_date(args.due)}
    siblings.append(item)
    store.save()
    print_item(args, item, path)


def cmd_edit(args):
    store = Store(args)
    loc = store.locate(args.id)
    item = loc.item
    refuse_fields(item["kind"], tag=args.tag, priority=args.priority, due=args.due)
    if args.title is not None:
        title = clean_title(args.title)
        # Read the Note's file before changing anything: it may need repair, or fail.
        note = NoteFile(store, item) if item["kind"] == "note" else None
        item["title"] = title
        if note:
            note.rename(store, item)
    if args.tag:
        item["tags"] = args.tag
    elif args.no_tags:
        item.pop("tags", None)
    if args.priority is not None:
        item["priority"] = check_priority(args.priority)
    moved = None
    if args.due == "none" and is_recurring(item):
        raise ToolError("a recurring task needs a due date", "'recurrence clear' first")
    if args.due == "none":
        # A schedule is dropped only once nothing is left in it.
        item.get("schedule", {}).pop("due", None)
        if not item.get("schedule"):
            item.pop("schedule", None)
    elif args.due is not None:
        schedule = item.setdefault("schedule", {})
        schedule["due"] = check_date(args.due)
        if "recurrence" in schedule:
            moved = snap(schedule)
    store.save()
    print_item(args, item, loc.path)
    print_snap_notice(args, moved, item)


def cmd_move(args):
    store = Store(args)
    loc = store.locate(args.id)
    if loc.archived:
        raise ToolError("can't move an archived item", "'unarchive' it first")
    parent, siblings, path = destination(store, args)
    if parent and any(a is loc.item for a in parent.ancestors + [parent.item]):
        raise ToolError("can't move an item under itself or one of its descendants",
                        "pick a target outside its subtree")
    loc.siblings.remove(loc.item)
    position = len(siblings) if args.position is None else args.position
    siblings.insert(position, loc.item)
    store.save()
    print_item(args, loc.item, path)


def set_archived(args, archived):
    store = Store(args)
    loc = store.locate(args.id)
    if archived and loc.archived:
        raise ToolError("already archived", "'unarchive' to restore it")
    if not archived and not loc.archived:
        raise ToolError("not archived", "'archive' to archive it")
    loc.siblings.remove(loc.item)
    loc.owner_list(archived).append(loc.item)
    store.save()
    print_item(args, loc.item, loc.path)


def cmd_archive(args):
    set_archived(args, True)


def cmd_unarchive(args):
    set_archived(args, False)


def cmd_delete(args):
    store = Store(args)
    loc = store.locate(args.id)
    descendants = sum(1 for _ in walk([loc.item])) - 1
    if descendants and not args.recursive:
        raise ToolError("item has %d descendants" % descendants,
                        "pass --recursive to delete them too")
    files = [path for path in (own_note_file(store, item) for item in walk([loc.item])) if path]
    loc.siblings.remove(loc.item)
    store.save()
    for path in files:
        os.remove(path)
    if args.json:
        print_item(args, loc.item, loc.path)
    else:
        suffix = " (+%d descendants)" % descendants if descendants else ""
        print("deleted: %s%s" % (item_line(loc.item, loc.path), suffix))


def match_rank(store, item, text):
    """SPEC §7.2 find: 0 exact title, 1 prefix, 2 substring, 3 a Task's content or a
    Note's body; None for no match. A Note's file is read only when its title misses."""
    title = item["title"].casefold()
    if title == text:
        return 0
    if title.startswith(text):
        return 1
    if text in title:
        return 2
    if text in searchable_text(store, item).casefold():
        return 3
    return None


def searchable_text(store, item):
    """The Item's text. A Note whose file is missing or carries another id has none,
    so one broken file never fails the whole search."""
    try:
        return Text(store, item).value
    except ToolError:
        return ""


def cmd_find(args):
    store = Store(args)
    text = args.text.casefold()
    ranked = []
    for loc in store.locations(args.archived):
        item = loc.item
        if args.kind and item["kind"] != args.kind:
            continue
        if args.tag and args.tag not in item.get("tags", []):
            continue
        rank = match_rank(store, item, text)
        if rank is not None:
            ranked.append((rank, loc))
    # sorted() is stable, so equal ranks keep tree order.
    matches = [loc for _, loc in sorted(ranked, key=lambda r: r[0])]
    shown, rest = matches[:args.limit], len(matches) - args.limit
    if args.json:
        print_json([{"item": loc.item, "path": loc.path, "status": item_status(loc.item)}
                    for loc in shown])
        return
    if not matches:
        print("no matches")
    for loc in shown:
        if args.brief:
            print("%s\t%s\t%s" % (loc.item["id"], loc.item["title"], loc.parent_title))
        else:
            print(item_line(loc.item, loc.path))
    if rest > 0:
        print("+%d more" % rest)


def locate_task(store, item_id, command):
    loc = store.locate(item_id)
    if loc.item["kind"] != "task":
        raise ToolError("%s doesn't apply to a %s" % (command, loc.item["kind"]))
    return loc


def cmd_complete(args):
    """SPEC §4.3: records the Occurrence in effect, `--date`'s, or a one-off Task's `due`."""
    store = Store(args)
    loc = locate_task(store, args.id, "complete")
    task = loc.item
    if args.date is not None:
        check_date(args.date)
        if not is_recurring(task):
            raise ToolError("--date applies only to recurring tasks, and this is a one-off task",
                            "complete it without --date")
        occurrence = unresolved_occurrence(task, args.date)
    else:
        word = task_status(task).word
        if word in ("done", "done today"):
            raise ToolError("already done", "'uncomplete' to undo, or --date for another occurrence")
        if word == "finished":
            raise ToolError("the series is finished", "'recurrence set' to start it again")
        occurrence = occurrence_state(task).in_effect.original if is_recurring(task) else task_due(task)
    completion = {"id": store.new_id(), "completedAt": today()}
    if occurrence:
        completion["occurrenceDate"] = occurrence
    task.setdefault("completions", []).append(completion)
    store.save()
    print_item(args, task, loc.path)


def exception_text(exception):
    """`2026-11-30 skipped [id]` or `2026-12-07 → 2026-12-08 [id]` (SPEC §7.2 show)."""
    change = "skipped" if is_skipped(exception) else "→ " + exception["type"]["rescheduled"]
    return "%s %s [%s]" % (exception["originalDate"], change, exception["id"])


def recurring_for_exception(store, item_id, command):
    """SPEC §4.3: Exceptions are only for recurring Tasks."""
    loc = locate_task(store, item_id, command)
    if not is_recurring(loc.item):
        raise ToolError("one-off task", "use 'edit --due' to postpone")
    return loc


def record_exception(store, args, loc, original, change):
    """Adds an Exception for `original`, replacing any earlier one on it, then saves."""
    task = loc.item
    not_done_occurrence(task, original)
    kept = [e for e in task.get("exceptions", []) if e["originalDate"] != original]
    kept.append({"id": store.new_id(), "originalDate": original, "type": change, "createdAt": today()})
    task["exceptions"] = kept
    store.save()
    print_item(args, task, loc.path)


def cmd_skip(args):
    """SPEC §4.3: skips the Occurrence in effect, or the one on --date."""
    store = Store(args)
    loc = recurring_for_exception(store, args.id, "skip")
    if args.date is not None:
        original = check_date(args.date)
    else:
        in_effect = occurrence_state(loc.item).in_effect
        if in_effect is None:
            raise ToolError("the series is finished", "'recurrence set' to start it again")
        original = in_effect.original
    record_exception(store, args, loc, original, {"skipped": True})


def cmd_reschedule(args):
    """SPEC §4.3: moves the Occurrence on --date to --to; `due` and the rest stay."""
    store = Store(args)
    loc = recurring_for_exception(store, args.id, "reschedule")
    original, to = check_date(args.date), check_date(args.to)
    record_exception(store, args, loc, original, {"rescheduled": to})


def cmd_uncomplete(args):
    """SPEC §4.3: removes the Completion with that id, or the most recently added one."""
    store = Store(args)
    loc = locate_task(store, args.id, "uncomplete")
    completions = loc.item.get("completions", [])
    if args.completion:
        matching = [c for c in completions if c["id"] == args.completion]
        if not matching:
            raise ToolError("no completion '%s' on this task" % args.completion,
                            "'show' lists completion ids")
        completions.remove(matching[0])
    elif completions:
        completions.pop()
    else:
        raise ToolError("no completion to remove", "the task isn't done")
    store.save()
    print_item(args, loc.item, loc.path)


def completion_text(c):
    """`completedAt for occurrenceDate [id]`, SPEC §7.2 show."""
    on = " for " + c["occurrenceDate"] if c.get("occurrenceDate") else ""
    return "%s%s [%s]" % (c["completedAt"], on, c["id"])


STATUS_CAP = 20       # lines, the Inbox line included (SPEC §7.2 status)
SOON_DAYS = 3         # "coming up" covers today+1 … today+3
SOON_LINES = 5
GROUPS = ["overdue", "today", "done", "soon"]


class Dated:
    """A live Task with its computed status and the date it shows."""

    def __init__(self, loc, status=None):
        self.loc = loc
        self.computed = status or task_status(loc.item)

    @property
    def status(self):
        return self.computed.word

    @property
    def date(self):
        return self.computed.date

    @property
    def line(self):
        return item_line(self.loc.item, self.loc.path, self.computed)


def live_tasks(store):
    """Every Task outside the archive, in tree order, as Dated."""
    return [Dated(loc) for loc in store.locations(archived=False) if loc.item["kind"] == "task"]


def by_date(tasks):
    """Sorted by date; sorted() is stable, so ties keep tree order."""
    return sorted(tasks, key=lambda t: t.date)


def status_groups(store):
    """{group: [Dated]} for `status`, each group in its display order."""
    now = today()
    horizon = add_days(now, SOON_DAYS)
    tasks = live_tasks(store)
    return {
        "overdue": by_date(t for t in tasks if t.status == "overdue"),
        "today": [t for t in tasks if t.status == "due today"],
        "done": [t for t in tasks if t.status == "done today"],
        "soon": by_date(t for t in tasks if t.status == "upcoming" and t.date <= horizon),
    }


def listing_json(rows):
    """--json for status and agenda: one object per (group, Dated) row (SPEC §6.2)."""
    return [{"item": t.loc.item, "path": t.loc.path, "status": t.computed.text, "group": group}
            for group, t in rows]


def cmd_status(args):
    store = Store(args)
    groups = status_groups(store)
    left = {g: 0 for g in GROUPS}
    if not args.all and len(groups["soon"]) > SOON_LINES:
        left["soon"] = len(groups["soon"]) - SOON_LINES
        groups["soon"] = groups["soon"][:SOON_LINES]
    rows = [(g, t) for g in GROUPS for t in groups[g]]
    inbox = len(store.area("inbox")["items"])
    if not args.all:
        budget = STATUS_CAP - (1 if inbox else 0)
        if any(left.values()) or len(rows) > budget:
            fit = min(len(rows), budget - 1)  # room for the +N more line
            for g, _ in rows[fit:]:
                left[g] += 1
            rows = rows[:fit]
    if args.json:
        print_json(listing_json(rows))
        return
    for _, t in rows:
        print(item_line(t.loc.item, t.loc.path))
    if any(left.values()):
        print("+%d more (%s)" % (sum(left.values()),
                                 ", ".join("%s %d" % (g, n) for g, n in left.items() if n)))
    if inbox:
        print("Inbox: %d unsorted" % inbox)


def cmd_agenda(args):
    """SPEC §7.2 agenda: overdue first, then a header per day and the Tasks due that day."""
    store = Store(args)
    now = today()
    last = add_days(now, args.days - 1)
    tasks = live_tasks(store)
    overdue = [("overdue", t) for t in by_date(t for t in tasks if t.status == "overdue")]
    # Every unresolved Occurrence in the range: today's carries the Task's own status
    # (and missed count); a recurring Task's later ones are each `upcoming`.
    dated = [t for t in tasks if t.status in ("due today", "upcoming") and not is_recurring(t.loc.item)]
    dated += [t for t in tasks if t.status == "due today" and is_recurring(t.loc.item)]
    for t in tasks:
        if is_recurring(t.loc.item):
            dated += [Dated(t.loc, Status("upcoming", "○", occ.effective, 0, True))
                      for occ in occurrences_between(t.loc.item, add_days(now, 1), last)]
    days = [(day, [("day:" + day, t) for t in by_date(dated) if t.date == day])
            for day in (add_days(now, n) for n in range(args.days))]
    if args.json:
        print_json(listing_json(overdue + [row for _, rows in days for row in rows]))
        return
    for _, t in overdue:
        print(t.line)
    for day, rows in days:
        print(day)
        for _, t in rows:
            print(t.line)


# --- Recurrence (SPEC §5) ------------------------------------------------------

def parse_rule(text):
    try:
        rule = json.loads(text)
    except ValueError:
        rule = None
    if not isinstance(rule, dict):
        raise ToolError("recurrence: not a JSON object", "pass the rule as a JSON object")
    return validate_rule(rule)


WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]  # date.weekday() order
SUPPORTED_HINT = "supported: daily, weekly on weekdays, monthly on days or nth weekday, yearly"
# SPEC §5.1: the filter fields each frequency takes.
FILTERS = {"daily": set(), "weekly": {"weekdays"}, "monthly": {"weekdays", "daysOfMonth"},
           "yearly": {"weekdays", "daysOfMonth", "months"}}
POSITIONS = (1, 2, 3, 4, -1)


def rule_error(what, hint=SUPPORTED_HINT):
    return ToolError("recurrence: " + what, hint)


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def int_list(rule, field, allowed, hint):
    values = rule[field]
    if not (isinstance(values, list) and values and all(is_int(v) and v in allowed for v in values)):
        raise rule_error("'%s' must be a non-empty list of %s" % (field, hint), hint)


def validate_rule(rule):
    """Refuses anything outside SPEC §5.1, naming the field; returns the Rule."""
    for field in rule:
        if field not in ("frequency", "interval", "weekdays", "daysOfMonth", "months"):
            raise rule_error("field '%s' not supported" % field)
    frequency = rule.get("frequency")
    if frequency is None:
        raise rule_error("'frequency' is required", "use daily, weekly, monthly or yearly")
    if not isinstance(frequency, str):
        raise rule_error("'frequency' must be a string", "use daily, weekly, monthly or yearly")
    if frequency not in FILTERS:
        raise rule_error("frequency '%s' not supported" % frequency)
    if "interval" in rule and not (is_int(rule["interval"]) and rule["interval"] >= 1):
        raise rule_error("'interval' must be a whole number of at least 1", "use 1 or more")
    for field in ("weekdays", "daysOfMonth", "months"):
        if field in rule and field not in FILTERS[frequency]:
            raise rule_error("'%s' doesn't apply to a %s rule" % (field, frequency))
    if "daysOfMonth" in rule and "weekdays" in rule:
        raise rule_error("'daysOfMonth' can't be combined with 'weekdays'",
                         "use days of the month or nth weekdays, not both")
    if "weekdays" in rule:
        validate_weekdays(rule["weekdays"], frequency)
    if "daysOfMonth" in rule:
        int_list(rule, "daysOfMonth", set(range(-31, 0)) | set(range(1, 32)), "1 to 31 or -31 to -1")
    if "months" in rule:
        int_list(rule, "months", set(range(1, 13)), "1 to 12")
    return rule


def validate_weekdays(weekdays, frequency):
    if not (isinstance(weekdays, list) and weekdays and all(isinstance(w, dict) for w in weekdays)):
        raise rule_error("'weekdays' must be a non-empty list like [{\"weekday\": \"mon\"}]",
                         "see the supported rules")
    for entry in weekdays:
        for key in entry:
            if key not in ("weekday", "position"):
                raise rule_error("'%s' not supported in a weekday" % key, "use weekday and position")
        if entry.get("weekday") not in WEEKDAYS:
            raise rule_error("'weekdays' has unknown weekday '%s'" % entry.get("weekday"),
                             "use " + " ".join(WEEKDAYS))
        if frequency == "weekly" and "position" in entry:
            raise rule_error("'position' not allowed with weekly", "leave it out")
        if frequency != "weekly" and not (is_int(entry.get("position")) and entry["position"] in POSITIONS):
            raise rule_error("'position' must be 1, 2, 3, 4 or -1 with %s" % frequency,
                             "e.g. {\"weekday\": \"tue\", \"position\": 2} for the 2nd Tuesday")


def periods(frequency, start, interval):
    """The first day of each period the interval selects, counting from `start`'s
    period: its day, Monday-to-Sunday week, month or year (SPEC §5.2 interval phase)."""
    monday = start - datetime.timedelta(days=start.weekday())
    for k in itertools.count():
        n = k * interval
        if frequency == "daily":
            yield start + datetime.timedelta(days=n)
        elif frequency == "weekly":
            yield monday + datetime.timedelta(weeks=n)
        elif frequency == "monthly":
            index = start.year * 12 + start.month - 1 + n
            yield datetime.date(index // 12, index % 12 + 1, 1)
        else:
            yield datetime.date(start.year + n, 1, 1)


def with_defaults(rule, start):
    """A copy of the Rule with SPEC §5.2's defaults taken from `start` (the `due`):
    its weekday for weekly, its day of the month, its month for yearly."""
    rule = dict(rule, interval=rule.get("interval", 1))
    frequency = rule["frequency"]
    if frequency == "weekly":
        rule.setdefault("weekdays", [{"weekday": WEEKDAYS[start.weekday()]}])
    if frequency == "yearly":
        rule.setdefault("months", [start.month])
    if frequency in ("monthly", "yearly") and "weekdays" not in rule:
        rule.setdefault("daysOfMonth", [start.day])
    return rule


def period_dates(rule, period):
    """The dates within one period that match a Rule whose defaults are filled in."""
    frequency = rule["frequency"]
    if frequency == "daily":
        return [period]
    if frequency == "weekly":
        return [period + datetime.timedelta(days=WEEKDAYS.index(w["weekday"])) for w in rule["weekdays"]]
    if frequency == "monthly":
        return month_dates(rule, period.year, period.month)
    return [d for m in rule["months"] for d in month_dates(rule, period.year, m)]


def month_dates(rule, year, month):
    """The matching dates in one month: nth weekdays, or days of the month clamped to
    the month (SPEC §5.2 clamping)."""
    last = calendar.monthrange(year, month)[1]
    if "weekdays" in rule:
        return [nth_weekday(year, month, last, w["weekday"], w["position"]) for w in rule["weekdays"]]
    days = rule["daysOfMonth"]
    return [datetime.date(year, month, max(1, last + d + 1) if d < 0 else min(d, last)) for d in days]


def nth_weekday(year, month, last, name, position):
    """The month's nth (1–4) or last (-1) such weekday."""
    target = WEEKDAYS.index(name)
    if position < 0:
        back = (datetime.date(year, month, last).weekday() - target) % 7
        return datetime.date(year, month, last - back)
    first = (target - datetime.date(year, month, 1).weekday()) % 7 + 1
    return datetime.date(year, month, first + 7 * (position - 1))


def series(due, rule):
    """The Series' original dates from `due`, lazily, in order (SPEC §5.2)."""
    start = datetime.date.fromisoformat(due)
    rule = with_defaults(rule, start)
    for period in periods(rule["frequency"], start, rule["interval"]):
        for day in sorted(set(period_dates(rule, period))):
            if day >= start:
                yield day.isoformat()


def schedule_series(schedule):
    """The Task's Series: its Rule's dates from `due`, limited by `endCondition`."""
    dates = series(schedule["due"], schedule["recurrence"])
    end = schedule.get("endCondition", {})
    if "afterOccurrences" in end:
        return itertools.islice(dates, end["afterOccurrences"])
    if "afterDate" in end:
        return itertools.takewhile(lambda day: day <= end["afterDate"], dates)
    return dates


Occurrence = collections.namedtuple("Occurrence", "original effective")
OccurrenceState = collections.namedtuple("OccurrenceState", "in_effect missed held")


def exceptions_by_date(task):
    return {exception["originalDate"]: exception for exception in task.get("exceptions", [])}


def is_skipped(exception):
    return exception is not None and "skipped" in exception["type"]


def effective_date(original, exceptions):
    """SPEC §4.1: the rescheduled date of the Occurrence, else its original date."""
    exception = exceptions.get(original)
    return exception["type"].get("rescheduled", original) if exception else original


def completed_dates(task):
    return {c.get("occurrenceDate") for c in task.get("completions", [])}


def caught_up(task, exceptions):
    """SPEC §4.1 *c*: the latest original date among Occurrences resolved with an
    effective date on or before today, or "" (before every date) if there is none."""
    now = today()
    resolved = [o for o in completed_dates(task) if o]
    resolved += [o for o, exception in exceptions.items() if is_skipped(exception)]
    return max((o for o in resolved if effective_date(o, exceptions) <= now), default="")


def unresolved(task):
    """The Task's unresolved Occurrences in Series order, lazily (SPEC §4.1). Those
    earlier in the Series than *c* have lapsed: they count as skipped ([0014])."""
    done = completed_dates(task)
    exceptions = exceptions_by_date(task)
    lapsed_before = caught_up(task, exceptions)
    for o in schedule_series(task["schedule"]):
        if o > lapsed_before and o not in done and not is_skipped(exceptions.get(o)):
            yield Occurrence(o, effective_date(o, exceptions))


def occurrences_between(task, first, last):
    """Unresolved Occurrences whose effective date is in first…last, in Series order."""
    stop = max([last] + list(exceptions_by_date(task)))
    for occ in unresolved(task):
        if occ.original > stop:
            break
        if first <= occ.effective <= last:
            yield occ


def in_series(task, day):
    """Fails unless `day` is an original date in the Task's Series."""
    for o in schedule_series(task["schedule"]):
        if o >= day:
            if o == day:
                return day
            break
    raise ToolError("%s is not an occurrence of this task" % day,
                    "'recurrence show' lists the next ones")


def not_done_occurrence(task, day):
    """`day`, if it is an Occurrence in the Series without a Completion."""
    in_series(task, day)
    if day in completed_dates(task):
        raise ToolError("the %s occurrence is already done" % day, "'uncomplete' to undo")
    return day


def unresolved_occurrence(task, day):
    """`day`, if it is an Occurrence that is neither done nor skipped."""
    not_done_occurrence(task, day)
    if is_skipped(exceptions_by_date(task).get(day)):
        raise ToolError("the %s occurrence was skipped" % day, "pick another occurrence")
    return day


def occurrence_state(task):
    """SPEC §4.1: the Occurrence in effect, the missed count, and whether a Completion
    is held for today. Walks the Series only as far as it needs to."""
    now = today()
    exceptions = exceptions_by_date(task)
    last_exception_date = max(exceptions, default="")
    past, soonest = [], None
    for occ in unresolved(task):
        # Past every Exception, later Occurrences fall on their own dates, so none
        # can come before `soonest` once the walk has passed it.
        if soonest and occ.original >= soonest.effective and occ.original > last_exception_date:
            break
        if occ.effective <= now:
            past.append(occ)
        elif soonest is None or occ.effective < soonest.effective:
            soonest = occ
    in_effect = max(past, key=lambda occ: occ.effective) if past else soonest
    held = any(c["completedAt"] == now and c.get("occurrenceDate")
               and effective_date(c["occurrenceDate"], exceptions) == now
               for c in task.get("completions", []))
    return OccurrenceState(in_effect, max(len(past) - 1, 0), held)


def snap(schedule):
    """Moves `due` to the first date on or after it that matches the Rule; returns
    the old `due` if it moved, else None. Refuses a `due` past an `afterDate` end."""
    first = next(series(schedule["due"], schedule["recurrence"]))
    until = schedule["endCondition"].get("afterDate")
    if until and first > until:
        raise rule_error("the first occurrence, %s, is after the end date %s" % (first, until),
                         "pick an earlier due, or a later --until")
    old, schedule["due"] = schedule["due"], first
    return old if old != first else None


def cmd_recurrence_set(args):
    store = Store(args)
    loc = locate_task(store, args.id, "recurrence")
    rule = parse_rule(args.rule)
    schedule = loc.item.setdefault("schedule", {})
    schedule.setdefault("due", today())
    schedule["recurrence"] = rule
    if args.after:
        schedule["endCondition"] = {"afterOccurrences": args.after}
    elif args.until:
        schedule["endCondition"] = {"afterDate": check_date(args.until)}
    else:
        schedule["endCondition"] = {"never": True}
    moved = snap(schedule)
    store.save()
    print_item(args, loc.item, loc.path, first=schedule["due"], dueMoved=bool(moved))
    if args.json:
        return
    print_snap_notice(args, moved, loc.item)
    print("first: " + schedule["due"])


def print_snap_notice(args, moved, task):
    if moved and not args.json:
        print("due moved to %s to match the rule" % task_due(task))


RECURRENCE_SHOW_NEXT = 5   # Occurrences listed by `recurrence show`
ITEM_SHOW_NEXT = 3         # ... and by `show`


def upcoming(task, n):
    """The effective dates of up to n unresolved Occurrences from today on, soonest
    first. The walk stops once n are found and no later Occurrence can come before
    them: past every Exception, an Occurrence falls on its own date (SPEC §5.2 bounds)."""
    now = today()
    last_exception_date = max(exceptions_by_date(task), default="")
    found = []
    for occ in unresolved(task):
        if len(found) >= n and occ.original > last_exception_date and occ.original >= found[n - 1]:
            break
        if occ.effective >= now:
            bisect.insort(found, occ.effective)
    return found[:n]


UNITS = {"daily": "day", "weekly": "week", "monthly": "month", "yearly": "year"}


def describe(schedule):
    """The Rule and its end in plain words, e.g. `monthly on the last Friday`."""
    rule = with_defaults(schedule["recurrence"], datetime.date.fromisoformat(schedule["due"]))
    frequency, interval = rule["frequency"], rule["interval"]
    words = frequency if interval == 1 else "every %d %ss" % (interval, UNITS[frequency])
    if frequency == "weekly":
        words += " on " + join_words([day_name(w["weekday"]) for w in rule["weekdays"]])
    elif frequency == "monthly":
        words += " on " + days_words(rule)
    elif frequency == "yearly":
        months = [calendar.month_name[m] for m in rule["months"]]
        days = rule.get("daysOfMonth", [])
        if "weekdays" in rule or any(d < 0 for d in days):
            words += " on %s of %s" % (days_words(rule), join_words(months))
        else:
            words += " on " + join_words(["%s %d" % (m, d) for m in months for d in days])
    end = schedule.get("endCondition", {})
    if "afterOccurrences" in end:
        words += ", ends after %d occurrences" % end["afterOccurrences"]
    elif "afterDate" in end:
        words += ", until " + end["afterDate"]
    return words


def days_words(rule):
    """`the 2nd Tuesday`, `the 1st and 15th`, `the last day`."""
    if "weekdays" in rule:
        return join_words(["the %s %s" % ("last" if w["position"] < 0 else ordinal(w["position"]),
                                          day_name(w["weekday"])) for w in rule["weekdays"]])
    return "the " + join_words([ordinal(d) if d > 0 else "last day" if d == -1
                                else "%s-to-last day" % ordinal(-d) for d in rule["daysOfMonth"]])


def day_name(weekday):
    return calendar.day_name[WEEKDAYS.index(weekday)]


def ordinal(n):
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return "%d%s" % (n, suffix)


def join_words(words):
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def recurring_task(store, item_id):
    loc = locate_task(store, item_id, "recurrence")
    if "recurrence" not in loc.item.get("schedule", {}):
        raise ToolError("task has no recurrence", "'recurrence set' to give it a rule")
    return loc


def cmd_recurrence_show(args):
    store = Store(args)
    loc = recurring_task(store, args.id)
    words, dates = describe(loc.item["schedule"]), upcoming(loc.item, RECURRENCE_SHOW_NEXT)
    if args.json:
        print_item(args, loc.item, loc.path, repeats=words, next=dates)
        return
    print(words)
    print("next: " + (", ".join(dates) or "none"))


def cmd_recurrence_clear(args):
    """SPEC §5.3: the Task becomes one-off, keeping `due`; one-off Tasks hold no Exceptions."""
    store = Store(args)
    loc = recurring_task(store, args.id)
    for field in ("recurrence", "endCondition"):
        loc.item["schedule"].pop(field, None)
    loc.item.pop("exceptions", None)
    store.save()
    print_item(args, loc.item, loc.path)


def cmd_show(args):
    store = Store(args)
    loc = store.locate(args.id)
    item = loc.item
    # Read the Note's file first: a repaired contentRef shows in the line.
    text = Text(store, item).value if item["kind"] != "section" else ""
    print_item(args, item, loc.path)
    if args.json:
        return
    if item.get("tags"):
        print("tags: " + ", ".join(item["tags"]))
    if item.get("priority"):
        print("priority: " + item["priority"])
    if is_recurring(item):
        print("repeats: " + describe(item["schedule"]))
        print("next: " + (", ".join(upcoming(item, ITEM_SHOW_NEXT)) or "none"))
    if item.get("completions"):
        print("completions: " + ", ".join(completion_text(c) for c in item["completions"][-5:]))
    if item.get("exceptions"):
        print("exceptions: " + ", ".join(exception_text(e) for e in item["exceptions"]))
    if text.strip():
        print("content:")
        print(text[:-1] if text.endswith("\n") else text)
    if args.children and item.get("children"):
        print("children:")
        for child in item["children"]:
            print(item_line(child, loc.child_path))


# --- Text (SPEC §7.6) ----------------------------------------------------------

def text_lines(text):
    """The text's lines; a final newline ends the last line rather than starting another."""
    if not text:
        return []
    return (text[:-1] if text.endswith("\n") else text).split("\n")


def fingerprint(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


def cmd_view(args):
    """Numbered lines, `cat -n` style, then the fingerprint that --expect checks."""
    store = Store(args)
    text = Text(store, store.locate(args.id).item).value
    lines = text_lines(text)
    first, last = args.range or (1, len(lines))
    if args.range and not 1 <= first <= last <= len(lines):
        raise ToolError("range %d-%d is out of bounds" % (first, last),
                        "the text has lines 1-%d" % len(lines) if lines else "the text is empty")
    shown = lines[first - 1:last]
    if args.json:
        print_json({"lines": shown, "fingerprint": fingerprint(text)})
        return
    for n, line in enumerate(shown, first):
        print("%6d\t%s" % (n, line))
    print("fingerprint: " + fingerprint(text))


def change_text(args, change):
    """Runs one text command: `change` takes the Item's Text and returns the new text,
    or fails leaving it unchanged. Prints the Item's line, like every change."""
    store = Store(args)
    loc = store.locate(args.id)
    text = Text(store, loc.item)
    text.write(change(text))
    print_item(args, loc.item, loc.path)


def cmd_str_replace(args):
    def change(text):
        if not args.old:
            raise ToolError("--old is empty", "give the exact text to replace")
        matches = text.value.count(args.old)
        if matches == 0:
            raise ToolError("--old not found, 0 matches", "view the text and copy it exactly")
        if matches > 1 and not args.all:
            raise ToolError("--old matches %d times" % matches,
                            "add surrounding text to make it unique, or use --all")
        return text.value.replace(args.old, args.new)
    change_text(args, change)


def join_lines(lines, like):
    """Lines back into text, ending in a newline when the text `like` did."""
    return "\n".join(lines) + ("\n" if like.endswith("\n") else "")


def cmd_insert(args):
    def change(text):
        text.expect(args.expect)
        lines = text_lines(text.value)
        if args.line > len(lines):
            raise ToolError("line %d is out of range" % args.line, "use 0 to %d" % len(lines))
        lines[args.line:args.line] = text_lines(args.text) or [""]
        return join_lines(lines, text.value)
    change_text(args, change)


def cmd_append(args):
    change_text(args, lambda text: join_lines(
        text_lines(text.value) + (text_lines(args.text) or [""]), text.value))


def cmd_write(args):
    def change(text):
        text.expect(args.expect)
        return args.text
    change_text(args, change)


def outline(owner, area, indent, depth, archived, inside_archive=False):
    """Indented lines for an owner's children, two spaces per level; depth None is unlimited.
    Everything inside an archived subtree is marked (archived)."""
    if depth is not None and depth < 1:
        return
    for item, is_archived in child_items(owner, area, archived):
        marked = inside_archive or is_archived
        yield "  " * indent + item_line(item) + (" (archived)" if marked else "")
        yield from outline(item, area, indent + 1, None if depth is None else depth - 1,
                           archived, marked)


def cmd_tree(args):
    store = Store(args)
    loc = store.locate(args.id) if args.id else None
    if args.json:
        print_json(loc.item if loc else store.areas)
        return
    if loc:
        print(item_line(loc.item))
        lines = outline(loc.item, loc.area, 1, args.depth, args.archived)
    else:
        lines = []
        for area in store.areas:
            lines.append(area_line(area))
            lines.extend(outline(area, area, 1, args.depth, args.archived))
    for line in lines:
        print(line)


def area_line(area):
    return "%s  %s" % (area["id"], area["name"])


def print_area(args, area):
    if args.json:
        print_json(area)
    else:
        print(area_line(area))


def cmd_area_add(args):
    store = Store(args)
    if not SLUG_PATTERN.match(args.slug):
        raise ToolError("invalid area slug '%s'" % args.slug,
                        "use lowercase letters and digits joined by single hyphens, like home-reno")
    if any(area["id"] == args.slug for area in store.areas):
        raise ToolError("area '%s' already exists" % args.slug, "pick another slug")
    area = {"id": args.slug, "name": clean_title(args.name), "items": [], "archived": []}
    store.areas.append(area)
    store.save()
    print_area(args, area)


def cmd_area_rename(args):
    store = Store(args)
    area = store.area(args.slug)
    area["name"] = clean_title(args.name)
    store.save()
    print_area(args, area)


def cmd_init(args):
    path = store_path_from_flag(args.store) if args.store else os.path.join(os.getcwd(), STORE_FILE)
    path = os.path.realpath(path)
    if os.path.exists(path):
        raise ToolError("a store already exists at %s" % path)
    notes = notes_dir(args, path)
    data = {
        "version": VERSION,
        "areas": [{"id": "inbox", "name": "Inbox", "items": [], "archived": []}],
    }
    os.makedirs(os.path.dirname(path), exist_ok=True)
    save(path, data)
    os.makedirs(notes, exist_ok=True)
    if args.json:
        print_json({"store": path})
    else:
        print("store created: %s" % path)


# --- CLI ---------------------------------------------------------------------

def non_negative_int(text):
    value = int(text)
    if value < 0:
        raise ValueError(text)
    return value


def positive_int(text):
    value = int(text)
    if value < 1:
        raise ValueError(text)
    return value


def build_parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--store", help="the Store's tasks.json, or a folder containing it")
    common.add_argument("--notes", help="the notes folder")
    common.add_argument("--json", action="store_true", help="print JSON instead of lines")

    parser = argparse.ArgumentParser(prog="tool.py", description="tasks-and-notes Tool")
    sub = parser.add_subparsers(dest="command", metavar="<command>")
    sub.required = True

    p = sub.add_parser("init", parents=[common], help="create a Store here")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("add", parents=[common], help="add a task, note or section")
    p.add_argument("kind", choices=["task", "note", "section"])
    p.add_argument("title")
    place = p.add_mutually_exclusive_group()
    place.add_argument("--under", metavar="ID", help="add as the last child of this Item")
    place.add_argument("--area", metavar="SLUG", help="add at the top level of this Area")
    p.add_argument("--tag", action="append", help="a tag; repeat for more")
    p.add_argument("--priority", help=", ".join(PRIORITIES))
    p.add_argument("--content", metavar="MD", help="the Task's inline Markdown details")
    p.add_argument("--due", metavar="DATE", help="due date, yyyy-MM-dd")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("edit", parents=[common], help="change an Item's fields")
    p.add_argument("id")
    p.add_argument("--title")
    tags = p.add_mutually_exclusive_group()
    tags.add_argument("--tag", action="append", help="sets the full list of tags; repeat for more")
    tags.add_argument("--no-tags", action="store_true", help="clear the tags")
    p.add_argument("--priority", help=", ".join(PRIORITIES))
    p.add_argument("--due", metavar="DATE", help="due date, yyyy-MM-dd, or 'none' to clear it")
    p.set_defaults(func=cmd_edit)

    p = sub.add_parser("move", parents=[common], help="move an Item, keeping its id")
    p.add_argument("id")
    target = p.add_mutually_exclusive_group(required=True)
    target.add_argument("--under", metavar="ID", help="move under this Item")
    target.add_argument("--area", metavar="SLUG", help="move to the top level of this Area")
    p.add_argument("--position", type=non_negative_int, help="0-based place among the new siblings")
    p.set_defaults(func=cmd_move)

    for name, func, text in (("archive", cmd_archive, "archive an Item under its parent"),
                             ("unarchive", cmd_unarchive, "restore an archived Item")):
        p = sub.add_parser(name, parents=[common], help=text)
        p.add_argument("id")
        p.set_defaults(func=func)

    p = sub.add_parser("delete", parents=[common], help="remove an Item for good")
    p.add_argument("id")
    p.add_argument("--recursive", action="store_true", help="also delete its descendants")
    p.set_defaults(func=cmd_delete)

    p = sub.add_parser("find", parents=[common], help="search titles and content")
    p.add_argument("text")
    p.add_argument("--tag", help="only Items with this tag")
    p.add_argument("--kind", choices=["task", "note", "section"], help="only Items of this kind")
    p.add_argument("--archived", action="store_true", help="also search archived Items")
    p.add_argument("--limit", type=non_negative_int, default=10, help="most results shown (default 10)")
    p.add_argument("--brief", action="store_true", help="print id<TAB>title<TAB>parent title")
    p.set_defaults(func=cmd_find)

    p = sub.add_parser("complete", parents=[common], help="record a Completion")
    p.add_argument("id")
    p.add_argument("--date", metavar="DATE", help="the Occurrence to complete (recurring Tasks)")
    p.set_defaults(func=cmd_complete)

    p = sub.add_parser("uncomplete", parents=[common], help="remove a Completion")
    p.add_argument("id")
    p.add_argument("--completion", metavar="CID", help="the Completion's id (default: the latest)")
    p.set_defaults(func=cmd_uncomplete)

    p = sub.add_parser("skip", parents=[common], help="skip an Occurrence of a recurring Task")
    p.add_argument("id")
    p.add_argument("--date", metavar="DATE", help="the Occurrence to skip (default: the one in effect)")
    p.set_defaults(func=cmd_skip)

    p = sub.add_parser("reschedule", parents=[common], help="move one Occurrence to another date")
    p.add_argument("id")
    p.add_argument("--date", metavar="DATE", required=True, help="the Occurrence's original date")
    p.add_argument("--to", metavar="DATE", required=True, help="its new date")
    p.set_defaults(func=cmd_reschedule)

    p = sub.add_parser("status", parents=[common], help="the session agenda")
    p.add_argument("--all", action="store_true", help="no line cap")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("agenda", parents=[common], help="due and overdue Tasks over a range of days")
    p.add_argument("--days", type=positive_int, required=True, help="days from today, today included")
    p.set_defaults(func=cmd_agenda)

    p = sub.add_parser("show", parents=[common], help="print one Item in full")
    p.add_argument("id")
    p.add_argument("--children", action="store_true", help="also list its children")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("tree", parents=[common], help="print the outline")
    p.add_argument("id", nargs="?", help="print only this Item's subtree")
    p.add_argument("--depth", type=non_negative_int, help="levels shown below the starting point")
    p.add_argument("--archived", action="store_true", help="include archived Items")
    p.set_defaults(func=cmd_tree)

    p = sub.add_parser("view", parents=[common], help="a Note's body or a Task's content, numbered")
    p.add_argument("id")
    p.add_argument("--range", nargs=2, type=int, metavar=("A", "B"), help="only lines A to B")
    p.set_defaults(func=cmd_view)

    p = sub.add_parser("str-replace", parents=[common], help="replace an exact piece of the text")
    p.add_argument("id")
    p.add_argument("--old", required=True, help="the text to replace, matching exactly once")
    p.add_argument("--new", required=True, help="its replacement; empty deletes it")
    p.add_argument("--all", action="store_true", help="replace every match")
    p.set_defaults(func=cmd_str_replace)

    p = sub.add_parser("insert", parents=[common], help="insert text after a line")
    p.add_argument("id")
    p.add_argument("--line", type=non_negative_int, required=True, help="insert after this line; 0 is the top")
    p.add_argument("--text", required=True, metavar="MD")
    p.add_argument("--expect", metavar="FINGERPRINT", help="refuse if the text changed since 'view'")
    p.set_defaults(func=cmd_insert)

    p = sub.add_parser("write", parents=[common], help="replace the whole text")
    p.add_argument("id")
    p.add_argument("--text", required=True, metavar="MD")
    p.add_argument("--expect", metavar="FINGERPRINT", help="refuse if the text changed since 'view'")
    p.set_defaults(func=cmd_write)

    p = sub.add_parser("append", parents=[common], help="add text at the end, on a new line")
    p.add_argument("id")
    p.add_argument("text", metavar="MD")
    p.set_defaults(func=cmd_append)

    p = sub.add_parser("recurrence", help="set, clear or show a Task's Recurrence")
    p.add_argument("id")
    rec_sub = p.add_subparsers(dest="subcommand", metavar="<subcommand>")
    rec_sub.required = True
    p = rec_sub.add_parser("set", parents=[common], help="set the Rule and snap due to it")
    p.add_argument("rule", metavar="RULE_JSON")
    ends = p.add_mutually_exclusive_group()
    ends.add_argument("--after", type=positive_int, metavar="N", help="end after N occurrences")
    ends.add_argument("--until", metavar="DATE", help="end on this date, inclusive")
    p.set_defaults(func=cmd_recurrence_set)
    p = rec_sub.add_parser("show", parents=[common], help="the Rule in words and the next Occurrences")
    p.set_defaults(func=cmd_recurrence_show)
    p = rec_sub.add_parser("clear", parents=[common], help="make the Task one-off, keeping due")
    p.set_defaults(func=cmd_recurrence_clear)

    p = sub.add_parser("area", help="add or rename an Area")
    area_sub = p.add_subparsers(dest="subcommand", metavar="<subcommand>")
    area_sub.required = True
    p = area_sub.add_parser("add", parents=[common], help="add an Area")
    p.add_argument("slug")
    p.add_argument("name")
    p.set_defaults(func=cmd_area_add)
    p = area_sub.add_parser("rename", parents=[common], help="rename an Area; its slug stays")
    p.add_argument("slug")
    p.add_argument("name")
    p.set_defaults(func=cmd_area_rename)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except ToolError as e:
        print(str(e), file=sys.stderr)
        return 1
    for notice in NOTICES:
        print(notice, file=sys.stderr if args.json else sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
