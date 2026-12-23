# A set of reusable agentic skills library

A personal library of [Claude Code / Agent **Skills**](https://docs.claude.com/en/docs/claude-code/skills) — reusable, model-invoked workflows. Each top-level folder is one skill, defined by a `SKILL.md` with YAML frontmatter (`name`, `description`, optional `allowed-tools`) plus any supporting scripts, templates, and reference files.

This repo is the canonical home for these skills. To use one, copy (or symlink) its folder into a skills directory Claude reads — e.g. the user domain `~/.claude/skills/` (available everywhere) or a project's `.claude/skills/` (scoped to that repo). Most of these were authored against the **EvolvingBrain** Obsidian vault and assume it as the working directory.

## Skills

| Skill                                               | What it does                                                                                                                                                                                               |
| --------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [`youtube-channel-ingest`](youtube-channel-ingest/) | Turns a new YouTube upload (channel run or ad-hoc URL) into a vault-ready reference note via `yt-dlp` + direct synthesis into a category template. Also supports a summarize-only mode. Requires `yt-dlp`. |

## Conventions

- **One skill per top-level folder**; the folder name is the skill slug.
- **`SKILL.md`** holds the full procedure and frontmatter. Keep the `description` trigger-rich — it's what Claude matches against.
- **Supporting files** live beside `SKILL.md` (e.g. `scripts/`, `templates/`, `references/`, `channels/`).
- **`state/`** (in `youtube-channel-ingest`) holds per-machine runtime data — yt-dlp download archives listing already-processed video IDs. These are **git-ignored** (see `.gitignore`) because they are local run history, not part of the skill definition; yt-dlp recreates them on first run.

## Notes

- Private repo. Several skills reference personal setup (calendar IDs, broker account labels, absolute home paths, a Google Sheet template URL). **Review and redact before making this repo public or sharing it.**
