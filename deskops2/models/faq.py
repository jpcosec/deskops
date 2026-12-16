"""``DeskFAQDoc``: the desk FAQ document model behind ``deskops faq``."""

from pydantic import Field
from sldb.api import StructuredNLDoc

from ._template import template as _template


class DeskFAQDoc(StructuredNLDoc):
    __artifact__ = {
        "id_pattern": "faq-{slug}",
        "status_default": "active",
        "tags": [],
    }
    __semantics__ = {
        "type": ["documentation", "faq"],
        "workspace": ["docs", "faq"],
    }
    __template__ = _template("DeskFAQDoc")

    title: str = Field(description="Primary H1 heading for the FAQ document.")
    body: str = Field(
        description="Full FAQ body after the H1, including questions, answers, command examples, and "
        "cross-references to atom docs."
    )
