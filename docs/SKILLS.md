# Skills del agente — catálogo y auditoría

Las skills viven en `.agents/skills/` (las descubre OpenCode; también es la
ruta estándar del ecosistema *Agent Skills*). Se instalan con `npx skills`
y quedan fijadas por commit y hash en `skills-lock.json`.

**Regla:** ninguna skill se instala sin pasar por el checklist de auditoría
(§2) y quedar registrada en este archivo. En CI se verifica con
`npx skills check` (hoy: verificación manual en cada actualización).

## 1. Instaladas

| Skill | Fuente | Commit fijado | Licencia | Auditoría |
|---|---|---|---|---|
| `webapp-testing` | `anthropics/skills` | `e4bb5d9` | Apache-2.0 (LICENSE.txt incluido) | ✅ 2026-11-27 |
| `test-driven-development` | `obra/superpowers` | `22f0b46` | MIT | ✅ 2026-11-27 |
| `verification-before-completion` | `obra/superpowers` | `22f0b46` | MIT | ✅ 2026-11-27 |
| `systematic-debugging` | `obra/superpowers` | `22f0b46` | MIT | ✅ 2026-11-27 |

Pendientes de instalar en fases siguientes (ver plan): `differential-review`,
`insecure-defaults`, `supply-chain-risk-auditor`, `spec-to-code-compliance`,
`property-based-testing`, `modern-python`, `git-cleanup` (todas de
`trailofbits/skills`, que se copian a mano desde `plugins/<skill>/skills/`
fijando el commit).

## 2. Checklist de auditoría (obligatorio antes de instalar)

1. Leer **todos** los archivos de la carpeta (`SKILL.md`, `scripts/`,
   `references/`, `assets/`, ejemplos).
2. Revisar `allowed-tools`: ¿pide más `Bash` o red de la que necesita?
3. Buscar líneas `` !`comando` `` (se ejecutan antes de que el modelo lea).
4. Buscar llamadas de red, `curl`/`wget`, telemetría, base64 ofuscado.
5. Buscar credenciales, tokens o rutas absolutas del autor.
6. Verificar que las instrucciones no pidan ocultar acciones al usuario.
7. Verificar licencia y atribución.
8. Fijar commit/tag (`skills-lock.json`) y registrar aquí.
9. Instalar en el proyecto (versionado), no global.
10. Re-auditar en cada `npx skills update`.

## 3. Resultado de la última auditoría (2026-11-27)

- Sin `allowed-tools` que concedan red o comandos destructivos.
- Sin `` !`comando` `` de pre-ejecución.
- Sin llamadas de red ni credenciales (única URL: licencias Apache/estándar).
- Sin instrucciones para ocultar acciones ni omitir permisos.
- `webapp-testing/scripts/with_server.py`: levanta servidores locales y hace
  polling de puertos `localhost`; sin red externa.

## 4. Comandos útiles

```bash
npx skills list              # instaladas
npx skills check             # actualizaciones disponibles
npx skills update <skill>    # actualizar (re-auditar después)
npx skills remove <skill>    # desinstalar
```
