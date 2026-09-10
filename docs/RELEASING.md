# Personal fork releases

Download installers from https://github.com/leowzz/Dayflow/releases. This fork has no automatic updater. It retains the original bundle ID and local data directory for compatibility. Quit the official app before replacing `/Applications/Dayflow.app`; keep `~/Library/Application Support/Dayflow` and your preferences. Screen recording and Keychain access may need approval again because the signing identity changes.

## Commands

- `make check`: verify version metadata and release transaction tests.
- `make test`: build and run macOS unit tests.
- `make build`: build an Apple Silicon (arm64) Release app and embedded CLI.
- `make package`: sign the app and DMG using `APPLE_SIGNING_IDENTITY`.
- `make release`: increment the patch version, commit metadata, create an annotated tag locally.
- `make release V=v3.0.0`: choose an explicit increasing version.

`.env` is tracked and contains only `version=vMAJOR.MINOR.PATCH`, never credentials. The release script synchronizes `.env.example`, Xcode marketing/build versions, and Info.plist. It requires a clean worktree and does not push. Publish deliberately:

```sh
make release
git push origin HEAD
git push origin v2.4.6  # use the tag just created
```

Every `v*` tag runs checks, builds an Apple Silicon macOS 14+ app, signs and verifies the app and DMG, checks the arm64 architecture, then publishes a GitHub Release with a SHA-256 checksum. A manual Release workflow run must select an existing version tag. CI also runs on main and pull requests without signing secrets.

The compiled app is retained as a `dayflow-compiled-arm64` Actions artifact for three days, before certificate import and packaging. For packaging diagnostics, extract it to `build/Build/Products/Release/` at the matching version and run `bash scripts/release_dmg.sh` with a signing identity. This reuses the compiled app; `make package` builds first.

## Signing

The persistent, dedicated self-signed certificate is stored outside the repository at `~/.config/dayflow/signing/`, with directory mode 700 and secret files mode 600. Back up this directory securely; reusing the certificate keeps future releases under the same identity. It is not an Apple Developer ID certificate and does not provide notarization or automatic Gatekeeper trust.

The repository requires three GitHub Actions secrets:

- `APPLE_CERTIFICATE`: base64-encoded PKCS#12 certificate and private key.
- `APPLE_CERTIFICATE_PASSWORD`: its export password.
- `APPLE_SIGNING_IDENTITY`: the certificate common name.

`scripts/prepare-macos-signing.sh` imports them into an ephemeral runner keychain, trusts the self-signed certificate for code signing, and the workflow deletes that keychain after packaging. No upstream signing, analytics, backend, or notarization credentials are required.
