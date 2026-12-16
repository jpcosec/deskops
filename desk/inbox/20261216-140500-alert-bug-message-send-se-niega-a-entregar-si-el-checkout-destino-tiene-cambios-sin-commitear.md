---
kind: alert
sender_project: antonia-lab
target_project: deskops
created_at: '2026-12-16T14:05:00'
status: open
ack_reason: ''
---

# Bug (otra vez): `message send` se niega a entregar si el checkout destino tiene cambios sin commitear

Escrita a mano por orden de JP (16-12), porque la CLI no la deja entregar.

**Qué pasó.** Desde antonia-lab corrí `deskops message send --to deskops --kind suggestion ...`. Falló las cinco veces con:

> Error: message send: no se escribió la nota en el checkout destino /home/jp/proyectos/SLDB_1/deskops: tiene sin commitear lo que esta entrega toca (p. ej. 'D desk/inbox/20261019-112931-suggestion-...md'); commitea o descarta esos cambios antes de enviar.

La otra sesión que trabajaba en deskops estaba retirando notas viejas del inbox, sin commitear todavía. Mi nota era un archivo nuevo, con nombre propio. No chocaba con nada de eso.

**Por qué es un bug.** Dejar una nota en el inbox de otro repo tiene que funcionar siempre: es el canal entre desks. Que otra sesión tenga cambios en curso en `desk/inbox/` no es motivo para rechazar un archivo nuevo que no toca los suyos. Hoy el remitente queda bloqueado y termina rodeando la CLI (worktree aparte, nota a mano), justo lo que la herramienta debería evitar. JP dice que esto ya se había reportado antes.

**Esperado.** `message send --to <repo>` escribe la nota nueva en el inbox destino aunque haya cambios sin commitear en otras rutas, incluidas otras notas del inbox. Commitea solo su propio archivo (y lo que la entrega realmente toque, como el registro en el store) con la ruta explícita, sin arrastrar lo ajeno. Si de verdad choca con un archivo que la entrega va a modificar, entrega igual a una cola, por ejemplo una carpeta de entrada pendiente, y la integra cuando el checkout quede limpio, en vez de fallar.

**Cómo reproducir.** En el repo destino, borra una nota cualquiera de `desk/inbox/` sin commitear. Desde otro repo, corre `deskops message send "x" --to <destino>`.
