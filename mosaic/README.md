# Mosaic

Mosaic is a disk inventory viewer for macOS and Linux. The Vu program scans file metadata and draws an interactive treemap in your default browser. Files and their names stay on the machine.

## Build and run

From the root of this checkout, with Python 3 and a C compiler installed (Xcode Command Line Tools on a Mac), run

```sh
./mosaic/build.sh
./mosaic/mosaic
```

The first build bootstraps Vu if needed. The resulting executable includes the viewer. Pass a folder to limit the scan, for example `./mosaic/mosaic "$HOME/Downloads"`. With no argument it starts in your home folder. A Mac may ask for access to protected folders. On Linux, install xdg-open to launch the browser and gio for Trash.

## Measure discovery

```sh
./mosaic/mosaic --profile 10
./mosaic/mosaic --profile 10 "$HOME/Downloads"
```

This runs the same eight discovery workers with a time limit in whole seconds. It prints JSON with elapsed time, regular files and subfolders discovered, skipped entries and whether it finished early. The folder count excludes the starting directory and includes discovered folders whose contents may still be pending. The clock starts before traversal, excluding build and startup. Already issued filesystem calls and combining their results can delay the final report. A blocked call can take longer than the time limit. No viewer, server, file names or Trash operations are involved.

## Explore

- Click the arrow beside a folder to expand its children in the browser. Click the folder name to focus the map. The breadcrumb trail returns to any ancestor.
- **By type** groups files across the current subtree. Click a group heading to zoom into a type, then narrow it with the extension menu. Select a tile to reveal the file in the tree. **By folder** shows immediate children. **All files** sizes files across the subtree.
- **Largest files** searches within the current scope. The map shows up to 96 individual tiles per type in the overview and 240 in focused views. Remaining items are combined. Use the paged lists to reach smaller files and zero-byte files.
- Use + and − to zoom. Click the percentage to reset. Use the sun or moon to switch between the light and dark themes.
- Review the selected path before confirming a move to Trash. Only individual regular files can move. Mosaic checks identity and metadata first and refuses changes. Avoid moving files in directories other processes may be changing concurrently. Trash must be emptied separately to reclaim disk space.

Sizes are logical bytes per path. Hard links, clones, sparse files, cloud placeholders and compression can make these totals differ from physical storage. The scan excludes symlinks, special files, invalid UTF-8 names, common Trash folders and some virtual filesystems. It can cross mounted volumes. Avoid running as root.

Use the power button to quit. The viewer listens on a temporary loopback port using a random session key. Keep the launch URL private. Closing the tab leaves the local process running for up to 15 minutes after the last request.

## Development

Run from the repository root after building

```sh
python3 mosaic/test.py ./mosaic/mosaic
python3 mosaic/bench.py ./mosaic/mosaic
```

Tests use a disposable directory and an isolated Linux Trash. The benchmark creates 120,000 synthetic files by default and measures the local scan, ranking, folder navigation and searches. It excludes browser rendering. Set N and ROUNDS to change the workload. Pass a second executable to compare responses and timings.

The Vu source implements the scanner, rankings, treemap and app routes. The POSIX and Foundation adapters are in bridge.c. The build embeds ui.html in the executable. To package a local Mac app, run `python3 package.py icon.png ./mosaic` from this folder with Pillow installed and a 1024-pixel PNG exported from icon.svg. The packager can also accept a pair of Intel and Apple silicon Mach-O binaries for a universal build. It does not sign or notarize the app.
