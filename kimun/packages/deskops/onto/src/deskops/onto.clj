(ns deskops.onto
  "Compiled Ring 1 declarations from Pydantic StructuredNLDoc models: ArtifactDoc, AtomDoc, AtomAdrDoc, PrimitiveDoc, OperationalArtifactDoc, BoardDoc, CommentDoc, CrossroadDoc, DeskFAQDoc, InboxNoteDoc, LightDecisionDoc, MaterializationContractDoc, PRDoc, PillDoc, ProtoAtomDoc, QuestionDoc, RepositoryDoc, ReviewDoc, RitualDoc, RoleDoc, RunDoc, RuntimeProfileDoc, StepDoc, TaskDoc."
  {:iri "urn:kimun:pkg:deskops:onto:" :vocab vocab.rdf :how :declared :by "sldb-compiler"}
  (:require [vocab.rdf :as rdf]
            [vocab.rdfs :as rdfs]
            [vocab.sh :as sh]))

;; Domain relations derived from model fields
(relation has-template "Original StructuredNLDoc __template__ string attached to class A." {:kind :property})
(relation semantic-facet "Compiled semantic facet token attached to class A." {:kind :property})
(relation ack-reason "Why the inbox note was acknowledged, recorded by `deskops message ack --reason` in `desk/retirements.jsonl`; empty when none was given." {:kind :datatype})
(relation acknowledged-at "Timestamp for when the inbox note was acknowledged." {:kind :datatype})
(relation acknowledged-by "Project identity that acknowledged the inbox note." {:kind :datatype})
(relation action "What the step should do." {:kind :datatype})
(relation actor "Identity that ran or disposed of the review (deskops/identity.py)." {:kind :datatype})
(relation advance-when "What must hold for a task to leave this ritual by `deskops advance`; when empty, `next` prints the ritual's completion instead." {:kind :datatype})
(relation alternatives "Optional: what was considered and discarded." {:kind :datatype})
(relation answer "The curated raw answer to the selected 5WH1+ question, written as one stable knowledge unit." {:kind :datatype})
(relation answered-at "ISO 8601 timestamp of the answer; empty while open." {:kind :datatype})
(relation answered-by "Who answered; empty while open." {:kind :datatype})
(relation asked-by "Who asks (an agent or a person)." {:kind :datatype})
(relation asked-to "Whom it is for; empty for whoever answers." {:kind :datatype})
(relation atom-type "Atom type; fixed to 'atom.adr' for this model." {:kind :datatype})
(relation atoms "Workflow or knowledge atoms explicitly bound to the task." {:kind :object})
(relation author "Who wrote the comment." {:kind :datatype})
(relation binary "Executable name or path Herdr invokes to start this runtime kind." {:kind :datatype})
(relation body "The comment itself, Markdown." {:kind :datatype})
(relation branch "PR branch." {:kind :datatype})
(relation change "What changes and why." {:kind :datatype})
(relation ci-commit "Commit the CI certified; empty if it did not run." {:kind :datatype})
(relation ci-seconds "Seconds until green per the CI certificate." {:kind :datatype})
(relation ci-tests "Tests the CI run selected." {:kind :datatype})
(relation closeout-evidence "Evidence the closeout gate requires, declared when the task is created. Closed vocabulary: tests, commit, atom, materialization, document, external. Empty means the task predates the field and is gated as code." {:kind :datatype})
(relation commit-sha "Git commit hash of the closeout commit linked to this run; empty until closeout completes." {:kind :datatype})
(relation completion "What indicates that the ritual has been completed." {:kind :datatype})
(relation consequences "What the decision makes easier, harder or impossible." {:kind :datatype})
(relation consumers "Who reads it: tasks, repos, views or people." {:kind :datatype})
(relation content "Written description of what hangs below this path; must not be empty." {:kind :datatype})
(relation context "The forces and the situation that made the decision necessary." {:kind :datatype})
(relation contract-sha256 "Preflight/bundle: SHA-256 of the review input with the TaskDoc text replaced by its __contract__ digest; review status compares it instead of input_sha256. Empty on older receipts." {:kind :datatype})
(relation conversation-ref "Optional conversation reference in the form \"<thread>/<message id>\" or just \"<thread>\" (e.g. \"#acuerdos-sldb1/1234\"); empty is not written." {:kind :datatype})
(relation created-at "ISO 8601 timestamp when the comment was written." {:kind :datatype})
(relation current-node "Current node of the artifact in its lifecycle graph (a ritual id, or 'complete')." {:kind :property})
(relation decided-by "Who made the decision (the owner who disposes the receipt)." {:kind :datatype})
(relation decided-on "Date of the decision, YYYY-MM-DD." {:kind :datatype})
(relation default-context "Default context type (e.g. fork)." {:kind :datatype})
(relation depends-on "Task identifiers that must complete first." {:kind :object})
(relation description "Markdown description of the repository's purpose and scope." {:kind :datatype})
(relation dispatch-confirmed-at "ISO 8601 timestamp when the agent was observed in Scion; empty until confirmed." {:kind :datatype})
(relation disposed-at "ISO 8601 timestamp of the disposition; empty while pending." {:kind :datatype})
(relation disposed-by "Identity that disposed of the review; empty while pending." {:kind :datatype})
(relation disposition "Verdict rationale and who disposed of the review." {:kind :datatype})
(relation done-when "Observable completion rule for the task." {:kind :datatype})
(relation durable "True when it outlives its task: an atom keeps it when the task closes." {:kind :datatype})
(relation ended-at "ISO 8601 timestamp when the run ended; empty while the run is in progress." {:kind :datatype})
(relation engine "RuntimeProfileDoc name that produced the review, or 'human'." {:kind :datatype})
(relation exit "How the pill ends when its work closes: it flows into code, into an atom, or is deleted." {:kind :datatype})
(relation external-ref "External reference of the run, e.g. 'scion://agent/<slug>'." {:kind :datatype})
(relation extra-args "Static CLI arguments always appended for this runtime, independent of role fields." {:kind :datatype})
(relation fact "Closeout evidence kind a kind 'evidence' receipt records; empty for every other kind." {:kind :datatype})
(relation failure-modes "Common mistakes, drifts, or anti-patterns to avoid." {:kind :datatype})
(relation fallback-models "Fallback models." {:kind :datatype})
(relation fallback-models-flag "CLI flag used to pass fallback model ids; empty means unsupported." {:kind :datatype})
(relation fallback-models-join "How multiple fallback model values are combined for fallback_models_flag: 'comma', 'space', or 'repeat'." {:kind :datatype})
(relation field "Task section the quote comes from (why, goal, scope, ...); empty for the whole task." {:kind :datatype})
(relation files "Files or paths expected to change during the task." {:kind :datatype})
(relation five-wh-one-plus "The single 5WH1+ question this atom answers: one of what, why, how, how_not, when, where, for_whom." {:kind :datatype})
(relation from-drawer "Repo-relative path of the desk/drawer/ file this task was authored from; empty when it was not." {:kind :datatype})
(relation goal "Concrete intended result for the task." {:kind :datatype})
(relation herdr-pane-id "Herdr pane identifier the agent ran in; empty if not recorded or the pane no longer exists." {:kind :datatype})
(relation history "Lifecycle transitions the artifact went through, by relation type." {:kind :datatype})
(relation how "How to apply the guidance in practice." {:kind :datatype})
(relation how-not "How not to apply the guidance or what to avoid." {:kind :datatype})
(relation id "'artifact-<slug>'." {:kind :datatype})
(relation implementation-path "Suggested implementation path for completing the task." {:kind :datatype})
(relation inherit-acceptance-context "Whether validation and done-when context should be inherited from referenced tasks." {:kind :datatype})
(relation inherit-project-context "Inherit project context." {:kind :datatype})
(relation inherit-skills "Inherit project skills." {:kind :datatype})
(relation inherits-from "Task identifiers that provide inherited workflow context." {:kind :object})
(relation input-sha256 "SHA-256 of the review input, 64 lowercase hex digits or empty." {:kind :datatype})
(relation intent "Human-readable intent describing how the target materializes the source atoms." {:kind :datatype})
(relation intent-at "ISO 8601 timestamp when the runtime template recorded the dispatch intent." {:kind :datatype})
(relation kind "Inbox note type: unresolved confusion, an improvement proposal, or a system alert to the desk." {:kind :datatype})
(relation last-run "ISO 8601 time it was last generated; empty if it never ran." {:kind :datatype})
(relation limits-exceeded-reason "max_turns or max_duration when the run stopped with limits_exceeded (read from the agent's [LIMITS_EXCEEDED] log line); empty if not applicable or not recorded." {:kind :datatype})
(relation model "Primary model ID." {:kind :datatype})
(relation model-flag "CLI flag used to pass the primary model id; empty means this runtime has no model flag." {:kind :datatype})
(relation name "Short human-readable name of the repository." {:kind :datatype})
(relation next-actions "What `deskops next` prints as the next actions at this ritual; when empty, `next` prints the ritual's steps instead." {:kind :datatype})
(relation notes "Short operational notes about the current routed set." {:kind :datatype})
(relation options "Suggested answers; empty for a free answer." {:kind :datatype})
(relation origin "Task it closes or advances, or the inbox note it comes from." {:kind :datatype})
(relation outcome "Run outcome: in_progress, success, failure, or aborted." {:kind :datatype})
(relation output-sha256 "SHA-256 of the review output, 64 lowercase hex digits or empty." {:kind :datatype})
(relation owns-paths "Globs relative to the ecosystem root of the paths this repository owns." {:kind :datatype})
(relation owns-topics "Topics this repository owns (answers `deskops owner <topic>`)." {:kind :datatype})
(relation partial-supersedes "Ids of the ADRs this one replaces only in a section; each stays 'accepted'." {:kind :object})
(relation path "Repo path of the artifact, or 'repo-<name>:<path>' in another repo." {:kind :datatype})
(relation pending "What is left; 'Nada' if nothing." {:kind :datatype})
(relation phase "DAG phase id this task belongs to, as declared by the Board; empty when it belongs to none. Edited with 'deskops edit task'; there is no phase command." {:kind :datatype})
(relation phases "DAG phase definitions: id and integration. A task names its phase in its own `phase` field; `Phase.tasks` is still read for boards declared before that field existed." {:kind :property})
(relation pills "Active pill document references routed by this board." {:kind :object})
(relation pointers "Where this applies, as pointers with a class prefix: 'doc:<Model>:<id>', 'tag:<namespace>:<value>' or 'code:<path>::<qualified_name>'. Optional; the free-text where/files stay as they are." {:kind :datatype})
(relation pr "PR number on the forge." {:kind :datatype})
(relation preconditions "Conditions that must hold before running the ritual." {:kind :datatype})
(relation producer "Who generates it: agent:<id>, human:<id>, or the command." {:kind :datatype})
(relation provenance "Optional URL or path to the authoritative source of this atom's knowledge. Used for traceability and provenance tracking." {:kind :datatype})
(relation purpose "Why this board exists and what it indexes." {:kind :datatype})
(relation quote "The selected text the comment points at; empty for the whole task." {:kind :datatype})
(relation reason "Why the verdict was reached; required when accepted or rejected." {:kind :datatype})
(relation references "What the decision applies to: files, documents, repositories or tasks." {:kind :property})
(relation regenerate "Command that generates it again; empty if none." {:kind :datatype})
(relation resolved-at "ISO 8601 timestamp of the resolution; empty while open." {:kind :datatype})
(relation resolved-by "Who resolved it; empty while open." {:kind :datatype})
(relation rituals "Ritual document references relevant to this board." {:kind :object})
(relation role-id "RoleDoc identifier that was dispatched for this run." {:kind :object})
(relation run-dir "Run evidence directory under runs/, relative to the project root." {:kind :datatype})
(relation scope "What area or workspace this board routes." {:kind :datatype})
(relation sender-project "Project that sent the inbox message, resolved from the repo registry when possible." {:kind :datatype})
(relation session "Task, run or assignment it was generated for; empty if none." {:kind :datatype})
(relation session-flag "CLI flag used to pass the session/transcript file path; empty means this runtime has no resumable session concept." {:kind :datatype})
(relation session-path "Path to the session/transcript file produced by the runtime, relative to the project root." {:kind :datatype})
(relation session-sha256 "SHA-256 digest of the session file at the time it was last recorded, matching the closeout commit trailer." {:kind :datatype})
(relation source-atoms "Source atom identifiers that this materialization contract derives from." {:kind :datatype})
(relation sources "What it is generated from." {:kind :datatype})
(relation started-at "ISO 8601 timestamp when the run started." {:kind :datatype})
(relation status "'accepted' while in force; 'superseded' once an accepted ADR replaces it in full." {:kind :datatype})
(relation steps "Ordered prose steps to execute as part of the ritual; not document references." {:kind :datatype})
(relation subject "Document anchor 'doc:st/<Model>/<id>' (optionally pinned with @sha256:<hash>); empty for reviews of plan nodes." {:kind :object})
(relation subject-ref "Plan-node reference '<plan>/dag.yaml#node:<ID>'; empty when subject names a document." {:kind :datatype})
(relation summary "What it says or is for." {:kind :datatype})
(relation superseded-section "With partial_supersedes: the section of the earlier ADR this one replaces." {:kind :datatype})
(relation supersedes "Ids of the ADRs this one replaces in full; each becomes 'superseded'." {:kind :object})
(relation system-prompt "Optional fixed system prompt text this profile carries (e.g. the isolated reviewer role); empty means the role provides the text." {:kind :datatype})
(relation system-prompt-delivery "How the system prompt text reaches the flag: 'inline' passes it directly as the flag value, 'file' writes it to a session-scoped file and passes the file path." {:kind :datatype})
(relation system-prompt-flag "CLI flag used to append or override the system prompt; empty means unsupported." {:kind :datatype})
(relation system-prompt-mode "System prompt mode." {:kind :datatype})
(relation tags "Namespaced semantic tags used for retrieval and grouping, each in the form namespace:value (e.g. system:deskops, topic:templates). Tags do not encode lifecycle, relations, evidence, or materialization." {:kind :datatype})
(relation target-identity "Stable target node id or path that this materialization contract must resolve to." {:kind :datatype})
(relation target-kind "Kind of artifact or surface targeted by this materialization contract." {:kind :datatype})
(relation target-project "Project the inbox note targets, resolved from the shared desk identity contract." {:kind :datatype})
(relation task "Id of the task the comment is about." {:kind :datatype})
(relation task-id "TaskDoc identifier this run executed against." {:kind :object})
(relation task-type "Workflow task type such as design, implementation, test, reflection, or closeout." {:kind :datatype})
(relation tasks "Legacy task references; no longer maintained. The routed tasks are computed from the TaskDocs under desk/tasks/ (doc_access.board_task_refs); a stale entry here is ignored and an unlisted task file still routes." {:kind :object})
(relation testing "How it was tested." {:kind :datatype})
(relation title "What the artifact is." {:kind :datatype})
(relation tools "Enabled tools." {:kind :datatype})
(relation tools-flag "CLI flag used to pass the tool allowlist; empty means unsupported." {:kind :datatype})
(relation tools-join "How multiple tool values are combined for tools_flag: 'comma', 'space', or 'repeat'." {:kind :datatype})
(relation trigger "When the ritual should be started." {:kind :datatype})
(relation typed-as "Model:id of the document this protoatom was typed into; when set, the protoatom is a redirect stub." {:kind :datatype})
(relation unsupported-role-fields "RoleDoc field names this runtime cannot honor; used to warn instead of silently dropping role settings." {:kind :datatype})
(relation validation "Validation commands or checks expected for this materialization contract." {:kind :datatype})
(relation value "What the closeout producer verified (kind 'evidence'): sorted items joined by newlines." {:kind :datatype})
(relation verdict "Review verdict: pending, accepted, rejected, or incomplete." {:kind :datatype})
(relation what "What the pill defines or clarifies." {:kind :datatype})
(relation when "When this pill should be applied." {:kind :datatype})
(relation where "Where this pill applies, either as general scope or as references to existing code or docs." {:kind :datatype})
(relation why "Why this context matters for implementation or refactoring." {:kind :datatype})
(relation work "The work this pill belongs to: a task id (task-...) or a drawer plan path under desk/drawer/plans/. Required for new pills; older pills may lack it." {:kind :datatype})

;; Class hierarchy
(rdf/type deskops.onto/ArtifactDoc rdfs/Class)
(has-template deskops.onto/ArtifactDoc "---\nid: ⸢rev•id⸥\n# Repo path of the artifact, or repo-<name>:<path>\npath: ⸢rev•path⸥\n# Who generates it: agent:<id>, human:<id> or the command\nproducer: ⸢rev•producer⸥\n# Task, run or assignment it was generated for\nsession: ⸢rev•session⸥\n# What it is generated from\nsources: ⸢rev•sources⸥\n# Who reads it: tasks, repos, views or people\nconsumers: ⸢rev•consumers⸥\n# ISO 8601 time it was last generated (empty if it never ran)\nlast_run: ⸢rev•last_run⸥\n# Command that generates it again\nregenerate: ⸢rev•regenerate⸥\n---\n\n# ⸢rev•title⸥\n\n⸢rev•summary⸥\n")
(semantic-facet deskops.onto/ArtifactDoc "class:execution")
(semantic-facet deskops.onto/ArtifactDoc "type:artifact")
(semantic-facet deskops.onto/ArtifactDoc "type:workflow")
(semantic-facet deskops.onto/ArtifactDoc "workspace:artifacts")
(semantic-facet deskops.onto/ArtifactDoc "workspace:desk")
(rdf/type deskops.onto/AtomDoc rdfs/Class)
(has-template deskops.onto/AtomDoc "---\nid: ⸢rev•id⸥\ntitle: ⸢rev•title⸥\nfive_wh_one_plus: ⸢rev•five_wh_one_plus⸥\ntags: ⸢rev•tags⸥\nprovenance: ⸢optrev•provenance⸥\nconversation_ref: ⸢optrev•conversation_ref⸥\npointers: ⸢optrev,list•pointers⸥\n---\n\n# ⸢render•title⸥\n\n## Answer\n\n⸢rev•answer⸥")
(semantic-facet deskops.onto/AtomDoc "type:atom")
(semantic-facet deskops.onto/AtomDoc "type:knowledge")
(semantic-facet deskops.onto/AtomDoc "workspace:atoms")
(semantic-facet deskops.onto/AtomDoc "workspace:desk")
(rdf/type deskops.onto/AtomAdrDoc rdfs/Class)
(rdfs/subClassOf deskops.onto/AtomAdrDoc deskops.onto/AtomDoc)
(has-template deskops.onto/AtomAdrDoc "---\nid: ⸢rev•id⸥\natom_type: ⸢optrev•atom_type⸥\nstatus: ⸢optrev•status⸥\nfive_wh_one_plus: ⸢optrev•five_wh_one_plus⸥\ndecided_on: ⸢rev•decided_on⸥\ndecided_by: ⸢rev•decided_by⸥\nsupersedes: ⸢optrev,list•supersedes⸥\npartial_supersedes: ⸢optrev,list•partial_supersedes⸥\nsuperseded_section: ⸢optrev•superseded_section⸥\nreferences: ⸢optrev,list•references⸥\npointers: ⸢optrev,list•pointers⸥\ntags: ⸢optrev,list•tags⸥\nprovenance: ⸢optrev•provenance⸥\nconversation_ref: ⸢optrev•conversation_ref⸥\n---\n\n# ⸢rev•title⸥\n\n## Context\n\n⸢rev•context⸥\n\n## Decision\n\n⸢rev•answer⸥\n\n## Consequences\n\n⸢rev•consequences⸥\n\n## Alternatives\n\n⸢optrev•alternatives⸥")
(semantic-facet deskops.onto/AtomAdrDoc "type:atom")
(semantic-facet deskops.onto/AtomAdrDoc "type:knowledge")
(semantic-facet deskops.onto/AtomAdrDoc "workspace:atoms")
(semantic-facet deskops.onto/AtomAdrDoc "workspace:desk")
(rdf/type deskops.onto/PrimitiveDoc rdfs/Class)
(has-template deskops.onto/PrimitiveDoc "---\n# primitive-xxx\nid: ⸢rev•id⸥\n# draft | active | archived\nstatus: ⸢rev•status⸥\n# e.g., system:deskops\ntags: ⸢rev•tags⸥\n---\n\n# ⸢rev•title⸥\n\n## Summary\n\n⸢rev•summary⸥")
(semantic-facet deskops.onto/PrimitiveDoc "representation:markdown")
(semantic-facet deskops.onto/PrimitiveDoc "source:document")
(semantic-facet deskops.onto/PrimitiveDoc "source:markdown")
(rdf/type deskops.onto/OperationalArtifactDoc rdfs/Class)
(rdfs/subClassOf deskops.onto/OperationalArtifactDoc deskops.onto/PrimitiveDoc)
(has-template deskops.onto/OperationalArtifactDoc "---\n# primitive-xxx\nid: ⸢rev•id⸥\n# draft | active | archived\nstatus: ⸢rev•status⸥\n# e.g., system:deskops\ntags: ⸢rev•tags⸥\n---\n\n# ⸢rev•title⸥\n\n## Summary\n\n⸢rev•summary⸥")
(semantic-facet deskops.onto/OperationalArtifactDoc "representation:markdown")
(semantic-facet deskops.onto/OperationalArtifactDoc "source:document")
(semantic-facet deskops.onto/OperationalArtifactDoc "source:markdown")
(rdf/type deskops.onto/BoardDoc rdfs/Class)
(rdfs/subClassOf deskops.onto/BoardDoc deskops.onto/OperationalArtifactDoc)
(has-template deskops.onto/BoardDoc "---\n# board-xxx\nid: ⸢rev•id⸥\n# Affected workspace or domain\nscope: ⸢rev•scope⸥\n# List of task-xxx paths\ntasks: ⸢rev•tasks⸥\n# List of pill-xxx paths\npills: ⸢rev•pills⸥\n# List of ritual-xxx paths\nrituals: ⸢rev•rituals⸥\n# DAG phases: id, tasks, integration\nphases: ⸢rev•phases⸥\n# e.g., system:sldb\ntags: ⸢rev•tags⸥\n---\n\n# ⸢rev•title⸥\n\n## Purpose\n\n_Explain what this board routes and why it exists._\n\n⸢rev•purpose⸥\n\n## Notes\n\n_Add short operational notes about the current routed set._\n\n⸢rev•notes⸥\n\n## Task Details\n\n_Generated from the task references above._\n\n⸢render•task_summaries⸥")
(semantic-facet deskops.onto/BoardDoc "class:generated")
(semantic-facet deskops.onto/BoardDoc "type:board")
(semantic-facet deskops.onto/BoardDoc "type:workflow")
(semantic-facet deskops.onto/BoardDoc "workspace:desk")
(rdf/type deskops.onto/CommentDoc rdfs/Class)
(has-template deskops.onto/CommentDoc "---\n# comment-<task>-<n>\nid: ⸢rev•id⸥\n# id of the task commented\ntask: ⸢rev•task⸥\n# task section the quote comes from, empty for the whole task\nfield: ⸢rev•field⸥\nauthor: ⸢rev•author⸥\n# ISO 8601 timestamp\ncreated_at: ⸢rev•created_at⸥\n# open | resolved\nstatus: ⸢rev•status⸥\nresolved_by: ⸢rev•resolved_by⸥\n# ISO 8601 timestamp, empty while open\nresolved_at: ⸢rev•resolved_at⸥\n---\n\n# ⸢rev•title⸥\n\n## Quote\n\n_The selected text the comment points at; empty for the whole task._\n\n⸢rev•quote⸥\n\n## Comment\n\n⸢rev•body⸥\n")
(semantic-facet deskops.onto/CommentDoc "class:execution")
(semantic-facet deskops.onto/CommentDoc "type:comment")
(semantic-facet deskops.onto/CommentDoc "type:workflow")
(semantic-facet deskops.onto/CommentDoc "workspace:desk")
(rdf/type deskops.onto/CrossroadDoc rdfs/Class)
(has-template deskops.onto/CrossroadDoc "---\nid: ⸢rev•id⸥\npath: ⸢rev•path⸥\ntitle: ⸢rev•title⸥\n---\n\n# ⸢render•title⸥\n\n## Content\n\n⸢rev,markdown•content⸥")
(semantic-facet deskops.onto/CrossroadDoc "type:crossroad")
(semantic-facet deskops.onto/CrossroadDoc "type:knowledge")
(semantic-facet deskops.onto/CrossroadDoc "workspace:atoms")
(semantic-facet deskops.onto/CrossroadDoc "workspace:desk")
(rdf/type deskops.onto/DeskFAQDoc rdfs/Class)
(has-template deskops.onto/DeskFAQDoc "# ⸢rev•title⸥\n\n_Write the FAQ content, including questions, answers, command examples, and references._\n\n⸢rev•body⸥")
(semantic-facet deskops.onto/DeskFAQDoc "type:documentation")
(semantic-facet deskops.onto/DeskFAQDoc "type:faq")
(semantic-facet deskops.onto/DeskFAQDoc "workspace:docs")
(semantic-facet deskops.onto/DeskFAQDoc "workspace:faq")
(rdf/type deskops.onto/InboxNoteDoc rdfs/Class)
(has-template deskops.onto/InboxNoteDoc "---\n# unclear | suggestion | alert\nkind: ⸢rev•kind⸥\n# e.g., other_repo\nsender_project: ⸢optrev•sender_project⸥\n# e.g., target_repo\ntarget_project: ⸢optrev•target_project⸥\n# ISO 8601 timestamp\ncreated_at: ⸢rev•created_at⸥\n# open: the note is deleted on ack, never closed\nstatus: ⸢rev•status⸥\n# project identity that acknowledged the note\nacknowledged_by: ⸢optrev•acknowledged_by⸥\n# ISO 8601 timestamp, set when acknowledged\nacknowledged_at: ⸢optrev•acknowledged_at⸥\n# why the note was acknowledged; empty when no reason was given\nack_reason: ⸢optrev•ack_reason⸥\n# conversation thread/message the note came from, e.g. #hilo/1234\nconversation_ref: ⸢optrev•conversation_ref⸥\n---\n\n# ⸢rev•title⸥\n\n_Describe the incoming message with enough evidence to triage._\n\n⸢rev,markdown•body⸥\n")
(semantic-facet deskops.onto/InboxNoteDoc "class:execution")
(semantic-facet deskops.onto/InboxNoteDoc "type:desk")
(semantic-facet deskops.onto/InboxNoteDoc "type:inbox-note")
(semantic-facet deskops.onto/InboxNoteDoc "workspace:desk")
(semantic-facet deskops.onto/InboxNoteDoc "workspace:inbox")
(rdf/type deskops.onto/LightDecisionDoc rdfs/Class)
(has-template deskops.onto/LightDecisionDoc "---\n# decision-<task>-<n>\nid: ⸢rev•id⸥\n# id of the task the decision belongs to\ntask: ⸢rev•task⸥\ndecided_by: ⸢rev•decided_by⸥\n# ISO 8601 timestamp\ncreated_at: ⸢rev•created_at⸥\n# true: an atom keeps it when its task closes\ndurable: ⸢rev•durable⸥\n---\n\n# ⸢rev•title⸥\n\n## Context\n\n⸢rev•context⸥\n\n## Alternatives\n\n_The options that were not chosen._\n\n- ⸢rev,list•alternatives⸥\n")
(semantic-facet deskops.onto/LightDecisionDoc "class:execution")
(semantic-facet deskops.onto/LightDecisionDoc "type:decision")
(semantic-facet deskops.onto/LightDecisionDoc "type:workflow")
(semantic-facet deskops.onto/LightDecisionDoc "workspace:desk")
(rdf/type deskops.onto/MaterializationContractDoc rdfs/Class)
(has-template deskops.onto/MaterializationContractDoc "---\nid: ⸢rev•id⸥\ntitle: ⸢rev•title⸥\nsource_atoms: ⸢rev•source_atoms⸥\ntarget_kind: ⸢rev•target_kind⸥\ntarget_identity: ⸢rev•target_identity⸥\nvalidation: ⸢rev•validation⸥\ntags: ⸢rev•tags⸥\nprovenance: ⸢optrev•provenance⸥\n---\n\n# ⸢render•title⸥\n\n## Intent\n\n⸢rev•intent⸥")
(semantic-facet deskops.onto/MaterializationContractDoc "type:knowledge")
(semantic-facet deskops.onto/MaterializationContractDoc "type:materialization_contract")
(semantic-facet deskops.onto/MaterializationContractDoc "workspace:desk")
(semantic-facet deskops.onto/MaterializationContractDoc "workspace:materializations")
(rdf/type deskops.onto/PRDoc rdfs/Class)
(has-template deskops.onto/PRDoc "---\nid: ⸢rev•id⸥\n# PR number on the forge\npr: ⸢rev•pr⸥\n# PR branch\nbranch: ⸢rev•branch⸥\n# Work it comes from: the task it closes or advances, or the inbox note\norigin: ⸢rev•origin⸥\n# Commit the CI certified (empty if it did not run)\nci_commit: ⸢rev•ci_commit⸥\n# Seconds until green, per the CI certificate\nci_seconds: ⸢rev•ci_seconds⸥\n# Tests the CI run selected\nci_tests: ⸢rev•ci_tests⸥\n---\n\n# ⸢rev•title⸥\n\n## Qué cambia y por qué\n\n⸢rev•change⸥\n\n## Cómo se probó\n\n⸢rev•testing⸥\n\n## Qué queda pendiente\n\n⸢rev•pending⸥\n")
(semantic-facet deskops.onto/PRDoc "class:execution")
(semantic-facet deskops.onto/PRDoc "type:pr")
(semantic-facet deskops.onto/PRDoc "type:workflow")
(semantic-facet deskops.onto/PRDoc "workspace:desk")
(semantic-facet deskops.onto/PRDoc "workspace:prs")
(rdf/type deskops.onto/PillDoc rdfs/Class)
(rdfs/subClassOf deskops.onto/PillDoc deskops.onto/OperationalArtifactDoc)
(has-template deskops.onto/PillDoc "---\n# pill-xxx\nid: ⸢rev•id⸥\nstatus: ⸢optrev•status⸥\nsummary: ⸢optrev•summary⸥\ncurrent_node: ⸢optrev•current_node⸥\nhistory: ⸢optrev,list•history⸥\n# e.g., language:python, library:pydantic\ntags: ⸢rev•tags⸥\npointers: ⸢optrev,list•pointers⸥\n# the work it belongs to (task id or drawer plan) and how it ends: code, atom or delete\nwork: ⸢optrev•work⸥\nexit: ⸢optrev•exit⸥\n---\n\n# ⸢rev•title⸥\n\n## What\n\n_Define the context or guardrail this pill carries._\n\n⸢rev•what⸥\n\n## Why\n\n_Explain why this context matters for safe execution._\n\n⸢rev•why⸥\n\n## When\n\n_Describe when an agent should apply this pill._\n\n⸢rev•when⸥\n\n## Where\n\n_Name the files, surfaces, or scope this pill applies to._\n\n⸢rev•where⸥\n\n## How\n\n_Describe the correct way to apply this guidance._\n\n⸢rev•how⸥\n\n## How Not\n\n_Describe the shortcut or failure mode to avoid._\n\n⸢rev•how_not⸥")
(semantic-facet deskops.onto/PillDoc "class:execution")
(semantic-facet deskops.onto/PillDoc "type:pill")
(semantic-facet deskops.onto/PillDoc "type:workflow")
(semantic-facet deskops.onto/PillDoc "workspace:desk")
(rdf/type deskops.onto/ProtoAtomDoc rdfs/Class)
(has-template deskops.onto/ProtoAtomDoc "---\nid: ⸢rev•id⸥\ntitle: ⸢rev•title⸥\ntags: ⸢rev•tags⸥\ntyped_as: ⸢optrev•typed_as⸥\nprovenance: ⸢optrev•provenance⸥\n---\n\n# ⸢render•title⸥\n\n## Content\n\n⸢rev,markdown•content⸥")
(semantic-facet deskops.onto/ProtoAtomDoc "type:knowledge")
(semantic-facet deskops.onto/ProtoAtomDoc "type:protoatom")
(semantic-facet deskops.onto/ProtoAtomDoc "workspace:atoms")
(semantic-facet deskops.onto/ProtoAtomDoc "workspace:desk")
(rdf/type deskops.onto/QuestionDoc rdfs/Class)
(has-template deskops.onto/QuestionDoc "---\n# question-<task>-<n>\nid: ⸢rev•id⸥\n# id of the task the question belongs to\ntask: ⸢rev•task⸥\nasked_by: ⸢rev•asked_by⸥\n# whom it is for, empty for whoever answers\nasked_to: ⸢rev•asked_to⸥\n# ISO 8601 timestamp\ncreated_at: ⸢rev•created_at⸥\n# open | answered\nstatus: ⸢rev•status⸥\nanswered_by: ⸢rev•answered_by⸥\n# ISO 8601 timestamp, empty while open\nanswered_at: ⸢rev•answered_at⸥\n---\n\n# ⸢rev•title⸥\n\n## Options\n\n_Suggested answers; empty for a free answer._\n\n- ⸢rev,list•options⸥\n\n## Answer\n\n⸢rev•answer⸥\n")
(semantic-facet deskops.onto/QuestionDoc "class:execution")
(semantic-facet deskops.onto/QuestionDoc "type:question")
(semantic-facet deskops.onto/QuestionDoc "type:workflow")
(semantic-facet deskops.onto/QuestionDoc "workspace:desk")
(rdf/type deskops.onto/RepositoryDoc rdfs/Class)
(has-template deskops.onto/RepositoryDoc "---\n# repo-xxx\nid: ⸢rev•id⸥\n# Relative path to repository\npath: ⸢rev•path⸥\n# active | maintenance | archived\nstatus: ⸢rev•status⸥\n# e.g., type:tool, layer:infra\ntags: ⸢rev•tags⸥\n# Globs relative to the ecosystem root that this repo owns\nowns_paths: ⸢rev•owns_paths⸥\n# Topics this repo owns\nowns_topics: ⸢rev•owns_topics⸥\n---\n\n# Repository: ⸢rev•name⸥\n\n## Description\n\n_Describe the repository purpose, scope, and role in the ecosystem._\n\n⸢rev,markdown•description⸥\n")
(semantic-facet deskops.onto/RepositoryDoc "class:declaration")
(semantic-facet deskops.onto/RepositoryDoc "type:desk")
(semantic-facet deskops.onto/RepositoryDoc "type:repository")
(semantic-facet deskops.onto/RepositoryDoc "workspace:desk")
(semantic-facet deskops.onto/RepositoryDoc "workspace:registry")
(rdf/type deskops.onto/ReviewDoc rdfs/Class)
(has-template deskops.onto/ReviewDoc "---\n# review-<task>-<kind>-<n>\nid: ⸢rev•id⸥\n# preflight | bundle | reproduction | goldens | owner | node | doc | evidence\nkind: ⸢rev•kind⸥\n# kind evidence only: tests | commit | atom | materialization | document | external\nfact: ⸢rev•fact⸥\n# kind evidence only: what the producer verified, one item per line\nvalue: ⸢rev•value⸥\n# doc:st/<Model>/<id> or empty for reviews of plan nodes\nsubject: ⸢rev•subject⸥\n# <plan>/dag.yaml#node:<ID>; empty when subject names a document\nsubject_ref: ⸢rev•subject_ref⸥\n# RuntimeProfileDoc name or \"human\"\nengine: ⸢rev•engine⸥\nactor: ⸢rev•actor⸥\n# Run evidence directory under runs/, relative to the project root\nrun_dir: ⸢rev•run_dir⸥\ninput_sha256: ⸢rev•input_sha256⸥\n# preflight/bundle: SHA-256 of the input with the TaskDoc replaced by its __contract__ digest\ncontract_sha256: ⸢rev•contract_sha256⸥\noutput_sha256: ⸢rev•output_sha256⸥\n# pending | accepted | rejected | incomplete\nverdict: ⸢rev•verdict⸥\nreason: ⸢rev•reason⸥\n# ISO 8601 timestamp\ncreated_at: ⸢rev•created_at⸥\n# ISO 8601 timestamp, empty while pending\ndisposed_at: ⸢rev•disposed_at⸥\ndisposed_by: ⸢rev•disposed_by⸥\n# e.g. system:deskops\ntags: ⸢rev•tags⸥\n---\n\n# ⸢rev•title⸥\n\n## Summary\n\n_Summarize what was reviewed and the evidence this receipt records._\n\n⸢rev•summary⸥\n\n## Disposition\n\n_Record the verdict rationale and who disposed of the review._\n\n⸢rev•disposition⸥")
(semantic-facet deskops.onto/ReviewDoc "class:execution")
(semantic-facet deskops.onto/ReviewDoc "type:review")
(semantic-facet deskops.onto/ReviewDoc "type:workflow")
(semantic-facet deskops.onto/ReviewDoc "workspace:desk")
(semantic-facet deskops.onto/ReviewDoc "workspace:runs")
(rdf/type deskops.onto/RitualDoc rdfs/Class)
(rdfs/subClassOf deskops.onto/RitualDoc deskops.onto/OperationalArtifactDoc)
(has-template deskops.onto/RitualDoc "---\n# ritual-xxx\nid: ⸢rev•id⸥\n# Ordered prose steps; not document references\nsteps: ⸢rev•steps⸥\n# What `deskops next` prints at this ritual; empty falls back to `steps`\nnext_actions: ⸢rev•next_actions⸥\n# What must hold for a task to leave this ritual; empty falls back to `completion`\nadvance_when: ⸢rev•advance_when⸥\n# e.g., layer:workflow, system:sldb\ntags: ⸢rev•tags⸥\n---\n\n# ⸢rev•title⸥\n\n## Purpose\n\n_Explain why this ritual exists._\n\n⸢rev•purpose⸥\n\n## Trigger\n\n_State when this ritual should start._\n\n⸢rev•trigger⸥\n\n## Preconditions\n\n_List the conditions that must hold before running the ritual._\n\n- ⸢rev,list•preconditions⸥\n\n## Validation\n\n_List the checks that prove the ritual was performed correctly._\n\n- ⸢rev,list•validation⸥\n\n## Failure Modes\n\n_List common mistakes this ritual prevents._\n\n- ⸢rev,list•failure_modes⸥\n\n## Completion\n\n_Describe what completion looks like._\n\n⸢rev•completion⸥")
(semantic-facet deskops.onto/RitualDoc "class:declaration")
(semantic-facet deskops.onto/RitualDoc "type:ritual")
(semantic-facet deskops.onto/RitualDoc "type:workflow")
(semantic-facet deskops.onto/RitualDoc "workspace:desk")
(rdf/type deskops.onto/RoleDoc rdfs/Class)
(has-template deskops.onto/RoleDoc "---\nid: ⸢rev•id⸥\nname: ⸢rev•name⸥\ndescription: ⸢rev•description⸥\nkind: ⸢rev•kind⸥\nmodel: ⸢rev•model⸥\nfallback_models: ⸢rev•fallback_models⸥\ntools: ⸢rev•tools⸥\nsystem_prompt_mode: ⸢rev•system_prompt_mode⸥\ninherit_project_context: ⸢rev•inherit_project_context⸥\ninherit_skills: ⸢rev•inherit_skills⸥\ndefault_context: ⸢rev•default_context⸥\n---\n\n⸢rev•body⸥")
(semantic-facet deskops.onto/RoleDoc "class:declaration")
(semantic-facet deskops.onto/RoleDoc "type:role")
(semantic-facet deskops.onto/RoleDoc "type:workflow")
(semantic-facet deskops.onto/RoleDoc "workspace:desk")
(semantic-facet deskops.onto/RoleDoc "workspace:roles")
(rdf/type deskops.onto/RunDoc rdfs/Class)
(has-template deskops.onto/RunDoc "---\n# run-xxx\nid: ⸢rev•id⸥\n# Task identifier this run executed against\ntask_id: ⸢rev•task_id⸥\n# Role identifier dispatched for this run\nrole_id: ⸢rev•role_id⸥\n# Runtime binary identifier, matching RuntimeProfileDoc.kind\nkind: ⸢rev•kind⸥\n# Run evidence directory, relative to the project root\nrun_dir: ⸢rev•run_dir⸥\n# Herdr pane identifier, empty if not recorded\nherdr_pane_id: ⸢rev•herdr_pane_id⸥\n# Session/transcript file path, relative to the project root\nsession_path: ⸢rev•session_path⸥\n# SHA-256 digest of the session file\nsession_sha256: ⸢rev•session_sha256⸥\n# ISO 8601 start timestamp\nstarted_at: ⸢rev•started_at⸥\n# ISO 8601 timestamp when the dispatch intent was recorded\nintent_at: ⸢rev•intent_at⸥\n# ISO 8601 timestamp when the agent was observed in Scion, empty until then\ndispatch_confirmed_at: ⸢rev•dispatch_confirmed_at⸥\n# External reference, e.g. scion://agent/<slug>\nexternal_ref: ⸢rev•external_ref⸥\n# ISO 8601 end timestamp, empty while in progress\nended_at: ⸢rev•ended_at⸥\n# in_progress | success | failure | aborted\noutcome: ⸢rev•outcome⸥\n# max_turns | max_duration when the run stopped with limits_exceeded, empty otherwise\nlimits_exceeded_reason: ⸢rev•limits_exceeded_reason⸥\n# Closeout commit hash, empty until closeout completes\ncommit_sha: ⸢rev•commit_sha⸥\n# e.g. system:deskops\ntags: ⸢rev•tags⸥\n---\n\n# ⸢rev•title⸥\n\n## Summary\n\n_Summarize what this run attempted and its result._\n\n⸢rev•summary⸥")
(semantic-facet deskops.onto/RunDoc "class:execution")
(semantic-facet deskops.onto/RunDoc "type:run")
(semantic-facet deskops.onto/RunDoc "type:workflow")
(semantic-facet deskops.onto/RunDoc "workspace:desk")
(semantic-facet deskops.onto/RunDoc "workspace:runs")
(rdf/type deskops.onto/RuntimeProfileDoc rdfs/Class)
(rdfs/subClassOf deskops.onto/RuntimeProfileDoc deskops.onto/PrimitiveDoc)
(has-template deskops.onto/RuntimeProfileDoc "---\n# runtime-xxx\nid: ⸢rev•id⸥\n# draft | active | archived\nstatus: ⸢rev•status⸥\n# Runtime binary identifier matching RoleDoc.kind values, e.g. pi, claude, codex\nkind: ⸢rev•kind⸥\nbinary: ⸢rev•binary⸥\n# Empty means this runtime does not support that capability\nmodel_flag: ⸢rev•model_flag⸥\nfallback_models_flag: ⸢rev•fallback_models_flag⸥\n# comma | space | repeat\nfallback_models_join: ⸢rev•fallback_models_join⸥\ntools_flag: ⸢rev•tools_flag⸥\n# comma | space | repeat\ntools_join: ⸢rev•tools_join⸥\nsystem_prompt_flag: ⸢rev•system_prompt_flag⸥\n# inline | file\nsystem_prompt_delivery: ⸢rev•system_prompt_delivery⸥\n# Optional fixed system prompt text; empty means role-provided\nsystem_prompt: ⸢rev•system_prompt⸥\nsession_flag: ⸢rev•session_flag⸥\nextra_args: ⸢rev•extra_args⸥\n# RoleDoc fields this runtime cannot honor\nunsupported_role_fields: ⸢rev•unsupported_role_fields⸥\n# e.g. system:deskops\ntags: ⸢rev•tags⸥\n---\n\n# ⸢rev•title⸥\n\n## Summary\n\n_Summarize what this runtime is and when to use it._\n\n⸢rev•summary⸥\n\n## Notes\n\n_Operational notes such as authentication requirements or version pins._\n\n⸢rev•notes⸥")
(semantic-facet deskops.onto/RuntimeProfileDoc "class:declaration")
(semantic-facet deskops.onto/RuntimeProfileDoc "type:runtime_profile")
(semantic-facet deskops.onto/RuntimeProfileDoc "type:workflow")
(semantic-facet deskops.onto/RuntimeProfileDoc "workspace:desk")
(semantic-facet deskops.onto/RuntimeProfileDoc "workspace:runtimes")
(rdf/type deskops.onto/StepDoc rdfs/Class)
(has-template deskops.onto/StepDoc "---\n# step-xxx\nid: ⸢rev•id⸥\n# e.g., topic:testing\ntags: ⸢rev•tags⸥\n---\n\n# ⸢rev•title⸥\n\n## Action\n\n_Describe the action this step performs._\n\n⸢rev•action⸥\n\n## Outcome\n\n_Describe the result or evidence this step should produce._\n\n⸢rev•outcome⸥")
(semantic-facet deskops.onto/StepDoc "class:declaration")
(semantic-facet deskops.onto/StepDoc "type:step")
(semantic-facet deskops.onto/StepDoc "type:workflow")
(semantic-facet deskops.onto/StepDoc "workspace:desk")
(rdf/type deskops.onto/TaskDoc rdfs/Class)
(rdfs/subClassOf deskops.onto/TaskDoc deskops.onto/OperationalArtifactDoc)
(has-template deskops.onto/TaskDoc "---\nid: ⸢rev•id⸥\nstatus: ⸢optrev•status⸥\nsummary: ⸢optrev•summary⸥\ntags: ⸢optrev,list•tags⸥\ncurrent_node: ⸢optrev•current_node⸥\nhistory: ⸢optrev,list•history⸥\nreferences: ⸢optrev,list•references⸥\ndepends_on: ⸢optrev,list•depends_on⸥\npills: ⸢optrev,list•pills⸥\nfiles: ⸢optrev,list•files⸥\npointers: ⸢optrev,list•pointers⸥\ntask_type: ⸢optrev•task_type⸥\nphase: ⸢optrev•phase⸥\ninherits_from: ⸢optrev,list•inherits_from⸥\ninherit_acceptance_context: ⸢optrev•inherit_acceptance_context⸥\natoms: ⸢optrev,list•atoms⸥\nfrom_drawer: ⸢optrev•from_drawer⸥\ncloseout_evidence: ⸢optrev,list•closeout_evidence⸥\n---\n\n# ⸢rev•title⸥\n\n## Rationale\n\n_Explain why this task exists or the business driver behind it._\n\n⸢rev•why⸥\n\n## Goal\n\n_Describe the concrete result this task must produce._\n\n⸢rev•goal⸥\n\n## Scope\n\n_State what is in scope and what is out of scope._\n\n⸢rev•scope⸥\n\n## Implementation Path\n\n_Outline the expected implementation route or affected surface._\n\n⸢rev•implementation_path⸥\n\n## Validation\n\n_List the checks required before this task can close._\n\n- ⸢rev,list•validation⸥\n\n## Done When\n\n_Name the observable condition that makes the task complete._\n\n⸢rev•done_when⸥")
(semantic-facet deskops.onto/TaskDoc "board:tareas")
(semantic-facet deskops.onto/TaskDoc "class:execution")
(semantic-facet deskops.onto/TaskDoc "type:task")
(semantic-facet deskops.onto/TaskDoc "type:workflow")
(semantic-facet deskops.onto/TaskDoc "workspace:desk")

;; SHACL shapes
(sh/NodeShape deskops.onto/ArtifactDocShape
  {sh/targetClass deskops.onto/ArtifactDoc
   sh/property [{sh/path deskops.onto/consumers sh/datatype xsd/string}
                {sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/last-run sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/path sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/producer sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/regenerate sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/session sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/sources sh/datatype xsd/string}
                {sh/path deskops.onto/summary sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/AtomDocShape
  {sh/targetClass deskops.onto/AtomDoc
   sh/property [{sh/path deskops.onto/answer sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/conversation-ref sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/five-wh-one-plus sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string sh/in ["for_whom" "how" "how_not" "what" "when" "where" "why"]}
                {sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/pointers sh/datatype xsd/string}
                {sh/path deskops.onto/provenance sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/tags sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/AtomAdrDocShape
  {sh/targetClass deskops.onto/AtomAdrDoc
   sh/property [{sh/path deskops.onto/alternatives sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/answer sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/atom-type sh/maxCount 1 sh/datatype xsd/string sh/in ["atom.adr"]}
                {sh/path deskops.onto/consequences sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/context sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/conversation-ref sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/decided-by sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/decided-on sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/five-wh-one-plus sh/maxCount 1 sh/datatype xsd/string sh/in ["for_whom" "how" "how_not" "what" "when" "where" "why"]}
                {sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/partial-supersedes sh/class deskops.onto/AtomAdrDoc}
                {sh/path deskops.onto/pointers sh/datatype xsd/string}
                {sh/path deskops.onto/provenance sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/references sh/datatype xsd/string}
                {sh/path deskops.onto/status sh/maxCount 1 sh/datatype xsd/string sh/in ["accepted" "superseded"]}
                {sh/path deskops.onto/superseded-section sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/supersedes sh/class deskops.onto/AtomAdrDoc}
                {sh/path deskops.onto/tags sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/PrimitiveDocShape
  {sh/targetClass deskops.onto/PrimitiveDoc
   sh/property [{sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/status sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/summary sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/tags sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/OperationalArtifactDocShape
  {sh/targetClass deskops.onto/OperationalArtifactDoc
   sh/property [{sh/path deskops.onto/current-node sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/history sh/datatype xsd/string}
                {sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/status sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/summary sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/tags sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/BoardDocShape
  {sh/targetClass deskops.onto/BoardDoc
   sh/property [{sh/path deskops.onto/current-node sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/history sh/datatype xsd/string}
                {sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/notes sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/phases}
                {sh/path deskops.onto/pills sh/datatype xsd/string}
                {sh/path deskops.onto/purpose sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/rituals sh/datatype xsd/string}
                {sh/path deskops.onto/scope sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/status sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/summary sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/tags sh/datatype xsd/string}
                {sh/path deskops.onto/tasks sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/CommentDocShape
  {sh/targetClass deskops.onto/CommentDoc
   sh/property [{sh/path deskops.onto/author sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/body sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/created-at sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/field sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/quote sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/resolved-at sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/resolved-by sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/status sh/maxCount 1 sh/datatype xsd/string sh/in ["open" "resolved"]}
                {sh/path deskops.onto/task sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/CrossroadDocShape
  {sh/targetClass deskops.onto/CrossroadDoc
   sh/property [{sh/path deskops.onto/content sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/path sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/DeskFAQDocShape
  {sh/targetClass deskops.onto/DeskFAQDoc
   sh/property [{sh/path deskops.onto/body sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/InboxNoteDocShape
  {sh/targetClass deskops.onto/InboxNoteDoc
   sh/property [{sh/path deskops.onto/ack-reason sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/acknowledged-at sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/acknowledged-by sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/body sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/conversation-ref sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/created-at sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/kind sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string sh/in ["alert" "suggestion" "unclear"]}
                {sh/path deskops.onto/sender-project sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/status sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string sh/in ["open"]}
                {sh/path deskops.onto/target-project sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/LightDecisionDocShape
  {sh/targetClass deskops.onto/LightDecisionDoc
   sh/property [{sh/path deskops.onto/alternatives sh/datatype xsd/string}
                {sh/path deskops.onto/context sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/created-at sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/decided-by sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/durable sh/maxCount 1 sh/datatype xsd/boolean}
                {sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/task sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/MaterializationContractDocShape
  {sh/targetClass deskops.onto/MaterializationContractDoc
   sh/property [{sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/intent sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/provenance sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/source-atoms sh/datatype xsd/string}
                {sh/path deskops.onto/tags sh/datatype xsd/string}
                {sh/path deskops.onto/target-identity sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/target-kind sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/validation sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/PRDocShape
  {sh/targetClass deskops.onto/PRDoc
   sh/property [{sh/path deskops.onto/branch sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/change sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/ci-commit sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/ci-seconds sh/maxCount 1 sh/datatype xsd/integer}
                {sh/path deskops.onto/ci-tests sh/maxCount 1 sh/datatype xsd/integer}
                {sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/origin sh/minCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/pending sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/pr sh/minCount 1 sh/maxCount 1 sh/datatype xsd/integer}
                {sh/path deskops.onto/testing sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/PillDocShape
  {sh/targetClass deskops.onto/PillDoc
   sh/property [{sh/path deskops.onto/current-node sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/exit sh/maxCount 1 sh/datatype xsd/string sh/in ["atom" "code" "delete"]}
                {sh/path deskops.onto/history sh/datatype xsd/string}
                {sh/path deskops.onto/how sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/how-not sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/pointers sh/datatype xsd/string}
                {sh/path deskops.onto/status sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/summary sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/tags sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/what sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/when sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/where sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/why sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/work sh/maxCount 1 sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/ProtoAtomDocShape
  {sh/targetClass deskops.onto/ProtoAtomDoc
   sh/property [{sh/path deskops.onto/content sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/provenance sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/tags sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/typed-as sh/maxCount 1 sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/QuestionDocShape
  {sh/targetClass deskops.onto/QuestionDoc
   sh/property [{sh/path deskops.onto/answer sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/answered-at sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/answered-by sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/asked-by sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/asked-to sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/created-at sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/options sh/datatype xsd/string}
                {sh/path deskops.onto/status sh/maxCount 1 sh/datatype xsd/string sh/in ["answered" "open"]}
                {sh/path deskops.onto/task sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/RepositoryDocShape
  {sh/targetClass deskops.onto/RepositoryDoc
   sh/property [{sh/path deskops.onto/description sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/id sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/name sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/owns-paths sh/datatype xsd/string}
                {sh/path deskops.onto/owns-topics sh/datatype xsd/string}
                {sh/path deskops.onto/path sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/status sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/tags sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/ReviewDocShape
  {sh/targetClass deskops.onto/ReviewDoc
   sh/property [{sh/path deskops.onto/actor sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/contract-sha256 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/created-at sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/disposed-at sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/disposed-by sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/disposition sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/engine sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/fact sh/maxCount 1 sh/datatype xsd/string sh/in ["" "atom" "commit" "document" "external" "materialization" "tests"]}
                {sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/input-sha256 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/kind sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string sh/in ["bundle" "doc" "evidence" "goldens" "node" "owner" "preflight" "reproduction"]}
                {sh/path deskops.onto/output-sha256 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/reason sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/run-dir sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/subject sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/subject-ref sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/summary sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/tags sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/value sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/verdict sh/maxCount 1 sh/datatype xsd/string sh/in ["accepted" "incomplete" "pending" "rejected"]}]})
(sh/NodeShape deskops.onto/RitualDocShape
  {sh/targetClass deskops.onto/RitualDoc
   sh/property [{sh/path deskops.onto/advance-when sh/datatype xsd/string}
                {sh/path deskops.onto/completion sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/current-node sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/failure-modes sh/datatype xsd/string}
                {sh/path deskops.onto/history sh/datatype xsd/string}
                {sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/next-actions sh/datatype xsd/string}
                {sh/path deskops.onto/preconditions sh/datatype xsd/string}
                {sh/path deskops.onto/purpose sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/status sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/steps sh/datatype xsd/string}
                {sh/path deskops.onto/summary sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/tags sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/trigger sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/validation sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/RoleDocShape
  {sh/targetClass deskops.onto/RoleDoc
   sh/property [{sh/path deskops.onto/body sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/default-context sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/description sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/fallback-models sh/datatype xsd/string}
                {sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/inherit-project-context sh/maxCount 1 sh/datatype xsd/boolean}
                {sh/path deskops.onto/inherit-skills sh/maxCount 1 sh/datatype xsd/boolean}
                {sh/path deskops.onto/kind sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/model sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/name sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/system-prompt-mode sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/tools sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/RunDocShape
  {sh/targetClass deskops.onto/RunDoc
   sh/property [{sh/path deskops.onto/commit-sha sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/dispatch-confirmed-at sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/ended-at sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/external-ref sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/herdr-pane-id sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/intent-at sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/kind sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/limits-exceeded-reason sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/outcome sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/role-id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/run-dir sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/session-path sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/session-sha256 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/started-at sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/summary sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/tags sh/datatype xsd/string}
                {sh/path deskops.onto/task-id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/RuntimeProfileDocShape
  {sh/targetClass deskops.onto/RuntimeProfileDoc
   sh/property [{sh/path deskops.onto/binary sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/extra-args sh/datatype xsd/string}
                {sh/path deskops.onto/fallback-models-flag sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/fallback-models-join sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/kind sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/model-flag sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/notes sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/session-flag sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/status sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/summary sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/system-prompt sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/system-prompt-delivery sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/system-prompt-flag sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/tags sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/tools-flag sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/tools-join sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/unsupported-role-fields sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/StepDocShape
  {sh/targetClass deskops.onto/StepDoc
   sh/property [{sh/path deskops.onto/action sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/outcome sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/tags sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}]})
(sh/NodeShape deskops.onto/TaskDocShape
  {sh/targetClass deskops.onto/TaskDoc
   sh/property [{sh/path deskops.onto/atoms sh/class deskops.onto/AtomDoc}
                {sh/path deskops.onto/closeout-evidence sh/datatype xsd/string}
                {sh/path deskops.onto/current-node sh/maxCount 1 sh/class deskops.onto/RitualDoc}
                {sh/path deskops.onto/depends-on sh/class deskops.onto/TaskDoc}
                {sh/path deskops.onto/done-when sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/files sh/datatype xsd/string}
                {sh/path deskops.onto/from-drawer sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/goal sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/history sh/datatype xsd/string}
                {sh/path deskops.onto/id sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/implementation-path sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/inherit-acceptance-context sh/maxCount 1 sh/datatype xsd/boolean}
                {sh/path deskops.onto/inherits-from sh/class deskops.onto/TaskDoc}
                {sh/path deskops.onto/phase sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/pills sh/class deskops.onto/PillDoc}
                {sh/path deskops.onto/pointers sh/datatype xsd/string}
                {sh/path deskops.onto/references sh/datatype xsd/string}
                {sh/path deskops.onto/scope sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/status sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/summary sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/tags sh/datatype xsd/string}
                {sh/path deskops.onto/task-type sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/title sh/minCount 1 sh/maxCount 1 sh/datatype xsd/string}
                {sh/path deskops.onto/validation sh/datatype xsd/string}
                {sh/path deskops.onto/why sh/maxCount 1 sh/datatype xsd/string}]})
