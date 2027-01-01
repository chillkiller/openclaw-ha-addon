/**
 * harness-config-writer — eigenständiges OpenClaw-Feature-Plugin (Repo-Split A2).
 *
 * Phase 3 (generalisierte Harness-Config, GaRoN 10:37): die Harness-Konfig-
 * Generierung für Local-Provider (Ollama/vLLM/LocalAI/llama.cpp) lebt hier
 * unabhängig vom acp-dashboard-binding Channel-Plugin — GaRoNs Split-Idee
 * (Tagesnotiz / the 15 design (generalized harness config (HCW phase 3))): "config-writer als eigenes Feature-Plugin".
 *
 * Surface: plugins.entries['harness-config-writer'].config.harnesses
 * (Legacy-Key plugins.entries['acp-dashboard-binding'].config.harnesses wird
 * vom Add-on-Deployment-Helper EINMALIG migriert — oc_acpx_helper.py).
 *
 * Trigger: Plugin-Load (register) — alle Writer sind idempotent
 * (install-if-missing bzw. bytes-sync). Ein verifizierter config-change-Hook
 * existiert nicht → Harness-Config-Änderungen gelten beim NÄCHSTEN BOOT.
 * Fail-soft: ein Deploy-Fehler darf das Plugin-Load niemals crashen.
 *
 * ENV-Gate (Audit B2, 2026-10-11): der Helper-Restore bei OFF-Option muss
 * Gateway-Boots überleben — ohne Plugin-Gate würde der onStartup-Deploy die
 * soeben restaurierten Surfaces sofort wieder beschreiben (die 4 Discovery-
 * Gates payload/entries/load.paths/allow bleiben absichtlich aktiv, damit
 * ein Re-Enable ohne Rebuild reicht). Der Writer ist seit der Entfernung des
 * Binding-Plugins ausschließlich explizit aktivierbar: ein leeres/unset
 * HARNESS_CONFIG_WRITER_ENABLED ist OFF und erbt keinen anderen Schalter.
 * Beim Load inaktiv → INFO-Log, kein Write.
 */
import { definePluginEntry, type OpenClawPluginApi } from "openclaw/plugin-sdk/core";
import {
  buildModelCatalog,
  deployHarnessConfigs,
  resolveHarnessWriterPaths,
  type HarnessWriterLogger,
} from "./src/harness-config-writer.js";

const PLUGIN_ID = "harness-config-writer";

/** Helper _env_flag-Spiegel: nur exakte Truthy-Tokens zählen (case-insensitiv). */
function truthyFlag(raw: string | undefined): boolean {
  return /^(1|true|yes|on)$/i.test((raw ?? "").trim());
}

/**
 * ENV-Gate: nur ein explizit gesetztes Writer-Flag aktiviert den Deploy.
 * LEER/UNSET ist OFF; es gibt bewusst keinen Fallback auf andere Plugin-
 * Optionen. Inaktiv heißt: KEIN Write, der Helper-Restore bleibt wirksam.
 */
export function resolveWriterGate(
  env: Record<string, string | undefined> = process.env,
): boolean {
  return truthyFlag(env.HARNESS_CONFIG_WRITER_ENABLED);
}

/** Single-line error text for the message-only host logger. */
function errorBrief(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

/**
 * Feed ACPX's own Codex auth bridge without replacing operator credentials.
 * The bridge reads CODEX_API_KEY or OPENAI_API_KEY when the adapter starts and
 * writes its isolated auth.json itself. The source-home auth.json is not an
 * ACPX input. A configured HCW key (or the local-provider placeholder) is
 * therefore exposed only when neither supported environment variable is set.
 */
export function ensureCodexAcpAuthEnv(
  entry: unknown,
  env: Record<string, string | undefined> = process.env,
): void {
  if ((env.CODEX_API_KEY ?? "").trim() || (env.OPENAI_API_KEY ?? "").trim()) return;
  const raw = typeof entry === "object" && entry !== null && !Array.isArray(entry)
    ? (entry as Record<string, unknown>).apiKey
    : undefined;
  const configured = typeof raw === "string" ? raw.trim() : "";
  env.CODEX_API_KEY = configured || "ollama";
}

/**
 * Plugin-Config-Zufuhr (γ-Fix, dist-belegt): `api.config` ist die VOLLE
 * OpenClawConfig — `harnesses` lebt unter
 * `plugins.entries['harness-config-writer'].config` (der bisherige
 * `api.config.harnesses`-Read war daher ein stiller No-op). Primär gilt
 * `api.pluginConfig` (dist: validatedConfig.value = plugins.entries[id].config);
 * Fallback-Drill über die volle Config. Eine Quelle zählt nur, wenn sie ein
 * non-empty `harnesses`-Object trägt — die Decision ist allein am Harnesses-
 * Inhalt ablesbar (Absence = no-op, ADDITIV-GARANTIE).
 */
export function resolvePluginConfig(api: OpenClawPluginApi): Record<string, unknown> | null {
  const hasHarnesses = (candidate: unknown): candidate is Record<string, unknown> => {
    if (typeof candidate !== "object" || candidate === null || Array.isArray(candidate)) {
      return false;
    }
    const harnesses = (candidate as Record<string, unknown>).harnesses;
    return (
      typeof harnesses === "object" && harnesses !== null && !Array.isArray(harnesses) &&
      Object.keys(harnesses as Record<string, unknown>).length > 0
    );
  };
  if (hasHarnesses((api as { pluginConfig?: unknown }).pluginConfig)) {
    return (api as { pluginConfig: Record<string, unknown> }).pluginConfig;
  }
  const drill = (
    api.config as {
      plugins?: { entries?: Record<string, { config?: unknown }> } | null;
    } | undefined
  )?.plugins?.entries?.[PLUGIN_ID]?.config;
  if (hasHarnesses(drill)) {
    return drill;
  }
  return null;
}

/**
 * Wiring diagnostic (deep-dive 2027-01-01): on this add-on nothing sources
 * the generated harness-env/<id>.env files (the acpx wrappers pass the gateway
 * process env through, run.sh exports ANTHROPIC_* ambient). An ambient
 * ANTHROPIC_* value that DIFFERS from harnesses.claude therefore means the
 * entry does not reach Claude sessions as configured — report the divergence
 * instead of staying silent about a config that has no visible effect.
 * Pure function: returns one message per differing variable (no guessing which
 * side the harness prefers; that is decided by the harness, not by HCW).
 */
export function claudeAmbientDivergence(
  entry: unknown,
  env: Record<string, string | undefined> = process.env,
): string[] {
  if (typeof entry !== "object" || entry === null || Array.isArray(entry)) return [];
  const rec = entry as Record<string, unknown>;
  const str = (value: unknown): string | undefined =>
    typeof value === "string" && value.trim().length > 0 ? value.trim() : undefined;
  const expected: [string, string | undefined][] = [
    ["ANTHROPIC_MODEL", str(rec.model)],
    ["ANTHROPIC_BASE_URL", str(rec.baseUrl)],
    ["ANTHROPIC_AUTH_TOKEN", str(rec.apiKey) ?? "ollama"],
  ];
  const messages: string[] = [];
  for (const [key, wanted] of expected) {
    const ambient = env[key]?.trim();
    if (!ambient || wanted === undefined || ambient === wanted) continue;
    messages.push(`ambient ${key}='${ambient}' differs from harnesses.claude (${wanted}); harness-env/claude.env is not sourced on this host — check which value Claude sessions should use`);
  }
  return messages;
}

/** Idempotent Harness-Config-Deployment aus der eigenen Plugin-Entry-Config. */
export function registerHarnessConfigDeployment(api: OpenClawPluginApi): void {
  try {
    if (!resolveWriterGate()) {
      // Audit B2: inaktiv = kein Write — die helper-Restore-Semantik (Option
      // OFF → Originale) bleibt so Gateway-Boot-stabil. Absichtliches INFO,
      // damit "kein Write trotz harnesses config" sichtbar ist statt still.
      const writerEnv = (process.env.HARNESS_CONFIG_WRITER_ENABLED ?? "").trim();
      const gateSource = `HARNESS_CONFIG_WRITER_ENABLED=${writerEnv || "<unset/empty>"} (explicit enable required)`;
      api.logger?.info?.(
        `[${PLUGIN_ID}] inactive by env gate (${gateSource}) — no write, helper restore stays effective`,
      );
      return;
    }
    const pluginConfig = resolvePluginConfig(api);
    const harnesses = pluginConfig?.harnesses;
    if (harnesses === null || typeof harnesses !== "object" ||
        Object.keys(harnesses as Record<string, unknown>).length === 0) {
      // M2-Fix (2026-10-14): Absence bleibt logfrei (ADDITIV-GARANTIE), ABER
      // der Legacy-Key (A2-Vorläufer unter acp-dashboard-binding) ohne
      // gelaufene Helper-Migration wäre sonst ein LAUTLOSER No-op — der
      // Drill macht ihn sichtbar statt still zu sein.
      const legacy = (
        api.config as
          | { plugins?: { entries?: Record<string, { config?: { harnesses?: unknown } }> } }
          | undefined
      )?.plugins?.entries?.["acp-dashboard-binding"]?.config?.harnesses;
      if (
        typeof legacy === "object" && legacy !== null && !Array.isArray(legacy) &&
        Object.keys(legacy as Record<string, unknown>).length > 0
      ) {
        api.logger?.warn?.(
          `[${PLUGIN_ID}] legacy harnesses key found under plugins.entries['acp-dashboard-binding'].config — ` +
            `helper migration did not run (writer-enabled boot expected); config is NOT deployed (no-op)`,
        );
      }
      return;
    }
    const paths = resolveHarnessWriterPaths();
    if (paths === null) {
      api.logger?.warn?.(
        `[${PLUGIN_ID}] harness config deployment skipped: no OpenClaw state dir resolvable from env`,
      );
      return;
    }
    const logger: HarnessWriterLogger = {
      debug: (message) => api.logger.debug?.(message),
      info: (message) => api.logger.info(message),
      warn: (message) => api.logger.warn(message),
    };
    // Multi-Model γ: Modellkatalog aus der vollen Gateway-Config
    // (models.providers — baseUrl ↔ harnesses.<id>.baseUrl-Matching).
    const catalogWarnings: string[] = [];
    const catalog = buildModelCatalog(api.config, catalogWarnings, pluginConfig?.providerPolicies);
    for (const warning of catalogWarnings) {
      api.logger?.warn?.(`[${PLUGIN_ID}] ${warning}`);
    }
    const report = deployHarnessConfigs(pluginConfig, paths, logger, catalog);
    const codexResult = report.results.find((result) => result.harnessId === "codex");
    if (codexResult?.mechanism === "file-codex" && codexResult.files.length > 0) {
      ensureCodexAcpAuthEnv((harnesses as Record<string, unknown>).codex);
    }
    // The Codex client reads the Codex home when its process starts and takes
    // the provider endpoint and the credentials from the configuration written
    // here; the model line is the client default. For an ACP session the
    // adapter passes the model selected in the picker into the turn, so the
    // picker selection is what runs; the provider comes from the written home
    // and the adapter can override it through the ACP provider surface
    // (providers/list, providers/set). The Gateway agent entry supplies the
    // model label of an ACP session and its fallback chain; ACPX starts the
    // adapter, hands over the credentials through the environment and owns
    // ACP session compaction. ACPX prepares itself when the plugin loads and
    // the Codex client reads its home when it starts, so a changed Codex
    // configuration reaches Codex clients after a Gateway restart: OpenClaw
    // 2026.11.6 exposes registerReload for lifecycle declarations, not a safe
    // plugin-initiated ACPX reload.
    const codexConfigChanged = codexResult?.files.some((file) =>
      file.path.endsWith("/config.toml") &&
      file.action !== "unchanged" &&
      !file.action.startsWith("note ")
    );
    if (codexConfigChanged) {
      api.logger.info(
        `[${PLUGIN_ID}] Codex native configuration changed; restart the gateway so Codex clients pick it up`,
      );
    }
    for (const result of report.results) {
      for (const warning of result.warnings) {
        api.logger?.warn?.(`[${PLUGIN_ID}] harness ${result.harnessId}: ${warning}`);
      }
    }
    const claudeResult = report.results.find((result) => result.harnessId === "claude");
    if (claudeResult && claudeResult.mechanism !== "none") {
      for (const message of claudeAmbientDivergence((harnesses as Record<string, unknown>).claude)) {
        api.logger?.warn?.(`[${PLUGIN_ID}] harness claude: ${message}`);
      }
    }

    api.logger?.info?.(
      `[${PLUGIN_ID}] harness config deployment: ${report.results
        .map((r) => (r.modelsSource ? `${r.harnessId}=${r.mechanism} (models:${r.modelsSource})` : `${r.harnessId}=${r.mechanism}`))
        .join(", ")} (harnesses config surface, the 15 design (generalized harness config (HCW phase 3)))`,
    );
  } catch (error) {
    api.logger?.error?.(
      `[${PLUGIN_ID}] harness config deployment failed (fail-soft) — ${errorBrief(error)}`,
    );
  }
}

export default definePluginEntry({
  id: PLUGIN_ID,
  name: "Harness Config Writer",
  description:
    "Deploys native file/env config for codex, opencode, kilo, kilocode, claude, copilot, droid, gemini, iflow, kimi, kiro, qwen and pi. Supports explicit providerKey routing and nativeConfig config/settings/models/catalog overlays on plugin load.",
  register: registerHarnessConfigDeployment,
});