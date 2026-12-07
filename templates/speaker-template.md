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

## Resources

Put each session's durable `https://` URLs in its own YAML frontmatter fields `slides`, `repository`, and/or `recording`. The top-level fields belong to the first session; use a separate `additionalSessions` entry for each other session. Omit any resource fields you do not have.

Hackmum currently reads only the top-level session and its resources. Support for `additionalSessions` and `coSpeakers` is being added to its importer; until it ships, those sessions are preserved in the archive but may not appear on the website. Markdown body links are not published automatically.

Use durable public `https://` hosts—do **not** commit images, videos, archives, or non-asset files larger than 500 KB (`Archive Guardian` blocks them). If a public host is unavailable, local `.pdf`/`.pptx` decks (`<= 25 MB`) may be placed only under `speakers/<your-github-handle>/assets/`:

- Slides: Speaker Deck, Google Slides, or similar in `slides:`
- Code: session repository URL in `repository:`
- Recording: YouTube or other public URL in `recording:`
- Speaker card (optional): link an external `https://` image URL if applicable; do not commit `.jpg`/`.png`/`.webp` files to Git.
