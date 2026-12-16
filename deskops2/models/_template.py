"""Load a model's round-trip template from the packaged data (``data/model_templates/``)."""

from pathlib import Path

TEMPLATES_DIR = Path(__file__).resolve().parents[1] / "data" / "model_templates"


def template(model_name: str) -> str:
    """The exact ``__template__`` text the old inline template declared for ``model_name``."""
    return (TEMPLATES_DIR / f"{model_name}.md").read_text(encoding="utf-8")
