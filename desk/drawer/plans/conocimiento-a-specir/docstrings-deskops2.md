# Docstrings de deskops2 que dicen a medias lo que hace la función

Fuente: capacidades-y-codigo.md (3644887c6). Cada línea: átomo → función de deskops2 y qué le falta al docstring según esa tabla.
Regla: el docstring describe solo lo que la función hace hoy. Si el átomo describe algo que la función no hace, eso NO va al docstring.

- `atom-add-task-from-yaml-rechaza-un-item-de-lista-que-yaml-leyo-como-dict` → `operations/flow.py:_read_yaml_source`; el rechazo no existe aquí (solo valida que sea un mapping): no lo dice
- `atom-al-llegar-una-nota-al-inbox-deskops-despierta-a-la-identidad-scion-del-desk-si-su-config-lo-pide` → `operations/mensajes.py:_wake_identity`: a medias (no dice que encola `wake-identity` ni el rc 3 del wake manual)
- `atom-atom-folder-axis-is-one-configurable-tag-namespace` → `operations/atomos.py:_atom_doc_path`: a medias (falta anidado por punto y el rechazo explícito; `reorganize` no existe en deskops2)
- `atom-atom-lifecycle-includes-validate-and-delete-with-inbound-reference-guard` → `operations/atomos.py:atoms_validate` y `atoms_delete`: a medias (no dicen crossroads de dominio ni `--force`)
- `atom-atom-lifecycle-is-complete-create-from-source-split-merge` → `operations/atomos.py:atoms_create` (lo dice), `atoms_merge` (a medias: falta preservar procedencia); split: sin código. Estado: a medias
- `atom-atomdoc-e-inboxnotedoc-ganan-conversation-ref-add-atom-message-send-y-list-atoms-aceptan-conv` → `operations/atomos.py:add_atom` y `list_atoms`: a medias (falta el formato `conv:<uuid>` o `#thread`; `message_send` no lo menciona)
- `atom-canonical-project-identity-resolves-through-a-shared-registry-resolver` → `operations/registro.py:_whoami` y `operations/_comun.py:_registry_entries`: a medias (no dice que lo comparte con el cruce de desks ni el fallo por duplicado)
- `atom-cross-desk-inbox-delivery-is-verifiable-and-acknowledgeable` → `operations/mensajes.py:message_send`, `message_ack`: a medias (el ack borra la nota y guarda el motivo: el átomo dice otra cosa; falta `verified`)
- `atom-desk-health-is-measured-by-cli-diagnostics` → `operations/mantenimiento.py:doctor`: a medias (dice detectar y reparar; no separa errores y alertas ni los códigos de salida)
- `atom-deskops-init-id-fija-la-project-identity-repo-whoami-set-la-cambia-por-cli-y-repo-register-avisa` → `operations/registro.py:repo_whoami`: a medias (no menciona `--set`; `init --id` y el aviso no existen)
- `atom-deskops-resuelve-documentos-por-los-selectores-de-sldb` → `documents.py:resolve`: a medias (dice exacto/`Tipo:id`/prefijo; usa `indexed_documents`, no `select_documents`)
- `atom-drawer-remove-retira-un-plan-entero-los-assets-de-un-issue-y-entradas-no-md-por-stem-y-registra-reas` → `operations/cajon.py:drawer_remove`: a medias (dice archivo, issue con assets y plan; falta stem de no-md, guarda de referencias, motivo)
- `atom-el-mcp-de-deskops-cubre-el-uso-diario-del-cli-y-deja-fuera-administracion-e-instalacion` → `surfaces/mcp.py:build_mcp`: a medias (una herramienta por función con `mcp`; no habla de uso diario vs administración ni de niveles)
- `atom-la-estructura-inicial-de-un-desk-se-declara-en-el-paquete-de-deskops-y-la-aplica-sldb` → `desk.py:init_desk`: a medias (idempotente; no dice que viene de la declaración ni de sldb)
- `atom-la-ficha-de-repo-del-registro-declara-owns-paths-y-owns-topics-y-deskops-owner-responde-el-dueno` → `operations/registro.py:owner`: a medias (dice que imprime el dueño; no `unowned` ni la config local)
- `atom-repo-register-accepts-explicit-path-and-registry-errors-name-the-fix` → `operations/registro.py:repo_register`: a medias (dice registrar; no dice la ruta explícita ni los errores accionables)
- `atom-self-generating-spec-derived-cli` → `surfaces/cli.py:build_app`: a medias (se deriva de las funciones de `operations`, no de los modelos: el mecanismo cambió)
- `atom-task-bundles-are-tracked-in-the-store-at-creation-time` → `operations/_comun.py:_create_doc` (crea dentro de `_store_tx`): a medias (dice "documento nuevo trackeado"; falta el deshacer y la tarea)
- `atom-operations-py-es-una-fachada-y-cada-artefacto-declara-su-forma-en-su-modelo` → `operations/interface.py` (docstring del módulo): a medias (dice que es la declaración de las operaciones; no habla de fachada ni de `id_pattern`/`status_default`)
