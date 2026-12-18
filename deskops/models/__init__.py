"""The deskops document models registered in every desk store (TaskDoc, AtomDoc, PillDoc, ...)."""

from .adr import ATOM_TYPE_MODELS, AtomAdrDoc
from .atom import AtomDoc
from .base import OperationalArtifactDoc, PrimitiveDoc
from .board import BoardDoc
from .comment import CommentDoc
from .crossroad import CrossroadDoc
from .faq import DeskFAQDoc
from .inbox import InboxNoteDoc
from .materialization import MaterializationContractDoc
from .pill import PillDoc
from .protoatom import ProtoAtomDoc
from .question import LightDecisionDoc, QuestionDoc
from .repository import RepositoryDoc
from .review import ReviewDoc
from .ritual import RitualDoc
from .role import RoleDoc
from .run import RunDoc
from .runtime_profile import RuntimeProfileDoc
from .step import StepDoc
from .task import TaskDoc
from .task_types import (
    TaskAggregateDoc,
    TaskCodeDoc,
    TaskDebugDoc,
    TaskDecisionDoc,
    TaskDocsDoc,
    TaskExternalDoc,
    TaskRefactorDoc,
)

__all__ = [
    "ATOM_TYPE_MODELS",
    "AtomAdrDoc",
    "AtomDoc",
    "BoardDoc",
    "CommentDoc",
    "LightDecisionDoc",
    "QuestionDoc",
    "CrossroadDoc",
    "DeskFAQDoc",
    "InboxNoteDoc",
    "MaterializationContractDoc",
    "OperationalArtifactDoc",
    "PillDoc",
    "PrimitiveDoc",
    "ProtoAtomDoc",
    "RepositoryDoc",
    "ReviewDoc",
    "RitualDoc",
    "RoleDoc",
    "RunDoc",
    "RuntimeProfileDoc",
    "StepDoc",
    "TaskAggregateDoc",
    "TaskCodeDoc",
    "TaskDebugDoc",
    "TaskDecisionDoc",
    "TaskDoc",
    "TaskDocsDoc",
    "TaskExternalDoc",
    "TaskRefactorDoc",
]
