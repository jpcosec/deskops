---
# run-xxx
id: ⸢rev•id⸥
# Task identifier this run executed against
task_id: ⸢rev•task_id⸥
# Role identifier dispatched for this run
role_id: ⸢rev•role_id⸥
# Runtime binary identifier, matching RuntimeProfileDoc.kind
kind: ⸢rev•kind⸥
# Run evidence directory, relative to the project root
run_dir: ⸢rev•run_dir⸥
# Herdr pane identifier, empty if not recorded
herdr_pane_id: ⸢rev•herdr_pane_id⸥
# Session/transcript file path, relative to the project root
session_path: ⸢rev•session_path⸥
# SHA-256 digest of the session file
session_sha256: ⸢rev•session_sha256⸥
# ISO 8601 start timestamp
started_at: ⸢rev•started_at⸥
# ISO 8601 timestamp when the dispatch intent was recorded
intent_at: ⸢rev•intent_at⸥
# ISO 8601 timestamp when the agent was observed in Scion, empty until then
dispatch_confirmed_at: ⸢rev•dispatch_confirmed_at⸥
# External reference, e.g. scion://agent/<slug>
external_ref: ⸢rev•external_ref⸥
# ISO 8601 end timestamp, empty while in progress
ended_at: ⸢rev•ended_at⸥
# in_progress | success | failure | aborted
outcome: ⸢rev•outcome⸥
# max_turns | max_duration when the run stopped with limits_exceeded, empty otherwise
limits_exceeded_reason: ⸢rev•limits_exceeded_reason⸥
# Closeout commit hash, empty until closeout completes
commit_sha: ⸢rev•commit_sha⸥
# e.g. system:deskops
tags: ⸢rev•tags⸥
---

# ⸢rev•title⸥

## Summary

_Summarize what this run attempted and its result._

⸢rev•summary⸥