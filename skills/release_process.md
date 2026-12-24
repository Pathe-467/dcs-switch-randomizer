# Release Process

## Choosing a version

Use [Semantic Versioning](https://semver.org/) for DSR releases. Judge compatibility
against the last stable release. For DSR this includes saved aircraft selections,
profile settings, exported backups and the documented DCS integration. An automatic
migration that preserves those settings and workflows can remain compatible.

| Change since the last stable release | Version to choose | Example after 3.1.0 |
| --- | --- | --- |
| Compatible fixes only, including incorrect cockpit mappings | Patch | `3.1.1` |
| Compatible features or new aircraft profiles | Minor | `3.2.0` |
| Breaking change, such as dropping support for the previous backup format without migration | Major | `4.0.0` |

Choose the highest applicable change in the batch. Group related work into
one release. Routine commits and local experiments can keep the current
version until a new build is ready to distribute.

For a stable target such as `3.1.0`, use `3.1.0-beta.6` for another test
build after `beta.5` if needed. Once the feature set is complete, use
`3.1.0-rc.1` for final validation. Increment the suffix for each additional
published build at that stage. After validation, publish `3.1.0` without a
suffix. Each stage is a separate release decision.

GitHub releases and DCS User Files submissions are separate. Keep published
GitHub versions in sequence even before the first DCS community announcement.
Use the same version for the same package on both sites.

## Build

The distributable is a single-file Windows executable, built with PyInstaller via a GitHub Actions workflow. The `.spec` file is auto-generated at build time and is covered by `.gitignore` — it isn't meant to be hand-maintained or committed.

The workflow builds from the `DSR\` folder (updated from the old `CockpitRandomizer\` path as part of the v3.0.0 rename). If a workflow run is referencing the old path, that's a regression, not a valid alternate config.

## Version check mechanism

The app compares a `version.txt` next to the EXE against a `version.txt` inside the DSR scripts directory, using plain string equality — not semver parsing. Any release needs `version.txt` kept in sync with the actual tag; the comparison won't catch a "newer-but-differently-formatted" mismatch on its own.

## Publishing and corrections

1. Choose the version using the policy above and check existing tags. Set `version.txt` and `APP_VERSION_FALLBACK` without the leading `v`. Update the README and prepare `release-notes/v<version>.md`. Check that the notes and package correspond to the same commit.
2. Run the offline tests and check the workflow. A workflow change on `main` runs the Windows build without publishing. Keep every action pinned to its full commit SHA.
3. After release approval, create an annotated `v<version>` tag on the verified commit and push only that tag. Authenticate with Git Credential Manager or GitHub CLI. Keep credentials out of URLs and scripts.
4. The read-only Windows job builds the ZIP. A separate Linux job downloads the bundle from that run and checks its SHA-256 before publishing. Only the tag job can write releases. GitHub CLI attaches the ZIP to a draft before publication. Suffixes such as `-beta.2` produce prereleases and preserve the stable Latest release.
5. Check the release status, asset digest and source archive. If a run fails, inspect its logs and any remaining draft before retrying. Re-run a transient failure on the original tag only after checking that no release was published.

Keep published tags and release assets intact. For code or package corrections, bump the version and use a new tag. Avoid deleting, moving or reusing release tags.

## Known regression to guard against

`copy_lua_files()` must copy both `.lua` **and** `.json` files to the install directory. An earlier version only copied `.lua`, which produced "No metadata found" errors at runtime because the JSON — the actual source the app reads settings from — was missing on the target machine. Fixed in v3.0.0. If this function is touched again, check that both extensions are still included.
