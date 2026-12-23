# Setup report

Windows 11 Home, 23 December 2026.

| Tool | Found at the start | Now |
| --- | --- | --- |
| winget | Yes | Used for installs |
| Git | No | 2.56.1, installed |
| Node.js | No | 26.15.1, installed |
| Blender | No | 5.3.1, unpacked to `%USERPROFILE%\Tools\Blender` |
| GitHub CLI | No | 2.108.0, in `%USERPROFILE%\Tools\gh` |
| Claude Code plugin | | Ponytail 5.4.0, by request |

**Removed after the change to a web app:** Unity Editor, Unity Hub, the Unity plugin and its PATH entry. Two small locked leftovers may remain and are safe to delete: `%LOCALAPPDATA%\Unity` and `%APPDATA%\UnityHub`.

**Blocked:** Windows' application control refused to load the linter that came with the project template (oxlint). It was removed rather than worked around. TypeScript's checks still run on every build.

**Not needed:** Android tools, Xcode, a Mac, any paid service.
