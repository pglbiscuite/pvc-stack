# Installing a skill

Read this file when a write into `.claude/` is refused, when the build adds a hook, or when the new folder replaces an old one.

- When a write into `.claude/` is refused, do not reach it another way, such as a shell move. Stage the finished folder in the project under its final name, for example `staged/<name>/`, and give the install command for this project's state, in bash and in PowerShell:

  ```
  mkdir -p .claude/skills && mv staged/<name> .claude/skills/ && rmdir staged
  New-Item -ItemType Directory -Force .claude\skills | Out-Null; Move-Item staged\<name> .claude\skills\; if ($?) { Remove-Item staged }
  ```

- For a hook, stage its settings entry and its script as well. When `.claude/settings.json` exists, tell the user to merge the entry into that file and never to copy a file over it.
- When the new folder replaces an old one, move the old one aside, move the new one in, and delete the old one last. Stop at a failed step: chain with `&&` in bash and with `if ($?) { ... }` in PowerShell.
