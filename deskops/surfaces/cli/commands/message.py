"""``deskops message`` handler: send, list, read and acknowledge cross-desk inbox messages."""

from __future__ import annotations

import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from sldb.api import (
    SLDBStoreError,
    SLDBValidationError,
    Transaction,
    extract_payload,
    get_store_context,
    registered_model,
    render_model_with_roundtrip,
    transaction,
    validate_document,
)
from sldb.api import render_payload as render_model_markdown
from sldb.api import store_project_root as project_root

from deskops.core.config import DeskConfig
from deskops.core.errors import UsageError
from deskops.core.models import InboxNoteDoc
from deskops.operations import (
    UNKNOWN_PROJECT_IDENTITY,
    EcosystemIdentity,
    doc_access,
    find_context_root,
    find_local_store,
    find_registered_desk,
    load_ecosystem_registry,
    resolve_registered_repo_by_root,
)
from deskops.surfaces.cli.commands.message_git import commitear_nota, verificar_checkout
from deskops.surfaces.cli.render import render, render_error


class MessageCLI:
    """Send, list, read, or acknowledge cross-desk messages.

    The surface is `deskops message {send|list|read|ack}`; argparse requires
    the subcommand, so `deskops message` alone is a usage error (rc 2).
    """

    def run(self, args: Any) -> int:
        try:
            return self._run_message_command(args)
        except (SLDBStoreError, SLDBValidationError, ValueError) as exc:
            return render_error(
                str(exc),
                getattr(args, "format", "text"),
                type_name=type(exc).__name__,
                text=f"Error: {exc}",
            )

    def _run_message_command(self, args: Any) -> int:
        subcmd = args.message_command
        if subcmd == "send":
            args.message = args.body
            return self._deliver_note(args)
        if subcmd == "wake":
            return self._wake(args)
        if subcmd == "list":
            return self._list_notes(args)
        if subcmd == "read":
            args.show = args.selector
            return self._show_note(args)
        if subcmd == "ack":
            args.ack = args.selector
            return self._ack_note(args)
        return render_error(
            f"Unknown message command: {subcmd}",
            getattr(args, "format", "text"),
            type_name="DomainError",
        )

    def _resolve_unowned(self, args: Any) -> None:
        """`--to unowned` becomes the repo of config `unowned_target`."""
        if getattr(args, "repo", None) != "unowned":
            return
        sender_desk = Path(args.root).resolve() / "desk" if getattr(args, "root", None) else None
        if sender_desk is None:
            store = find_local_store()
            sender_desk = (project_root(store) / "desk") if store is not None else Path.cwd() / "desk"
        target = DeskConfig.load(sender_desk).unowned_target if sender_desk.exists() else None
        if not target:
            raise ValueError("unowned_target no configurado en desk/config.json ni en config.local.json")
        args.repo = target

    def _deliver_note(self, args: Any) -> int:
        self._resolve_unowned(args)
        target_project, desk_root = self._resolve_target(args)
        # Un destino git solo recibe la nota si está limpio y al día con su
        # origin, y la nota queda commiteada allí; si no, no se escribe nada.
        git_checkout = verificar_checkout(desk_root.parent)
        inbox_dir = desk_root / "inbox"
        inbox_dir.mkdir(parents=True, exist_ok=True)

        created_at = datetime.now()
        title = args.title.strip() if args.title else self._derive_title(args.message)
        slug = self._slug(title)
        path = inbox_dir / f"{created_at.strftime('%Y%m%d-%H%M%S')}-{args.kind}-{slug}.md"
        sender_project = self._sender_project(args)
        payload = {
            "kind": args.kind,
            "sender_project": sender_project,
            "target_project": target_project,
            "created_at": created_at.isoformat(timespec="seconds"),
            "status": "open",
            "title": title,
            "body": args.message.strip(),
        }
        conversation_ref = (getattr(args, "conversation_ref", None) or "").strip()
        if conversation_ref:
            payload["conversation_ref"] = conversation_ref
        # Validate before writing: a note that cannot be read back should never
        # reach the target's inbox.
        report = render_model_with_roundtrip(InboxNoteDoc, payload)
        rendered = report["markdown"] + "\n"
        if not report["ok"]:
            raise SLDBValidationError("Message failed validation", report["differences"] or report)

        # The note and its tracking are written in the target store's transaction.
        # Tracking is a courtesy to the target's doctor: a foreign desk may keep its
        # models in a package this process cannot import, which must not turn a
        # delivered note into a reported failure, so a tracking error is caught inside
        # the block and the delivered note stays.
        context = self._note_store_context(args, desk_root)
        tracked_name = None
        if context is None:
            doc_access.write_doc(desk_root.parent, path, InboxNoteDoc, payload)
            self._warn_no_store(desk_root, path)
        else:
            store_path, _root = context
            with transaction(store_path, args.pythonpath) as tx:
                try:
                    tx.create("InboxNoteDoc", path.stem, payload, path)
                    tracked_name = path.stem
                except Exception as exc:
                    # The note still reaches the inbox untracked, as before: a
                    # foreign store whose model this process cannot use must not
                    # turn a delivered note into a reported failure.
                    print(
                        f"Warning: delivered to {path} but could not track it in that store: {exc}",
                        file=sys.stderr,
                    )
                    tx.write_file(path, rendered.encode("utf-8"))
                    try:
                        tracked_name = self._track_note(tx, args, path, store_path)
                    except Exception:
                        tracked_name = None
        result = {
            "sender_project": sender_project,
            "target_project": target_project,
            "path": str(path),
            "tracked_name": tracked_name,
            "verified": tracked_name is not None,
        }
        self._wake_after_delivery(desk_root, path.stem)
        if git_checkout is not None:
            store_yaml = context[0] / "store.yaml" if context is not None else None
            paths = [path] + ([store_yaml] if store_yaml is not None and store_yaml.is_file() else [])
            result["commit"] = commitear_nota(git_checkout, paths, path.stem, target_project)
        return self._print_delivery_result(result, args.format)

    @staticmethod
    def _wake_after_delivery(desk_root: Path, note_name: str) -> None:
        """Wake the target's identity; a failure or a block never fails the send."""
        from deskops.operations import WAKE_JOB_KIND, queue, wake_identity

        root = desk_root.parent
        try:
            outcome = wake_identity(root, note_name)
        except Exception as exc:
            outcome = f"fallo: {exc}"
        if outcome is None or outcome == "despertado":
            return
        print(f"Warning: identity of {root} not woken ({outcome}).", file=sys.stderr)
        if not outcome.startswith("bloqueado"):
            return
        try:
            if WAKE_JOB_KIND in DeskConfig.load(desk_root).queue_jobs:
                queue.enqueue(root, WAKE_JOB_KIND, note_name, None)
        except Exception as exc:
            print(f"Warning: could not enqueue {WAKE_JOB_KIND}: {exc}", file=sys.stderr)

    def _wake(self, args: Any) -> int:
        from deskops.operations import wake_identity

        desk_root = self._desk_root(args)
        note_name = args.note
        if note_name is None:
            notes = self._iter_notes(desk_root)
            note_name = notes[0].stem if notes else ""
        outcome = wake_identity(desk_root.parent, note_name)
        fmt = getattr(args, "format", "text")
        rc = 3 if outcome and outcome.startswith("bloqueado") else 1 if outcome and outcome.startswith("fallo") else 0
        result = {"note": note_name, "outcome": outcome or "sin identity"}
        render(result, fmt, lambda d: f"{d['note'] or '(sin nota)'}: {d['outcome']}")
        return rc

    def _list_notes(self, args: Any) -> int:
        notes = self._iter_notes(self._desk_root(args))[: args.limit]
        payload = [self._note_summary(path) for path in notes]
        return self._print(payload, args.format, key="notes")

    def _show_note(self, args: Any) -> int:
        note = self._resolve_note(self._desk_root(args), args.show)
        if note is None:
            return render_error(
                f"Unknown message: {args.show}",
                getattr(args, "format", "text"),
                type_name="DomainError",
            )
        payload = self._note_detail(note)
        return self._print(payload, args.format)

    def _ack_note(self, args: Any) -> int:
        target_project, desk_root = self._resolve_target(args)
        note = self._resolve_note(desk_root, args.ack)
        if note is None:
            return render_error(
                f"Unknown message: {args.ack}",
                getattr(args, "format", "text"),
                type_name="DomainError",
            )

        # The index entry as it is before the note is read: its source hash guards the update.
        context = self._note_store_context(args, desk_root)
        entry = doc_access.index_entry(context[1], note) if context is not None else None
        payload = extract_payload(InboxNoteDoc, note.read_text(encoding="utf-8"))
        if payload.get("status") == "closed":
            raise ValueError(f"Message '{note.stem}' is already acknowledged.")

        acknowledged_at = datetime.now().isoformat(timespec="seconds")
        payload["status"] = "closed"
        payload["target_project"] = payload.get("target_project") or target_project
        payload["acknowledged_by"] = target_project
        payload["acknowledged_at"] = acknowledged_at
        ack_reason = (getattr(args, "reason", None) or "").strip()
        payload["ack_reason"] = ack_reason
        rendered = render_model_markdown(InboxNoteDoc, payload) + "\n"
        tracked_name = None
        if context is None:
            doc_access.write_doc(desk_root.parent, note, InboxNoteDoc, payload)
            self._warn_no_store(desk_root, note)
        else:
            # The ack is an update of the tracked note, guarded, in the store's transaction;
            # a note the store does not track yet is written and tracked in the same block,
            # so a tracking failure leaves the note as it was.
            store_path, root = context
            with transaction(store_path, args.pythonpath) as tx:
                if entry is not None:
                    doc_access.update_tracked_doc(tx, root, note, entry, payload)
                    tracked_name = entry.name
                else:
                    tx.write_file(note, rendered.encode("utf-8"))
                    tracked_name = self._track_note(tx, args, note, store_path)
        result = {
            "id": note.stem,
            "path": str(note),
            "status": "closed",
            "target_project": payload["target_project"],
            "acknowledged_by": target_project,
            "acknowledged_at": acknowledged_at,
            "ack_reason": ack_reason,
            "tracked_name": tracked_name,
            "verified": True,
        }
        return self._print_ack_result(result, args.format)

    def _desk_root(self, args: Any) -> Path:
        if getattr(args, "desk_root", None):
            return Path(args.desk_root).resolve()

        if getattr(args, "repo", None):
            return self._resolve_repo_desk(args.repo, args.store, args.pythonpath)

        if getattr(args, "root", None):
            return (Path(args.root).resolve() / "desk").resolve()

        if args.store:
            return (project_root(Path(args.store).resolve()) / "desk").resolve()

        local_store = find_local_store()
        if local_store is not None:
            return (project_root(local_store) / "desk").resolve()

        return (Path.cwd() / "desk").resolve()

    def _resolve_target(self, args: Any) -> tuple[str, Path]:
        desk_root = self._desk_root(args)
        repo_root = desk_root.parent.resolve()
        config = DeskConfig.load(desk_root) if desk_root.exists() else DeskConfig()

        target_project = None
        ecosystem = self._target_ecosystem(args, repo_root)
        if ecosystem is not None:
            target_project = ecosystem.what_repository_am_i_in(
                repo_root,
                require_registry_match=True,
                allow_unregistered=True,
                default_to_directory_name=True,
            )
        if target_project is None:
            config_identity = (config.project_identity or UNKNOWN_PROJECT_IDENTITY).strip() or UNKNOWN_PROJECT_IDENTITY
            target_project = config_identity if config_identity != UNKNOWN_PROJECT_IDENTITY else repo_root.name

        if config.project_identity.strip() in {"", UNKNOWN_PROJECT_IDENTITY}:
            print(
                f"Warning: target desk '{desk_root}' has no project_identity; "
                f"resolved it as '{target_project}' from its directory or registry.",
                file=sys.stderr,
            )
        return target_project, desk_root

    def _target_ecosystem(self, args: Any, repo_root: Path) -> EcosystemIdentity | None:
        """The ecosystem anchored at the target repo, never the sender's."""
        target_store = find_local_store(repo_root)
        if target_store is None and args.store:
            candidate = Path(args.store).resolve()
            if project_root(candidate).resolve() == repo_root:
                target_store = candidate
        if target_store is None:
            return None
        try:
            return EcosystemIdentity(str(target_store))
        except SLDBStoreError:
            return None

    def _sender_ecosystem(self) -> EcosystemIdentity | None:
        """The sender's own ecosystem; the target registry must never decide it."""
        try:
            return EcosystemIdentity(None)
        except SLDBStoreError:
            return None

    def _resolve_repo_desk(self, repo_name: str, store_arg: str | None, pythonpath: str | None) -> Path:
        _ = pythonpath
        return find_registered_desk(repo_name, store_arg)

    def _note_store_context(self, args: Any, desk_root: Path) -> tuple[Path, Path] | None:
        """The store that owns the target desk, or None when its repo has no store.

        ``--store`` may still describe the sender's store (for example with
        ``--to``/``--repo``), so it is honored only when it belongs to the
        target repo. The sender's store is never a fallback for the target.
        """
        repo_root = desk_root.parent.resolve()
        if args.store:
            store_path, root = get_store_context(args.store)
            if root.resolve() == repo_root:
                return store_path, root
        store_path = repo_root / ".sldb"
        if not store_path.is_dir():
            return None
        return store_path, repo_root

    def _iter_notes(self, desk_root: Path) -> list[Path]:
        inbox_dir = desk_root / "inbox"
        if not inbox_dir.exists():
            return []
        return sorted(inbox_dir.glob("*.md"), reverse=True)

    def _resolve_note(self, desk_root: Path, raw: str) -> Path | None:
        notes = self._iter_notes(desk_root)
        exact = next((path for path in notes if raw in {path.name, path.stem}), None)
        if exact is not None:
            return exact
        lowered = raw.lower()
        matches = [path for path in notes if lowered in path.stem.lower()]
        if len(matches) > 1:
            listing = ", ".join(path.stem for path in sorted(matches))
            raise UsageError(
                f"Ambiguous message selector '{raw}' matches {len(matches)} notes: {listing}. "
                "Pass the full filename or stem."
            )
        return matches[0] if matches else None

    def _note_payload(self, path: Path) -> tuple[dict[str, Any], str]:
        """The note read through its model (sldb extraction), never parsed by hand."""
        text = path.read_text(encoding="utf-8")
        try:
            return extract_payload(InboxNoteDoc, text), text
        except Exception:
            # A note the model cannot read (written before the template, say)
            # still lists and reads, with the raw text as its body.
            return {}, text

    @staticmethod
    def _heading_title(text: str) -> str:
        """The first ``# `` heading of a note the model cannot read (its title line)."""
        for line in text.splitlines():
            if line.startswith("# "):
                return line[2:].strip()
        return ""

    def _note_summary(self, path: Path) -> dict[str, str | None]:
        payload, text = self._note_payload(path)
        return {
            "id": path.stem,
            "path": str(path),
            "kind": payload.get("kind") or "",
            "sender_project": payload.get("sender_project") or "",
            "target_project": payload.get("target_project") or "",
            "status": payload.get("status") or "",
            "created_at": payload.get("created_at") or "",
            "acknowledged_by": payload.get("acknowledged_by"),
            "acknowledged_at": payload.get("acknowledged_at"),
            "title": payload.get("title") or self._heading_title(text) or path.stem,
        }

    def _note_detail(self, path: Path) -> dict[str, Any]:
        payload, text = self._note_payload(path)
        detail: dict[str, Any] = {
            "id": path.stem,
            "path": str(path),
            "title": payload.get("title") or self._heading_title(text) or path.stem,
            "body": payload.get("body") or (text.strip() if not payload else ""),
        }
        for key, value in payload.items():
            if key not in {"title", "body"} and value is not None:
                detail[key] = value
        # A note written before ack_reason existed reads as having no reason.
        detail["ack_reason"] = payload.get("ack_reason") or ""
        return detail

    def _print(self, payload: Any, fmt: str, key: str | None = None) -> int:
        data = {key: payload} if key else payload
        if key == "notes":
            return render(data, fmt, lambda _data: self._format_note_list(payload))
        return render(data, fmt, lambda _data: self._format_note_detail(payload))

    @staticmethod
    def _format_note_list(payload: list[dict[str, Any]]) -> str:
        if not payload:
            return "No messages."
        return "\n".join(
            f"{item['id']} | {item['kind']} | {item['sender_project']} -> {item['target_project']} | "
            f"{item['status']} | {item['title']}"
            for item in payload
        )

    @staticmethod
    def _format_note_detail(payload: dict[str, Any]) -> str:
        lines = [f"# {payload['title']}", ""]
        for meta in (
            "kind",
            "sender_project",
            "target_project",
            "created_at",
            "status",
            "acknowledged_by",
            "acknowledged_at",
            "path",
        ):
            if meta in payload and payload[meta] not in {None, ""}:
                lines.append(f"{meta}: {payload[meta]}")
            if meta == "acknowledged_at" and payload.get("ack_reason"):
                lines.append(f"Ack reason: {payload['ack_reason']}")
        lines.append("")
        lines.append(payload.get("body", ""))
        return "\n".join(lines)

    def _print_delivery_result(self, payload: dict[str, Any], fmt: str) -> int:
        def text(data: dict[str, Any]) -> str:
            lines = [f"Delivered message from {data['sender_project']} to {data['target_project']} at {data['path']}"]
            if data.get("tracked_name"):
                lines.append(f"Tracked '{data['tracked_name']}'")
            else:
                lines.append("Not tracked in the target store (see the warning above).")
            if data.get("commit"):
                lines.append(f"Committed '{data['commit']}' in the target checkout.")
            return "\n".join(lines)

        return render(payload, fmt, text)

    def _print_ack_result(self, payload: dict[str, Any], fmt: str) -> int:
        def text(data: dict[str, Any]) -> str:
            lines = [
                f"Acknowledged {data['id']} as {data['status']} "
                f"by {data['acknowledged_by']} at {data['acknowledged_at']}",
                f"Path: {data['path']}",
            ]
            if data.get("ack_reason"):
                lines.append(f"Ack reason: {data['ack_reason']}")
            if data.get("tracked_name"):
                lines.append(f"Tracked '{data['tracked_name']}'")
            else:
                lines.append("Not tracked in the target store (see the warning above).")
            return "\n".join(lines)

        return render(payload, fmt, text)

    def _derive_title(self, message: str) -> str:
        first = message.strip().splitlines()[0] if message.strip() else "Message"
        return first[:72]

    def _slug(self, text: str) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
        return slug or "note"

    def _sender_project(self, args: Any) -> str:
        sender_root = find_context_root()
        ecosystem = self._sender_ecosystem()
        config_identity = self._config_identity(sender_root)
        explicit = getattr(args, "sender", None)

        if explicit:
            registered = ecosystem is not None and any(entry.id == explicit for entry in ecosystem.entries)
            if registered or config_identity == explicit:
                return explicit
            if config_identity is None and (ecosystem is None or not ecosystem.entries):
                # No sender registry or config to check against; honor the explicit id.
                return explicit
            raise SLDBStoreError(
                f"Sender identity '{explicit}' is not the sender repo's identity "
                f"'{config_identity or UNKNOWN_PROJECT_IDENTITY}' and is not in its registry."
            )

        if ecosystem is not None:
            sender_project = ecosystem.what_repository_am_i_in(
                sender_root,
                require_registry_match=False,
                allow_unregistered=True,
            )
            if sender_project is not None:
                return sender_project
        if config_identity is not None:
            return config_identity
        # Last: the ecosystem registry may name the sender's root.
        entry = resolve_registered_repo_by_root(load_ecosystem_registry(), sender_root)
        if entry is not None:
            return entry.id
        raise SLDBStoreError(
            f"Unable to resolve sender identity for '{sender_root}'. Use --sender or register the repository "
            f"canonically."
        )

    @staticmethod
    def _config_identity(repo_root: Path) -> str | None:
        desk_root = repo_root / "desk"
        if not desk_root.exists():
            return None
        identity = (DeskConfig.load(desk_root).project_identity or UNKNOWN_PROJECT_IDENTITY).strip()
        return identity if identity not in {"", UNKNOWN_PROJECT_IDENTITY} else None

    @staticmethod
    def _warn_no_store(desk_root: Path, path: Path) -> None:
        print(
            f"Warning: no .sldb store at {desk_root.parent / '.sldb'}; not tracking {path.name}.",
            file=sys.stderr,
        )

    def _track_note(self, tx: Transaction, args: Any, path: Path, store_path: Path) -> str:
        """Track the note at ``path`` in the open transaction of its store; its name."""
        model_type, _entry, _idx = registered_model(store_path, "InboxNoteDoc", args.pythonpath)

        rendered = path.read_text(encoding="utf-8")
        valid, details = validate_document(model_type, rendered)
        if not valid:
            raise SLDBValidationError("Message failed validation", details)

        note_name = path.stem
        try:
            tx.track(path, "InboxNoteDoc", note_name)
        except SLDBStoreError as exc:
            if "already tracked" not in str(exc):
                raise
            # Re-sign an existing tracking entry instead of tracking it twice.
            tx.untrack(note_name)
            tx.track(path, "InboxNoteDoc", note_name)
        return note_name

    def _store_context(self, args: Any) -> tuple[Path, Path] | None:
        if args.store:
            return get_store_context(args.store)
        local_store = find_local_store()
        if local_store is None:
            return None
        return local_store, project_root(local_store)
