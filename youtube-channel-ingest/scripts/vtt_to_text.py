#!/usr/bin/env python3
"""Collapse a yt-dlp auto-caption .vtt file into clean transcript prose.

YouTube's auto-generated captions are "rolling": each cue typically repeats the tail of the
previous cue's text plus a few new words (to produce the word-by-word karaoke effect on-screen),
rather than each cue being a fresh, disjoint chunk of the transcript. Naively concatenating every
cue's text produces a transcript with heavy duplication. This keeps only the text each cue adds
beyond what the previous cue already contained.

Usage: vtt_to_text.py <path-to-vtt-file>
Prints the cleaned transcript to stdout.
"""
import re
import sys

TAG_RE = re.compile(r"<[^>]+>")
TIMING_RE = re.compile(r"^\d{2}:\d{2}:\d{2}\.\d{3}\s*-->\s*\d{2}:\d{2}:\d{2}\.\d{3}")
HEADER_PREFIXES = ("WEBVTT", "Kind:", "Language:", "STYLE", "NOTE", "Region:")


def parse_cues(path):
    cues = []
    current = []
    with open(path, encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.rstrip("\n")
            stripped = line.strip()
            if not stripped:
                if current:
                    cues.append(current)
                    current = []
                continue
            if stripped.startswith(HEADER_PREFIXES) or stripped.isdigit():
                continue
            if TIMING_RE.match(stripped):
                if current:
                    cues.append(current)
                    current = []
                continue
            current.append(line)
    if current:
        cues.append(current)
    return cues


def clean_line(line):
    text = TAG_RE.sub("", line)
    return re.sub(r"\s+", " ", text).strip()


def collapse(cues):
    """Emit only the text each cue adds beyond what's already been captured.

    YouTube auto-caption cues grow a line word-by-word, then a later cue often re-shows just the
    trailing portion of that same line as it scrolls off — so a cue can be redundant either by
    being a prefix *or* a suffix of what's already been emitted, not just an exact repeat.
    """
    previous = ""
    pieces = []
    for cue_lines in cues:
        text = clean_line(" ".join(cue_lines))
        if not text or text == previous:
            continue
        if previous and previous.startswith(text):
            continue  # truncated repeat of the previous cue — nothing new
        if previous and text.startswith(previous):
            new_part = text[len(previous):].strip()
            if new_part:
                pieces.append(new_part)
            previous = text
            continue
        if previous and previous.endswith(text):
            continue  # just the scrolled-off tail of what's already been emitted
        pieces.append(text)
        previous = text
    return " ".join(pieces)


def main():
    if len(sys.argv) != 2:
        print("usage: vtt_to_text.py <path-to-vtt-file>", file=sys.stderr)
        sys.exit(1)
    transcript = collapse(parse_cues(sys.argv[1]))
    print(transcript)


if __name__ == "__main__":
    main()
