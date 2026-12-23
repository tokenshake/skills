---
name: youtube-channel-ingest
description: Turns a new video upload on a youtube channel into a vault-ready reference note, end to end, with zero manual copy-paste. Use this skill whenever the user says "check for new channel videos", "run the youtube channel ingest", "any new videos from Professor G?", "ingest the investing channel", or when a scheduled task fires for this workflow. Takes a channel slug argument (e.g. "investing") matching a file under channels/, or a single YouTube video URL for ad-hoc ingest ("ingest this video <url>") — see "Ad-hoc mode". Also use it to just summarize a single YouTube video in chat without saving anything to the vault ("summarize this video <url>", "what's this video about?", "tl;dw", "give me the gist of this youtube link") — see "Summarize-only mode"; prefer this over fabric-based summarizers when the user only wants a summary and hasn't asked to save, capture, or add it to their inbox. Requires `yt-dlp` installed (`brew install yt-dlp`).
allowed-tools: Bash (yt-dlp:*), Bash(mkdir:*), Bash(python3:*), Bash(git:*), WebSearch/WebFetch, Read/Write
---

## YouTube channel ingest instructions

Using yt-dlp's own channel listing,
--download-archive, and --dateafter — pulls each new video's transcript with yt-dlp,
and synthesizes it directly, without any external summarization tool, into a note using a fixed
template selected by the channel's category (finance, health, diet, etc.), then drops the note
into user's obsidian vault(evolving brain) .inbox/youtube/ for the regular inbox processor to process it.
Discovery, dedup, and transcript fetching are all handled by `yt-dlp` itself pointed
directly at the channel. Synthesis is done directly by Claude reading the transcript.
This skill is generic across channels.

**Three modes** — pick by what the user asked for:

| User intent | Mode | Writes to vault? |
|---|---|---|
| Channel run / scheduled task ("check for new videos", "ingest the investing channel") | Steps 0–6 | Yes — inbox note + archive + commit |
| One video, *saved* ("ingest this video", "add this to my inbox", "capture this") | "Ad-hoc mode" | Yes — inbox note + archive + commit |
| One video, *just summarized* ("summarize this", "what's this video about?", "tl;dw") | "Summarize-only mode" | **No** — summary in chat only |

If a single-URL request is ambiguous ("summarize and keep this", "process this video"), ask
whether they want it saved before writing anything — summarizing without saving is cheap to
upgrade later, but an unwanted ingest leaves a note, an archive entry, and a commit to undo.

## Resources

- Per-channel settings (YouTube channel ID, category, date floor, archive file, vault destinations) live in `channels/<slug>.yaml`.
- The note output template is selected by `channel_category`, not by the individual channel — two channels in the same category (e.g. two finance channels) share the same template. Templates live in `templates/<category>.md`

**Pipeline:** one `yt-dlp` invocation against the channel (enumerates uploads, skips anything
already in `--download-archive` or older than `--dateafter`, pulls auto-captions + info-json for
whatever's left) → `vtt_to_text.py` (collapse into clean transcript prose) → Claude synthesizes
directly into the category's template (see Step 3) → `.inbox/youtube/`.

## Steps

### Step 0 — Load channel config

Read `channels/{slug}.yaml` (slug comes from the invocation, default to `investing` if the user
just says "run the youtube ingest" and only one channel is configured). This gives you:

- `youtube_channel_id` / `youtube_handle` — which channel to watch for new videos
- `channel_category` — required. Which area of interest this channel belongs to. Must be one of
  the fixed set below — it becomes a tag on every note the channel produces (see Step 4) **and**
  it determines which note template gets used (see Step 3), so consistency here matters more than
  precision. Fixed set (add to this list, here, if a genuinely new area is needed — don't invent a
  category ad hoc in a channel yaml without updating this list too):
  - `finance`
  - `health`
  - `diet`
  - `spiritual`
  - `productivity`
  - `technology`
  - `career-growth` — job search, workplace dynamics, career strategy (added 2026-11-20)
  - `ai` — AI engineering, LLMs, agents, AI tooling and industry (added 2026-12-02)
  - `general` — fallback for a channel that doesn't fit any of the above
- `dateafter` — required. `YYYYMMDD` string, passed straight to yt-dlp's `--dateafter`. A
  permanent floor — applied on every run, forever, not just a one-time backfill cutoff. Videos
  uploaded before this date are never considered, regardless of archive state.
- `state_file` — path (relative to this skill folder) to yt-dlp's own `--download-archive` file
  (plain text, one `youtube VIDEO_ID` line per processed video). yt-dlp reads and updates this
  file itself in Step 1 — nothing in this skill hand-writes it.
- `inbox_target` — where finished notes get written (always `.inbox/youtube/` today)

If `youtube_channel_id` is blank, resolve it — don't guess a handle. Use `WebSearch` to find the
channel's real handle/URL, then confirm via a one-off fetch of
`https://www.youtube.com/feeds/videos.xml?channel_id={candidate_id}` (WebFetch) that the feed's
channel title matches `channel_name` in the YAML before saving. (A guessed handle previously
resolved to a completely unrelated channel — always verify, never trust the handle alone.) This
RSS check is a one-time setup verification only — regular runs (Step 1) never touch RSS.

### Step 1 — Discover new videos and pull transcripts via yt-dlp

One yt-dlp invocation, pointed at the channel's uploads listing (use `youtube_channel_id`, not the
handle), handles discovery, date filtering, archive-based dedup, and the caption pull together:

```bash
mkdir -p "/tmp/yt-ingest-{slug}"

yt-dlp --write-auto-sub --skip-download --sub-lang en-orig --sub-format vtt --write-info-json \
  --force-write-archive \
  --download-archive "{state_file}" \
  --dateafter {dateafter} \
  -o "/tmp/yt-ingest-{slug}/%(id)s.%(ext)s" \
  "https://www.youtube.com/channel/{youtube_channel_id}/videos"
```

What this does, all in one command:

- Walks the channel's uploads (newest first).
- Skips any video whose ID is already a line in `{state_file}` — yt-dlp's own dedup.
- Skips any video uploaded before `{dateafter}`, regardless of archive state.
- For everything that passes both filters: downloads the original English auto-captions (`.vtt`) and an
  `.info.json` metadata sidecar (`id`, `title`, `upload_date`, `webpage_url`, `channel`), then
  **appends that video's ID to `{state_file}` automatically** once it finishes with that entry.
  `--force-write-archive` is required for this: yt-dlp's archive is normally only written after an
  actual video download completes, and this pipeline uses `--skip-download` (captions/metadata
  only) — without the flag, no entry is ever recorded, so every run silently re-walks the entire
  channel history from scratch (and can trip YouTube's per-session rate limit on large channels).

**Why `en-orig`, not `en`:** many channels now publish AI-dubbed audio tracks (Ukrainian, Hindi,
etc.), and on those videos YouTube's `en` auto-caption entry is a *machine translation* of a dubbed
track back into English (the request URL shows `lang=uk&tlang=en`). That translation endpoint is
throttled hard — it returns `HTTP Error 429: Too Many Requests` even after waiting a day — and when
it does succeed the transcript is garbled. `en-orig` is the native English ASR track; it's listed
on dubbed and non-dubbed videos alike. Never switch back to `--sub-lang en`.

After the command, collect every `/tmp/yt-ingest-{slug}/*.info.json` file — each one is a "new
video this run." Parse `upload_date` (`YYYYMMDD`) from each and **sort ascending (oldest first)**
before continuing, since the channel listing itself is newest-first and the inbox should end up in
upload order, not reverse.

If zero `.info.json` files were produced: report "no new videos" and stop. Do not commit when
there's nothing to do.

### Step 2 — Per video: clean up the transcript

For each candidate video from Step 1, in upload-date order:

```bash
python3 .claude/skills/youtube-channel-ingest/scripts/vtt_to_text.py \
  "/tmp/yt-ingest-{slug}/{videoId}.en-orig.vtt" > /tmp/yt-ingest-{slug}/{videoId}-transcript.md
```

`vtt_to_text.py` collapses yt-dlp's rolling-caption duplication (each auto-caption cue repeats
part of the previous one) into a single clean block of prose. Delete the raw `.vtt` file once the
transcript file is written — don't leave it under `/tmp`.

Delete `/tmp/yt-ingest-{slug}/{videoId}-transcript.md` (and the `.info.json`) once you've read them
into the note in Step 3 — don't leave them behind.

### Step 3 — Synthesize directly into the category template

Read `templates/{channel_category}.md` (e.g. `templates/finance.md`). This is the **only** source
of truth for the output shape for this category — do not invent a different structure, and do not
infer the format from whatever notes happen to already be sitting in the vault.

Fill in every `{placeholder}` yourself, reading directly from the transcript (Step 2) — there is
no external summarization tool in this pipeline; you are doing the synthesis:

- `channel_name` — from the channel config (Step 0). `video_title`, `video_url`, `published_date`
  — from that video's `.info.json` (`title`, `webpage_url`, `upload_date`), written by yt-dlp in
  Step 1.
- Use the rules defined in `references/extract_summary.md` to process the video transcript.

### Step 4 — Write to the inbox

Wrap the body from Step 3 in the standard `.inbox/` contract frontmatter (see `.inbox/README.md`)
and write to `{inbox_target}`:

```
---
source: youtube
captured_at: {video published_date}T00:00:00
type: reference
author: gaurav
origin: "yt-dlp transcript (channel-native discovery), synthesized directly — youtube-channel-ingest skill ({slug})"
video_url: {video_url}
video_id: {id from .info.json}
channel: {channel_name}
tags: [ai-note, {channel_category}]
---

{body from Step 3}
```

`tags: [ai-note]` is required on every note this skill generates — that's a standing rule for
anything Claude writes into this vault, not specific to this skill. `{channel_category}` (from
Step 0) is always appended alongside it, so every note is filterable by area of interest. Do not add/invent additional
tags of your own.

Filename: `.inbox/youtube/{YYYY-MM-DD}-{HHMMSS}-{slugified-title}.md`, timestamp = now (capture
time), not the video's publish date — consistent with the inbox naming contract.

### Step 5 — Commit

`{state_file}` was already updated in place by yt-dlp in Step 1 — there's nothing to hand-write
here.

1. Stage only what this run touched: the new `.inbox/youtube/*.md` files and `{state_file}`
   (yt-dlp's archive changes need to be committed too, or the next run will reprocess everything).
2. Commit:

   ```
   connector: youtube-channel-ingest ({slug}) — N new video(s) → .inbox/youtube/

   - <video title 1>
   - <video title 2>
   ...
   ```

3. Do **not** push automatically — leave that to the user or the next workflow that already
   pushes (inbox processing). Do not move the files to `.inbox/processed/` yourself — that's the
   inbox processor's job once it files them into `7 - Resources/`.

### Step 6 — Report

Print a short summary: channel, how many videos yt-dlp newly processed (i.e. `.info.json` count
from Step 1), how many notes succeeded/failed, and the commit hash.

---

## Errors

- **`yt-dlp` not installed / not on PATH**: stop the whole run and tell the user to run
  `brew install yt-dlp` (or `pip install -U yt-dlp`). Don't attempt to install it yourself.
- **Channel listing unreachable / channel ID resolution fails** (bad ID, private/terminated
  channel, network error): report and stop, leave `{state_file}` untouched, will retry next
  scheduled run. Don't guess a different channel ID or handle — stop and ask the user to supply
  one directly in `channels/{slug}.yaml`.
- **No auto-captions available for a specific video** (or that video is private/pulled): yt-dlp
  itself skips/warns on that one entry and continues — no `.info.json` is produced for it, so it's
  simply absent from this run's candidate list in Step 1. No special handling needed.
- **`HTTP Error 429` on subtitles**: first confirm the command uses `--sub-lang en-orig` (see
  Step 1) — a 429 on `en` is almost always the dubbed-track translation problem, not a real rate
  limit. If `en-orig` itself 429s, it's a genuine per-IP limit: wait a few hours and retry.
- **`yt-dlp` errors mentioning player/format issues**: YouTube changed something internally;
  suggest `brew upgrade yt-dlp` — it ships fixes for this quickly, but the installed version can
  lag.
- **Archive-ownership caveat**: yt-dlp marks a video as archived (adds its ID to `{state_file}`)
  as soon as _it_ successfully finishes the caption pull in Step 1 — before Claude has attempted
  synthesis (Step 3) or written the note (Step 4) at all. If synthesis or the note write then
  fails for some reason, that video will **not** be automatically retried next run, because
  yt-dlp already considers it done. This is a deliberate tradeoff of handing dedup fully to
  yt-dlp; if a video's note is missing, check the run log for that video's ID and, if needed,
  manually remove its line from `{state_file}` to force a retry.
- **`channel_category` missing or not one of the fixed set** (Step 0): stop and ask the user to
  set a valid value, or confirm adding a genuinely new category to the fixed list in Step 0. Don't
  guess a category or default to `general` silently.
- **No template exists yet for this channel's category** (`templates/{channel_category}.md`
  missing, Step 0/3): stop and tell the user — don't fall back to a different category's template
  or invent a structure. A new category needs its template written before any channel in that
  category can be ingested; see "Adding a new channel".

## Adding a new channel

1. Add `channels/<slug>.yaml` with the fields shown in `channels/investing.yaml` (channel ID,
   `channel_category` from the fixed set in Step 0, a `dateafter` floor, an empty archive file
   path for `state_file`, inbox target).
2. If `templates/{channel_category}.md` doesn't already exist for that category, create it first —
   use `templates/finance.md` as a starting shape, adjusting the sections to fit what that
   category's videos actually contain (e.g. a health template wouldn't need a Tickers/ETFs table).
3. Schedule a run (see `9 - Operations/workflows/youtube channel ingest.md` for the cron
   registration pattern) or invoke on demand: "run youtube-channel-ingest for `<slug>`".

## Ad-hoc mode (single video by URL)

Use this when the user pastes a specific YouTube video URL ("ingest this video", "add this one to
my inbox") instead of asking for a channel run. If they only want to know what the video says,
use "Summarize-only mode" instead — this mode writes to the vault. It reuses Steps 2–6 unchanged; only discovery
(Steps 0–1) differs.

1. **Resolve the video's channel** — never guess it from the title:

   ```bash
   yt-dlp --skip-download --print "%(channel)s|%(channel_id)s|%(uploader_id)s|%(upload_date)s|%(title)s" "{video_url}"
   ```

2. **Pick the config:**
   - If `channel_id` matches `youtube_channel_id` in an existing `channels/*.yaml`, use that slug's
     `channel_name`, `channel_category`, and `state_file`.
   - If it doesn't match, ask the user whether to (a) also add the channel going forward (follow
     "Adding a new channel", then continue with the new slug), or (b) ingest just this one video
     under slug `adhoc` (`state_file: state/adhoc.archive`, `channel_name` from the video's
     metadata, and ask the user which category from the Step 0 fixed set to use).
   - **Category override:** a per-video category different from the channel's is allowed only when
     the user asks for it (e.g. a finance-focused episode on a `general` channel). The override
     changes the template and the category tag for that one note; it never edits the channel yaml.

3. **Pull captions for just that video** — the same command as Step 1, pointed at the video URL
   instead of the channel listing, and **without `--dateafter`** (ad-hoc runs deliberately bypass
   the channel's date floor). Keep `--download-archive` pointed at the slug's `state_file`, so a
   later scheduled channel run never reprocesses the same video:

   ```bash
   mkdir -p "/tmp/yt-ingest-{slug}"

   yt-dlp --write-auto-sub --skip-download --sub-lang en-orig --sub-format vtt --write-info-json \
     --force-write-archive \
     --download-archive "{state_file}" \
     -o "/tmp/yt-ingest-{slug}/%(id)s.%(ext)s" \
     "{video_url}"
   ```

   If yt-dlp reports the video is already in the archive, no `.info.json` is produced: tell the
   user it was already ingested and ask before forcing a retry (removing its line from
   `{state_file}`).

4. **Continue with Steps 2–6** as normal. In Step 4 the `origin` reads
   `"yt-dlp transcript (ad-hoc URL), synthesized directly — youtube-channel-ingest skill ({slug})"`.
   In Step 5 the commit subject is
   `connector: youtube-channel-ingest (ad-hoc, {slug}) — 1 video → .inbox/youtube/`.

## Summarize-only mode (single video, no vault writes)

Use this when the user wants to know what a video says — not to keep it. The output is the same
quality synthesis as an ingest, delivered in chat; nothing in the vault or this skill folder
changes. The point of this mode is that it leaves **zero footprint**: no `.inbox/` note, no
`state/*.archive` entry (so a later channel run or ad-hoc ingest still treats the video as new),
and no git commit.

1. **Fetch metadata + captions into a throwaway dir**, with no `--download-archive` and no
   `--force-write-archive` (those are what would mark the video as ingested), and no
   `--dateafter` (the user picked this video deliberately):

   ```bash
   mkdir -p "/tmp/yt-summary"

   yt-dlp --write-auto-sub --skip-download --sub-lang en-orig --sub-format vtt --write-info-json \
     -o "/tmp/yt-summary/%(id)s.%(ext)s" \
     "{video_url}"
   ```

   Same `en-orig` reasoning as Step 1. If no `.en-orig.vtt` appears (some non-English or
   caption-less videos), check the `.info.json`'s `subtitles` / `automatic_captions` keys: if the
   uploader published manual English subs, retry once with `--write-sub --sub-lang en` instead of
   auto-subs. If there is no English transcript at all, tell the user — don't summarize from the
   title and description alone and present it as a video summary.

2. **Clean the transcript** with `scripts/vtt_to_text.py`, exactly as in Step 2.

3. **Pick the template:**
   - If the video's `channel_id` (from the `.info.json`) matches `youtube_channel_id` in an existing
     `channels/*.yaml`, use that channel's `channel_category` template.
   - Otherwise choose the best fit yourself from the templates that exist under `templates/`
     (e.g. `finance.md` for an investing/money video, `general.md` for everything else) — no need
     to ask the user, since nothing gets tagged or filed. Never invent a new template structure.
   - If the user asked for a different shape ("just give me 5 bullets", "short version"), follow
     their request instead of the template; still apply the grounding rules from
     `references/extract_summary.md` (no invented numbers, claims, or tickers).

4. **Synthesize** per Step 3 (`references/extract_summary.md`), and **print the note body in
   chat** — no `.inbox` frontmatter, since this isn't going into the inbox. Lead with the title,
   channel, and URL so the summary stands on its own.

5. **Clean up** — delete `/tmp/yt-summary/{videoId}.*` (vtt, info.json, transcript). Do not
   write to `.inbox/`, `state/`, or anywhere else in the vault, and do not commit.

6. **Offer the upgrade in one line** at the end: e.g. "Want me to ingest this into the vault?"
   If they say yes, run "Ad-hoc mode" from the top — it needs its own yt-dlp call so the archive
   entry gets written; you can reuse the synthesis you already produced for the note body rather
   than re-reading the transcript.
