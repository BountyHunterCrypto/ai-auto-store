# Rules
- cd /d with a normalised absolute path. Never a path ending in \..
- After a failed command, echo %CD% before retrying.
- Secrets live in gh secrets. Never commit .env or keys.
- State lives in state/*.json and is committed by the workflow. Never delete state/.
- Do not add dependencies beyond `requests`.
- The budget gate is load-bearing. Do not bypass it.
- Work only from %LOCALAPPDATA%\ai-auto-store. It is the repo root.
- Every command starts with cd /d "%LOCALAPPDATA%\ai-auto-store" & unless already there.
- Never start a command with a backslash.

- The runner commits on every green run. Always git fetch origin and git pull --rebase origin master before any push. A rejected push is expected, not an error.
