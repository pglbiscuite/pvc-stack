# Requirements: pvc-claude-md

Nothing to install: this skill needs only Claude Code itself.

Optional: git. With git, the audit starts its search at the repository root, unless that root is the home folder, a folder above it or a root, it leaves out instruction files that git ignores in a subfolder, such as a virtual environment, and the skill checks that git ignores `CLAUDE.local.md` before it writes there. Without git, the search starts at the working folder, the report says that ignored files could not be told apart, and the skill proposes the `.gitignore` line anyway.
