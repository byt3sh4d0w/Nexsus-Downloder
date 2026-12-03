# Security Model — Nexus Downloader v10.5

## 1. Scope and trust boundaries

Nexus is a local desktop application operating under the current OS user's permissions. It accepts remote URLs and torrent metadata, writes files to user-selected destinations, observes network interfaces, and stores local state. It does not currently implement user accounts or a remote application server.

Trust boundaries:
- User input → URL/name/destination parsing.
- Remote HTTP server → headers, redirects, byte ranges, content bytes.
- Magnet/torrent metadata and peer network → names, paths, metadata and content.
- GUI workers/threads → shared engine state and persistence.
- Application → filesystem and OS networking.
- Local reports/logs/database → potentially sensitive URLs and paths.

## 2. Assets to protect

- User files and existing destination data.
- Partial downloads and temporary range files.
- SQLite database, history, and settings.
- Signed URLs and any credentials embedded in source links.
- Local file paths and IP/interface metadata.
- Application integrity and reliable state transitions.

## 3. Main risks and controls

### URL and transport
- Keep TLS certificate verification enabled.
- Validate schemes and reject unsupported protocols in HTTP download paths.
- Handle redirects safely and do not leak sensitive URL credentials unnecessarily.
- Apply bounded timeouts, concurrency, and retries.
- Treat server headers as untrusted input.

### Range downloads and integrity
- Validate HTTP status, `Content-Range`, expected start/end/total, response length, and file validators where supported.
- Never append a full `200` response to a partial range file.
- Prevent overlapping range writes and duplicate chunk assembly.
- Verify part sizes and final output before completion.
- Use atomic replacement when possible and retain safe recovery data after failure.

### Filesystem
- Sanitize server-provided filenames and torrent paths.
- Prevent path traversal and unsafe absolute paths where metadata is expected to be relative.
- Avoid overwriting existing user files without an explicit conflict workflow.
- Cleanup only exact application-owned temporary paths derived from a recorded download.
- Do not follow symlinks/junctions during cleanup in a way that deletes unrelated content.
- Do not delete files while a worker can still write to them.

### Concurrency and lifecycle
- Protect shared state and database access.
- Make cancellation idempotent and close blocking responses/sockets where needed.
- Use bounded retries and worker shutdown timeouts.
- Never mark a task complete after a swallowed worker exception.

### Settings and persistence
- Use parameterized SQL and allowlisted update fields.
- Preserve database migrations and user data.
- Do not store coding-provider credentials in application settings.
- Treat settings JSON as untrusted/corruptible input and fall back safely.

### Logs and diagnostics
- Avoid logging API keys, tokens, passwords, signed URL query values, and unnecessary personal paths.
- Keep error messages actionable without dumping secrets.

## 4. Permissions and network changes

The application must not require administrator privileges for normal operation. Do not change routing tables, firewall rules, VPN settings, or system network configuration without explicit user approval. Source-address binding is not a guarantee of physical NIC selection on all operating systems.

## 5. Dependency and supply-chain review

Review dependency versions, supported Python versions, package sources, and licenses. Do not install untrusted packages or execute downloaded content automatically. Review libtorrent and Qt/PySide6 distribution obligations before packaging binaries.

## 6. Threat response and severity

Prioritize exploitable path traversal, data loss/corruption, TLS bypass, arbitrary execution, credential exposure, and unsafe cleanup above cosmetic or low-impact issues. For each finding record reproduction/evidence, impact, mitigation, test, and residual risk.

## 7. Known boundaries and unresolved verification

This document is a model, not proof that every control is implemented. Confirm each item in code and tests. Real interface routing and packaged dependency/license obligations require platform-specific verification. No official security certification is implied.
