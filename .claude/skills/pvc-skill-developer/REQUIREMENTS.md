# Requirements: pvc-skill-developer

The skill itself needs only Claude Code.

Its bundled validator, `scripts/validate_skill.py`, needs Python 3.9 or later and nothing else. It uses PyYAML when that package is already there, and its own YAML reader when it is not. Use `python` where `python3` is not found.
