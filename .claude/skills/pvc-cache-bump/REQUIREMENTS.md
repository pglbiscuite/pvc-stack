# Requirements: pvc-cache-bump

- Claude Code, to run the skill.
- Python 3.9 or later, for the bundled script `scripts/cache_bump.py` and its tests. Claude runs `python3`, or `python` on a system with no `python3`, or `py -3` on Windows when neither is there.
- Nothing to install. The script and the tests use the Python standard library only.
- No network access and no account.

The script has code for Windows, macOS and Linux. Its tests ran on Windows with Python 3.13. They have not run on macOS, on Linux or on Python 3.9 yet.
