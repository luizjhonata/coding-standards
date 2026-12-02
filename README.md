# Coding Standards

Actionable coding standards for AI-assisted development. Ensures consistent, high-quality code generation across projects regardless of the AI tool being used.

Currently covers **Go backend**, **React/TypeScript frontend**, and **Terraform/Terragrunt infrastructure**, with plans to expand to other stacks.

These rules are designed for [Claude Code](https://docs.anthropic.com/en/docs/claude-code) but the standards themselves are tool-agnostic.

## What's included

### CLAUDE.md (universal standards)

Core rules loaded in every session regardless of language: architecture (Clean Architecture + DDD), design principles, commit conventions, development workflow (TDD), pre-PR validation, agent usage, and self-review checklist.

### Rules (path-scoped)

Loaded automatically when editing matching files:

| Rule | Scope |
|------|-------|
| **Go backend** | |
| `golang.md` | All `.go` files — architecture, code style, type system, logging, linting, SonarQube, security |
| `go/api-design.md` | Controllers, requests, responses, mappers |
| `go/controllers.md` | Gin controller patterns and Swagger |
| `go/database.md` | Repositories, migrations, transactions |
| `go/dependency-injection.md` | Wire and manual DI |
| `go/repository-testing.md` | Repository test patterns |
| `go/testing.md` | Build flags, BDD, parallel tests, sub-test naming, builders, testify |
| **Frontend** | |
| `frontend/react-general.md` | React, TypeScript, styled-components, ESM/CJS |
| `frontend/type-safety.md` | Runtime type safety for TS/JS — validate external data, narrowing, guards |
| `frontend/osd-plugin.md` | OpenSearch Dashboards plugin development |
| **Infrastructure** | |
| `infra/terraform.md` | Terraform, Terragrunt, Helm, version verification |
| `terra-cli.md` | Terraform/Terragrunt CLI wrapper usage |
| **General** | |
| `commit-changelog.md` | CHANGELOG.md — chlog and legacy workflows, entries, rebase conflict resolution |
| `project-onboarding.md` | README, main.go, go.mod, Dockerfile |
| `azure-devops-pr.md` | Azure DevOps PR descriptions via MCP |

### Commands

| Command | Description |
|---------|-------------|
| `/blint` | Run linter on changed files only (Go and Frontend), auto-fix and retry |
| `/btest` | Run tests for changed files only (Go and Frontend), fix failures and retry |
| `/breview` | Review architecture, design, and standards compliance on changed files |
| `/jira-create` | Create Jira tickets (Epic, Story, Bug, Subtask) with structured content |
| `/handoff` | Generate or resume a session handoff document to continue work in a new conversation |

### Recommended workflow

All commands compare committed changes in the current branch against `main`. Commit your work before running them.

```
write code → commit → /blint → /btest → commit fixes → /breview → fix if needed → /blint → /btest → commit → push
```

1. **`/blint`** first — auto-fixes formatting and catches static analysis issues
2. **`/btest`** second — runs tests and fixes failures
3. **Commit** any fixes from lint and test
4. **`/breview`** last — read-only analysis of architecture, design, and naming (only checks what automated tools can't catch)
5. If review leads to code changes, **re-run `/blint` and `/btest`** to ensure nothing broke
6. **Commit and push**

### Shell commands

Standalone shell helpers, installed separately from the Claude rules:

| Command | Description |
|---------|-------------|
| `cs` | Claude session finder — lists recent Claude Code sessions with their directory, start/last activity times, and first/last prompts, then `cd`s into the chosen one and resumes it. Handy for picking up work after a reboot. |
| `eod` / `sod` | End and start of the workday — `eod` saves every open Claude Code session, `sod` reopens all of them the next day, one Windows Terminal tab each, resumed where you left off. WSL only. |

Usage:

```
cs                 # list recent sessions and pick one to resume
cs <keyword>       # show only sessions whose directory or prompts contain <keyword>
                   #   e.g. `cs payments` matches ~/work/payments-api or a prompt about payments
cs --list          # print the table only, no selection prompt
cs --limit 40      # show more sessions (default is 20)
```

Running `cs` prints a numbered table — for each session you see its directory, how long ago it was last active, and both the first prompt (what it was about) and the last prompt (where you left off). You then type a number to resume that session:

```
 1  ~/work/payments-api  (2h)
     ↪ start  Fri 20/06 09:14:  implement webhook retry with exponential backoff
     ↩ last   Fri 20/06 16:52:  add a test for the max-retries ceiling
 2  ~/work/payments-api  (5h)
     ↪ start  Fri 20/06 11:03:  why is the idempotency key being ignored on refunds
     ↩ last   Fri 20/06 13:40:  fixed — it was lowercased before the lookup
 3  ~/work/auth-service  (1d)
     ↪ start  Thu 19/06 15:20:  add rate limiting to the login endpoint
     ↩ last   Thu 19/06 15:58:  done, 5 attempts per minute per IP

Number to resume (Enter to cancel): 1
```

In this example, two sessions share the same directory (`payments-api`); the `start`/`last` lines and timestamps let you tell which one continues the work you care about — usually the most recent.

#### `eod` / `sod` — save and reopen your workday

`cs` resumes one session at a time. `eod` and `sod` handle all of them at once: close the day with every session saved, start the next one with every session back in its own tab.

```
eod                # end of day: save every open Claude Code session, then close the terminals
sod                # start of day: reopen all saved sessions in a new Windows Terminal window
sod --pick         # choose which saved sessions to reopen by number
sod --list         # show the saved sessions without opening anything
sod --dry-run      # print the wt.exe command instead of running it
```

`eod` records, for each live interactive session, its id, name, directory, git branch with the number of uncommitted files, the last prompt and the last automatic recap. It saves them to `~/.local/state/workday/<timestamp>.json` (`latest.json` points to the newest) and prints them:

```
 1  payments-api  ~/work/payments-api  [feat/webhook-retry, 3 uncommitted]
      recap: Retry with backoff done; max-retries test still failing on the ceiling
      last : add a test for the max-retries ceiling
 2  auth-service  ~/work/auth-service  [main]
      last : add rate limiting to the login endpoint

Saved 2 sessions to ~/.local/state/workday/2026-06-20T183012.json
You can close the terminals now. Run `sod` to reopen them.
```

If a session is still working (background task, loop or running command), `eod` warns you: that work is lost when the terminal closes, only the conversation is kept.

`sod` opens one tab per session, in the session's directory, running `claude --resume <id>`. Sessions that are already running are skipped. When you exit Claude, the tab stays open with a normal shell.

**Shell support.** Each tab runs your login shell, taken from `$SHELL` (`/bin/bash` when it is not set), started as a login and interactive shell so your rc file loads — the same `PATH`, aliases and environment you get in a new terminal. It works with any shell that accepts `-l -i -c` — bash, zsh, fish and sh. To use a different shell for the tabs, change your login shell (`chsh -s $(which fish)`) or run `SHELL=/usr/bin/fish sod`.

**Requirements and limits**

- WSL with Windows Terminal (`wt.exe`). The tabs open in the WSL distribution you run `sod` from (`$WSL_DISTRO_NAME`). macOS and native Linux are not supported yet.
- `claude-sessions.py` must sit next to `workday.py` (`eod` reuses its prompt parsing). The installer takes care of it.
- It reads files that Claude Code writes for its own use (`~/.claude/sessions/*.json` and the session transcripts). A Claude Code update may change them and break `eod`.
- Known issue: after closing a window opened by `sod` with its X button, running `sod` again may report those sessions as "Already running". Closing every terminal (so WSL shuts down) clears it.

## Installation

### Global (applies to all projects)

```bash
curl -fsSL https://raw.githubusercontent.com/luizjhonata/coding-standards/main/install-rules.sh | sh
```

### Project-level

```bash
curl -fsSL https://raw.githubusercontent.com/luizjhonata/coding-standards/main/install-rules.sh | sh -s ./my-project
```

### Global force overwrite (no prompts)

```bash
curl -fsSL https://raw.githubusercontent.com/luizjhonata/coding-standards/main/install-rules.sh | sh -s -- --force
```

### Project-level force overwrite (no prompts)

```bash
curl -fsSL https://raw.githubusercontent.com/luizjhonata/coding-standards/main/install-rules.sh | sh -s -- --force ./my-project
```

### `cs` Claude session finder (separate installer)

Installs `~/.local/bin/claude-sessions.py` and adds a `cs` function to your shell rc file. Requires `python3` (3.7+) and the `claude` CLI in PATH.

> An **rc file** ("run commands") is the startup script your shell runs every time it opens — it holds your aliases, functions, and environment variables. For most people that's `~/.zshrc` (zsh) or `~/.bashrc` (bash); the installer detects which one you use.

```bash
curl -fsSL https://raw.githubusercontent.com/luizjhonata/coding-standards/main/install-cs.sh | sh
```

By default the installer auto-detects your shell and adds the function to `~/.zshrc` (zsh) or `~/.bashrc` (bash). To overwrite the script without prompting, or to target a non-default rc file:

```bash
# overwrite an existing install without prompting
curl -fsSL https://raw.githubusercontent.com/luizjhonata/coding-standards/main/install-cs.sh | sh -s -- --force

# install into a specific rc file (overrides auto-detection)
curl -fsSL https://raw.githubusercontent.com/luizjhonata/coding-standards/main/install-cs.sh | sh -s -- /path/to/your/rc-file
```

### `eod` / `sod` workday commands (separate installer)

Installs `~/.local/bin/workday.py` and the `eod` and `sod` symlinks to it, plus `~/.local/bin/claude-sessions.py` when it is not there yet (an existing copy, for example from `cs`, is kept). Requires WSL with Windows Terminal, `python3` (3.8+), the `claude` CLI, and `~/.local/bin` in your `PATH`.

```bash
curl -fsSL https://raw.githubusercontent.com/luizjhonata/coding-standards/main/install-workday.sh | sh
```

To overwrite an existing `workday.py` without prompting:

```bash
curl -fsSL https://raw.githubusercontent.com/luizjhonata/coding-standards/main/install-workday.sh | sh -s -- --force
```

## Structure

```
coding-standards/
├── install-rules.sh
├── install-cs.sh
├── install-workday.sh
├── cli/
│   ├── cs/
│   │   ├── claude-sessions.py
│   │   └── cs.sh
│   └── workday/
│       └── workday.py
└── claude/
    ├── CLAUDE.md
    ├── commands/
    │   ├── blint.md
    │   ├── btest.md
    │   ├── breview.md
    │   ├── handoff.md
    │   └── jira-create.md
    └── rules/
        ├── golang.md
        ├── go/
        │   ├── api-design.md
        │   ├── controllers.md
        │   ├── database.md
        │   ├── dependency-injection.md
        │   ├── repository-testing.md
        │   └── testing.md
        ├── frontend/
        │   ├── react-general.md
        │   ├── type-safety.md
        │   └── osd-plugin.md
        ├── infra/
        │   └── terraform.md
        ├── azure-devops-pr.md
        ├── commit-changelog.md
        ├── project-onboarding.md
        └── terra-cli.md
```

## Roadmap

- [ ] Java backend standards
- [ ] TypeScript backend standards
