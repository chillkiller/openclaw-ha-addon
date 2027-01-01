# Changelog — OpenClaw Assistant (Home Assistant App)

All notable changes to this project are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/2.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

For a release-facing summary, see the root [CHANGELOG.md](../CHANGELOG.md).

## [0.7.13.60] - 2027-01-01

OpenClaw 2026.12.22 → 2026.12.25 (2026.12.22, 2026.12.23, 2026.12.24, 2026.12.25). Highlights:

- Plugin installation from chat (admin-gated ClawHub recommendations); Knowledge pages get versioning/undo; broader conversation search; busy-chat follow-ups and offline-message redelivery; Interruption-tolerant delivery and scheduled jobs; scheduled jobs respect owner tool/app limits; exit code 78 on invalid config; Windows/SSH improvements.
- **Harness env channel is live**: `harness-env/<id>.env` is now sourced through generated `harness-env/<id>.sh` wrappers registered as acpx command overrides; per-harness env (model/baseUrl/key) reaches the actual harness process. Missing binaries are skipped with an INFO. Disabling the writer removes the wrappers and restores previous acpx agent entries.
- **Add-on options now win over hand edits** in `harnesses` (previous values are logged). Previously a hand edit silently disabled the add-on option for that harness.
- ACP env writing kept in sync: `ANTHROPIC_DEFAULT_HAIKU_MODEL` (new name) is written alongside the deprecated `ANTHROPIC_SMALL_FAST_MODEL`; Codex model catalog description no longer falsely claims "Ollama".
- Tests: new wrapper round-trip tests (source env → exec); stale "operator wins" expectations updated to add-on-wins. 265 tests OK.
- unicode-guard re-verified against the 2026.12.25 dist (0 remnants / 17,644 files); ciao-mdns-guard applies cleanly. Gate: exit 0.

## [0.7.13.59] - 2026-12-25

**Fix: container healthcheck no longer waits for the gateway.** The Docker HEALTHCHECK now probes only the Ingress front door (`http://localhost:49200/api/health`). Previously it additionally required the OpenClaw gateway `/healthz`; during the post-update image-activation/`doctor --fix` window (can take ~30 min) the gateway is down while nginx serves fine, Docker marked the container unhealthy, and the Supervisor SIGTERMed the add-on mid-repair (observed 2026-12-25, exit 143, repair restarted from scratch). The gateway is supervised by run.sh (restart with backoff + automatic doctor repair), so no Supervisor signal is needed for it.

OpenClaw 2026.12.19 → 2026.12.21 (2026.12.20, 2026.12.21). Highlights:

- **Dreaming is retired upstream** (2026.12.21): the automatic sweep/diary/promotion and its cron schedule are removed on upgrade, even with read-only/symlinked configs. Existing notes and DREAMS.md files are untouched. No config migration required on our side (the `dreaming` block stays but becomes inert).
- 2026.12.20: chats recover better after interruptions/updates; Telegram attachments fixed; updates and memory search more reliable.
- 2026.12.21: self-repairing automations (a failing recurring job can route a repair request back to the owning chat), admin-managed SSH machines for remote commands (explicit grants — review before enabling), drag-and-drop chat organization in the sidebar.
- unicode-guard re-verified against the 2026.12.21 dist (0 remnants / 17,538 files; package shrank with upstream); ciao stays 1.3.12.
- Pin gate: exit 0. Tests: 262 OK.

## [0.7.13.58] - 2026-12-24

OpenClaw 2026.12.16 → 2026.12.19 (2026.12.17, 2026.12.18, 2026.12.19). Highlights:

- **Knowledge prompt-budget fix is in** (upstream #228056, released in 2026.12.18): the gateway no longer leaves the Knowledge index starved behind the 1 s before_prompt_build budget. Directly addresses the `before_prompt_build handler from knowledge failed: project memory budget exhausted (1000ms)` errors observed 2026-12-19/20.
- Memory/search: forget-session no longer deletes the paragraph after a session entry; short-word and Chinese/Japanese search fixed; search after an interrupted import matches again; Active Memory replies are faster on large SQLite stores.
- Scheduler/cron: invalid job definitions rejected up front; fewer false failure alerts; safer run-once jobs; webhook error routing fixed.
- Models/UX: Opus 5.6 / Sonnet 5.6 shortcuts, GPT-6.2 Cyber (OpenAI Daybreak Red) and Gemini 4 family availability (provider-gated), automation reviews with opt-in suggestions.
- Gateway robustness: fewer OOM paths on huge histories; smoother updates (managed Gateway reuses patched Node).
- unicode-guard re-verified against the 2026.12.19 dist (0 remnants / 18,859 files); ciao stays 1.3.12 (ciao-mdns-guard applies cleanly; the 1.4.x ciao line is NOT what we pin); ciao-mdns-guard unchanged.
- Pins: Qwen Code 0.31.0, Kilo 7.11.3, Factory Droid 1.41.0, node-llama-cpp 3.22.5, mcporter 0.20.1; OpenClaw + acpx 2026.12.19. crawl4ai stays 0.9.6.
- Pin gate: exit 0. Tests: 262 OK.

## [0.7.13.57] - 2026-12-20

OpenClaw 2026.12.15 → 2026.12.16. Highlights:

- Scheduler reliability: scheduled runs skip automatic retries after a failed run may have changed state; resumed sessions regain saved skill tools; recovered runs stop emitting false failure alerts.
- Gateway restart: recognizes finished work instead of re-prompting or duplicating replies; long runs keep chats responsive.
- Long chats keep your requests and match late tool results to the right calls across compaction.
- Linux/containers: Gateway services respect parent memory limits and stay responsive during Codex startup.
- Smaller npm package (packed repeated files).
- Harness pins refreshed at build time: Qwen Code 0.30.8, Factory Droid 1.38.0.
- Not included: Knowledge prompt-budget fix (upstream #228056, merged after this release) — expected in the next stable.
- unicode-guard re-verified against the 2026.12.16 dist (0 remnants / 18,441 files); ciao stays 1.3.12; ciao-mdns-guard applies cleanly. Pin gate: see gate output at tag time.
- No breaking changes; ACP adapter pins unchanged (acpx 2026.12.16 → same deps as 2026.12.15).
- Boot: the Ingress listener (nginx, port 49200) now starts right after the app options are read — before certificate handling,
  `openclaw --version`, D-Bus/Avahi, the terminal and the gateway — so the Supervisor watchdog (`tcp://[HOST]:49200`) sees a
  listening port within seconds, including on the first boot after an image update (previously the container could be killed there).
  The landing page is rendered without the gateway token first and re-rendered in the background once token and version are known.
  `lan_https` keeps the previous start point (nginx needs the server certificate there). Boot log marker:
  `INFO: nginx front door bound to :49200 after Ns of boot`.
- mDNS: new option `gateway_ext.mdns_backend` (`avahi`, default | `bonjour`). With `avahi`, `avahi-daemon` advertises
  `<mdns_host_name>.local` and `_openclaw-gw._tcp` on the primary LAN interface (IPv4 default route) with IPv4 only; OpenClaw's
  bundled ciao advertiser is disabled in this mode (it published every host address incl. Docker bridges/IPv6, which made
  `openclaw.local` unreliable for LAN clients). `bonjour` restores the previous behaviour; `mdns_mode: off` still disables everything.
  Image: `avahi-daemon` + `avahi-utils` added to the apt package list. If the binary is missing, the app falls back to `bonjour` with a warning.

## [0.7.13.56] - 2026-12-19

OpenClaw 2026.12.14 → 2026.12.15. Highlights:

- Live steering for coding agents (mid-run corrections; compatible ACP agents).
- Auto-retry of interrupted replies at usage-limit reset; optional provider switch to finish sooner.
- Settings → Models can pull Ollama/llmman models (incl. progress view).
- Learn from Memory: /new and /reset notes included in Knowledge imports; imports resumable; per-claim contradiction checks surfaced for review.
- Model switching in long chats keeps goal + recent messages; ACP session fixes.
- Update UX: step timing, restart grace period (up to 60 s) for active work, clearer update status.
- unicode-guard re-verified against the 2026.12.15 dist (0 remnants / 18,399 files); ciao stays 1.3.12; ciao-mdns-guard applies cleanly. Pin gate: see gate output at tag time.
- Harness/tooling pins refreshed to latest at build time (Copilot 1.0.129, Kilo 7.10.0, Droid 1.37.0, pnpm 12.30.1, bun 1.5.0); crawl4ai stays 0.9.6; uv 0.14.0, Go 1.27.5 unchanged.
- No breaking changes for this add-on; ACP adapter pins unchanged (acpx deps).

## [0.7.13.55] - 2026-12-18

OpenClaw 2026.12.3 → 2026.12.14 (2026.12.13 skipped; 12.14 is the current latest). Highlights:

- Chat/startup reliability: Gateway no longer runs out of memory loading large session lists at startup; startup crash fix for multi-agent model refresh; Control-UI disconnect/reload reliability; chat history catch-up instead of queueing every update.
- Attachments routed to the requesting conversation; Telegram attachment retries on connection drops; room greetings no longer attach unreadable local files.
- Update hardening: no double state-store re-check on update start; update rehearsal path-collision fixed; auto-installed plugins stay disabled until configured; session-store cleanup respects a running Gateway.
- Context: sessions stay stable across same-provider model switches; reasoning limits honoured for DeepSeek V4 Pro / GLM 5.x; OpenAI transcription stays on the configured account.
- Dreaming/idle summaries remain enabled by default above ~150k tokens upstream — unchanged, flagged for owner decision.
- unicode-guard re-verified against the 2026.12.14 dist (0 remnants / 18,066 files); ciao-mdns-guard unchanged (@homebridge/ciao stays 1.3.12).
- Pin gate: exit 0 (all pins current).
- Harness/tooling pins refreshed to latest at build time: Copilot 1.0.128, Kilo 7.9.0, Qwen Code 0.30.6, Gemini CLI 0.74.1, Factory Droid 1.36.1, mcporter 0.18.0, pnpm 12.29.0, Go 1.27.5, uv 0.14.0; crawl4ai 0.9.6 and floors unchanged. The two ACP adapters stay at the versions acpx depends on.

## [0.7.13.54] - 2026-12-05

OpenClaw 2026.11.12 → 2026.12.3 (+ @openclaw/acpx in lockstep). Fixes the HA Ingress 403 regression (`proxy_attribution_required`) and finishes the mDNS hardening.

### Fixed

- Ingress: the bundled nginx no longer blanks `X-Forwarded-For`; it forwards the chain built by HA Core + Supervisor (extended with the supervisor peer) plus `X-Forwarded-Host`/`X-Forwarded-Proto` when present. HA Core ≥ 2026.11 sends `X-Forwarded-Prefix` on every ingress request (home-assistant/core#193747), which alone made the request count as forwarded traffic; combined with a stripped XFF the gateway could not attribute a client and rejected every gateway-authenticated route with `proxy_attribution_required` (403). With a resolvable chain the request attributes correctly again (verified live: `X-Forwarded-Prefix` alone → 403, chain present → 200).
- The app now guarantees `127.0.0.1`, `::1` and `172.30.32.0/23` are present in `gateway.trustedProxies` at every start (operator entries are preserved). Fresh installs would otherwise hit the same 403 because the helper never wrote `trustedProxies` outside `reverse_proxy` mode.
- mDNS settings moved from the `Logging & diagnostics` section to the `gateway_ext` ("Gateway (external)") section (`mdns_mode`, `mdns_host_name`); the legacy keys under `logging_diag` still work and take second precedence.
- When mDNS is enabled, `<host>.local` is now always added to the TLS certificate (DNS SAN, valid for IPv4 and IPv6 resolution; plus the host's non-temporary global IPv6 addresses as IP SANs) and to the Control UI `allowedOrigins` (`https://<host>.local:<port>`), so the advertised name works out of the box. Previously the name was advertised over mDNS but neither certified nor origin-allowed, so the Web UI was unreachable via it.
- Regression coverage: `tests/test_ingress_forwarding.py` (template contract + `trustedProxies` union/idempotency); full suite 249 passed, 86 subtests.

### Changed

- OpenClaw pinned to 2026.12.3 (`openclaw@2026.12.3`, verified against the registry dist); `@openclaw/acpx` pinned to 2026.12.3. ACPX 2026.12.3 still depends on `@agentclientprotocol/codex-acp` 2.3.0 and `@agentclientprotocol/claude-agent-acp` 0.99.1 (advisory drift only; not independently bumppable).
- Harness CLI pins refreshed: `@github/copilot` 1.0.121, `@kilocode/cli` 7.8.40, `@qwen-code/qwen-code` 0.29.4, `@google/gemini-cli` 0.72.0, `@factory/cli` 1.28.0. `pnpm` 12.26.0, `uv` 0.13.13. `opencode-ai` 1.19.6 and `@mariozechner/pi-coding-agent` 0.73.1 stay at latest.
- The pin freshness gate additionally reports ACP adapter drift (WARN by default, FAIL with `--strict`) and gained `--analysis` release-notes digests.
- Release gate (`oc_pin_freshness.py`) passes for this release: all runtime-family pins at latest; remaining WARNs are the two transitive ACP adapters above.
- Dockerfile pin comments document the 2026.12.3 bump; unicode-guard re-verified against the 2026.12.3 dist (universality sweep: 0 naive remnants across 16,645 files); ciao-mdns-guard anchor intact and patched.

## [0.7.13.53] - 2026-11-29

OpenClaw bump 2026.11.11 → 2026.11.12 plus the image-activation capture-marker fix from `main`.

### Changed

- OpenClaw pinned to 2026.11.12 (`openclaw@2026.11.12`, `@openclaw/acpx` 2026.11.12). Upstream highlights: scheduled tasks no longer report success when the model prints the tool call without executing it; intentional NO_REPLY is honored even when reasoning closes the turn first, and stray silent placeholders / fabricated final replies are suppressed; command approvals are preserved across updates; goals continue after background-command completion; native cron completion no longer waits on its own session cleanup; interrupted runs notify the parent run; Doctor recovers interrupted heartbeat runs (relevant on multi-agent installs); update health checks work behind Tailscale Serve/Funnel; the updater hands the state store off before Gateway activation. The unicode-guard build patch was re-verified against the 2026.11.12 dist (universality sweep: 0 remnants); the ciao mDNS anchor is untouched (`@homebridge/ciao` stays at 1.3.12).

### Fixed

- The image-activation capture marker (OPENCLAW_IMAGE_ACTIVATION_CAPTURE_MARKER) is now persisted at `${OPENCLAW_CONFIG_DIR}/image-activation-<uid>-<key>-<openclaw-version>` instead of a container-ephemeral /tmp path. Upstream skips the full pre-repair integrity capture when the marker names a sealed capture; previously every container recreate re-ran the ~20-minute capture on large states. The marker is pinned to the OpenClaw version, so a version bump forces a fresh capture; if the version cannot be determined the marker stays in /tmp (fail-safe: capture every boot).

## [0.7.13.52] - 2026-11-28

Security release: crawl4ai 0.9.6 with dependency floors for the browser stack.

### Added

- The release pin freshness gate now covers every bundled pin across ecosystems instead of npm only: PyPI requirements (the `uv pip install` lines in the Dockerfile) are checked against PyPI and against a curated security-floor table (crawl4ai 0.9.6, playwright 1.64.1, patchright 1.64.2, brotli 1.2.1), the Go `GO_VERSION` toolchain pin is checked against the current stable Go release, and every pinned GitHub release download (bun, uv, ttyd) is checked against its repository's latest release. Unpinned GitHub `releases/latest/download` URLs fail the gate outright, so a moving-target binary download can no longer slip into an image. Homebrew is installed from HEAD and is reported for information only; it never gates the release.

### Changed

- Bun and uv are no longer fetched through the unpinned GitHub `releases/latest/download` URLs. The image pins the exact release tags bun-v1.4.5 and uv 0.13.10 (the current latest releases at build time), so every image build ships reviewed, reproducible binaries and the freshness gate can drift-check them.
- crawl4ai is updated to 0.9.6 — a security release covering 11 advisories, among them the high-severity Brotli CVE-2026-111497. The exact pin stays on crawl4ai itself.
- The browser-stack dependencies move from exact pins to floors matching crawl4ai 0.9.6's own requirements: playwright>=1.64.1, patchright>=1.64.2, plus an explicit brotli>=1.2.1 floor. The build still re-runs `playwright install chromium` and `patchright install chromium` afterwards, so the matching Chromium revisions are fetched into /opt/ms-playwright and /usr/bin/chromium is re-linked (browser_links.sh).

### Notes

- verbose-patch re-check (0.9.6 wheel): the 0.9.3-era `aprocess_html() got multiple values for keyword argument 'verbose'` is still not fixed upstream — `arun(**kwargs)` still forwards caller kwargs into a call that also passes `verbose=config.verbose`. No caller in this deployment passes verbose as an arun kwarg (the CLI passes it to the constructor, where it is swallowed harmlessly), so no image patch is needed; 0.9.4 status quo. To be re-checked on the next crawl4ai bump.

## [0.7.13.51] - 2026-11-28

The add-on clears state locks left behind by a crashed gateway before it repairs the retained state, so the state repair is no longer blocked by a lock of a process that no longer exists. The sidebar panel now opens a built-in tabbed launcher that follows the Home Assistant theme, and the add-on ships the official OpenClaw artwork.

### Added

- The sidebar panel opens a tabbed landing page with Control UI, Terminal and Docs views instead of jumping straight into the Control UI. The page pairs with the gateway automatically on first open, shows a live gateway health indicator, and also offers the CA certificate download and an external Control UI link. The Control UI stays available directly at /webui/. When a remote gateway is configured, the landing starts on the Terminal view and reports the remote gateway instead of an empty Control UI.
- The landing page follows the active Home Assistant theme (light or dark) via the parent document, falling back to the operating system color scheme when no parent document is reachable. It uses the bundled documentation (served at /docs).
- The add-on now ships the official OpenClaw artwork as its app icon.
- The sidebar panel is visible to all Home Assistant users by default; administrators can restrict it per user in Home Assistant (panel visibility is governed by HA, not by this add-on).

### Changed

- OpenClaw and the bundled ACP runtime are updated to 2026.11.11.

### Fixed

- Before the state repair, the add-on now recovers a gateway state lock that an earlier crashed run left behind. The runtime keeps a lease of the gateway that owned the state; while such a lease is present the runtime refuses to enter maintenance, so on an installation that had a crashed gateway the repair could never run and the gateway stayed down. The add-on uses the runtime's own recovery command for this case and only acts when the runtime reports an owner lease that is present.
- The landing page references the app icon with a release version query, so artwork updates are visible from the next page load without waiting for the browser cache to expire. The icon file itself is cached for a day as before.

## [0.7.13.50] - 2026-11-27

The Node.js line is derived from the OpenClaw release, the shutdown path stays inside the stop budget, and the configuration writer is installed where the runtime manages its plugins.

### Added

- `oc_node_version.py` resolves the Node.js release to install: it reads the engine range of the pinned OpenClaw release, picks the newest matching stable release and installs that line without a patch pin. The secure patch floor is read from the runtime's own table (`runtime_security_floors`) instead of being maintained twice.
- The configuration writer is deployed into the runtime's managed plugin install root as well, because the runtime only owns the data and settings migration of plugins it finds as installed.

### Fixed

- The shutdown stops the gateway first within its own budget, folds the write-ahead logs of the state and agent databases while the remaining services stop, and reaps them.
- A stale loopback relay is stopped before the shutdown trap is installed, and a rejected adopted gateway process is stopped and reaped before a replacement is started.
- The failure streak is only reset by a clean gateway exit, and the restart delay has a floor of 120 seconds. When the automatic repair budget is used up, the add-on keeps restarting the gateway with that delay and logs the exhaustion.
- `run.sh` now performs the runtime's own image activation before the first gateway start: `openclaw doctor --fix --non-interactive` runs while no gateway is running, with the activation marker scoped to that repair run only. The repair runs in a subshell with its own signal handling, so the shutdown handler of the add-on stays in place and stop signals reach the repair instead of waiting for the full repair budget. While the repair has not succeeded, no gateway start is attempted; the repair is retried up to three times, and an operator maintenance hold takes precedence over the automatic retry. Remote gateway mode has no local state to repair and skips the step. Releasing the operator's
maintenance hold restarts the repair budget.

### Changed

- OpenClaw and the ACPX integration are updated to 2026.11.10.
- The runtime patch that raised the startup read wait was removed again: the analysis of the upstream container deployment showed that it addresses a different code path than the fatal one.

### Known issues

- The runtime can abort the gateway start with an agent-database admission error on a large installation state. The runtime's own repair run does not resolve it, and the cause is not yet clarified upstream.

## [0.7.13.49] - 2026-11-27

The log-position helper is defined before its first use.

### Fixed

- `run.sh` defines `gateway_log_mark()` before the first call. The previous release called it earlier, and with `set -e` the add-on stopped at startup.

## [0.7.13.48] - 2026-11-27

The failure streak is only reset by a clean gateway exit.

### Fixed

- `run.sh` resets the failure streak only when the previous gateway run ended with exit code 0. A run that ends with an error never finished its startup - the runtime exits with 1 while the agent-database admission is pending - so it counts as a failed start regardless of its lifetime. Resetting the streak there kept the restart delay at its minimum and kept the automatic doctor repair from ever running.

## [0.7.13.47] - 2026-11-27

The startup-admission detection is scoped to the boot that produced it.

### Fixed

- `run.sh` records the gateway log offset when a boot starts and looks for the agent-database startup refusal only in the lines written by that boot. The refusal marker of an older boot could otherwise keep the failure streak from growing, so the automatic doctor repair never ran and the preparation could not finish.

## [0.7.13.46] - 2026-11-27

The restart delay floor is raised so the agent-database preparation can finish.

### Fixed

- `run.sh` raises the restart-delay floor to 120 seconds. The runtime prepares every agent database (schema, integrity, FTS repair) before it admits the agents; the largest repair needs minutes, and a shorter delay restarted the gateway in the middle of it, so the preparation never completed.

## [0.7.13.45] - 2026-11-27

The supervisor no longer restarts the gateway in a loop while the runtime prepares the agent databases.

### Fixed

- `run.sh` keeps the failure streak when the previous gateway run ended in the agent-database startup admission (`has not completed startup inspection and preparation`). Such a run never finished its startup, so it must not count as a healthy boot: with the streak reset, the backoff stayed at two seconds and the agent-database preparation was restarted before it could make progress. The restart delay also gets a floor of 30 seconds, because the preparation needs minutes rather than seconds.

## [0.7.13.44] - 2026-11-27

The configuration writer is deployed into the runtime's managed plugin install root next to the bundled root.

### Fixed

- `oc_acpx_helper.py` writes the bundled plugin payload into `<state>/extensions/<plugin>` as well, because the runtime only owns the data and settings migration of plugins it finds as *installed* (`resolveActivePluginInstallDir("extensions", …)`). Without the managed install root the plugin has no migration owner after a runtime upgrade, its retained data never converges, and the gateway startup is refused with an agent-database admission error. The deploy is idempotent (sha256 per file) and writes nothing when the payload is unchanged.

## [0.7.13.43] - 2026-11-27

The image derives its Node.js line from the OpenClaw release it ships instead of pinning a patch version, the command line and the gateway share one runtime, and the shutdown path stays inside the stop budget.

### Added

- `oc_node_version.py` resolves the Node.js release to install: it reads the engine range of the pinned OpenClaw release, picks the newest matching stable release and installs that line without a patch pin. The Node.js line is derived from the OpenClaw release, and the minimum patch level is read from the runtime's own table at build time and at boot, so a new Node.js line is enforced without a code change. The helper is part of the image and backs the runtime check.
- The runtime check in `run.sh` verifies the installed Node.js against the engine range of the installed OpenClaw package and against that package's security floors.

### Fixed

- The Homebrew directory is appended to `PATH` instead of prepended, so the command line, the doctor and the backup no longer run on a different, unpatched Node.js release than the gateway.
- The shutdown stops the gateway first within its own budget, folds the write-ahead logs of the state and agent databases while the remaining services stop, and reaps them. The container therefore exits with status 0 instead of being killed.
- The bundle target follows the Node.js line the image runs instead of a fixed one.
- A stale harness command in the configuration is removed when its target no longer exists, after a backup of the configuration has been written; valid commands stay untouched and the backup set is bounded.
- The Qwen harness receives the Anthropic base URL as the base root, so the client no longer requests `/v1/v1/messages`.
- A configured Gemini base URL is reported as unusable for the Gemini CLI.
- The retired Codex harness wrapper of the bundled configuration writer is removed; it was unreachable code that pointed the harness command at a file the add-on cleanup deletes.

### Changed

- OpenClaw and the ACPX integration are updated to 2026.11.10; the Copilot, Qwen, Gemini and Droid command line tools, the local model runtime and pnpm move to current releases.
- The range check follows npm semantics for caret and tilde ranges, bare major versions, prereleases and `x` ranges, and is verified against `npm semver`.

### Security

- The image build fails when the selected Node.js release is below the minimum patch level the runtime requires.

## [0.7.13.42] - 2026-11-22

The upgrade path now migrates the retired heartbeat key automatically and performs doctor repairs without racing the gateway supervisor. MCP startup supports the official Home Assistant OAuth endpoint and the community secret-URL server independently, and writes the registry OpenClaw actually reads.

### Added

- **Three coherent Home Assistant connection ways (`config.yaml`, `run.sh`, `DOCS.md`):** the existing options are grouped and documented as way 1 (HA API long-lived token), way 2 (official MCP with OAuth 2.0/PKCE) and way 3 (community MCP with exact URL plus optional bearer). Only configured ways emit a single ordered, secret-free status line; way 1 deliberately performs no authentication probe, empty ways are silent no-ops, and credentials never cross between ways.
- **OpenClaw native registry (`run.sh`):** way 2 writes `mcp.servers.ha_official` with Streamable HTTP, OAuth, the verified OpenClaw client metadata URL and loopback callback, and bounded timeouts. Way 3 writes `mcp.servers.ha`. The community bearer is persisted only as `Bearer ${HA_MCP_TOKEN}`; the option is exported for runtime substitution without logging it.
- **OAuth operator flow and verification (`run.sh`, `DOCS.md`):** status and doctor probes emit only `authorization-required`, `connected, N tools`, or `probe failed`. The exact `openclaw mcp login ha_official` command is printed when required. Documentation covers interactive PKCE consent, the manual code fallback, `state/openclaw.sqlite`, admin/individual-API differences, issuer discipline, and the inability to automate consent.
- **Hermetic dual-mode coverage (`tests/`):** fixtures cover independent no-op gates, both OpenClaw definitions, semantic idempotence without writes, byte-preserved foreign entries, ownership refusal, environment-only bearer references, exact login guidance, no-fallback behavior, and secret-free status/probe logs. OpenClaw, curl, npm and timeout use local stubs and temporary files only; fail-closed mcporter/npm sentinels prove that neither MCP path invokes client or package repair automation.

### Fixed

- **Retired heartbeat migration:** before the gateway starts, the app detects `agents.defaults.heartbeat`, writes a timestamped configuration snapshot, removes exactly that key with an atomic write, and logs the retirement. Other keys and the configuration file itself are preserved. A second start is a no-op and creates no additional snapshot, so a successful migration needs no manual doctor run. A snapshot or write failure is deliberately fail-closed: startup exits before the gateway and automatic repair, the original configuration remains preserved, and the error tells the operator to remove only `agents.defaults.heartbeat` and restart, or schedule that one-key removal for a maintenance window.
- **Offline repair supervision:** automatic doctor repair now uses an atomic no-clobber create to acquire the same maintenance latch as a manual gateway hold before starting. Only a latch created by the automatic path is released, after both successful and failed repairs and during add-on shutdown. A pre-existing operator hold skips repair, remains byte-for-byte unchanged, and keeps the gateway down with a distinct status. After an owned repair, state and agent-database lease rows are checked individually and removed only when their recorded owner process is dead.
- **Legacy wrapper cleanup:** upgrade maintenance removes only the obsolete wrapper-specific Codex home, its wrapper script and its adapter-path file when present. Named symlinks are unlinked without following them; the ACP-owned Codex home and unrelated files are preserved.
- **Registry preservation (`run.sh`):** failed community probes leave every OpenClaw entry untouched. OpenClaw updates use an atomic span-based JSON merge rather than whole-file serialization, preserve foreign entry bytes and file mode, skip semantically identical writes, and refuse changed same-named values without a regular ownership marker.

### Changed

- **Unified Home Assistant terminology and operator guide (`DOCS.md`):** all former path labels now use way 1/way 2/way 3, and one prominent comparison table links each option to its credential, capability and verification command. The guide retains the explicit no-silent-fallback rule and the warning that a long-lived token returns HTTP 401 at the official MCP endpoint.
- **Repair timing and option-read safety:** the built-in `gateway_doctor_repair_timeout` default is now 7200 seconds per invocation, while the existing operator override is retained. GNU timeout applies a 30-second kill grace after SIGTERM, making each invocation a hard bound; safe and full repair attempts log measured durations including any grace so operators can size the override for their database set. A failed `jq` read logs a warning and falls back to 7200 seconds rather than aborting startup under `set -euo pipefail`.
- **Native-only MCP automation (`run.sh`):** both paths use OpenClaw's native `mcp.servers` configuration instead of the mcporter registry. Startup performs no client installation, version check, registry ownership check, or secondary registration.
- **Credential handling (`run.sh`, `DOCS.md`):** URLs and optional community tokens never appear in startup messages; OpenClaw CLI output is captured and classified rather than relayed. The OpenClaw config contains no literal bearer token. Documentation distinguishes official OAuth 2.0/PKCE from community secret-URL authentication and warns about issuer mismatches and repeated HA auth attempts.
- **Release metadata:** the app configuration, its header, the Docker image label, and the deployment matrix all identify release version 0.7.13.42.
- **MCP option model (`config.yaml`, `run.sh`):** `ha_integration` carries `ha_official_mcp_url` plus `ha_official_mcp_enabled` for the official OAuth server and `mcp_urls` plus `mcp_enabled` for community/custom servers; `auto_configure_mcp`, `ha_mcp_url`, `ha_mcp_token` and `ha_oauth_mcp_url` are gone. `mcp_urls` is a comma-separated list: every entry is trimmed, probed with a bounded MCP initialize request and, only on HTTP 200, written as its own native OpenClaw entry named `ha-mcp-<host>` (a second URL on the same host continues as `ha-mcp-<host>-2`). A URL that does not answer is reported without printing the URL or the secret and leaves every existing entry untouched. The official URL falls back to `http://homeassistant.local:8123/api/mcp` when empty. The two switches are independent and neither way substitutes a credential for the other. The MCP servers are not Home Assistant specific, so the community/custom options carry no `ha_` prefix. The initialize probe now requires HTTP 200 **and** an MCP result in the body, because an initialize request is answered with 200 while 202 is the answer to a notification; a server that answers with a protocol error is not registered.
- **OAuth client identity (`run.sh`, `render_nginx.py`):** `GATEWAY_PUBLIC_ORIGIN` is derived from the LAN address and the gateway port (or from `gateway_public_url`), `/config/oauth/client-metadata.json` is regenerated on every boot with a matching `client_id` and the redirect URI on the same origin, `NODE_EXTRA_CA_CERTS` trusts the persistent local CA so the gateway can fetch that document over its own HTTPS origin, and nginx serves the document next to the existing `/cert/ca.crt` location. The published OpenClaw client document is no longer used, because its loopback redirects are unreachable for a browser on the LAN. The startup status names the Control UI page and the sign-in action instead of the offline-only `openclaw mcp login` command.
- **Online startup verification (`run.sh`, `tests/`):** `verify_openclaw_mcp_server` classifies the server from `openclaw mcp status --verbose --json` (server entry `ok`, `authStatus.requiresAuthorization`, `authStatus.state` in `authorization-required`/`pending-authorization`). The offline-only `openclaw mcp doctor --probe` is no longer invoked during startup, because it requires exclusive offline state ownership and can never succeed while the Gateway runs. The startup line now reports `connected` or `authorization-required` with the exact `openclaw mcp login <name>` command; no secret is printed.

### Removed

- **HA mcporter registry automation (`run.sh`):** the home-scoped `HA` entry, its ownership marker, and the startup installation/repair route are gone. The Dockerfile still installs pinned `mcporter` 0.17.1 so OpenClaw's bundled ad-hoc skill remains available; `oc_pin_freshness.py` therefore keeps the image-tool pin unchanged.

---

## [0.7.13.41] — 2026-11-22

OpenClaw and ACPX move to 2026.11.6, the separate native Codex plugin is retired, and an offline-testable release gate checks npm pin freshness.

### Changed

- **Runtime pin (`Dockerfile`):** OpenClaw `2026.11.3` -> `2026.11.6`. The tarball was verified before the bump: the unicode-guard byte anchors and the sanitize anchor remain present and `@homebridge/ciao` stays at `1.3.12`. The post-install check requires exactly `2026.11.6` and fails the image build on any other installed version.
- **Agent package pin (`oc_acpx_helper.py`):** `@openclaw/acpx` `2026.7.1` -> `2026.11.6`. The Codex CLI used through ACP is supplied transitively by ACPX and follows that dependency tree rather than a separate add-on pin. The other harness CLI pins are unchanged.
- **Image tool pins (`Dockerfile`):** `mcporter` `0.17.0` -> `0.17.1` and `pnpm` `12.18.0` -> `12.21.0`; `node-llama-cpp` remains at `3.22.3`. The MCP repair comparison and its user documentation use the same current `mcporter` pin.
- **Release pin freshness (`oc_pin_freshness.py`):** a standard-library-only source parser reads helper package defaults through the Python AST and tokenizes Dockerfile `RUN` instructions to enumerate the actual OpenClaw pin plus every image-global npm pin. All 13 bundled npm pins—OpenClaw, all nine managed helper/harness declarations (including ACPX), and `node-llama-cpp`, `mcporter` and `pnpm`—are checked against npm `latest` with a bounded timeout. OpenClaw/ACPX runtime-family drift fails; all other drift warns unless `--strict` is set. Registry failure has a distinct exit code and cannot pass silently. The check is documented for release maintainers and is not connected to image builds or startup.

### Fixed

- **Upstream compaction continuity:** OpenClaw 2026.11.4 preserves history when a summary reaches its output limit, 2026.11.5 adds the `maxSummaryChars` control and recovers OpenAI sessions from compaction item conflicts, and 2026.11.6 keeps loaded chat history visible during compaction.
- **Upstream memory and large-store behavior:** 2026.11.4 bounds large transcript trimming and sync-index work and avoids materializing unrelated retained summaries during large-store startup; 2026.11.5 avoids worker out-of-memory failures during large transcript-index repair and inspects the backup engine without copying the live database; 2026.11.6 keeps large rewinds from exhausting the shared database worker.
- **Upstream credential handling:** 2026.11.4 stops importing plaintext catalog credentials alongside stored SecretRefs, and 2026.11.6 redacts inline environment credentials in configuration reads and preserves SecretRef-backed skill API keys instead of replacing them with plaintext.

### Removed

- **The separate native Codex plugin (`@openclaw/codex`):** always-run upgrade maintenance removes only its managed manifest dependency and exact `node_modules/@openclaw/codex` payload with ACPX either on or off, including partial states and without creating a project or invoking npm. The ACPX-on installer retains its normal dependency pruning. Gateway cleanup removes only `plugins.entries.codex` and the exact `codex` id from an existing `plugins.allow`; unrelated packages, entries and ids are preserved.
- **The add-on-owned native Codex files now have a single writer layer, and the separate Codex wrapper is gone.** The Codex client reads the configuration the harness-config-writer writes into the Codex home: provider endpoint, credentials, model catalog, direct-CLI profiles and the Codex native compaction threshold; the model line stays the client default, while an ACP session runs the model selected in the picker. The Gateway agent entry supplies the model label of an ACP session and its fallback chain; ACPX starts the adapter, hands over the credentials through the environment and owns ACP session compaction. A changed Codex configuration reaches Codex clients after a Gateway restart.

---

## [0.7.13.40] — 2026-11-22

Home Assistant MCP registration now authenticates the configured token first, repairs the pinned client safely, and cleans up only registry entries proven to belong to the app.

### Fixed

- **Standard Home Assistant MCP authentication:** the standard `http://supervisor/core/api/mcp` route now uses the Home Assistant long-lived token entered in the app configuration whenever one is set. Every credential is checked with a bounded MCP initialization request before registration; an unreachable route or any response other than HTTP 200 is skipped with an actionable warning instead of creating a failing entry. If the ownership marker proves that the app wrote the existing `HA` entry, a failed probe removes exactly that stale home-scoped entry and deletes the marker. An unmarked `HA` entry and every other entry survive unchanged. The Supervisor token is only a fallback when no Home Assistant token is configured, and the loopback route remains available only when no Supervisor token is present.
- **MCP tooling availability:** while MCP auto-configuration is enabled, `mcporter` is kept installed at pinned version 0.17.0 and runs with the image's Node.js runtime. A missing or different version is reinstalled automatically, the persistent binary is resolved again after repair, and installation, version and registry calls have hard timeouts. Failures are logged without aborting startup.

### Changed

- **User-owned MCP configuration:** the app manages only the standard Home Assistant entry. All further MCP servers and tools remain under the user's control in the OpenClaw Control UI.

---

## [0.7.13.39] — 2026-11-22

### Changed

- **Native harness configuration (`plugins/harness-config-writer`):** the writer now covers every catalogued harness id (`codex`, `opencode`, `kilo`, `kilocode`, `claude`, `copilot`, `droid`, `gemini`, `iflow`, `kimi`, `kiro`, `qwen`, `pi`) and exposes `nativeConfig.config|settings|models|catalog` overlays that are deep-merged after the generated defaults. Provider selection prefers an explicit `providerKey`, then a unique base-URL match, then a unique model plus harness-compatible wire-API match; only an ambiguous route falls back to the address-derived id and warns. The Codex provider id `ollama` stays reserved and provider table keys are TOML-quoted. Model metadata such as context and output limits is propagated whenever the gateway catalog provides it; a model without catalog metadata keeps the harness default instead of receiving an invented limit.
- **Ownership-aware managed state:** the sidecar next to each generated file records the harness id and the managed paths only (no values, no credentials), so a second deployment removes what the writer owns and keeps what the operator added. Legacy sidecars without an ownership marker migrate conservatively to the augmented scope.
- **Writer gate (`plugins/harness-config-writer/index.ts`):** `resolveWriterGate` now reads `HARNESS_CONFIG_WRITER_ENABLED` only. The previous fallback to the removed binding option is gone, and the plugin loads and deploys from a tree that contains only `harness-config-writer`.
- **Supervisor role (`config.yaml`):** `hassio_role: manager` is declared next to `hassio_api`, with the operator trade-off documented in `DOCS.md`. `openclaw_ha_addon/tests/test_oc_acpx_helper_deploy_plugin.py` fails if the key is removed or changed.
- **Default ACP allowlist (`oc_acpx_helper.py`):** the add-on adds `codex`, `claude`, `opencode` and `pi` to `acp.allowedAgents`. An existing coordinator entry is preserved and only its `subagents.allowAgents` list is extended; the add-on creates neither the coordinator nor the four worker agent entries.

### Fixed

- **Plugin-source probe:** `resolve_plugin_src_dir(plugin_name)` now probes for the requested plugin instead of a hard-coded name, so harness configuration deploys independently of the removed integration.
- **Runtime Node determinism (`Dockerfile`, `run.sh`):** NodeSource is pinned to `24.22.3` with an exact package version and a build-time equality check; start-up validates the executed `/usr/bin/node` against `>=24.16.0 <25 || >=26.1.0` and logs `process.versions.node`; gateway children inherit the image-owned runtime instead of a persisted copy that could drift.
- **Interrupted upgrade archives (`run.sh`, `config.yaml`):** archive fragments matching `openclaw-state-*.tar.gz.partial` are removed before the gate returns, completed archives and the version marker are kept, and the fragments are excluded from Home Assistant backups.
- **Conditional proxy preload (`run.sh`):** the outbound proxy helper is preloaded only when `HTTP_PROXY`, `HTTPS_PROXY`, `http_proxy` or `https_proxy` is set; the heap and rejection shim options are preserved.
- **Gateway process adoption (`run.sh`):** the supervisor matches the gateway by exact process title, skips rejected pids, confirms the port owner against `GATEWAY_INTERNAL_PORT` within a deadline and switches to the real port owner. Remote mode, doctor budget and the maintenance latch are unchanged.
- **Doctor option propagation (`run.sh`):** `gateway_doctor_repair_timeout` and `gateway_doctor_capture_keep` now reach their consumers also when they are configured through the sectioned options layout, instead of silently falling back to the defaults.
- **Home Assistant Core proxy credential (`run.sh`):** the Core MCP route is registered with the Supervisor token when present, with the direct Home Assistant token and the loopback fallback unchanged.
- **Build context (`.dockerignore`):** vendored dependency payloads that are not part of the tracked source no longer enter the image.

### Removed

- **The dashboard binding integration** (`plugins/acp-dashboard-binding/`, its option, its environment variable and its deployment, opt-out and smoke-check logic). Only the legacy `plugins.entries["acp-dashboard-binding"].config.harnesses` map is migrated, once, into `plugins.entries["harness-config-writer"].config.harnesses`. Its dashboard session bindings, bound and excluded agent selections, dispatch mode, workspace mappings, session provisioning, reply mirroring, and binding lifecycle are not migrated and have no replacement in this release. Existing dashboard conversations that relied on this integration lose that routing and fall back to the host's generic dispatch. The Home Assistant Assist and OpenAI-compatible API integration is unaffected.
- **The legacy template payloads** (`acpx/opencode.jsonc`, `acpx/.codex-source/config.toml`) and their placeholder substitution code.

### Attribution

Parts of this add-on were originally derived from the MIT-licensed `techartdev/OpenClawHomeAssistant` project; see `NOTICE`. The behaviours adopted from its pull requests (interrupted-archive cleanup, conditional proxy preload, exact gateway-process adoption) are implemented independently in this branch.

---

## [0.7.13.38] — 2026-11-14

### Changed

- **Runtime pin (`Dockerfile`):** OpenClaw `2026.11.1` -> `2026.11.3` (npm `latest`, stable). The tarball was verified before the bump: the unicode-guard byte anchors and the sanitize anchor are still present, and `@homebridge/ciao` stays pinned at `1.3.12`, so the mDNS patch anchor is unchanged. The Node engine floor of the runtime (`>=24.16.0 <25 || >=26.1.0`) is unchanged; the build now verifies the installed Node version and fails the image build immediately when it no longer satisfies the floor.
- **Tool pins (`Dockerfile`):** `node-llama-cpp` `3.20.0` -> `3.22.3` (the `NLC_BUILD_PARALLEL` patch marker `getParallelBuildThreadsToUse` is present in both versions), `mcporter` `0.12.3` -> `0.17.0`, and `pnpm` is now pinned to `12.18.0` instead of tracking the newest release, so repeated image builds stay reproducible. Engine floors are satisfied by the Node version the image installs.
- **Model resolution (`oc_acpx_helper.py`):** the ladder for harness models is now `harness_<id>_model` -> shared `harness_model` -> gateway default `agents.defaults.model.primary` -> no entry. The previously hard-wired per-harness defaults were removed, and an empty result produces no writer entry instead of an unusable model. The option values are read from the environment at call time, and the template substitutions are resolved lazily so that the model resolution happens per write.
- **Default model of a harness (`plugins/harness-config-writer/src/harness-config-writer.ts`):** the first model of the configured list is used as the harness default, so the effective model matches the model list the harness was given.

### Fixed

- **Skills layout (`run.sh`):** the startup copy into `/config/.openclaw/skills` and the symlink replacing the package skills directory are removed. The symlink aborted the package-swap rollback scan of an OpenClaw runtime update (`Package rollback symlink leaves the retained tree`), and state-directory copies of bundled skills would shadow future bundle updates (managed skills load with higher precedence). Bundled skills stay package-local and are loaded from the package; operator skills in the persistent directory keep working with managed precedence. Existing copies are preserved. A regression test guards the layout (`tests/test_bundled_skills_layout.py`).
- **Provider key inheritance (`plugins/harness-config-writer/src/harness-config-writer.ts`):** the key of the matching gateway provider is inherited by the harness instead of one derived from the provider URL. The derived key broke on every address or port change and left the previous key behind as a leftover in the merged configuration. The key is only taken when exactly one gateway provider matches the base URL; otherwise the previous fallback applies.
- **Reload loop on startup (`plugins/harness-config-writer/index.ts`):** the write of the Codex command into `plugins.entries` triggered a configuration reload of the running gateway while the plugin was being loaded, which could end with the integration being retired while calls were still running. The write is now gated and can be disabled with `HCW_SET_ACPX_CODEX_COMMAND=0`.

### Tests

- `openclaw_ha_addon/tests/test_oc_acpx_helper_deploy_plugin.py`: the model ladder tests were rewritten for the new precedence and a case was added that verifies that no harness entry is written when neither an option nor a gateway default exists.
- `plugins/harness-config-writer/src/harness-config-writer.test.ts`: regression tests for the provider key inheritance, the full model catalog and the default model taken from the model list.

---

## [0.7.13.37] — 2026-11-06

### Fixed

- **Web terminal watchdog (`run.sh`):** the terminal was restarted while it was healthy. The check now reads the kernel socket table, a single failed check no longer triggers a restart, a running terminal process is never terminated, and the watchdog pauses after a restart before checking again. Commands running in the web terminal are no longer ended by a terminal restart.
- **Bounded shutdown (`run.sh`):** the gateway was waited for indefinitely, so the supervisor killed the container (exit code 137). Shutdown now uses a bounded stop budget (SIGTERM, poll, then SIGKILL) for the gateway, nginx, ttyd, avahi and dbus.
- **Health probe (`Dockerfile`):** the probe requested an endpoint the gateway no longer offers and sent the request without a host header, so every probe failed and a healthy add-on was reported as unhealthy and restarted by the supervisor. The probe now uses the gateway health endpoint with an explicit host header.
- **Automatic repair timeout (`run.sh`):** the repair was limited to 300 seconds, which cut it off mid-way on every attempt before it could change anything. The budget is now 1800 seconds and configurable via `gateway_doctor_repair_timeout` (300..7200).
- **Repair snapshot retention (`run.sh`):** every `doctor --fix` run writes a snapshot of the complete agent database set (1-6 GB per run) and nothing removed them, so the configuration directory grew by tens of gigabytes and every snapshot copy pulled gigabytes through memory. The add-on now keeps only the newest snapshots (`gateway_doctor_capture_keep`, 1..10, default 2) after each repair run.

### Changed

- **Repair fallback (`run.sh`):** when the non-interactive repair fails, the add-on now retries once as a full repair (`doctor --fix --yes --force`), which is the form that releases a blocked agent database lease. Both attempts are bounded by the repair timeout.
- **OpenClaw 2026.11.1 (`Dockerfile`):** the pinned runtime version was updated from 2026.10.10. The new patch release fixes Doctor reporting success when an inspection is blocked, lets an update restart a service that Doctor stopped, and reduces how often unchanged databases are re-read.

## [0.7.13.36] — 2026-11-05

### Fixed

- **harness-config-writer copilot BYOK provider variables:** `COPILOT_PROVIDER_TYPE`, `_MODEL_ID`, `_WIRE_MODEL`, `_WIRE_API`, and `_MAX_PROMPT_TOKENS` are now written when the values are derivable from the harness entry and model catalog. Unknown provider-specific values are left unset and reported in warnings instead of guessed. Existing foreign keys in `copilot.env` are preserved on update (merge semantics).
- **Codex base prompt in the add-on:** the Codex catalog was written without
  `base_instructions`, so the Codex agent ran without the model-aware base prompt.
  The plugin ships as a compiled bundle, so the prompt template was not part of it
  and was lost during the deploy; the add-on now copies it into the plugin
  directory. Every model in the catalog carries the prompt again.
- **Helper rolls back every file the writer created:** the managed file set now covers the
  Codex-HCW wrapper, its own Codex home (`auth.json`, `config.toml`, `model-catalog.json`),
  the Claude Code settings file and the pi agent configuration (`models.json`, `settings.json`).
  Those files survived a disable of the writer before — including the file that holds the API
  key. The restore allow-list was extended with the Claude and pi roots accordingly.
- **Codex ACP adapter resolution in the add-on:** the stable relative adapter path does not
  exist in the container, because the adapter ships inside the plugin capture. The helper now
  publishes the adapter paths that do exist in `<state>/acpx/adapter-paths.json`; the wrapper
  reads that file first, expands the capture glob (newest capture first) and only then falls
  back to the stable path and the runtime package download. The wrapper logs which adapter it
  starts and where it was resolved from.

### Added

- **harness-config-writer Codex ACP catalog delivery:** the generated model catalog is now also
  delivered to Codex ACP sessions. The writer deploys a dedicated adapter wrapper and its own
  Codex home, and points the ACP Codex command at it. The catalog file is written before the
  adapter starts, and the wrapper starts the adapter with that home. The ACP command is only
  written when it differs from the current value, so an unchanged deployment performs no config
  write, no reload and no restart. The plugin-owned adapter wrapper is left untouched.
- **harness-config-writer OpenCode config path:** the OpenCode global config directory is now
  resolved from the running process home (`XDG_CONFIG_HOME/opencode`, otherwise
  `HOME/.config/opencode`) instead of a fixed path. OpenCode ignores a configuration outside its
  own config directory, so the generated file had no effect on the model in use.
- **harness-config-writer Claude Code settings file:** when a `claude` harness is configured, the writer also deploys `~/.claude/settings.json` with `model`, optional `effort`, and the managed `env` block (`ANTHROPIC_BASE_URL`, `ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_SMALL_FAST_MODEL`). The file is merged with any existing operator settings, atomically written with `0600`, and idempotent.
- **harness-config-writer pi coding agent config:** a new `pi` harness writes `<home>/.pi/agent/models.json` and `settings.json`. The generated `settings.json` always contains `enabledModels: ["<providerId>/*"]` so pi starts on the configured provider instead of failing with an Anthropic 401. Provider metadata and thinking levels are validated; existing foreign providers and settings keys are preserved on merge.

- **harness-config-writer writes a usable Codex model catalog:** the generated `model_catalog.json` had 29 of 36 model fields missing or wrong, which left direct `codex` CLI users with a degraded model setup. `base_instructions` was empty, so the model received no Codex base instructions at all. The catalog now carries the full field set: base instructions (from a bundled template with the model name substituted), reasoning levels, `default_reasoning_level`, parallel tool calls, the `unified_exec` shell type, token-based output truncation, search-tool support, usage instructions, and model priority. Models are marked as Ollama-served so the compaction tooling recognizes them.
- **harness-config-writer no longer writes into operator-owned config sections:** the post-turn compaction threshold was inserted into the operator part of `config.toml`, which duplicated the key and placed it inside a provider table where Codex ignores it. The key is now written once, at the top level of the managed section, before the first table header. Operator content stays byte-preserved.
- **harness-config-writer reasoning default and provider detection:** `default_reasoning_level` no longer falls back to the last entry of the reasoning-level list, because that list does not state which level is the default. The OpenAI provider detection no longer treats every `gpt-` prefixed model as an OpenAI model, which would have skipped the compaction safety margin for Ollama-served `gpt-oss` models.

- **Optional provider policy for the Codex harness:** providers can declare a context-window factor, an auto-compaction factor, a post-turn compaction threshold, and the supported reasoning levels. The policy applies per provider and can be overridden per model. Nothing changes for existing configurations until a policy is set, and providers flagged as OpenAI are never adjusted.

### Added

- **Apache-2.0 attribution for the bundled Codex prompt:** the bundled Codex base instructions
  are a modified excerpt of the OpenAI Codex CLI (Apache-2.0). The plugin ships a `NOTICES.md`
  with upstream project, upstream file, license and the applied modifications, and the prompt
  file carries the same notice in its header. The notice is stripped before the prompt reaches
  the model — only blocks carrying the `ATTRIBUTION-END` marker are removed, unrelated leading
  comments stay untouched.

### Changed

- **OpenClaw pinned to 2026.10.10** (was 2026.10.4) in the container image; the post-install
  version gate stays in place and fails the build on a wrong registry manifest. The control
  interface is served from the packaged version and therefore uses the new layout.

---

## [0.7.13.35] — 2026-10-18

### Fixed

- **Helper never creates an empty `plugins.allow` list:** the plugin registration helper called `setdefault("allow", [])` on every boot. Once created, an allow-list acts as an exclusive gate and silently blocked every other plugin — including all provider plugins activated before onboarding. Fix: absence of `plugins.allow` now means nothing is blocked; the helper never creates the key. Union-into-existing only. 3 regression tests added.
- **harness-config-writer small-model fallback:** `ANTHROPIC_SMALL_FAST_MODEL` now falls back to `model` when `smallModel` is absent (no dangling reference). Copilot `WIRE_API="responses"` documented. Claude harness documentation completed with an operator hint to pick a small non-thinking model. Stale dispatcher docstring corrected.

### Changed

- **Container shutdown escalation:** shutdown sequence improved: SIGTERM → 3 s poll → SIGKILL → re-check, so run.sh exits before Docker's stop budget with cleanup complete. `oc-gateway stop` and `oc-gateway doctor` now use port-owner aware SIGTERM/SIGKILL with orphan sweep.

---

## [0.7.13.34] — 2026-10-17

### Fixed

- **harness-config-writer hardening (audit-fix batch):**
  - Match key no longer contains the URL scheme (http↔https catalog providers now match — multi-model auto-match was silently dead for http-Ollama vs https-catalog entries).
  - `smallModel` is always included in the opencode `provider.models` map when it differs from `model` (no dangling `small_model` reference without a models list).
  - Per-harness fail-soft: one bad config file no longer collapses the entire deployment.
  - Bare-filename `OPENCLAW_CONFIG_PATH` resolves to `.` instead of falling through to XDG/HOME.
- **Augment/merge semantics for foreign operator configs:** codex `config.toml` — a foreign file without a writer signature gets a marker-framed provider section appended (operator content byte-preserved; operator edits after the END marker survive). Header collisions skip with a warning, never guess. opencode `opencode.jsonc` — foreign plain-JSON files are merged (operator keys preserved, only the provider block is inserted); shorthand `provider: "string"` and commented JSONC are left intact with a NOTE. Legacy `config.toml` with real operator content is no longer clobbered. New deploy action `augmented`.
- **Marker lifecycle hardened:** markers match only full lines (a marker inside an operator comment no longer truncates the file); BEGIN without END is treated as foreign content; empty refresh strips the dead marked section (converges); bare vs quoted TOML headers alias correctly; writer-owned detection is structure-based (positive) instead of key-subset — operator files like `{"model": …}` are never silently replaced.
- **Cursor harness stays unsupported:** standalone Ollama works via an undocumented package, but the `acp` subcommand does not wire the local-provider runtime in this build — re-evaluate when Cursor ships official ACP support.

### Added

- **copilot BYOK/Ollama support:** new environment variables — `COPILOT_PROVIDER_BASE_URL`, `COPILOT_PROVIDER_API_KEY`, `COPILOT_PROVIDER_WIRE_API="responses"` (only when baseUrl is set), `COPILOT_MODEL`. Verified via Ollama integration docs and the `@github/copilot` 1.0.98 binary help text.

---

## [0.7.13.33] — 2026-10-16

### Fixed

- **Reset command in bound ACP sessions:** the second reset path (resetting the dashboard conversation, not just the work session) was using a plugin-RPC call that the gateway ownership gate blocks for conversations. Replaced with a direct call to the built-in ACP driver — host-side, without plugin identity, the same primitive as a normal `/reset` on unbound conversations. Codex-audited; 254 binding tests pass.

### Known issues

- **`plugins reload` does not reload plugin module code:** the require cache is process-wide and keyed by file path; new bundle bytes are only picked up on the next gateway process start. The fix ships in the image.

---

## [0.7.13.32] — 2026-10-16

### Fixed

- **Reset command missing for derived bindings:** the dual-reset driver from 0.7.13.31 only matched explicitly stored bindings. Derived/bridged bindings (computed on-the-fly, not stored) were not found by the reverse lookup, so the second reset path was skipped. Added a bounded reverse-lookup cache (512 entries) that records every resolved binding — derived or explicit — so the reset driver finds both. Binding suite 251/251.

---

## [0.7.13.31] — 2026-10-16

### Fixed

- **mDNS self-conflict rename storm:** the bundled ciao library keyed its IPv6 address records using raw OS interface strings, but decoded inbound DNS answers using RFC-compressed form. The two never matched, so the library treated its own address as a foreign conflict and renamed itself on every echo — generating ~1 rename per second. Fixed with a build-time patch that normalizes the map keys to the decoded form. Live verification: 0 conflicts after patch.
- **Boot heal timing on large stores:** the single-shot boot sweep ran before agents were fully admitted, so stuck sessions on large stores were not healed. Replaced with a bounded retry driver (0/15/30/60/120/240 s delays) that runs detached from the hook runner.

### Added

- **Dual-reset driver:** `/reset` in an ACP-bound session now resets both the work session and the dashboard conversation. Implemented as a stateful binding target driver registered alongside the built-in ACP driver. Best-effort: if the conversation reset fails, it logs a warning but never degrades the work result.
- **OpenClaw 2026.10.4** (stability patch over 2026.10.3; relevant fixes: gateway shutdown/restart no longer hangs on transcript workers, no more writer-claim errors on plugin-launched turns, gateway stays responsive during long reply streams).

---

## [0.7.13.30] — 2026-10-14

### Fixed

- **mDNS advertisement inactive:** the native OpenClaw Bonjour plugin was silently disabled because the container-detection logic in OpenClaw was not recognizing the Home Assistant environment. Fixed by exporting `OPENCLAW_DISABLE_BONJOUR` from run.sh matching the `mdns_mode` option.
- **harness-config-writer was a silent no-op:** the plugin was reading from `api.config.harnesses` (always undefined — that's the full OpenClaw config, not the plugin config) instead of `api.pluginConfig`. Fixed. Legacy key under `acp-dashboard-binding` now logs a visible warning instead of failing silently.
- **Review-fix batch (5 fixes):** catalog key only written when a catalog is actually built (no dangling file reference); secret file modes written atomically before rename (no exposure window); `maxTokens` collection removed (no consuming surface); "SKIP → picker loss" documented; double-warning on invalid `models` fixed; `modelsSource:"optout"` correctly distinguished from an empty operator `models: []`.
- **Audit round 2 fixes:** target file mode is applied even when content is byte-identical (heals wrong modes on every boot); chmod failures surface in warning logs; catalog skip log now distinguishes "no models" from "no contextWindow metadata."

### Added

- **Multi-model support:** all models from the `openclaw.json` provider list are now distributed across all harness surfaces (codex profiles, opencode models map, claude `CLAUDE_MODEL_CONFIG`, environment variable comment lists). The add-on model remains the default. Generated configs are refreshable by signature.
- **codex model catalog:** `contextWindow` metadata from `openclaw.json` is written to `/config/.codex/model-catalog.json` so the codex CLI can resolve model metadata for direct users.
- **Binding pack merged:** native dispatch mode (archive stamps never written in native mode); boot heal clears `spawnedBy` over-hiding stamps on clone sessions (5 sessions were incorrectly hidden as subagents); init race bounded with a 10 s join on all async ingress boundaries.
- **Options UI restructured:** collapsible sections; `ha_integration` group moved first; `acpx_enabled` and `harness_config_writer_enabled` are now top-level standalone switches above the `harness` group. Provider keys are harness-scoped, not Ollama-scoped. `enable_terminal` retired — the web terminal is always on via Ingress; only `terminal_port` is configurable.

### Changed

- **`acpx_enabled` is the master gate:** with it off, no writer or binding deploy or config transfer happens, whatever their individual switches say. With it on, writer and binding act independently of each other.
- **Option renames:** `ollama_base_url` → `harness_base_url`, `ollama_acp_*_model` → `harness_*_model`, `acp_additional_allowed_agents` → `additional_agents`. Migration tool rebuilt.

---

## [0.7.13.29] — 2026-10-14

### Changed

- **Auto-archive disabled by default:** new option `cloneAutoArchive` (default `false`). When off, the binding plugin never writes archive stamps — archived sessions heal on next dispatch or stay archived. When on, the pre-0.7.13.29 behavior is restored. The re-archive race condition is structurally impossible in the default state.

---

## [0.7.13.28] — 2026-10-14

### Changed

- **Rollback to v0.7.13.25 code:** all code reverted to the 0.7.13.25 state. Reason: stability regressions in login, Ingress, and add-on reliability since 0.7.13.26. Slow-boot issue tracked separately.

---

## [0.7.13.27] — 2026-10-13

### Fixed

- **Reply loss on clone archive:** the archive step now runs five minutes after a turn completes, outside the commit window, with re-checks at fire time. Replies are no longer lost to `Terminal write owner changed before commit`.
- **Real sessions incorrectly hidden:** the provenance stamp now refuses any session outside the clone key grammar. Eighteen real harness sessions that had been hidden as subagents were restored and can no longer be re-stamped.
- **Boot sweep gating and idle grace:** the archive step is disabled in native dispatch mode (prevents permanently archived binding targets after a mode flip) and waits for 15 minutes of inactivity, so recently active clones are no longer archived at boot.

### Verification

- 220 binding tests pass, strict TypeScript build clean.

---

## [0.7.13.26] — 2026-10-13

### Fixed

- **Benign wait cancellation:** a cancelled wait observation during a UI reload or reconnect is now handled as a normal client disconnect — info-level log and a "still running" notice instead of an error. The harness run itself is never cancelled by the wait; the settle and mirror paths are unchanged.

### Verification

- 215 binding tests pass (new case for the cancelled observation), strict TypeScript build clean.

---

## [0.7.13.25] — 2026-10-13

### Fixed

- **Clone invisibility:** idle harness clone sessions no longer appear in the user-visible session list. Archived state keeps the dispatch path clean.

### Added

- **Native dispatch mode:** new plugin option `dispatchMode: "claim" | "native"` (default `"claim"` — unchanged behavior until flipped). In `"native"` mode, binding records are emitted without ownership metadata so the host routes the webchat conversation directly into the ACP session — no clone, no mirror, no claim. Rollback is a config flip.
- **Gateway lifecycle operators:** new `oc-gateway` helper (installed to `/usr/local/bin`): `status`, `health`, `stop`, `resume`, `maintenance-status`, `restart`. Maintenance latch file `/config/.openclaw/.gateway-maintenance` survives addon restarts.
- **Terminal supervisor:** ttyd is revived within 30 s if it stops listening (port-based liveness check).
- **Terminal-first boot gate:** gateway start waits up to 30 s for the terminal to be listening before starting. Does not hard-fail on permanent timeout — nginx and Ingress remain available as escape hatches.

---

## [0.7.13.24] — 2026-10-13

### Fixed

- **Boot sweep hook now fires:** the session-settlement sweep that clears stuck sessions was registered via the wrong API and never dispatched. Moved to the typed hook runner (`api.on("gateway_start", …)`), which is the only surface that actually fires that event.

---

## [0.7.13.23] — 2026-10-13

### Fixed

- **Hook registration crash:** the gateway registry throws for every `api.registerHook` call without a name. The boot-sweep hook was nameless and crashed the gateway on every boot. All hooks are now named. Also fixed: the bridge projection was dropping the third argument when forwarding hook options, so bridge hook names never reached the host.
- **New contract test:** `src/hook-contract.test.ts` runs `registerFull` against the verbatim host contract and statically ensures every `registerHook` call passes named options.

---

## [0.7.13.22] — 2026-10-13

### Fixed

- **Claim-path conversation never settled:** the host never writes run-terminal entries for claimed turns, so the origin conversation node stayed `running` indefinitely. The plugin now writes the correct settle record after every claim return and clears the restart-recovery field set.
- **Claim replies not persisted:** the plugin delivered claim replies to the origin conversation but never wrote them to the transcript — re-renders lost every answer. The plugin now mirrors every delivered claim reply into the origin transcript via the official append API.
- **Stuck `running` clone nodes:** terminal-write races on the direct dispatch path no longer leave clone nodes stuck forever. Boot sweep at `gateway_start` clears orphaned `running` nodes of the binding key grammars.

### Added

- **Hidden harness sub-sessions:** harness clone sessions get a `spawnedBy` provenance stamp so the Control UI excludes them from subagent counts.
- **`utility_model` option:** sets `agents.defaults.utilityModel` (the model behind internal gateway utility callouts, e.g. the session observer). Fixes "session observer returned invalid JSON twice" events. Unset = no write (operator owns the value).

---

## [0.7.13.21] — 2026-10-12

### Changed

- **OpenClaw 2026.10.2** with dist verification. Startup gate unchanged.
- **Dashboard binding default changed to `true`:** the binding is now on out of the box. Explicit `false` is a real opt-out that disables the plugin entry and strips the channel block.
- **Activation manifest updated:** `openclaw.plugin.json` adds `activation:{"onStartup":true}` so the host considers the plugin for gateway startup.

---

## [0.7.13.20] — 2026-10-12

### Fixed

- **Plugin never instantiated after bundled-root deploy:** the plugin was deployed to `dist/extensions/` with a channel manifest, which made the gateway treat it as a bundled channel and enforce a contract (`kind`, `loadChannelPlugin` export) it didn't have. The host logged `missing bundled-channel-entry contract; skipping` 11 times per boot and the plugin never loaded. Fixed by switching to a contract-compliant entry shape. Boot proof: `loadedPluginCount=15`, `channels.acp-dashboard-binding.*` steps present.

---

## [0.7.13.19] — 2026-10-12

### Fixed

- **Terminal-write owner race on claimed turns:** the claimed reply turn completed but the session-entry patch threw `Terminal write owner changed before commit` — mirror/delivery writes rebind the owner between capture and commit in the same tick. Failed commits left `session_nodes` rows stuck `status:"running"` with a dangling `lifecycleRunId`. Fix: 500 ms yield after terminal `waitForRun` result before returning the claim reply (configurable via `postSettleYieldMs`).

---

## [0.7.13.18] — 2026-10-11

### Fixed

- **Plugin trust refusal on restart:** plugins deployed to `dist/extensions/` ran untrusted — the gateway grants keyed store access only to `origin: "bundled"` plugins. The binding plugin's persisted store threw `PluginTrustRefusalError` on every restart. Fixed by compiling both plugins into the gateway's own `dist/extensions` root (origin "bundled") and removing stale external copies.
- **Helper deploy switched to bundled root:** compiles with esbuild, writes to the bundled extensions directory, removes stale external copies, falls back to legacy external deploy on failure.

### Added

- **`gateway_startup_trace` option:** exports `OPENCLAW_GATEWAY_STARTUP_TRACE` for per-phase/per-plugin boot timing diagnostics.
- **`acp_smoke_check.sh`:** read-only post-restart smoke test (gateway alive, bundled payload valid, no stale external shadowing, ACP roster, stuck sessions, boot errors, harness env wiring). Zero writes.

---

## [0.7.13.17] — 2026-10-11

### Added

- **Standalone harness-config-writer:** split from the binding plugin into its own feature plugin. The two fail independently.
- **Add-on-level harness defaults:** new options — `harness_base_url` (activator, empty = nothing generated), `harness_model`, `harness_api_key`, `harness_excluded_agents`. Operator hand-entries in `openclaw.json` are never touched; stale generated entries are removed only when byte-identical to the generated value.
- **Backup rewrite:** first writer-enabled boot snapshots pre-writer state of all managed files; disabling restores originals and consumes the snapshot; re-enabling takes a fresh snapshot. Quarantined manifests block re-snapshots until resolved.

---

## [0.7.13.16] — 2026-10-11

### Added

- **Generalized harness config:** the plugin now configures all acpx harnesses (not just the three flagship ones). Three config mechanisms cover the full harness catalog: FILE (codex, opencode), ENV (claude, gemini, droid, qwen, kimi, kiro, iflow), NONE (copilot, cursor). Absent harness entry = plugin writes nothing; bundled acpx defaults run unchanged.

---

## [0.7.13.15] — 2026-10-11

### Fixed

- **`bindMainSessions` flag was ignored:** the flag controls whether `agent:<harnessId>:main` sessions bind to ACP sessions. With explicit `false`, binding was still attempted. Now enforced before the shape match.

### Added

- **Main clone binding completed:** `agent:<harnessId>:main` sessions now bind to their own clone key deterministically, with `bindMainSessions` (default `true`) declared in the manifest configSchema.

---

## [0.7.13.14] — 2026-10-11

### Added

- **Per-conversation ACP sessions:** every dashboard conversation gets its own persistent ACP session. The ACP key is a deterministic clone of the origin session key's conversation identity. New UI session → new ACP session; existing session → existing key.

---

## [0.7.13.13] — 2026-10-11

### Fixed

- **Per-workspace binding keys now get real sessions:** the provisioner was passing a legacy `harness:<agent>` conversation id to the ensure contract instead of the actual target session key. This caused ACP session rows to land on the wrong key while resolves answered the correct one — turns perished with `ACP_SESSION_INIT_FAILED`. Fixed by passing the target key to the ensure contract.

---

## [0.7.13.12] — 2026-10-11

### Added

- **Harness sessions inherit origin workspace:** dashboard-bound harness sessions now use the origin session's working directory (derived from `session_nodes.entry_json.sessionRoot` → `projects.repo_root`). Agents work inside the project folder they were opened from.
- **Per-workspace session keys:** `harness:<agent>:ws:<sha16(cwd)[0..12]>` — one persistent ACP session per agent × workspace.

---

## [0.7.13.11] — 2026-10-10

### Fixed

- **Turn-1 binding race:** the async bridge start left the config roster null on the first turn, so `harnessSessions` was ignored and chat send died with `ACP_TURN_FAILED`. Fix: both delegation calls now pass the config roster directly, race-free by construction.

---

## [0.7.13.10] — 2026-10-10

### Added

- **`harnessSessions` config option:** dashboard conversations bind to a real, explicitly spawned persistent ACP session per harness instead of synthetic binding keys that die with `ACP_SESSION_INIT_FAILED`. The manifest `configSchema` now declares `boundAgents`, `excludedAgents`, `harnessSessions`.

---

## [0.7.13.9] — 2026-10-10

### Changed

- **Binding selection priority:** replaced the hard orchestrator block with a prioritized gate — `boundAgents` (explicit allowlist) > `excludedAgents` (replacement for the default exclusion) > safe-default exclusion. No ban without an escape hatch.

---

## [0.7.13.8] — 2026-10-10

### Fixed

- **Plugin always re-enabled on boot:** the ACPX helper was overwriting an operator's explicit `enabled: false` with `true` on every boot. Now respects explicit opt-out; the flag is never flipped back and plugin registration is skipped while disabled.

---

## [0.7.13.7] — 2026-10-10

### Fixed

- **Plugin discovery path:** `deploy_plugin()` now also ensures `plugins.load.paths` contains the user-plugins root. Without this, the plugin was deployed and registered but never appeared in the gateway's boot list.

---

## [0.7.13.6] — 2026-10-10

### Fixed

- **Plugin never deployed:** the Dockerfile had no `COPY plugins` step — `deploy_plugin()` early-returned and the plugin was absent at boot. Fixed.

---

## [0.7.13.5] — 2026-10-10

### Added

- **Custom ACP harness support:** new options `ollama_acp_codex_model` / `ollama_acp_opencode_model` and `acp_additional_allowed_agents`. New bundled plugin `acp-dashboard-binding`: a webchat `SessionBindingAdapter` that routes Control UI dashboard sessions at configured ACP harness agents automatically.

---

## [0.7.13.4] — 2026-10-09

### Security

- **Removed shell injection in `gateway_remote_url`:** the remote-URL parser used `eval`'d shell code; shell metacharacters in user-controlled URLs executed as root at boot. Replaced with plain-data hand-off and character-validated hostnames.
- **Removed hardcoded gateway token:** the ACPX helper bootstrapped a missing `openclaw.json` with a known placeholder token. The duplicate bootstrap was removed; run.sh generates a random per-install token instead.
- **Corrupt `openclaw.json` is quarantined, never overwritten:** parse failures previously fell back to an empty config, so a later write-back could destroy the entire configuration. Corrupt files are now renamed to `openclaw.json.corrupt` and the boot fails closed. All JSON writes are atomic.
- **`gateway_env_vars` validation hardened:** may no longer override app-validated runtime variables. Port validation tightened.
- **Helper failures exit honestly:** the ACPX helper now propagates real failures in its exit code.

---

## [0.7.13.3] — 2026-10-09

### Fixed

- **Boot crash on unset API key:** ACP ambient-env routing read `$ANTHROPIC_API_KEY` guarded by `[ -z ... ]` which triggers an unbound-variable error under `set -u` when the key is not configured (the default case). Fixed with POSIX-safe `${ANTHROPIC_API_KEY:-}` expansion.

---

## [0.7.13.2] — 2026-10-09

### Changed

- **ACP harness modernization:** removed all custom ACP wrappers — acpx passthrough wrappers with ambient env routing instead. Claude Code, Codex and OpenCode reach the local Ollama backend with zero wrapper files.

---

## [0.7.13.1] — 2026-10-09

### Fixed

- **Boot exit-3 on safety-net options:** option reads used `|number` which is not a jq builtin, causing compilation failure on every start. Fixed with `tonumber` and explicit null guard.

---

## [0.7.13] — 2026-10-09

### Changed

- **OpenClaw 2026.9.9** (from 2026.9.8): upstream stability improvements for restart recovery, Docker upgrade-loop fix, doctor session-archive repairs, quarantined-database respect, memory-checkpoint timeout fix.

### Added

- **Pre-upgrade state backup gate:** on any detected version change, the app archives `openclaw.json` + `state/` + `agents/` to `/config/.openclaw/upgrade-backups/` before the gateway starts. Configurable via `abort_on_upgrade_backup_failure` (default true) and `upgrade_backup_keep` (default 3).
- **Automatic doctor repair:** after 2 consecutive failed starts, runs `openclaw doctor --fix --non-interactive --yes` automatically. Budget controlled via `gateway_doctor_repair_max` (default 3).
- **Exponential restart backoff:** replaces the flat 2-second restart loop with a doubling backoff (2s → 60s cap).

### Security

- **Both 0.7.12.7 security controls re-verified** against the 2026.9.9 dist. The undefined-rejection shim remains required (upstream has not shipped an equivalent).

---

## [0.7.12.7] — 2026-10-08

### Security

- **OWASP LLM01 Control #5 — invisible unicode stripping:** OpenClaw 2026.9.8's naive character-class strip broke valid ZWJ emoji and left variation selectors untouched. Fixed with a build-time patch (`unicode-guard/`) that applies context-sensitive stripping at every external-content ingest boundary.

### Fixed

- **Healthcheck kill on clean Pi boot:** HEALTHCHECK start-period extended from 120s to 420s, retries from 3 to 4. Homebrew sync and skill copy can take >4 minutes on the Pi; the old window expired before the gateway answered `/startupz`.
- **External WebUI button URL:** now uses a same-origin relative URL instead of a statically rendered LAN IP, so it works from both local and external access.

### Added

- **`sshpass` baked into the image:** previously a runtime install only, now part of the base image.

---

## [0.7.12.6] — 2026-10-07

### Fixed

- **Dangling Chromium symlinks on arm64:** Playwright installs arm64 Chromium in a different directory layout than x64. The symlink resolver is now layout-agnostic. Build self-heal added for every boot.
- **crawl4ai browser-revision drift:** both Playwright and Patchright Chromium revisions are now synced on every build.

---

## [0.7.12.4] — 2026-10-03

### Performance

- **RAM-adaptive Node.js heap:** the heap is now sized from host RAM at boot (≥24 GB → 8192 MB, ≥12 GB → 6144 MB, ≥8 GB → 4096 MB, below → 2048 MB). Fixes `sessions.list` stalling for 5+ seconds on high-RAM hosts.

### Fixed

- **Server TLS certificate generation restored:** the v0.7.10.0 refactor accidentally dropped server-cert generation. Fresh `lan_https` installs had no server certificate. Restored and hardened with X.509v3 extensions.
- **Boolean option reads:** explicit `false` options were silently reverted to defaults by jq's `//` operator. All boolean reads now use `if has(...)`.
- **502 during startup:** the landing page now intercepts 502 errors and shows a loading page with a terminal hint.

---

## [0.7.12.3] — 2026-09-26

### Changed

- **Terminology: Add-ons → Apps:** all user-facing strings updated to match Home Assistant 2026.2's official rename.

---

## [0.7.12.2] — 2026-09-26

### Performance

- **Ingress asset compression restored:** static ControlUI assets now serve brotli/gzip (measured: 468 KB → 138 KB for the largest bundle, 3.4× less transfer per cold load).

### Fixed

- **CSP synced with upstream 2026.9.6:** added `frame-src`, `img-src https:`, `connect-src data:`; replaced over-broad `script-src 'unsafe-eval'` with `'wasm-unsafe-eval'` (bundle-verified: zero eval across all ControlUI bundles).

---

## [0.7.12.1] — 2026-09-25

### Security

- **Ingress lockdown:** nginx now only accepts loopback and the HA Supervisor network. Direct LAN access to the terminal and landing page is rejected with 403.
- **nginx.conf permissions:** rendered config is written with `0600` instead of `0644`.

### Changed

- **Boot order inverted:** nginx and terminal start before the gateway. The Ingress panel is reachable during slow gateway startup.
- **TUI removed:** the `openclaw tui` iframe tab is gone — bash Terminal is the only fallback surface.

---

## [0.7.12.0] — 2026-09-25

### Changed

- **OpenClaw 2026.9.6:** restart recovery for unfinished conversations, slow-startup detection (exit 2 = starting, not failed), `openclaw doctor --session-sqlite recover`, lossless history/storage compaction, WebChat reconnect resilience.

---

## [0.7.11.15.3] — 2026-09-25

### Fixed

- **Nabu Casa reconnect failure:** WebSocket clients never follow HTTP redirects, so after idle disconnects the Control UI tried to reconnect to a redirect URL and died. Fixed by proxying `/webui` directly without redirect.

---

## [0.7.11.15.2] — 2026-09-24

### Fixed

- **Ingress ControlUI asset 404s:** HA Supervisor sends `X-Ingress-Path` without the `/webui` suffix, causing asset URLs to resolve incorrectly. Fixed with a normalization map.
- **Stale gateway URL in localStorage:** cleanup script now removes any stored URL that does not match the current ingress base path, forcing re-derivation.

---

## [0.7.11.15.1] — 2026-09-23

### Fixed

- **Ingress WebSocket through HA/Nabu Casa:** added unauthenticated nginx locations for static assets and forced loopback `Host` header so OpenClaw treats HA Ingress traffic as local.

---

## [0.7.11.11] — 2026-09-23

### Changed

- **Rollback to v0.7.11.3:** the nginx/Ingress changes from v0.7.11.4–v0.7.11.10 broke the ControlUI WebSocket through Nabu Casa. Reverted to the last working state.

---

## [0.7.11.3] — 2026-09-20

### Fixed

- **OpenAI-compatible endpoint for HA Assist pipeline:** the `/v1/chat/completions` endpoint was returning `500` because `buildAgentCommandInput` did not pass the resolved `agentId`. Patched at build time.

---

## [0.7.11.2] — 2026-09-20

### Fixed

- **Docs/Info tab showing placeholders:** version, gateway status, and ingress status were unrendered in the landing page. Fixed.

---

## [0.7.10.31] — 2026-09-12

### Fixed

- **Ingress base-path fallback for Companion App iframe:** when HA Supervisor does not pass `X-Ingress-Path`, the ControlUI now reads the base path from the browser URL instead of falling back to `127.0.0.1:18789`.

---

## [0.7.10.30] — 2026-09-12

### Fixed

- **Ingress base-path injection for OpenClaw 2026.9.4:** nginx now explicitly injects `data-openclaw-control-ui-base-path` on the `<html>` tag when missing. Fixes "Gateway not reachable" in the HA Ingress iframe.

---

## [0.7.10.29] — 2026-09-12

### Changed

- **OpenClaw 2026.9.4.**

---

## [0.7.10.28] — 2026-09-08

### Changed

- **OpenClaw 2026.9.3** and Node 24.20.0.

---

## [0.7.10.27]

### Fixed
- **Dockerfile alignment**: Actually install `openclaw@2026.9.2` (the 0.7.10.26 release only updated `config.yaml` version metadata). Bumped add-on version to 0.7.10.27 so Home Assistant rebuilds the image.

---

## [0.7.10.26]

### Changed
- **OpenClaw**: Intended update to `2026.9.2`.

### Notes
- This release did not update the Dockerfile install line, so the built image still contained OpenClaw 2026.9.1. Superseded by 0.7.10.27 and 0.7.10.28.
- Compatibility note: preserves active settings, enabled skills, and default-agent ownership across Gateway restarts triggered by HA add-on updates.

---

## [0.7.10.25] — 2026-09-05

- No changes; placeholder release.

---

## [0.7.10.17] — 2026-09-04

### Fixed

- **Ingress WebUI assets with OpenClaw 2026.8.2:** `<base href="/">` caused assets to resolve against the HA origin instead of the Ingress path. nginx now rewrites it to the Ingress base path.

---

## [0.7.10.2] — 2026-09-04

### Fixed

- **Ingress WebUI with HTTPS gateway:** nginx now proxies `/webui/` to `https://127.0.0.1:18789/` when the gateway runs in `lan_https` mode.
- **TUI startup:** `openclaw tui` now starts with `--session agent:coding-main:main` for OpenClaw 2026.8.2 multi-agent requirement.

---

## [0.7.10.1] — 2026-09-04

### Fixed

- **TUI startup:** `openclaw tui` now starts with `--session agent:coding-main:main` to satisfy OpenClaw 2026.8.2 multi-agent requirement.
- **Ingress base-path injection:** nginx `sub_filter` now injects the HA Ingress base path for both terminal enabled states.

---

## [0.7.9.28] — 2026-09-03

### Fixed

- **Homebrew installation on Node 24:** the installer path is robust against the Homebrew layout used by OpenClaw 2026.8.2.

---

## [0.7.9.27]

### Changed
- **OpenClaw**: Update to `2026.8.2`.
- **Node.js**: Update from NodeSource `node_22.x` to `node_24.x`.
- **mcporter**: Add global install `mcporter@0.12.3` for MCP server auto-configuration.
- **node-llama-cpp**: Keep at `3.20.0` as requested.

### Notes
- This release follows the upstream 2026.8.x line. The 2026.8.x OpenClaw release migrates sessions/transcripts to SQLite; a full `/config` backup is required before first start after update.

---

## [0.7.9.26]

### Changed
- **Landing page titlebar redesign**: Home Assistant Material Design 3 styling with corrected colors; the tab structure stays.
- **UX**: removed the HTTPS/secure-context warning banner inside the ingress.

### Fixed
- **Tab visibility**: tabs are shown/hidden correctly based on app configuration and iframe context.

---

## [0.7.9.24]

### Changed
- **Landing page redesign**: Home Assistant Material Design 3 style with cards, chips and tile navigation.
- **Security**: `__GATEWAY_TOKEN__` is escaped with `html.escape()` in `render_nginx.py`.
- **Features restored**: CA cert download (only `lan_https`) and disk usage display in the footer.

---

## [0.7.9.23]

### Fixed
- **Ingress Gateway Health Sensor (HA iframe path)**: Changed health fetch from absolute `/api/health` to relative `./api/health` in landing page, TUI and docs, so requests resolve correctly inside the HA Ingress iframe context.

---

## [0.7.9.22]

### Fixed
- **Ingress Gateway Health Sensor**: `/api/health` now proxies to the actual OpenClaw Gateway `/health` endpoint instead of returning a static nginx 200 OK.
- landing, TUI and docs pages parse JSON response and check `data.ok`.

---

## [0.7.9.21]

### Fixed
- **Codex ACP Wrapper auth race**: `resolveProviderEnv()` is now called before checking/writing `auth.json`, ensuring the Ollama fallback key is correctly visible to the wrapper.

---

## [0.7.9.20]

### Fixed
- **Plugin API version compatibility**: `run.sh` now exports a plain semver string for `OPENCLAW_VERSION` so the plugin API compatibility check (`>=2026.7.1`) passes and ACPX loads.

---

## [0.7.9.19]

### Fixed
- Quote ACPX_ENABLED jq selector in run.sh.

---

## [0.7.9.18]

### Fixed
- Line-ending normalization in `run.sh` so HA picks up the file correctly.

---

## [0.7.9.11] — 2026-08-23

### Added

- **ACPX harness auto-initialization** for Claude Code, Codex and OpenCode.

---

## [0.7.9.4] — 2026-09-02

### Added

- **Dedicated TUI terminal** via ttyd running `openclaw tui`.

---

## [0.7.9.3] — 2026-09-01

### Added

- **Ingress iframe auto-login**, terminal fixes and a CSP override for the embedded Control UI.

---

## [0.7.9.2] — 2026-09-01

### Changed

- **OpenClaw 2026.7.1-2** and `node-llama-cpp` 3.20.0.

---

## [0.7.9.1] — 2026-08-31

### Fixed

- **Ingress UI refactor:** tab-based Ingress UI, health-check URL and nginx stream handling corrected.

---

## [0.7.7.7] — 2026-08-29

### Fixed

- **D-Bus and Avahi startup:** system paths are pinned, stale PIDs are cleaned and the daemon starts in the background.

---

## [0.7.7.6] — 2026-08-27

### Changed

- **OpenClaw 2026.6.11** and `node-llama-cpp` 3.19.0.

### Fixed

- **D-Bus/Avahi after Homebrew installs:** system paths pinned and stale PIDs cleaned.

---

## [0.7.7.1] — 2026-08-24

### Fixed

- **Audit findings:** ten required changes applied; the builder stage was removed and `build-essential` purged from the runtime image.

---

## [0.7.7.0] — 2026-08-23

### Changed

- **OpenClaw 2026.6.8**, CUPS/Scanner support, `crawl4ai` integration, Go 1.24.1 toolchain and the D-Bus/Avahi stack.

### Fixed

- **Browser and memory bootstrap**, Node.js heap limit (4096 MB) and the base image moved from Debian Trixie to Bookworm.

---

## [0.7.5.3] — 2026-04-24

### Fixed

- **D-Bus production configuration** and the Avahi service patch for reliable mDNS discovery.

---

## [0.7.5.2] — 2026-04-23

### Added

- **Exclusive mDNS mode selection** (`off`, `minimal`, `full`, `avahi`) and the `trace_log_to_console` / `gateway_log_level` options.

### Fixed

- **D-Bus startup on Debian Trixie**, missing `dbus` package for Avahi, the mDNS host name default and the missing `avahi` entry in all six translations. Obsolete `build.yaml` removed.

---

## [0.7.5.1] — 2026-04-20

### Added

- **First production release:** professional project structure, complete documentation and the Home Assistant app metadata.
