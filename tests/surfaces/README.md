# tests/surfaces — contrato de superficies

Esta carpeta lleva los tests del contrato de superficies: el CLI y el MCP
llegan a la misma operación y deben comportarse igual.

Los once archivos heredados de la suite vieja (cierre de `../RETIRO.md`, décimo
tramo) ejercitan la CLI (`deskops.surfaces.cli.main`) como caja negra o en
proceso y viven aquí intactos; cuando el servidor MCP en proceso exista, aquí
van además los tests que ejercitan la misma operación por ambas superficies.
La convención general está en `../README.md`.
