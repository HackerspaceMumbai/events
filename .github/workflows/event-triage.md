---
name: "Events Archive: Validate & Fix Event Schema"
on:
  workflow_dispatch:
    inputs:
      event_path:
        description: "Event folder to validate, e.g. events/2026/2026-12-12-demo-meetup-mumbai"
        required: true
        type: string

permissions:
  contents: read
  copilot-requests: write

concurrency:
  job-discriminator: ${{ github.run_id }}

engine: copilot

# docker-sbx runs the agent inside a Docker Sandboxes microVM. gh-aw v0.88.7 marks it
# deprecated in favour of `docker`, but `docker` is plain rootless Docker, not Docker Sandboxes.
sandbox:
  agent:
    id: awf
    runtime: docker-sbx

network:
  allowed:
    - defaults
    - github

runtimes:
  python:
    version: "3.12"

# Runs on the runner before the sandboxed agent starts so the validator works offline.
# The sandbox image only ships python3; `python` resolves to the mounted runner tool cache.
steps:
  - name: Install PyYAML for the event validator
    run: pip install --quiet pyyaml

safe-outputs:
  create-pull-request:
    title-prefix: "[event-fix] "
    draft: true
    allowed-files:
      - "events/**"
---

# Validate Event Metadata

Target event folder: `${{ github.event.inputs.event_path }}`

Only inspect and edit `event.yml` inside that folder. Do not touch any other file.

1. Run the same validator CI uses:
   `python .github/scripts/validate_event_metadata.py`
   Note any errors reported for `${{ github.event.inputs.event_path }}/event.yml`.
2. If there are no errors for that file, stop and report that the event is valid. Do not create a pull request.
3. If `eventType` is invalid, read `docs/event-taxonomy.md` (see "Valid event types" and "Choosing a type") and pick the value whose meaning best fits the event's `title`, `series`, and the folder README. Change only the `eventType` value.
4. Fix any other reported errors only when the correct value is unambiguous from files in the event folder. Otherwise leave them and list them in the pull request body.
5. Re-run `python .github/scripts/validate_event_metadata.py` and confirm `${{ github.event.inputs.event_path }}/event.yml` now passes.
6. Create a draft pull request with the corrected `event.yml`. In the body, include the original validator error, the value you chose, and the line in `docs/event-taxonomy.md` that justifies it.