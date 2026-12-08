# Plain text knowledge management for the terminal


Track projects, tasks, ideas, and progress using markdown files and git.


## Philosophy

- **Plain text + git + minimal tooling** - Simple, using open formats. 
- **Writing is thinking** - Tools assist, not replace. The editor is the main interface. The writing and thinking should be the main driver to organize the content.
- **Files over folders** - Flat structure with dot notation (`project.group.task.md`). `archive` folder serve to hide unactive files. 

## Installation

```bash
pip install cor-text
```

Or install from source:

```bash
pip install -e .
```

### Dependencies

- **ripgrep** (rg) - Required for content search (`cor search`)
  ```bash
  # Ubuntu/Debian
  sudo apt-get install ripgrep

  # Arch Linux
  sudo pacman -S ripgrep
  
  # Via conda
  conda install -c conda-forge ripgrep
  ```

- **fd** - Required only by the Neovim plugin (`cor init` offers to install it),
  which lists notes and finds backlinks in Lua rather than shelling out to `cor`.
  See [docs/nvim.md](docs/nvim.md).
  ```bash
  sudo apt-get install fd-find    # Ubuntu/Debian (binary is `fdfind`)
  sudo pacman -S fd               # Arch Linux
  ```

## Development

```bash
pip install -e ".[dev]"  # Install with test dependencies
pytest                   # Run all tests
pytest tests/test_cli.py # Run CLI tests only
pytest tests/test_precommit.py # Run pre-commit hook tests
pytest -v                # Verbose output
```

### Test Coverage

The test suite covers:
- **CLI commands**: `init`, `new`, `edit`, `mark`, `sync`, `projects`, `tree`, (`rename` | `move`)
- **Pre-commit hook**: Status sync, archiving, unarchiving, task groups, separators
- **Edge cases**: Multi-task commits, group status propagation, link updates

## Before you touch a vault

**Read the vault's own instructions first.** `cor rules` prints them -- `AGENTS.md`, `CLAUDE.md`
or `README.md`, whichever the vault has:

```bash
cd ~/my-vault && cor rules
```

A vault states its own scope, naming, hierarchy and confirmation boundary, and those override
every default described below. This matters most for agents, and the reason is mechanical: **the
vault is selected from the working directory**, so a command run from the wrong directory lands
silently in the wrong vault, and a vault you were never meant to touch has no way to object.

## Quick Start

```bash
# 1. Create a directory for your vault
mkdir ~/notes
cd ~/notes

# 2. Initialize Cortex vault
# This creates the vault structure, initializes git, and installs git hooks
cor init

# Or create an example vault to explore features
cor example-vault

# Create a new project
cor new project my-project

# Create a task under a project (use dot notation + tab completion)
cor new task my-project.implement-feature

# Create a standalone note
cor new note meeting-notes

# Check what needs attention
cor daily

# Summarize recent work
cor weekly

# Git sync
cor sync
```

## File Types

| Pattern | Type | Purpose |
|---------|------|---------|
| `project.md` | Project | Main project file with goals, scope, done criteria |
| `project.task.md` | Task | Actionable item within a project |
| `project.group.md` | Task Group | Organizes related tasks (also a task itself) |
| `project.group.task.md` | Task | Nested task under a task group |
| `project.group.smaller_group.task.md` | Task | Deeply nested task (supports any depth) |
| `project.note.md` | Note | Reference/thinking, not actionable |
| `backlog.md` | Backlog | Unsorted inbox for capture |
| `README.md`, `AGENTS.md`, … | Document | All-uppercase root files are documents for people and tools, not entries; sync, search and transactions ignore them |

## Metadata Reference

All files use YAML frontmatter. See `schema.yaml` for full specification.

### Common Fields

| Field | Type | Description |
|-------|------|-------------|
| `created` | date | Auto-set by `cor new` |
| `modified` | date | Auto-updated by git hook |
| `started` | date | Auto: when the entry first entered `active` (kept on reopen) |
| `completed` | date | Auto: when the entry entered `done`/`dropped` (cleared on reopen) |
| `due` | date | Deadline (optional) |
| `priority` | enum | `low` \| `medium` \| `high` |
| `tags` | list | Freeform tags |
| `cadence` | int | Projects only: expected days between advances; idle beyond it (default 7) |

### Project Status

| Value | Description |
|-------|-------------|
| `planning` | Defining goals/scope |
| `active` | Currently being worked on |
| `paused` | Temporarily on hold |
| `done` | Done, goals achieved |

### Task Status

| Value | Symbol | Description |
|-------|--------|-------------|
| `todo` | `[ ]` | Ready to start |
| `active` | `[.]` | Currently in progress |
| `blocked` | `[o]` | Blocked, cannot proceed |
| `waiting` | `[/]` | Waiting on external input (other people/AIs) |
| `done` | `[x]` | Completed (archived) |
| `dropped` | `[~]` | Cancelled/abandoned |

### Example

```yaml
---
created: 2025-12-30
modified: 2025-12-30
status: active
due: 2025-01-15
priority: high
tags: [coding, urgent]
---
```

## Commands

| Command | Description |
|---------|-------------|
| `cor init` | Initialize vault (structure, git, hooks, `AGENTS.md` for coding agents; `--no-agent` to skip) |
| `cor example-vault` | Create a sample vault to explore features |
| `cor new <type> <name>` | Create file from template (project, task, note) |
| `cor expand <task>` | Expand task checklist into individual subtasks |
| `cor extract <note> --lines N[-M]` | Turn a block of lines into a task, leaving a link in its place |
| `cor edit <name>` | Open existing file in editor (use `-a` to include archived) |
| `cor delete <name>` (`del`) | Delete a file |
| `cor mark <name> <status>` | Change task status (also parses `due`/`tag` from trailing text) |
| `cor tag <name> <tags…>` | Add (or `-d` remove) tags on a note |
| `cor due <name> <date…>` | Set (or `-d` clear) a due date using natural language |
| `cor link <query>` | Print a `[Title](stem.md)` markdown link (for piping) |
| `cor depend <add\|remove\|list> …` | Manage soft task/project dependencies |
| `cor rel <add\|rm\|show> …` | Manage relations: `continues`, `related`, `requires` |
| `cor sync` | Commit, pull, and push every registered vault (`--vault NAME`, `--no-pull`, `--no-push`) |
| `cor daily [tag]` | Forecast (overdue / today / upcoming), ranked next actions, follow-ups; `--days`, `--explain`, `--json`, `--vault NAME`, `--all-vaults` |
| `cor weekly` | Show this week's summary |
| `cor projects` | List active projects with status and last activity (from children) |
| `cor status` | Vault statistics and overview |
| `cor tree <project>` | Show task tree (`-i` for interactive vim-key navigation) |
| `cor focus [project\|off]` | Set/show the focused project (defaults other commands to it) |
| `cor rename <old> <new>` (`move`) | Rename/move project/task with all dependencies |
| `cor group <project.group> <tasks>` | Group existing tasks under a new task group |
| `cor inbox add <text>` | Append a line to the backlog inbox |
| `cor inbox pull` | Pull messages from the configured Telegram bot |
| `cor inbox process` | Interactively file backlog items into projects |
| `cor ref <add\|list\|show\|edit\|del\|search\|validate> …` | Manage bibliography references |
| `cor config [vault\|inbox\|verbosity\|timezone] …` | Show or set configuration |
| `cor vault <list\|add\|rm\|default> …` | Manage named vaults |
| `cor` / `cor shell` | Open the interactive shell pinned to one vault |
| `cor calendar <auth\|sync\|status\|logout>` | Google Calendar integration (needs `cor-text[calendar]`) |
| `cor maintenance sync` | Manually run archive/status sync |
| `cor maintenance hooks <install\|uninstall>` | Install/remove the pre-commit hook and completion |
| `cor maintenance agents-file [--force]` | Install or refresh the vault's `AGENTS.md` from the shipped version |
| `cor search <query>` | Full-text or inventory search; filters `status:`, `#tag`, `project:`, `type:`, `priority:`, `due:`; `--json` |
| `cor get <stem> --json` | Read one exact entry with its content revision |
| `cor update <stem> --section <heading> --json <text>` | Replace or append one Markdown section |
| `cor batch [manifest.json]` | Apply structured operations as one atomic transaction |
| `cor validate --json` | Validate vault documents, links, relations, and cycles |
| `cor history --json` | List compact local transaction records |
| `cor undo <transaction-id>` | Undo the latest unchanged committed transaction |
| `cor recover [transaction-id]` | Restore the before-state of an interrupted transaction |

### Daily View

`cor daily` answers two questions: what is due, and what to do now. It is
computed from the vault every time you run it; there is no list to maintain.

```
Mon 13 Sep    [Focusing on: research]

OVERDUE
   2d  [ ] Measure validation F1                 high   blocks 1  research
TODAY
       [ ] Write method section 15:00                             research.paper
UPCOMING
  Fri  [ ] Select figures                        medium           research.paper
  Fri   ◆  Research                                               (project due)

NEXT                                   why
   1. Measure validation F1            overdue 2d · high · unblocks Write up
   2. Write method section             due today 15:00
   3. Select figures                   due 4d · medium
   4. Draft outline                    project idle 26d
  ... 3 more (cor daily -a)

FOLLOW-UP
  stale    Old benchmark            overdue 94d: reschedule/drop   research
  waiting  Reviewer feedback        10d, no due                    research
  blocked  Write up                 needs research.measure         research
  stuck    Side quest               active project, no next action last activity 2026-08-30
  idle     Book chapter             idle 26d, 4 open tasks         last activity 2026-08-18
  inbox    4 unprocessed items                                     backlog.md
```

- **OVERDUE / TODAY / UPCOMING** list every open task or project with a due
  date, by day. `--days N` sets the horizon (default 7). A time is shown when
  the due date has one.
- **NEXT** ranks actionable leaf tasks (status `todo` or `active`, requirements
  met, project neither paused nor done) by an additive urgency score. The `why`
  column lists what contributed: due proximity, priority, `active`, how many
  tasks it unblocks, `untouched Nd` for active tasks idle for more than a
  week, and `project idle Nd` (below). Ties go to the older task. `--explain`
  prints the score and its components; `--limit N` and `-a` control how many
  rows you see.
- **Stale deadlines.** A task overdue for longer than `overdue_stale_days`
  (14) is a dead deadline, not an urgent task: it leaves NEXT and is listed
  under FOLLOW-UP as `stale … reschedule/drop`, for `cor due` or
  `cor mark … dropped`. Within the grace period lateness still compounds, so
  a deadline tomorrow keeps beating everything undated.
- **Idle projects.** A live project (active or planning) that has not moved
  for longer than its cadence (`cadence:` in the project's frontmatter, default
  `project_cadence_days` = 7) is listed under FOLLOW-UP with its open-task
  count, and its single best task gets a `project_idle` bonus that grows with
  the idle time (`idle_base` 1 + `idle_per_day` 0.25 per day past cadence,
  capped at `idle_cap` 4, which is below "due today"). So when nothing is due,
  the projects you have neglected longest surface in NEXT, one task each, and
  a real deadline always wins. "Moved" means a `started`/`completed` stamp or
  a creation date; `modified` is only the fallback (see Activity stamps).
- **FOLLOW-UP** shows stale deadlines, waiting tasks with their age, blocked
  tasks with what they need, active projects with no next action, idle
  projects, and the unprocessed inbox count.

A tag argument narrows every section (`cor daily research`); without one, the
focused project (`cor focus`) applies. `-v` adds each task's description.
Weights and thresholds can be overridden in the `agenda:` block of the config
file.

**Several vaults.** `cor daily --all-vaults` (`-A`) reads every registered
vault and merges the view with the same ordering, each row labelled
`vault › `; `cor daily --vault NAME` reads one registered vault from anywhere.
Each vault keeps its own focus, inbox and revision; a vault that cannot be
read is reported and skipped. Both are read-only.

`cor daily --json` prints the whole result for automation. Every item carries
`stem`, `status`, `priority`, `due`, `days_until_due`, `blocks`, `blocked_by`,
`urgency`, `reasons`, `urgency_components`, `stale`, `project_idle_days` and
`vault`; `follow_up` adds `stale` and `idle_projects`; `vaults` lists
`{name, path, revision, focus, inbox_count, error}` for each vault read; the
top level carries the vault `revision` to pass to `cor batch --expect-revision`
(`null` when several vaults were merged: use `vaults[i].revision`).

### Activity Stamps

Every commit and every batch write rewrites `modified`, so it cannot tell
whether a project moved or was merely re-saved. Two stamps record real moves
and are written on the status change itself (`cor mark`, `cor batch`, or a
hand edit at commit time through the pre-commit hook):

| Field | Set when | Cleared when |
|---|---|---|
| `started` | the entry first enters `active` | never (kept on reopen) |
| `completed` | the entry enters `done` or `dropped` | it is reopened |

`cor weekly` counts a task as completed only by its `completed` stamp and says
how many closed tasks predate it. `cor projects` dates a project by its latest
stamp or creation date and marks a date that had to fall back on `modified`
with `~`. Both fields are managed: `cor batch update` refuses them.

### Agent and Automation Interface

Machine commands use exact bare stems: no fuzzy matching, paths, or `.md`
suffixes. JSON errors have the stable form
`{"ok":false,"error":{"code":"conflict","message":"..."}}`.

`cor get <stem> --json` returns the entry revision. Pass it to
`cor update --expect-revision <revision>` to reject stale edits. Search can
return compact JSON and be used as an inventory:

```bash
cor search --all --project research --type task --status active --json
```

`cor batch` reads a version-1 JSON manifest from a file or standard input. All
operations commit or roll back together. Use `--dry-run` to validate without
persisting and `--expect-revision` to guard the whole vault. A stable
`request_id` makes retries idempotent.

```json
{
  "version": 1,
  "request_id": "research-plan-v1",
  "operations": [
    {"op": "create", "type": "project", "stem": "research",
     "sections": {"Goal": "Evaluate a compact model."}},
    {"op": "create", "type": "task", "stem": "research.measure",
     "sections": {"Description": "Measure validation F1."}},
    {"op": "transition", "stem": "research.measure", "status": "done",
     "result": "Validation F1 was 0.32."},
    {"op": "relate", "stem": "research", "relation": "related",
     "targets": ["research.measure"]}
  ]
}
```

Supported batch operations are `create`, `update`, `move`, `transition`,
`relate`, and `unrelate`. Run `cor validate --json` after larger changes. Cortex refuses new
writes if a transaction was interrupted after its durable journal was created;
inspect `cor history --json`, then run `cor recover [transaction-id]` to restore
the saved before-state. Transaction history is local under `.git/cortex/` when
the vault is a Git repository.

`cor daily --json` is the briefing input: what is due, the ranked next actions
with their reasons, the follow-ups, and the vault `revision`.

#### Working with a coding agent

`cor init` installs `AGENTS.md` at the vault root: instructions that any coding
agent picks up when run from the vault directory. They tell the agent to read
through `cor daily --json`, `cor search --json` and `cor get --json`, to write
only through `cor batch` (dry-run first, then apply with a `request_id` and
`--expect-revision`), and they describe a daily briefing procedure you trigger
by asking for "the daily briefing". Edit the file to fit your workflow; `cor
init` never overwrites an edited copy without asking. Skip the installation
with `cor init --no-agent`. If your agent expects a differently named
instructions file, create one locally with a single line that includes
`AGENTS.md`.

`AGENTS.md` is only loaded when the agent runs from the vault. To reach the
vault from anywhere else, put the same pointer in a user-level instruction file
or skill: `cor` resolves its vault from `~/.config/cor/config.yaml`, so no extra
plumbing is needed - the agent only has to know the vault exists.

`cor/assets/claude_skill.md` is a ready-made Claude Code skill for that. It
carries the read and write discipline and the content rules, and leaves the
mechanics to the vault's `AGENTS.md`. Install it by hand, as a copy or a symlink:

```sh
mkdir -p ~/.claude/skills/cor
ln -s "$(python -c 'import cor, pathlib; print(pathlib.Path(cor.__file__).parent)')/assets/claude_skill.md" \
      ~/.claude/skills/cor/SKILL.md
```

Claude then picks the vault up from any directory - asking for the daily
briefing or capturing a task no longer depends on where the session started.

### Bulk Operations

Perform operations on multiple files at once using glob patterns:

```bash
# Bulk status update
cor mark "project.*" done              # Mark all project tasks as done
cor mark "project.group.*" active      # Mark group tasks as active
cor mark -s done "project.*"           # Alternative syntax with --status flag

# Bulk move/rename  
cor move "project.old-*" "project.new-*"    # Rename matching tasks
cor move "p1.*" "p2.*"                        # Move all tasks to different project
cor move "*.old.*" "*.new.*" --dry-run        # Preview changes without applying
```

**Pattern wildcards:**
- `*` matches any sequence of characters
- `?` matches a single character
- `[abc]` matches any character in brackets

**Confirmation:** Operations affecting more than 3 files require confirmation. Use `--dry-run` to preview changes first.

### Search

Full-text content search using ripgrep (fast, no indexing required):

```bash
# Basic content search
cor search "neural network"

# Search with filters
cor search "status:active ML"
cor search "#urgent"
cor search "project:foundation_model"

# Include archived files
cor search "experiments" -a

# Limit results
cor search "training" -n 50

# Compact output (no context lines)
cor search "TODO" --no-context

# Filter by priority and due date (an inventory when there is no search text)
cor search "priority:high"
cor search "due:overdue"                 # past due and still open
cor search "due:week status:todo"        # due within the next 7 days
cor search "due:none type:task"          # tasks without a due date
cor search "due:<=2026-09-30"            # also >=YYYY-MM-DD and exact dates
cor search --due week --priority high    # option form of the same filters

# Machine-readable records: stem, title, type, status, archived, priority, due,
# due_has_time, days_until_due, created, modified, tags, requires, parent, project
cor search "due:week" --json
```

### Sync & Conflict Resolution

`cor sync` runs commit → pull → push in every vault registered with `cor vault add`, wherever you run it from. A vault that fails (merge conflict, no remote) is reported and the others still sync. A vault found from cwd but not registered is skipped with a warning.

When working across multiple machines, sync conflicts can occur:

```bash
# Normal sync of all registered vaults (commit → pull → push)
cor sync

# Sync only one vault
cor sync --vault work

# Skip pull (commit + push only)
cor sync --no-pull

# Commit only, don't push
cor sync --no-push
```

If the pull produces a merge conflict, `cor sync` exits with the list of conflicting files. Resolve them, run `git add <files>` and `git commit`, then re-run `cor sync`.

### Natural Language Dates and Tags

The `cor new task` command supports natural language date and tag parsing:

**Due Dates**: Use `due <date>` to set a due date with natural language
```bash
cor new task project.taskname description due tomorrow
cor new task project.taskname description due next friday
cor new task project.taskname description due 2026-02-15
```

**Tags**: Use `tag <tag1> <tag2>` to add tags
```bash
cor new task project.taskname description tag urgent
cor new task project.taskname description tag ml nlp research
```

**Combined**: Use both in the same command
```bash
cor new task project.taskname finish the pipeline due tomorrow tag urgent ml
cor new task project.taskname code review due next friday tag review quality
```

Supported date formats include: tomorrow, today, next friday, in 3 days, 2026-02-15, and many more natural language expressions.

### References (Bibliography)

Manage bibliography as markdown notes in `ref/` and a BibLaTeX file `ref/references.bib`.

- **Add**: Add a reference from a DOI or URL.
   - Command: `cor ref add <identifier> [--key KEY] [--tags TAG ...] [--no-edit]`
   - Identifier can be:
      - A DOI: `10.xxxx/abcd.2024`
      - A DOI URL: `https://doi.org/10.xxxx/abcd.2024` or publisher paths containing a DOI (e.g., `https://www.biorxiv.org/content/10.1101/...`)
      - An arXiv URL or ID: `https://arxiv.org/abs/1706.03762` or `1706.03762` (mapped to `10.48550/arXiv.<id>`)
      - PDFs download automatically for arXiv, bioRxiv/medRxiv and ACL Anthology papers; for other DOIs set `unpaywall_email` in the config (or `UNPAYWALL_EMAIL`) to look up open-access copies
      - An ACL Anthology URL, ID or DOI: `https://aclanthology.org/2026.findings-emnlp.141.pdf`, `P19-1001` or `10.18653/v1/P19-1001` (metadata, abstract and PDF come from the Anthology, so workshop papers without a DOI work too)
   - Behavior: creates `ref/<citekey>.md` and updates `ref/references.bib`.
   - Note: does not scrape publisher pages. If the URL does not contain a DOI, a friendly error explains how to supply one.

- **List**: Show all references.
   - Command: `cor ref list [--format table|short]`

- **Show**: Display details for a reference.
   - Command: `cor ref show <citekey>`

- **Edit**: Open the reference note.
   - Command: `cor ref edit <citekey>`

- **Delete**: Remove the reference note.
   - Command: `cor ref del <citekey> [--force]`

- **Search** (experimental): Text search across stored reference metadata.
   - Command: `cor ref search <query> [--limit N]`

Examples:

```bash
# Add from DOI
cor ref add 10.1101/2025.07.24.666581

# Add from DOI URL
cor ref add https://doi.org/10.1101/2025.07.24.666581

# Add from publisher URL (DOI embedded in path)
cor ref add https://www.biorxiv.org/content/10.1101/2025.07.24.666581v1

# Add from a bioRxiv/medRxiv PDF link (version and .full.pdf are stripped)
cor ref add https://www.biorxiv.org/content/10.1101/2025.07.24.666581v1.full.pdf

# Add from arXiv ID
cor ref add 1706.03762

# Add from an ACL Anthology link (PDF or landing page)
cor ref add https://aclanthology.org/2026.findings-emnlp.141.pdf

# Custom citekey and tags
cor ref add 10.1101/2025.07.24.666581 --key smith2026transformers --tags ml --tags nlp
```

## Configuration

### Vaults

`cor init` registers the directory as a vault in `~/.config/cor/config.yaml`. You can have as many vaults as you like:

```bash
cor vault add work ~/notes/work
cor vault add personal ~/notes/personal
cor vault list                      # shows which is active, and why
cor vault default work              # used when nothing else says otherwise
```

**Which vault am I in?** Cor resolves it in this order, and the first rule that matches wins:

1. **`COR_VAULT`** environment variable — an explicit vault selection
2. **cwd** — the nearest ancestor directory containing `backlog.md` (the vault marker)
3. **the default vault** from the config file

When `COR_VAULT` is unset, `cd ~/notes/work && cor daily` uses the vault containing the current directory. When it is set, it remains authoritative even while the process is inside another vault. `cor vault list` and `cor status` both print the active vault and which rule produced it.

Rule 3 is a guess: nothing about your current location said which vault you meant. So **commands that write refuse to guess**. Outside a vault, `cor new task adas` asks which vault to use, and in a script or git hook — where there is nobody to ask — it fails with an error rather than writing to the wrong place. Read-only commands like `status` and `search` still fall back to the default silently.

To avoid being asked at all, use the interactive shell, `cd` into a vault, or set `COR_VAULT`.

### Interactive shell

Run `cor` with no command to open a shell pinned to one vault:

```
$ cor

  vault: work  (/home/user/notes/work)
  42 notes, 6 projects
  Type a command without the 'cor' prefix.  :help for shell commands, :quit to exit.

cor(work)> new task adas
Created task at /home/user/notes/work/adas.md
cor(work)> :vault personal
Switched to personal  (/home/user/notes/personal)
cor(personal)>
```

The vault name is in the prompt on every line, so there is never a question about where a command will land. Commands are typed without the `cor` prefix and Tab-completion works exactly as it does in your shell. `cor shell` does the same thing explicitly.

Shell commands are prefixed with `:` to keep them distinct from cor's own:

| Command | Description |
|---------|-------------|
| `:vault [name]` | Show the active vault, or switch to another |
| `:vaults` | List registered vaults |
| `:cd <path>` | Move within the vault |
| `:pwd` | Show the current directory |
| `:help` | Shell command help |
| `:quit` | Exit (also Ctrl-D, `exit`, `quit`) |

The shell is additive — every command still works as `cor <command>` from scripts, git hooks, and the Neovim plugin.

### Config File Format

`~/.config/cor/config.yaml`:
```yaml
vaults:                        # Named vaults
  work: /home/user/notes/work
  personal: /home/user/notes/personal
default: work                  # Used when cwd and COR_VAULT say nothing
vault: /home/user/notes/work   # Legacy key, mirrors the default
verbosity: 1                   # 0=silent, 1=normal, 2=verbose, 3=debug
timezone: UTC                  # For calendar event times
remote_inbox: 123456:ABC...    # Telegram bot token (optional)
agenda:                        # Optional weight/threshold overrides for cor daily
  priority_high: 4
  untouched_days: 7
  overdue_stale_days: 14       # overdue longer than this is triage, not NEXT
  project_cadence_days: 7      # a project is idle beyond this (or its own cadence:)
  idle_cap: 4                  # max project_idle bonus (also idle_base, idle_per_day)
  project_stale_days: 14       # red "(stale)" in cor projects
vault_state:                   # Per-vault state, so focus doesn't leak
  work:
    focus: myproject
```

A config with only the old single `vault:` key keeps working — it is read as a one-entry registry.

### Configuration Commands

```bash
cor config                  # Display current config
cor config vault            # Show the active vault and resolution order
cor config vault <path>     # Set vault path
cor config verbosity <0-3>  # Set verbosity level
cor config inbox <token>    # Configure Telegram inbox
cor vault list              # List named vaults
cor vault add <name> <path> # Register a vault
cor vault rm <name>         # Unregister a vault (files untouched)
cor vault default <name>    # Set the fallback vault
```

### Mobile Inbox via Telegram

Capture notes from your phone by sending messages to a Telegram bot. Messages are automatically pulled into the default vault's backlog during `cor sync`.

#### Setup (2 minutes)

1. **Create a Telegram bot**:
   - Open Telegram and message [@BotFather](https://t.me/BotFather)
   - Send `/newbot` and follow the prompts to create your bot
   - Copy the bot token (looks like `123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11`)

2. **Configure Cortex**:
   ```bash
   cor config inbox <your-bot-token>
   ```

3. **Initialize the bot**:
   - Find your bot in Telegram (search for the username you created)
   - Send `/start` to your bot
   - Send a test message

4. **Test the connection**:
   ```bash
   cor inbox pull --dry-run  # Show pending messages without modifying the backlog
   ```

5. **Sync to pull messages**:
   ```bash
   cor sync   # Pulls messages into backlog and clears them from Telegram
   ```


### Google Calendar Integration

Sync task due dates to Google Calendar. Events are created automatically from the default vault when you run `cor sync` (if authenticated).

2. **Authenticate**:
   ```bash
   cor calendar auth
   ```
   - This opens a browser for Google sign-in
   - Grant permission to manage your calendar
   - The refresh token is stored securely (you won't need to do this again)

3. **Verify**:
   ```bash
   cor calendar status   # Should show "✓ Authenticated"
   ```

#### Usage

```bash
# Sync due dates manually
cor calendar sync

# Sync to a different calendar
cor calendar sync -c "My Work Calendar"

# Check authentication status
cor calendar status

# Logout and remove stored credentials
cor calendar logout
```

**Auto-sync**: When you run `cor sync`, calendar events are updated automatically if you're authenticated.

**How it works**:
- Creates events for tasks with `due:` dates that are not done/dropped
- Updates existing events when due dates change
- Creates a "Cor Tasks" calendar if it doesn't exist
- Events include task status in the title: `[active] Task name`


### Relations Between Notes

Beyond hierarchy, notes can carry three relations. All hold **bare stems**, so
they survive a note moving in or out of `archive/`.

| Field | Meaning | Inverse |
|---|---|---|
| `continues` | This project picks up finished work | `continued_by` |
| `related` | Symmetric "see also" | itself |
| `requires` | Soft dependency | `blocks` |

Only the forward edge is ever stored. Inverses are computed by scanning, so the
two directions cannot drift apart and archived targets are never rewritten.

**Continuing a finished project.** When work resumes on a project you already
closed, don't resurrect it from the archive — that erases the `done` state and
its closing Summary. Create a new project linked to the old one:

```bash
cor new project pipeline-v2 -c pipeline-v1     # at creation time
cor rel add pipeline-v2 pipeline-v1 --as continues   # or later
```

The predecessor stays archived and stays `done`. Its **Goal** is copied into a
`## Continues` section in the new project, with a link back to the full file:

```markdown
## Continues

[< Continues: Pipeline V1](archive/pipeline-v1.md)

**Goal (Pipeline V1):**

Ship the first analysis pipeline.
```

A project can continue several predecessors (`-c old-a -c old-b`), and one
predecessor can be continued by several successors — useful when a project
splits. `cor rel show <name>` prints every relation in both directions.

Which sections get copied is one constant, `COPIED_SECTIONS` in
`cor/core/continuation.py`. Sections that are missing, or that still hold only
the template's placeholder comment, are skipped rather than copied empty.

### File Hierarchy & Linking

Cor uses **dot notation** for hierarchy: `project.group.task.md`

**Forward links** (parent → children):
```markdown
## Tasks
- [ ] [Implement API](project.implement-api)
- [.] [Testing group](project.testing)
```

**Backlinks** (child → parent):
```markdown
[< Project Name](project)
```

Links use **relative paths** to maintain compatibility when files are archived:
- Active child → Active parent: `[< Parent](parent)`
- Archived child → Active parent: `[< Parent](../parent)`
- Active child → Archived parent: Not typical, but supported

### Renaming & Moving Files

Use `cor rename` or `cor move` to safely refactor your vault. The hook automatically:
- Updates all forward links in parents
- Updates all backlinks in children  
- Updates `parent` field in child frontmatter
- Updates all descendants' parent chains
- Moves files to/from archive as needed

```bash
# Rename a project (updates all tasks)
cor rename old-project new-project

# Rename a task
cor rename project.old-task project.new-task

# Move a group to a different project
cor move p1.experiments p2.experiments

# Preview changes before committing
cor rename old-project new-project --dry-run

# Commit the changes
git add -A && git commit -m "Rename project"
```

### Converting Tasks to Groups

When designing complex features, you might start with a single task and then realize it needs to be broken down. Cortex makes this easy by expanding checklist items into individual subtasks:

**Before** - Single task with checklist (`my-project.feature.md`):
```markdown
## Description

Implement new authentication feature:

- [ ] design-api
- [ ] implement-backend
- [ ] write-tests
- [ ] update-documentation
```

**After running** `cor expand my-project.feature`:
- Creates `my-project.feature.design-api.md`
- Creates `my-project.feature.implement-backend.md`
- Creates `my-project.feature.write-tests.md`
- Creates `my-project.feature.update-documentation.md`
- Updates `my-project.feature.md` with proper task links
- Removes the original checklist

The task becomes a proper task group with full hierarchy and linking support.

### Turning a Note Line Into a Task

Notes grow tasks. When one bullet of a note turns out to be work, promote it
instead of retyping it:

**Before** (`my-project.meeting-notes.md`):
```markdown
1. Reviewed the pipeline output
2. Agreed on the metric
3. Someone should fix login redirect on Safari
   - only reproduces on iOS 17
```

**After running** `cor extract my-project.meeting-notes --lines 16-17`:
```markdown
1. Reviewed the pipeline output
2. Agreed on the metric
3. [Someone should fix login redirect](my-project.someone_should_fix_login_redirect.md)
```

The lines move into the new task's `## Description`, the task is created as a
sibling of the note (`my-project.<slug>`) and indexed in `my-project.md`'s
`## Tasks`, and the note keeps a link where the bullet was. Options:

- `--name fix_login` names the task (dotted names choose another parent, e.g.
  `--name my-project.bugs.fix_login`); omitted, the name comes from the text.
- `--keep` copies instead of moving, leaving the original lines in place.

The last line printed is the path of the new task, which is what makes this
usable from an editor — see [nvim integration](docs/nvim.md) and `<leader>cx`
below.

### Useful nvim Commands

Installed by `cor init` into `~/.config/nvim/lua/plugins/cortex.lua`. All
bindings are buffer-local to markdown files **inside the vault**, so they never
shadow anything elsewhere. Full details in [docs/nvim.md](docs/nvim.md).

| Key | Mode | Action |
|-----|------|--------|
| `gf` | Normal | Follow the link under the cursor (built-in, no plugin needed) |
| `<C-l>` | Insert | Insert a link to a note (picker shows status, title, tags) |
| `<C-S-l>` | Insert | Insert a link, archive included |
| `<leader>bl` | Normal | List files linking to this one (backlinks) |
| `<leader>cx` | Normal | Extract the current line into a new task and open it |
| `<leader>cx` | Visual | Extract the selected lines into a new task and open it |
| `<leader>cm` | Normal | Set status (`cor mark`) |
| `<leader>ct` | Normal | Add a tag (`cor tag`, completes from tags in the vault) |
| `<leader>cd` | Normal | Set a due date in natural language (`cor due`) |
| `<leader>cc` | Normal | Link the project this one continues (`cor rel add`) |
| `<leader>cr` | Normal | Link a related note (`cor rel add`) |
| `<leader>cR` | Normal | Show all relations for this note (`cor rel show`) |

Reads (pickers, backlinks) are pure Lua over `fd`/`rg`; every write shells out
to `cor` so the CLI stays the single source of truth.

### Completion Configuration

Control fuzzy completion behavior via environment variable:

```bash
# Allow cycling through all 100%-score matches (default, recommended)
export COR_COMPLETE_COLLAPSE_100=0

# Collapse to shortest match only (faster single-result completion)
export COR_COMPLETE_COLLAPSE_100=1
```

## Shell Setup

Shell completion is automatically configured when you run `cor init`. The setup detects your shell (zsh or bash) and adds the necessary completion code to your shell config file.

### Zsh

After running `cor init`, optionally add to your `~/.zshrc` to enable Tab cycling through suggestions:

Then reload:
```zsh
source ~/.zshrc # or .bashrc
```

## Directory Structure

### User Configuration & Vault

```
~/.config/cor/
├── config.yaml             # Global config (vault path, verbosity)
└── google_credentials.pickle  # Google Calendar auth (chmod 600)

~/.zshrc or ~/.bashrc       # Shell completion automatically added here

your-vault/                 # Your notes directory
├── .git/                   # Git repository (auto-initialized by cor init)
│   └── hooks/
│       └── pre-commit      # Auto-maintenance hook
├── backlog.md              # Unsorted inbox for capture (vault marker)
├── AGENTS.md               # Instructions for coding agents (skip with --no-agent)
├── archive/                # Completed/archived items
│   ├── old-project.md
│   ├── project.old-task.md
│   └── ...
└── templates/              # File templates
    ├── project.md
    ├── task.md
    └── note.md
```

### Project Source (Development)

```
cortex_pkm/                 # Repository root
├── cor/                    # Main package
│   ├── __init__.py         # Version
│   ├── config.py           # Vault path resolution & user config
│   ├── schema.py           # Schema constants (loaded from assets/schema.yaml)
│   ├── exceptions.py       # Custom exception hierarchy
│   ├── utils.py            # Utility functions (incl. NLP date/tag parsing)
│   ├── completions.py      # Shell completion logic
│   ├── crossref.py         # Crossref/arXiv/ACL Anthology lookup
│   ├── bibtex.py           # references.bib read/write
│   ├── dependencies.py     # Task/project dependency logic
│   ├── cli/                # CLI entry point & command groups
│   │   ├── __init__.py     # `cli` group, registration, hook install
│   │   ├── init.py         # init / example-vault
│   │   ├── notes.py        # new, edit, mark, expand, ...
│   │   ├── config.py       # config, focus, inbox
│   │   ├── maintenance.py  # sync, maintenance, hooks
│   │   └── search_cmd.py   # search
│   ├── commands/           # Additional command modules
│   │   ├── daily.py        # daily (forecast + ranked next actions)
│   │   ├── status.py       # weekly, projects, tree, status
│   │   ├── refactor.py     # rename/move/group
│   │   ├── process.py      # backlog processing
│   │   ├── refs.py         # bibliography (cor ref)
│   │   ├── dependencies.py # cor depend
│   │   ├── calendar.py     # Google Calendar integration
│   │   ├── inbox.py        # Telegram inbox
│   │   └── log.py          # backlog capture
│   ├── core/               # Core business logic
│   │   ├── files.py        # FileIterator / NoteFileManager
│   │   ├── notes.py        # note parsing
│   │   ├── agenda.py       # forecast + urgency ranking behind cor daily
│   │   ├── links.py        # link parsing & rewriting
│   │   ├── archive.py      # ArchiveManager
│   │   └── refs.py         # reference metadata
│   ├── search/             # Search & completion
│   │   ├── content.py      # ripgrep content search
│   │   ├── fuzzy.py        # fuzzy matching
│   │   └── completion.py   # completion helpers
│   ├── sync/
│   │   └── runner.py       # MaintenanceRunner (hook/sync logic)
│   ├── tui/
│   │   └── tree_app.py     # interactive tree (cor tree -i)
│   ├── hooks/
│   │   └── pre-commit      # Pre-commit hook script
│   └── assets/             # Built-in templates, schema, nvim plugin
│       ├── schema.yaml
│       ├── project.md / task.md / note.md / backlog.md / ref.md
│       ├── vault_agents.md # Installed into vaults as AGENTS.md
│       └── cortex.lua      # Neovim/LazyVim plugin
├── tests/                  # Test suite
├── docs/                   # Additional docs (nvim.md)
├── pyproject.toml          # Project config & dependencies
├── README.md               # This file
├── LICENSE                 # MIT License
└── MANIFEST.in             # Package manifest
```

## Git Hooks & Automation

The pre-commit hook automatically runs on every commit to keep your vault consistent. It is automatically installed when you run `cor init`.

### What the Hook Does

**Validation & Consistency:**
1. Validates frontmatter - Checks status/priority values against schema
2. Detects broken links - Blocks commits with missing link targets
3. Prevents orphan files - Files must have valid parent references
4. Detects partial renames - Ensures all related files are renamed together

**Automatic Updates:**
5. Updates modified dates - Sets `modified` field to current timestamp (YYYY-MM-DD HH:MM)
6. Handles file renames - When you rename a file:
   - Updates all parent links (adds/removes task entries)
   - Updates all child parent references
   - Updates backlinks with new parent title
   - Preserves link semantics (relative paths for archive)
7. Archives completed items - Moves to `archive/` when `status: done`
8. Unarchives reactivated items - Moves back from archive when status changes from done
9. Syncs task status - Updates parent checkboxes to match task status:
   - `[ ]` = todo, `[.]` = active, `[o]` = blocked, `[/]` = waiting, `[x]` = done, `[~]` = dropped

**Hierarchy & Organization:**
10. Updates task group status - Calculates from children (blocked > active > done > todo)
11. Updates project status - Sets to `active` if any task is active, back to `planning` when none
12. Sorts tasks - By status (blocked, active, waiting, todo, then done, dropped)
13. Adds separators - Inserts `---` between active and completed tasks for readability

### How It Works

The hook uses `git diff --cached` to detect changes, so it only processes modified files:

```bash
git add my-project.task.md         # Stage changes
git commit -m "Update task"        # Hook runs automatically
```

### Disabling Temporarily

```bash
git commit --no-verify -m "Skip hook"  # Bypass hook for this commit
```

### Manual Sync

To manually run the sync logic on all files (useful after bulk edits):

```bash
cor maintenance sync        # Preview changes
cor maintenance sync --all  # Sync all files (not just modified)
```
