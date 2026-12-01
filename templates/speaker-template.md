---
name: Anas Khan
# Choose which session uses the existing top-level fields; it need not be first chronologically.
sessionTitle: One Interface, Infinite Agents
github: anxkhn
# card: card.jpg
linkedin: https://www.linkedin.com/in/example
# Replace example URLs with your own, or omit fields without a resource.
slides: https://speakerdeck.com/example
repository: https://github.com/example/session
recording: https://youtube.com/watch?v=example
# If you co-presented this session, list the other presenters' GitHub usernames (not yourself):
# coSpeakers: [other-github-handle]
# If you presented more sessions, uncomment and repeat an entry for each one:
# additionalSessions:
#   - sessionTitle: "Another session title"
#     coSpeakers: [other-github-handle]
#     slides: https://speakerdeck.com/example-second-session
#     repository: https://github.com/example/second-session
#     recording: https://youtube.com/watch?v=example-second-session
---

# Anas Khan

> Copy this file to `events/YYYY/<event>/speakers/<your-github-handle>/speaker.md`.
> The folder name must match your GitHub username.
> Your Pull Request may only change `speakers/<your-github-handle>/**`.
> Keep your sessions for this event in this one file; you can add resources later.

## One Interface, Infinite Agents

### Abstract

What the session covers, in a few sentences.

### Key Takeaways

- Takeaway one
- Takeaway two
- Takeaway three

Add a separate heading, abstract, and takeaways for each additional session.

## Co-presented sessions

If you presented a session with someone else, each presenter keeps their own `speaker.md` and opens their own PR. In your file, use the **exact** `sessionTitle` from the agenda and list the other presenters in that session's `coSpeakers` (GitHub usernames, without `@`, never yourself). Your co-speakers do the same in their files, listing you. CI warns (but does not fail) when a co-speaker's file is missing, does not list you back, or uses a slightly different title, so you can submit at different times.

## Speaker card

Optional but strongly encouraged: add the **final published** promotional card as `card.jpg` (or `card.webp`) in this folder and set `card:` in frontmatter to that filename.

- Supported formats: `.jpg`, `.webp`
- You own only `speakers/<your-github-handle>/` — do not place cards in shared marketing folders
- Target ≤ 500 KB (maximum 1 MB); compress before commit (Squoosh, TinyPNG, `cwebp`)
- Do not commit drafts or versioned exports (`card-v2.png`, etc.)

## Resources

Put each session's durable `https://` URLs in its own YAML frontmatter fields `slides`, `repository`, and/or `recording`. The top-level fields belong to the first session; use a separate `additionalSessions` entry for each other session. Omit any resource fields you do not have.

Hackmum currently reads only the top-level session and its resources. Support for `additionalSessions` and `coSpeakers` is being added to its importer; until it ships, those sessions are preserved in the archive but may not appear on the website. Markdown body links are not published automatically.

Prefer public hosts over binaries:

- Slides: Speaker Deck, Google Slides, or similar in `slides:`
- Code: session repository URL in `repository:`
- Recording: YouTube or other public URL in `recording:`

If a session file must live in git, put it under `assets/` (for example `assets/slides.pdf`), keep it at or below 25 MB, **and** still set that session's `slides:` to a durable URL (Speaker Deck, or the file's `https://raw.githubusercontent.com/HackerspaceMumbai/events/main/...` URL after merge). Do not leave session binaries loose beside `speaker.md` except for the optional speaker `card`.
