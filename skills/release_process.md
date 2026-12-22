# Release Process

## Build

The distributable is a single-file Windows executable, built with PyInstaller via a GitHub Actions workflow. The `.spec` file is auto-generated at build time and is covered by `.gitignore` — it isn't meant to be hand-maintained or committed.

The workflow builds from the `DSR\` folder (updated from the old `CockpitRandomizer\` path as part of the v3.0.0 rename). If a workflow run is referencing the old path, that's a regression, not a valid alternate config.

## Version check mechanism

The app compares a `version.txt` next to the EXE against a `version.txt` inside the DSR scripts directory, using plain string equality — not semver parsing. Any release needs `version.txt` kept in sync with the actual tag; the comparison won't catch a "newer-but-differently-formatted" mismatch on its own.

## Publishing and corrections

1. Set `version.txt`, update the fallback version and prepare `release-notes/v<version>.md`. Check that the notes and package correspond to the same commit.
2. Run the offline tests and check the workflow. A workflow change on `main` runs the Windows build without publishing. Keep every action pinned to its full commit SHA.
3. After release approval, create an annotated `v<version>` tag on the verified commit and push only that tag. Authenticate with Git Credential Manager or GitHub CLI. Keep credentials out of URLs and scripts.
4. The read-only Windows job builds the ZIP. A separate Linux job downloads the bundle from that run and checks its SHA-256 before publishing. Only the tag job can write releases. GitHub CLI attaches the ZIP to a draft before publication. Suffixes such as `-beta.2` produce prereleases and preserve the stable Latest release.
5. Check the release status, asset digest and source archive. If a run fails, inspect its logs and any remaining draft before retrying. Re-run a transient failure on the original tag only after checking that no release was published.

Keep published tags and release assets intact. For code or package corrections, bump the version and use a new tag. Avoid deleting, moving or reusing release tags.

## Known regression to guard against

`copy_lua_files()` must copy both `.lua` **and** `.json` files to the install directory. An earlier version only copied `.lua`, which produced "No metadata found" errors at runtime because the JSON — the actual source the app reads settings from — was missing on the target machine. Fixed in v3.0.0. If this function is touched again, check that both extensions are still included.
