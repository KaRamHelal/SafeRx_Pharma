# SafeRx Enterprise release checklist

1. Validate the checked-in Enterprise OpenAPI projection and component mirrors, and
   scan everything this repo actually ships (SDKs and the fern docs pages) for
   forbidden internal patterns and pre-2.0 candidate versions:
   `python scripts/release_preflight.py`. This also enforces release-version
   immutability: if `release/current.yaml`'s `release_version` matches an
   already-tagged `vX.Y.Z` release whose OpenAPI/component/manifest content has since
   changed, preflight fails until `release_version` is bumped — any regeneration or
   contract correction always ships under a new version, never silently overwriting
   a published one.
2. Verify generated SDK artifacts:
   `python scripts/generate_enterprise_sdks.py --check`.
3. Build the signing-aware Python, TypeScript, and C# artifacts.
4. Run contract, signing, closed-schema, and package tests.
5. Add a `## [X.Y.Z]` entry to `CHANGELOG.md` describing the release — `sdk-publish.yml`
   fails the publish if the tagged version has no matching entry. Then regenerate the
   Fern changelog docs page: `python scripts/render_fern_changelog.py`.
6. Confirm the live API availability state, security checks, documentation build, and
   release sign-off.
7. Only after every gate clears, select an immutable release version, tag it `vX.Y.Z`,
   and push the tag — `sdk-publish.yml` publishes all artifacts and creates the
   matching GitHub Release automatically.
8. After the publish, scan the bytes actually published to PyPI, npm and NuGet (wheels,
   tarballs and `.nupkg` including DLL strings) from the SafeRx-MIS checkout:
   `python tools/scan_published_artifacts.py --strict <downloaded wheel / tgz / nupkg ...>`.
   It must print nothing and exit 0; only then announce the release.

The current checked-in release is `4.0.1` (see `release/current.yaml`; the filename is
stable across releases, only its contents change). Publication is triggered only by a
`git tag v4.0.1` + push, or the `sdk-publish.yml` `workflow_dispatch` with
`version: 4.0.1`.

## Publishing (credentials)

`sdk-publish.yml` publishes all three registries. Run it by pushing a `vX.Y.Z` tag, or with
`gh workflow run sdk-publish.yml -R KaRamHelal/SafeRx_Pharma -f version=X.Y.Z`.

- **npm (`saferx-pharma-sdk`): trusted publishing only, with no token.**
  - The package's Trusted Publisher on npmjs.com (package Settings) is
    user `KaRamHelal`, repository `SafeRx_Pharma`, workflow `sdk-publish.yml`, and no
    environment.
  - The job's GitHub `id-token` is exchanged for a one-time publish credential, and npm
    attaches signed provenance.
  - Do not add an npm token to the workflow or to Fern; npm is retiring tokens that bypass
    2FA. If a publish fails with `OIDC token exchange error - package not found`, the
    Trusted Publisher's four values no longer match this repository or workflow file
    (renaming either breaks it).
- **PyPI (`saferx-pharma`)** publishes with the `PYPI_TOKEN` repository secret.
- **NuGet (`SafeRx`)** publishes via NuGet Trusted Publishing (OIDC through
  `NuGet/login@v1` for user `SafeRx`), with no static NuGet API key secret.
- Fern builds the docs site only (`docs-publish.yml`). SDK generation and
  publishing are owned solely by `scripts/generate_enterprise_sdks.py` and
  `.github/workflows/sdk-publish.yml`.
