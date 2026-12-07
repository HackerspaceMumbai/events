## What kind of change is this?

- [ ] Organizer: new or updated event metadata, agenda, or structure
- [ ] Speaker: my `speakers/<github-handle>/` folder only
- [ ] Community: photos, notes, stories, highlights, social links, recap, links, contributors, or docs

## Summary

<!-- What knowledge does this PR add or fix? -->

## Event

<!-- Path under events/YYYY/, if this change is event-specific -->

## Speaker checklist

- [ ] Used sparse checkout (or GitHub Web UI)
- [ ] Modified only the target event directory (`speakers/<my-handle>/**`)
- [ ] Added no raw images, videos, or archives; any local `.pdf`/`.pptx` files live under `speakers/<my-handle>/assets/` and are 25 MB or smaller (all other files 500 KB or smaller)
- [ ] Folder name matches my GitHub username
- [ ] I did not edit `event.yml`, `README.md`, `agenda.md`, `recap.md`, `contributors.md`, `.github/`, root files, or another speaker's folder
- [ ] My first session uses the top-level `sessionTitle:` and resource fields; each additional session has its own entry under `additionalSessions:`
- [ ] Each session's available `slides:`, `repository:`, and/or `recording:` URLs are in its YAML frontmatter (not only the Markdown body)
- [ ] Each `sessionTitle:` matches the title in the event's `agenda.md` exactly, and no session is listed twice
- [ ] For a co-presented session (or N/A if solo): I listed the other presenters' GitHub usernames (not mine) in that session's `coSpeakers:`, and I have asked them (cc `@handle`) to add the same title and list me in their own `speaker.md` PR
- [ ] Slides, demos, and recordings use durable `https://` links (or local `.pdf`/`.pptx` files <= 25 MB under `speakers/<my-handle>/assets/` only; no images, videos, or archives committed to git)
- [ ] I understand Hackmum currently reads only the top-level session; `additionalSessions` and `coSpeakers` require the website importer update that is in progress
- [ ] I have requested at least one reviewer

## Organizer checklist

- [ ] `event.yml` uses a documented `eventType`
- [ ] Folder name matches `YYYY-MM-DD-slug` or series `YYYY-MM-slug`
- [ ] `agenda.md`, `recap.md`, and `contributors.md` are present
- [ ] `community/` tree is present for new events
- [ ] PR is labeled `organizer` if it also touches speaker folders (or the author is an org member / collaborator — those bypass the speaker path check automatically)

## Community checklist

- [ ] Paths are under my own handle only:
  - `community/photos/<my-handle>/README.md` (links to external public albums; no image binaries)
  - `community/notes/<my-handle>.md`
  - `community/stories/<my-handle>.md`
  - `community/highlights/<my-handle>.md`
  - `community/social/<my-handle>.md`
- [ ] Added no raw images, videos, archives, or files larger than 500 KB (link public galleries/posts instead)
- [ ] Social: public links only (LinkedIn, X/Twitter, blogs, videos, galleries); no private or gated URLs
- [ ] No attendee lists, emails, or other private data
- [ ] New links are public and durable
- [ ] I added myself under **Community Contributors** in `contributors.md` (or a maintainer will)
- [ ] I have requested at least one reviewer
