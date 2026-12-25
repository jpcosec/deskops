# Recibos de owner pendientes de 6 ADRs

**Qué pasa:** `deskops doctor` falla con 6 errores `rules/rule-adr-owner-receipt`. Cada ADR necesita un recibo de owner aceptado, y solo el owner (tú) puede aceptarlo. Los 6 recibos existen y están en `pending`.

| ADR | Recibo |
|---|---|
| `atom-el-mecanismo-de-notaciones-queda-en-sldb-y-su-contenido-pasa-a-specir` | `review-atom-el-mecanismo-de-notaciones-queda-en-sldb-y-su-contenido-pasa-a-specir-owner-1` |
| `atom-la-superficie-es-un-contrato-de-editores-texto-y-grafo-son-sus-dos-casos` | `review-atom-la-superficie-es-un-contrato-de-editores-texto-y-grafo-son-sus-dos-casos-owner-1` |
| `atom-pron-queda-archivado-y-la-puerta-al-store-es-la-api-de-sldb` | `review-atom-pron-queda-archivado-y-la-puerta-al-store-es-la-api-de-sldb-owner-1` |
| `atom-sldb-absorbe-kgdb-un-sustrato-con-dos-capas-internas` | `review-atom-sldb-absorbe-kgdb-un-sustrato-con-dos-capas-internas-owner-1` |
| `atom-specir-cumple-capacidades-no-reproduce-el-codigo-de-spec2viz` | `review-atom-specir-cumple-capacidades-no-reproduce-el-codigo-de-spec2viz-owner-1` |
| `atom-una-taxonomia-de-comandos-servida-por-fastmcp` | `review-atom-una-taxonomia-de-comandos-servida-por-fastmcp-owner-1` |

**Qué hacer, por cada ADR que apruebes:**

```bash
deskops review dispose <recibo> --verdict accepted --reason "<por qué>"
```

Si rechazas uno, usa `--verdict rejected` y el ADR sigue fallando en doctor hasta que se corrija.

**No tiene que ver con el enrutado de modelos:** estos errores ya estaban antes.
