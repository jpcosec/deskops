(ns deskops.readers
  "Deskops Ring 3 readers and operational views over `deskops.onto`.
   Extracts facts from `desk/` Markdown artifacts and links them to `deskops.onto` classes."
  {:iri "urn:kimun:pkg:deskops:readers:" :how :declared :by "deskops"}
  (:require [deskops.onto :as onto]
            [vocab.rdf :as rdf]))

;; ---------------------------------------------------------------------------
;; Relations observed by deskops Markdown readers

(relation isa "A es de la clase B.")
(relation tagged "A lleva la etiqueta B.")
(relation titled "A se titula B.")
(relation answers "A responde la pregunta B (five_wh_one_plus).")
(relation has-status "A esta en el estado B.")
(relation depends-on "A no puede cerrarse antes que B.")
(relation uses "A se apoya en el atomo B.")
(relation has-pill "La tarea A lleva la pill B.")
(relation at-node "La tarea A esta en el nodo B del ritual.")
(relation has-type "La tarea A es del tipo B.")
(relation touches "A toca el archivo B.")
(relation materializes "El atomo A se materializa en B.")
(relation target-kind "El contrato A materializa en una cosa de tipo B.")
(relation contract-for "El contrato A materializa el atomo B.")
(relation has-owner-repo "La tarea A pertenece al repositorio B.")
(relation has-node-role "La tarea A tiene el papel B en su arbol de tareas.")
(relation has-requires "A requiere B.")
(relation has-parent-id "A es hija de B.")
(relation has-children "A tiene por hija a B.")
(relation has-kind "A es del tipo (kind) B.")
(relation has-sender-project "La nota A la envia el proyecto B.")
(relation has-target-project "La nota A va al proyecto B.")
(relation has-acknowledged-by "La nota A fue acusada por B.")
(relation has-subject "A trata sobre B.")
(relation has-severity "La regla A tiene severidad B.")
(relation has-moment "La regla A se evalua en el momento B.")
(relation relation-source "La relacion A parte de B.")
(relation relation-target "La relacion A llega a B.")
(relation relation-type "La relacion A es del tipo B.")
(relation has-name "A se llama B.")
(relation has-direction "La relacion A tiene direccion B.")
(relation has-cardinality "La relacion A tiene cardinalidad B.")
(relation has-axis "La relacion A esta en el eje B.")
(relation has-source-types "La relacion A admite como origen el tipo B.")
(relation has-target-types "La relacion A admite como destino el tipo B.")
(relation has-path "A esta en la ruta B.")
(relation has-fact "La review A trata el hecho B.")
(relation has-engine "A usa el motor B.")
(relation has-actor "A la hizo el actor B.")
(relation has-verdict "La review A tiene el veredicto B.")
(relation has-model "El rol A usa el modelo B.")
(relation has-fallback-models "El rol A tiene de reserva el modelo B.")
(relation has-tools "El rol A puede usar la herramienta B.")
(relation has-system-prompt-mode "A tiene el modo de prompt de sistema B.")
(relation has-default-context "El rol A parte con el contexto B.")
(relation has-binary "El runtime A ejecuta el binario B.")
(relation has-model-flag "El runtime A pasa el modelo con B.")
(relation has-fallback-models-flag "El runtime A pasa los modelos de reserva con B.")
(relation has-fallback-models-join "El runtime A une los modelos de reserva con B.")
(relation has-tools-flag "El runtime A pasa las herramientas con B.")
(relation has-tools-join "El runtime A une las herramientas con B.")
(relation has-system-prompt-flag "El runtime A pasa el prompt de sistema con B.")
(relation has-system-prompt-delivery "El runtime A entrega el prompt de sistema por B.")
(relation has-session-flag "El runtime A retoma sesion con B.")
(relation has-extra-args "El runtime A pasa el argumento B.")
(relation has-scope "El tablero A es del ambito B.")
(relation has-tasks "El tablero A lista la tarea B.")
(relation has-unsupported-role-fields "El runtime A no soporta el campo de rol B.")
(relation cites "La tarea A cita la referencia B (campo references).")
(relation inherits-from "La tarea A hereda criterios de la tarea B.")
(relation has-pills "El tablero A lista la pill B.")
(relation has-rituals "El tablero A lista el ritual B.")
(relation adr-supersedes "La decision A reemplaza entera a la decision B.")
(relation adr-partially-supersedes "La decision A reemplaza una seccion de la decision B.")
(relation has-section "El documento A tiene la seccion de ruta B (titulos unidos por /).")
(relation run-of-task "La corrida A ejecuto la tarea B.")
(relation run-by-role "La corrida A la despacho el rol B.")
(relation has-outcome "La corrida A termino con el resultado B.")
(relation has-notation "La vista A usa la notacion B.")
(relation has-subject-ref "La review A revisa el nodo de plan B.")
(relation task-activates "El ritual A pasa la tarea al ritual B (activar).")
(relation task-completes "El ritual A cierra la tarea en el ritual B.")
(relation task-hands-to-closeout "El ritual A entrega la tarea al cierre en el ritual B.")
(relation task-returns-to-execution "El ritual A devuelve la tarea a ejecucion en el ritual B.")
(relation supersedes "La decision A reemplaza (entera o una seccion) a la decision B.")

;; ---------------------------------------------------------------------------
;; Pure normalization helpers for Markdown frontmatter

(defn ref-id [v]
  (if-let [m (re-matches #"(?:doc:)?[A-Z][A-Za-z0-9]*:([^@\s]+)(?:@sha256:[0-9a-fA-F]+)?" (str v))]
    (second m)
    (str v)))

(defn basename [path]
  (let [n (last (clojure.string/split (str path) #"/"))]
    (if (clojure.string/ends-with? n ".md") (subs n 0 (- (count n) 3)) n)))

(defn vals-of [f k]
  (let [v (get f k)]
    (cond (string? v) (if (clojure.string/blank? v) [] [v])
          (sequential? v) (filter #(and (string? %) (not (clojure.string/blank? %))) v)
          :else [])))

(defn term [v] (symbol (ref-id v)))

(defmacro each [rel id f k]
  `(doseq [v# (~'vals-of ~f ~k)] (~rel ~id (~'term v#))))

(defn edge! [rt a b]
  (case rt
    "task_activates" (task-activates a b)
    "task_completes" (task-completes a b)
    "task_hands_to_closeout" (task-hands-to-closeout a b)
    "task_returns_to_execution" (task-returns-to-execution a b)
    "supersedes" (supersedes a b)
    nil))

;; ---------------------------------------------------------------------------
;; Operational views

(def-view desk-board
  "Desk Board neighborhood over tasks, pills, and rituals."
  {:focus "board-001" :depth 2 :direction :out})

(def-view desk-tasks
  "Task hierarchy and workflow connections across the desk."
  {:hierarchy "task"})

;; ---------------------------------------------------------------------------
;; Markdown document readers bridging `desk/` files to `deskops.onto`

(reading (files "desk/atoms/**/*.md")
  (fn [doc]
    (when-let [f (:front doc)]
      (let [id (term (get f "id"))]
        (cond (= "atom.adr" (get f "atom_type"))
              (do (isa id AtomAdr) (rdf/type id deskops.onto/AtomAdrDoc))
              (clojure.string/starts-with? (basename (:path doc)) "crossroad-")
              (do (isa id Crossroad) (rdf/type id deskops.onto/CrossroadDoc))
              :else
              (do (isa id Atom) (rdf/type id deskops.onto/AtomDoc)))
        (each adr-supersedes id f "supersedes")
        (each adr-partially-supersedes id f "partial_supersedes")
        (when (seq (get f "title")) (titled id (get f "title")))
        (each answers id f "five_wh_one_plus")
        (each tagged id f "tags")))))

(reading (files "desk/tasks/Board.md")
  (fn [doc]
    (when-let [f (:front doc)]
      (let [id (term (get f "id"))]
        (isa id Board)
        (rdf/type id deskops.onto/BoardDoc)
        (each has-scope id f "scope")
        (each tagged id f "tags")
        (doseq [p (vals-of f "tasks")]
          (has-tasks id (symbol (basename p))))
        (doseq [p (vals-of f "pills")]
          (has-pills id (symbol (basename p))))
        (doseq [p (vals-of f "rituals")]
          (has-rituals id (symbol (basename p))))))))

(reading (files "desk/contexts/**/*.md")
  (fn [doc]
    (when-let [f (:front doc)]
      (let [id (term (get f "id"))]
        (isa id Pill)
        (rdf/type id deskops.onto/PillDoc)
        (each tagged id f "tags")))))

(reading (files "desk/drawer/tasks/**/*.md")
  (fn [doc]
    (when-let [f (:front doc)]
      (let [id (term (get f "id"))]
        (isa id DrawerTask)
        (rdf/type id deskops.onto/TaskDoc)
        (each has-status id f "status")
        (each has-owner-repo id f "owner_repo")
        (each has-node-role id f "node_role")
        (each has-requires id f "requires")
        (each has-parent-id id f "parent_id")
        (each has-children id f "children")
        (each at-node id f "current_node")
        (each has-type id f "task_type")
        (each depends-on id f "depends_on")
        (each uses id f "atoms")
        (each has-pill id f "pills")
        (each touches id f "files")
        (each tagged id f "tags")))))

(reading (files "desk/inbox/**/*.md")
  (fn [doc]
    (when-let [f (:front doc)]
      (let [id (symbol (basename (:path doc)))]
        (isa id InboxNote)
        (rdf/type id deskops.onto/InboxNoteDoc)
        (each has-kind id f "kind")
        (each has-sender-project id f "sender_project")
        (each has-target-project id f "target_project")
        (each has-status id f "status")
        (each has-acknowledged-by id f "acknowledged_by")
        (each tagged id f "tags")))))

(defn read-lifecycle-doc [doc]
  (when-let [f (:front doc)]
    (let [id (symbol (basename (:path doc)))]
      (cond
        (contains? f "source_id")
        (do (isa id LifecycleRelation)
            (each relation-source id f "source_id")
            (each relation-target id f "target_id")
            (each relation-type id f "relation_type")
            (edge! (get f "relation_type") (term (get f "source_id")) (term (get f "target_id")))
            (each tagged id f "tags"))

        (and (contains? f "name") (contains? f "direction"))
        (let [rid (symbol (get f "name"))]
          (isa rid RelationType)
          (each has-direction rid f "direction")
          (each has-cardinality rid f "cardinality")
          (each has-axis rid f "axis")
          (each has-source-types rid f "source_types")
          (each has-target-types rid f "target_types"))

        :else
        (do (isa id LifecycleRule)
            (each has-subject id f "subject")
            (each has-severity id f "severity")
            (each has-moment id f "moment")
            (each tagged id f "tags"))))))

(reading (files "desk/lifecycle/**/*.md") read-lifecycle-doc)
(reading (files "desk/supersessions/**/*.md") read-lifecycle-doc)
(reading (files "sldb/relation_types/*.md") read-lifecycle-doc)

(reading (files "desk/materializations/**/*.md")
  (fn [doc]
    (when-let [f (:front doc)]
      (let [id (term (get f "id"))]
        (isa id Materialization)
        (rdf/type id deskops.onto/MaterializationContractDoc)
        (when (seq (get f "title")) (titled id (get f "title")))
        (each target-kind id f "target_kind")
        (doseq [a (vals-of f "source_atoms")]
          (contract-for id (term a))
          (when (seq (get f "target_identity"))
            (materializes (term a) (term (get f "target_identity")))))
        (each tagged id f "tags")))))

(reading (files "desk/registry/**/*.md")
  (fn [doc]
    (when-let [f (:front doc)]
      (let [id (term (get f "id"))]
        (isa id Repository)
        (rdf/type id deskops.onto/RepositoryDoc)
        (each has-path id f "path")
        (each has-status id f "status")
        (each tagged id f "tags")))))

(reading (files "desk/reviews/**/*.md")
  (fn [doc]
    (when-let [f (:front doc)]
      (let [id (term (get f "id"))]
        (isa id Review)
        (rdf/type id deskops.onto/ReviewDoc)
        (each has-kind id f "kind")
        (each has-fact id f "fact")
        (each has-subject id f "subject")
        (each has-subject-ref id f "subject_ref")
        (each has-engine id f "engine")
        (each has-actor id f "actor")
        (each has-verdict id f "verdict")
        (each tagged id f "tags")))))

(reading (files "desk/rituals/**/*.md")
  (fn [doc]
    (when-let [f (:front doc)]
      (let [id (term (get f "id"))]
        (isa id Ritual)
        (rdf/type id deskops.onto/RitualDoc)
        (each tagged id f "tags")))))

(reading (files "desk/roles/**/*.md")
  (fn [doc]
    (when-let [f (:front doc)]
      (let [id (term (get f "id"))]
        (isa id Role)
        (rdf/type id deskops.onto/RoleDoc)
        (each has-name id f "name")
        (each has-kind id f "kind")
        (each has-model id f "model")
        (each has-fallback-models id f "fallback_models")
        (each has-tools id f "tools")
        (each has-system-prompt-mode id f "system_prompt_mode")
        (each has-default-context id f "default_context")
        (each tagged id f "tags")))))

(reading (files "runs/subagents/**/run.md")
  (fn [doc]
    (when-let [f (:front doc)]
      (let [id (term (get f "id"))]
        (isa id Run)
        (rdf/type id deskops.onto/RunDoc)
        (each run-of-task id f "task_id")
        (each run-by-role id f "role_id")
        (each has-kind id f "kind")
        (each has-outcome id f "outcome")
        (each tagged id f "tags")))))

(reading (files "desk/runtimes/**/*.md")
  (fn [doc]
    (when-let [f (:front doc)]
      (let [id (term (get f "id"))]
        (isa id Runtime)
        (rdf/type id deskops.onto/RuntimeProfileDoc)
        (each has-status id f "status")
        (each has-kind id f "kind")
        (each has-binary id f "binary")
        (each has-model-flag id f "model_flag")
        (each has-fallback-models-flag id f "fallback_models_flag")
        (each has-fallback-models-join id f "fallback_models_join")
        (each has-tools-flag id f "tools_flag")
        (each has-tools-join id f "tools_join")
        (each has-system-prompt-flag id f "system_prompt_flag")
        (each has-system-prompt-delivery id f "system_prompt_delivery")
        (each has-session-flag id f "session_flag")
        (each has-extra-args id f "extra_args")
        (each has-unsupported-role-fields id f "unsupported_role_fields")
        (each tagged id f "tags")))))

(defn read-sections [doc]
  (let [f (:front doc)
        id (if (and f (string? (get f "id")) (not (clojure.string/blank? (get f "id"))))
             (term (get f "id"))
             (symbol (basename (:path doc))))]
    (doseq [s (:sections doc)]
      (when-not (clojure.string/blank? (:title s))
        (has-section id (clojure.string/join " > " (:path s)))))))

(reading (files "desk/**/*.md") read-sections)
(reading (files "runs/subagents/**/run.md") read-sections)
(reading (files "deskops/data/views/*.md") read-sections)
(reading (files "sldb/relation_types/*.md") read-sections)

(reading (files "desk/tasks/**/task-*.md")
  (fn [doc]
    (when-let [f (:front doc)]
      (let [id (term (get f "id"))]
        (isa id Task)
        (rdf/type id deskops.onto/TaskDoc)
        (each has-status id f "status")
        (each at-node id f "current_node")
        (each has-type id f "task_type")
        (each depends-on id f "depends_on")
        (each uses id f "atoms")
        (each has-pill id f "pills")
        (each touches id f "files")
        (each inherits-from id f "inherits_from")
        (doseq [v (vals-of f "references")] (cites id v))
        (each tagged id f "tags")))))

(reading (files "deskops/data/views/*.md")
  (fn [doc]
    (when-let [f (:front doc)]
      (let [id (term (get f "id"))]
        (isa id View)
        (each has-notation id f "notation")
        (each tagged id f "tags")))))
