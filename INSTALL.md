# Installation
**Windows x64 + Python 3.14.** This is a developer preview.

Option A: if you have an offline copy prepared from this exact source release with the three pinned wheels and notices, extract it and run Install.cmd; then run Open.cmd. The public source archive does not bundle wheels.

Option B: to install from the repository source, first obtain the pinned Windows wheels. On a Windows x64 computer with Python 3.14, you may explicitly download them from PyPI:
    py -3.14 -m pip download --only-binary=:all: --require-hashes --dest wheelhouse -r requirements.lock
This is the only optional network step; it downloads dependencies, not project data. For offline installation, prepare the wheelhouse on a compatible connected machine and transfer only the pinned wheels. Install.cmd uses only this local directory and checks all pinned hashes. The source folder and the wheelhouse must be from the same release.

Use Open.cmd to launch the UI. Keep local context databases, workspaces, grant files, identities and exports outside source control; never add them to the repository. Before updating, back up the application workspace and context database, then install to a fresh folder. You can restore the old folder to roll back. No automatic updates or migration guarantees.

## Agent-only bridge
If you only need scoped context tools (no UI or encrypted exchange), the bridge and its two tools use Python's standard library. Follow HARNESS-INTEGRATION.md, then run `python test_portable_context_bridge.py`. No wheel download or network listener is needed for this path. Full app installation remains as above.
