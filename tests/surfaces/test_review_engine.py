"""The review manifest names the real model, and caps/unchanged count per engine."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from deskops.core.errors import DomainError
from deskops.core.review import ReviewService

OK_OUTPUT = "REFORMULACION\nPropósito: revisar.\n"


class FakeRunner:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def run(self, argv: list[str], **_: Any) -> SimpleNamespace:
        self.calls.append(argv)
        return SimpleNamespace(timed_out=False, stdout=OK_OUTPUT, stderr="", returncode=0)


@pytest.fixture
def service(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[ReviewService, FakeRunner]:
    runner = FakeRunner()
    svc = ReviewService(tmp_path, runner=runner)
    prompt = {"system_prompt_flag": "--append-system-prompt", "system_prompt": "revisor"}
    engines = {
        "engine-a": {"binary": "pi", "extra_args": ["--provider", "local", "--model", "qwen36"], **prompt},
        "engine-b": {"binary": "pi", "extra_args": ["--model", "other"], **prompt},
    }
    monkeypatch.setattr(svc, "_load_engine", lambda engine_id: engines[engine_id])
    monkeypatch.setattr(svc, "_write_review", lambda **_: ("review-x", tmp_path / "review-x.md"))
    return svc, runner


def _review(svc: ReviewService, engine: str, max_attempts: int) -> dict[str, Any]:
    return svc._run_one(
        run_name="run",
        key="k/doc",
        input_data=b"same text",
        sources=[],
        omitted=[],
        engine_id=engine,
        max_attempts=max_attempts,
        force=False,
        reason="",
        timeout=5,
        kind="doc",
        subject="doc:M:k",
        subject_ref="",
        node_id=None,
    )


def test_manifest_records_provider_and_model_from_argv(service: tuple[ReviewService, FakeRunner]) -> None:
    svc, _ = service
    report = _review(svc, "engine-a", 1)
    manifest = json.loads((svc.root / report["run_dir"] / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["model"] == "local/qwen36"
    assert svc._pi_model(["pi", "--provider", "local"]) == "deepseek/deepseek-flash"


def test_same_text_with_another_engine_runs_without_force(service: tuple[ReviewService, FakeRunner]) -> None:
    svc, runner = service
    assert _review(svc, "engine-a", 1)["state"] == "reviewed"
    assert _review(svc, "engine-b", 1)["state"] == "reviewed"
    assert len(runner.calls) == 2


def test_same_text_same_engine_is_unchanged_the_second_time(service: tuple[ReviewService, FakeRunner]) -> None:
    svc, runner = service
    assert _review(svc, "engine-a", 2)["state"] == "reviewed"
    assert _review(svc, "engine-a", 2)["state"] == "unchanged"
    assert len(runner.calls) == 1


@pytest.mark.parametrize(
    ("missing_key", "profile"),
    [
        ("system_prompt_flag", {"system_prompt": "revisor"}),
        ("system_prompt", {"system_prompt_flag": "--x", "system_prompt": "  "}),
    ],
)
def test_pi_profile_without_system_prompt_is_refused_before_the_model_runs(
    service: tuple[ReviewService, FakeRunner],
    monkeypatch: pytest.MonkeyPatch,
    missing_key: str,
    profile: dict[str, str],
) -> None:
    svc, runner = service
    engine = {"id": "runtime-x", "binary": "pi", "extra_args": ["--model", "m"], **profile}
    monkeypatch.setattr(svc, "_load_engine", lambda engine_id: engine)
    with pytest.raises(DomainError, match="runtime-x") as info:
        _review(svc, "engine-a", 1)
    assert missing_key in str(info.value)
    assert runner.calls == []


def test_cap_counts_per_engine(service: tuple[ReviewService, FakeRunner]) -> None:
    svc, _ = service
    _review(svc, "engine-a", 1)
    svc_input = b"other text"
    with pytest.raises(DomainError, match="tope"):
        svc._run_one(
            run_name="run", key="k/doc", input_data=svc_input, sources=[], omitted=[], engine_id="engine-a",
            max_attempts=1, force=False, reason="", timeout=5, kind="doc", subject="doc:M:k",
            subject_ref="", node_id=None,
        )
