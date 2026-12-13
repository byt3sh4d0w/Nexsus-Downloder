# Coding agent rules

Codex, Antigravity, OpenCode and Kilo Code share these rules. Start with the [current development checkpoint](DEVELOPMENT_PROGRESS.md#current-development-checkpoint) for the active version, commands, optional skills and verification evidence.

## Scope and source of truth

- Check the repository, branch, working tree and worktrees before changes. Preserve existing user work and inspect the code, callers and tests that govern the task.
- Read [PRD](PRD.md), [design](DESIGN.md), [architecture](ARCHITECTURE.md), [database](DATABASE.md), [API](API.md), [data sources](DATA_SOURCES.md), [security model](SECURITY_MODEL.md) and [test plan](TEST_PLAN.md) before substantial changes. Resolve documented discrepancies against the implementation and approved requirements.
- Preserve PySide6, the HTTP engine, SQLite and libtorrent boundaries, along with settings, history, partial files and backward compatibility. Keep HTTP scheduling separate from torrent networking. Obtain approval before starting Phase 4, optimizing the engine further, or changing architecture, platform support, licensing ownership or privileged network settings.

## Implementation and verification

1. Establish a baseline and reproduce defects before fixing them. Explain the root cause and add a regression for each confirmed bug.
2. Make the smallest correct change. Use explicit state transitions, bounded operations and validated inputs. Keep network and large file operations off the Qt GUI thread. Preserve keyboard access, reduced motion, accessible status indicators and safe persisted defaults. Use real backend data for metrics.
3. Review the diff, find and fix defects, and review again. Run focused tests first and related checks at meaningful milestones. Require two consecutive substantive reviews with no new actionable defects. For performance work, compare equivalent workloads and record the environment and measurement limits.
4. Preserve test thresholds and report actual results, including failures and skips. Reuse successful evidence where it still applies. Use deterministic loopback fixtures, preserve test isolation, and investigate hangs before changing a timeout. Run `git diff --check` and inspect Git status before finishing.

## Security and integrity

- Preserve TLS and destination checks, range status and header validation, exclusive write ownership, atomic publication and SHA-256 verification when a digest is supplied.
- Guard paths and cleanup. Preserve exact byte coverage and resumable checkpoints. Keep timeouts, retries, concurrency and shutdown bounded. System-wide counters alone cannot prove adapter participation.
- Keep secrets out of source and logs. Inspect dependency and platform compatibility before adding dependencies. Coding tools such as FreeLLMAPI MCP are separate from runtime dependencies. Claim inference only after observing a successful call.
- Preserve copyright, license and attribution notices. Follow the [security model](SECURITY_MODEL.md) and [third-party notices](THIRD_PARTY_NOTICES.md).

## Documentation and Git

- Update the README and relevant documentation with verified behavior or results. Use `docs/performance-data.json` and `scripts/render_performance.py` to synchronize the dashboard. Keep simulated measurements separate from physical results and preserve benchmark history.
- Use the protected pull request workflow for changes to main. Follow authorization for pushing and merging, and obtain explicit approval before publishing a release or deleting a branch. Preserve existing release tags. Avoid forced pushes, history rewrites and destructive resets.
