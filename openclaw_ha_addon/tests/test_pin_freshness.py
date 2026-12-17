#!/usr/bin/env python3
"""Offline unit tests for the release-time multi-ecosystem pin freshness gate."""

import io
import sys
import tempfile
import unittest
from pathlib import Path

ADDON_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ADDON_DIR))

import oc_pin_freshness as freshness  # noqa: E402


class PinFreshnessTests(unittest.TestCase):
    def check(self, pins, *, strict=False, latest=None, pypi_latest=None, go_latest=None, github_latest=None):
        stdout = io.StringIO()
        stderr = io.StringIO()
        npm = latest or {}
        pypi = pypi_latest or {}
        github = github_latest or {}

        def npm_lookup(package, _timeout):
            return npm.get(package, next(pin.pin for pin in pins if pin.package == package))

        def pypi_lookup(package, _timeout):
            return pypi.get(
                package,
                next(
                    pin.pin for pin in pins
                    if pin.package == package and pin.ecosystem == freshness.PYPI_ECOSYSTEM
                ),
            )

        def go_lookup(_package, _timeout):
            return go_latest or next(
                pin.pin for pin in pins if pin.ecosystem == freshness.GO_ECOSYSTEM
            )

        def github_lookup(repo, _timeout):
            return github.get(
                repo,
                next(
                    pin.pin for pin in pins
                    if pin.package == repo and pin.ecosystem == freshness.GITHUB_ECOSYSTEM
                ),
            )

        result = freshness.check_pins(
            pins,
            strict=strict,
            registry_lookup=npm_lookup,
            pypi_lookup=pypi_lookup,
            go_lookup=go_lookup,
            github_lookup=github_lookup,
            stdout=stdout,
            stderr=stderr,
        )
        return result, stdout.getvalue(), stderr.getvalue()

    # --- npm ecosystem (existing gate behaviour) -----------------------------

    def test_runtime_family_behind_latest_fails(self):
        pins = [freshness.PackagePin("openclaw", "2026.11.3", freshness.RUNTIME_FAMILY)]
        result, output, _ = self.check(pins, latest={"openclaw": "2026.11.6"})
        self.assertEqual(result, freshness.EXIT_DRIFT)
        self.assertIn("openclaw | pin=2026.11.3 | latest=2026.11.6 | FAIL", output)

    def test_harness_cli_behind_latest_only_warns_by_default(self):
        pins = [freshness.PackagePin("opencode-ai", "1.19.5", freshness.HARNESS_FAMILY)]
        result, output, _ = self.check(pins, latest={"opencode-ai": "1.19.6"})
        self.assertEqual(result, freshness.EXIT_OK)
        self.assertIn("opencode-ai | pin=1.19.5 | latest=1.19.6 | WARN", output)

    def test_strict_fails_on_harness_drift(self):
        pins = [freshness.PackagePin("opencode-ai", "1.19.5", freshness.HARNESS_FAMILY)]
        result, output, _ = self.check(
            pins,
            strict=True,
            latest={"opencode-ai": "1.19.6"},
        )
        self.assertEqual(result, freshness.EXIT_DRIFT)
        self.assertIn("| FAIL", output)

    def test_image_tool_behind_latest_only_warns_by_default(self):
        pins = [freshness.PackagePin("mcporter", "0.16.9", freshness.IMAGE_FAMILY)]
        result, output, _ = self.check(pins, latest={"mcporter": "0.17.1"})
        self.assertEqual(result, freshness.EXIT_OK)
        self.assertIn("mcporter | pin=0.16.9 | latest=0.17.1 | WARN", output)

    def test_strict_fails_on_image_tool_drift(self):
        pins = [freshness.PackagePin("pnpm", "12.17.0", freshness.IMAGE_FAMILY)]
        result, output, _ = self.check(
            pins,
            strict=True,
            latest={"pnpm": "12.21.0"},
        )
        self.assertEqual(result, freshness.EXIT_DRIFT)
        self.assertIn("| FAIL", output)

    def test_all_current_passes(self):
        pins = [
            freshness.PackagePin("openclaw", "2026.12.14", freshness.RUNTIME_FAMILY),
            freshness.PackagePin("opencode-ai", "1.19.6", freshness.HARNESS_FAMILY),
        ]
        result, output, error = self.check(pins)
        self.assertEqual(result, freshness.EXIT_OK)
        self.assertEqual(output.count("| OK"), 2)
        self.assertEqual(error, "")

    def test_simulated_registry_outage_exits_with_distinct_error_code(self):
        stdout = io.StringIO()
        stderr = io.StringIO()

        def outage(_package, _timeout):
            raise freshness.RegistryError("simulated registry outage")

        result = freshness.main(
            [],
            registry_lookup=outage,
            pypi_lookup=outage,
            go_lookup=outage,
            github_lookup=outage,
            stdout=stdout,
            stderr=stderr,
        )
        self.assertEqual(result, freshness.EXIT_REGISTRY_ERROR)
        self.assertNotEqual(result, freshness.EXIT_DRIFT)
        self.assertIn("latest=unavailable | ERROR", stdout.getvalue())
        self.assertIn("refusing to pass the release gate", stderr.getvalue())

    def test_real_helper_pin_extraction_yields_expected_pairs(self):
        pins = freshness.extract_helper_pins()
        actual = {pin.package: pin.pin for pin in pins}
        self.assertEqual(
            actual,
            {
                "@openclaw/acpx": "2026.12.14",
                "opencode-ai": "1.19.6",
                "@mariozechner/pi-coding-agent": "0.73.1",
                "@github/copilot": "1.0.121",
                "@kilocode/cli": "7.8.40",
                "@qwen-code/qwen-code": "0.29.4",
                "@google/gemini-cli": "0.72.0",
                "@factory/cli": "1.28.0",
                "@iflow-ai/iflow-cli": "0.5.19",
            },
        )
        self.assertEqual(
            {pin.package for pin in pins if pin.family == freshness.RUNTIME_FAMILY},
            {"@openclaw/acpx"},
        )

    def test_adapter_lookup_failure_does_not_break_gate(self):
        def boom(_acpx_version, _timeout):
            raise freshness.RegistryError("network down")

        pins = freshness.load_pins(adapter_lookup=boom)
        npm = {pin.package for pin in pins}
        self.assertNotIn("@agentclientprotocol/codex-acp", npm)
        self.assertNotIn("@agentclientprotocol/claude-agent-acp", npm)
        self.assertIn("openclaw", npm)  # rest of the gate still intact

    def test_acp_adapters_warn_by_default_and_fail_under_strict(self):
        pins = [
            freshness.PackagePin(
                "@agentclientprotocol/codex-acp", "2.3.0", freshness.ACP_ADAPTER_FAMILY
            )
        ]
        result, output, _ = self.check(
            pins, latest={"@agentclientprotocol/codex-acp": "2.13.0"}
        )
        self.assertEqual(result, freshness.EXIT_OK)
        self.assertIn("@agentclientprotocol/codex-acp | pin=2.3.0 | latest=2.13.0 | WARN", output)
        strict_result, strict_output, _ = self.check(
            pins,
            strict=True,
            latest={"@agentclientprotocol/codex-acp": "2.13.0"},
        )
        self.assertEqual(strict_result, freshness.EXIT_DRIFT)
        self.assertIn("| FAIL", strict_output)

    def test_real_dockerfile_runtime_pin_is_included(self):
        runtime = freshness.extract_runtime_pin()
        self.assertEqual(
            runtime,
            freshness.PackagePin("openclaw", "2026.12.14", freshness.RUNTIME_FAMILY),
        )
        self.assertEqual(
            freshness.load_pins(adapter_lookup=lambda _v, _t: {})[0],
            runtime,
        )

    def test_real_dockerfile_image_pins_are_included(self):
        pins = freshness.extract_image_pins()
        self.assertEqual(
            {pin.package: pin.pin for pin in pins},
            {
                "node-llama-cpp": "3.22.4",
                "mcporter": "0.17.1",
                "pnpm": "12.26.0",
            },
        )
        self.assertEqual({pin.family for pin in pins}, {freshness.IMAGE_FAMILY})

    def test_load_pins_enumerates_every_bundled_pin(self):
        pins = freshness.load_pins(
            adapter_lookup=lambda acpx_version, _timeout: {
                "@agentclientprotocol/codex-acp": "2.3.0",
                "@agentclientprotocol/claude-agent-acp": "0.99.1",
            }
        )
        self.assertEqual(len(pins), 24)
        self.assertEqual(
            {pin.package for pin in pins if pin.ecosystem == freshness.NPM_ECOSYSTEM},
            {
                "openclaw",
                "@openclaw/acpx",
                "opencode-ai",
                "@mariozechner/pi-coding-agent",
                "@github/copilot",
                "@kilocode/cli",
                "@qwen-code/qwen-code",
                "@google/gemini-cli",
                "@factory/cli",
                "@iflow-ai/iflow-cli",
                "node-llama-cpp",
                "mcporter",
                "pnpm",
                "@agentclientprotocol/codex-acp",
                "@agentclientprotocol/claude-agent-acp",
            },
        )
        self.assertEqual(
            {pin.package for pin in pins if pin.family == freshness.ACP_ADAPTER_FAMILY},
            {
                "@agentclientprotocol/codex-acp",
                "@agentclientprotocol/claude-agent-acp",
            },
        )
        self.assertEqual(
            {pin.package for pin in pins if pin.ecosystem == freshness.PYPI_ECOSYSTEM},
            {"crawl4ai", "playwright", "patchright", "brotli"},
        )
        self.assertEqual(
            {pin.package for pin in pins if pin.ecosystem == freshness.GO_ECOSYSTEM},
            {"go"},
        )
        self.assertEqual(
            {pin.package for pin in pins if pin.ecosystem == freshness.GITHUB_ECOSYSTEM},
            {"oven-sh/bun", "astral-sh/uv", "tsl0922/ttyd", "Homebrew/brew"},
        )
        self.assertEqual(
            {pin.package for pin in pins if pin.family == freshness.RUNTIME_FAMILY},
            {"openclaw", "@openclaw/acpx"},
        )
        self.assertEqual(
            {pin.package for pin in pins if pin.family == freshness.REPORT_FAMILY},
            {"Homebrew/brew"},
        )

    def test_new_dockerfile_global_npm_pin_is_discovered_automatically(self):
        source = """\
RUN npm install -g openclaw@2026.11.6 \\
    && npm install -g node-llama-cpp@3.22.3 \\
    && npm install -g mcporter@0.17.1 \\
    && npm install -g pnpm@12.21.0 \\
    && npm install -g example-tool@2.0.0
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Dockerfile"
            path.write_text(source, encoding="utf-8")
            pins = freshness.extract_image_pins(path)
        self.assertIn(
            freshness.PackagePin("example-tool", "2.0.0", freshness.IMAGE_FAMILY),
            pins,
        )

    # --- PyPI ecosystem ------------------------------------------------------

    def test_real_dockerfile_pypi_pins_are_included(self):
        pins = freshness.extract_pypi_pins()
        self.assertEqual(
            {pin.package: (pin.operator, pin.pin) for pin in pins},
            {
                "playwright": (">=", "1.64.1"),
                "crawl4ai": ("==", "0.9.6"),
                "patchright": (">=", "1.64.2"),
                "brotli": (">=", "1.2.1"),
            },
        )
        self.assertEqual({pin.family for pin in pins}, {freshness.IMAGE_FAMILY})
        self.assertEqual({pin.ecosystem for pin in pins}, {freshness.PYPI_ECOSYSTEM})

    def test_new_uv_pip_requirement_is_discovered_automatically(self):
        source = """\
RUN uv pip install --system --break-system-packages "crawl4ai==0.9.6" \\
    "playwright>=1.64.1" "patchright>=1.64.2" "brotli>=1.2.1" \\
    && python3 -c 'print("installed")'
RUN uv pip install --system --break-system-packages "example-mcp>=0.1.0"
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Dockerfile"
            path.write_text(source, encoding="utf-8")
            pins = freshness.extract_pypi_pins(path)
        self.assertIn(
            freshness.PackagePin(
                "example-mcp", "0.1.0", freshness.IMAGE_FAMILY,
                freshness.PYPI_ECOSYSTEM, ">=",
            ),
            pins,
        )

    def test_unpinned_pypi_requirement_fails_closed(self):
        source = 'RUN uv pip install --system --break-system-packages requests\n'
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Dockerfile"
            path.write_text(source, encoding="utf-8")
            with self.assertRaises(freshness.PinParseError):
                freshness.extract_pypi_pins(path)

    def test_pypi_floor_pin_satisfied_reports_ok(self):
        pins = [
            freshness.PackagePin(
                "playwright", "1.64.1", freshness.IMAGE_FAMILY,
                freshness.PYPI_ECOSYSTEM, ">=",
            )
        ]
        result, output, error = self.check(pins, pypi_latest={"playwright": "1.65.2"})
        self.assertEqual(result, freshness.EXIT_OK)
        self.assertIn("playwright | pin=>=1.64.1 | latest=1.65.2 | OK", output)
        self.assertEqual(error, "")

    def test_pypi_floor_below_curated_security_floor_fails(self):
        pins = [
            freshness.PackagePin(
                "playwright", "1.63.0", freshness.IMAGE_FAMILY,
                freshness.PYPI_ECOSYSTEM, ">=",
            )
        ]
        result, output, error = self.check(pins, pypi_latest={"playwright": "1.65.2"})
        self.assertEqual(result, freshness.EXIT_DRIFT)
        self.assertIn("playwright | pin=>=1.63.0 | latest=1.65.2 | FAIL", output)
        self.assertIn("below the curated security floor 1.64.1", error)

    def test_pypi_exact_pin_drift_warns_by_default(self):
        pins = [
            freshness.PackagePin(
                "crawl4ai", "0.9.6", freshness.IMAGE_FAMILY,
                freshness.PYPI_ECOSYSTEM, "==",
            )
        ]
        result, output, error = self.check(pins, pypi_latest={"crawl4ai": "0.9.7"})
        self.assertEqual(result, freshness.EXIT_OK)
        self.assertIn("crawl4ai | pin=0.9.6 | latest=0.9.7 | WARN", output)
        self.assertEqual(error, "")

    def test_pypi_exact_pin_below_curated_floor_fails(self):
        pins = [
            freshness.PackagePin(
                "crawl4ai", "0.9.5", freshness.IMAGE_FAMILY,
                freshness.PYPI_ECOSYSTEM, "==",
            )
        ]
        result, output, error = self.check(pins, pypi_latest={"crawl4ai": "0.9.7"})
        self.assertEqual(result, freshness.EXIT_DRIFT)
        self.assertIn("crawl4ai | pin=0.9.5 | latest=0.9.7 | FAIL", output)
        self.assertIn("below the curated security floor 0.9.6", error)

    def test_strict_fails_on_pypi_exact_pin_drift(self):
        pins = [
            freshness.PackagePin(
                "crawl4ai", "0.9.5", freshness.IMAGE_FAMILY,
                freshness.PYPI_ECOSYSTEM, "==",
            )
        ]
        result, output, _ = self.check(
            pins,
            strict=True,
            pypi_latest={"crawl4ai": "0.9.6"},
        )
        self.assertEqual(result, freshness.EXIT_DRIFT)
        self.assertIn("| FAIL", output)

    def test_missing_curated_floor_package_fails_closed(self):
        pins = [
            freshness.PackagePin(
                name, "1.0.0", freshness.IMAGE_FAMILY, freshness.PYPI_ECOSYSTEM, ">="
            )
            for name in ("crawl4ai", "playwright", "patchright")
        ]
        with self.assertRaises(freshness.PinParseError):
            freshness.check_curated_floor_coverage(pins)
        pins.append(
            freshness.PackagePin(
                "brotli", "1.2.1", freshness.IMAGE_FAMILY,
                freshness.PYPI_ECOSYSTEM, ">=",
            )
        )
        freshness.check_curated_floor_coverage(pins)  # must not raise

    # --- Go ecosystem --------------------------------------------------------

    def test_real_dockerfile_go_pin_is_included(self):
        self.assertEqual(
            freshness.extract_go_pin(),
            freshness.PackagePin(
                "go", "1.27.4", freshness.IMAGE_FAMILY, freshness.GO_ECOSYSTEM
            ),
        )

    def test_go_drift_warns_by_default(self):
        pins = [
            freshness.PackagePin("go", "1.24.1", freshness.IMAGE_FAMILY, freshness.GO_ECOSYSTEM)
        ]
        result, output, _ = self.check(pins, go_latest="1.27.4")
        self.assertEqual(result, freshness.EXIT_OK)
        self.assertIn("go | pin=1.24.1 | latest=1.27.4 | WARN", output)

    def test_strict_fails_on_go_drift(self):
        pins = [
            freshness.PackagePin("go", "1.24.1", freshness.IMAGE_FAMILY, freshness.GO_ECOSYSTEM)
        ]
        result, output, _ = self.check(pins, strict=True, go_latest="1.27.4")
        self.assertEqual(result, freshness.EXIT_DRIFT)
        self.assertIn("| FAIL", output)

    def test_missing_go_version_pin_fails_closed(self):
        source = 'RUN echo "no go here"\n'
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Dockerfile"
            path.write_text(source, encoding="utf-8")
            with self.assertRaises(freshness.PinParseError):
                freshness.extract_go_pin(path)

    # --- GitHub release ecosystem --------------------------------------------

    def test_real_dockerfile_github_release_pins_are_included(self):
        pins = freshness.extract_github_release_pins()
        self.assertEqual(
            {pin.package: pin.pin for pin in pins},
            {
                "oven-sh/bun": "bun-v1.4.5",
                "astral-sh/uv": "0.13.13",
                "tsl0922/ttyd": "1.7.7",
            },
        )
        self.assertEqual({pin.family for pin in pins}, {freshness.IMAGE_FAMILY})
        self.assertEqual({pin.ecosystem for pin in pins}, {freshness.GITHUB_ECOSYSTEM})

    def test_unpinned_github_latest_download_fails_closed(self):
        source = """\
RUN curl -fsSL "https://github.com/oven-sh/bun/releases/latest/download/bun-linux-aarch64.zip" \\
    -o /tmp/bun.zip
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Dockerfile"
            path.write_text(source, encoding="utf-8")
            with self.assertRaises(freshness.PinParseError):
                freshness.extract_github_release_pins(path)

    def test_github_release_drift_warns_by_default(self):
        pins = [
            freshness.PackagePin(
                "oven-sh/bun", "bun-v1.4.5", freshness.IMAGE_FAMILY,
                freshness.GITHUB_ECOSYSTEM,
            )
        ]
        result, output, _ = self.check(pins, github_latest={"oven-sh/bun": "bun-v1.4.6"})
        self.assertEqual(result, freshness.EXIT_OK)
        self.assertIn("oven-sh/bun | pin=bun-v1.4.5 | latest=bun-v1.4.6 | WARN", output)

    def test_strict_fails_on_github_release_drift(self):
        pins = [
            freshness.PackagePin(
                "astral-sh/uv", "0.13.13", freshness.IMAGE_FAMILY,
                freshness.GITHUB_ECOSYSTEM,
            )
        ]
        result, output, _ = self.check(
            pins,
            strict=True,
            github_latest={"astral-sh/uv": "0.13.11"},
        )
        self.assertEqual(result, freshness.EXIT_DRIFT)
        self.assertIn("| FAIL", output)

    # --- Homebrew (report-only) -----------------------------------------------

    def test_homebrew_row_reports_latest_and_never_gates(self):
        pin = freshness.PackagePin(
            "Homebrew/brew", "HEAD", freshness.REPORT_FAMILY, freshness.GITHUB_ECOSYSTEM
        )
        result, output, error = self.check([pin], github_latest={"Homebrew/brew": "7.0.17"})
        self.assertEqual(result, freshness.EXIT_OK)
        self.assertIn("Homebrew/brew | pin=HEAD | latest=7.0.17 | INFO", output)
        self.assertEqual(error, "")

    def test_homebrew_lookup_failure_does_not_block_the_gate(self):
        pin = freshness.PackagePin(
            "Homebrew/brew", "HEAD", freshness.REPORT_FAMILY, freshness.GITHUB_ECOSYSTEM
        )
        stdout = io.StringIO()
        stderr = io.StringIO()

        def outage(_repo, _timeout):
            raise freshness.RegistryError("Homebrew lookup failed")

        result = freshness.check_pins(
            [pin],
            github_lookup=outage,
            stdout=stdout,
            stderr=stderr,
        )
        self.assertEqual(result, freshness.EXIT_OK)
        self.assertIn("Homebrew/brew | pin=HEAD | latest=unavailable | ERROR", stdout.getvalue())
        self.assertIn("ERROR (report-only):", stderr.getvalue())
        self.assertNotIn("refusing to pass the release gate", stderr.getvalue())
    # --- Parser hardening (audit 2026-11-28 follow-up) ----------------------

    def _write_dockerfile(self, tmp_path, body):
        path = Path(tmp_path) / "Dockerfile"
        path.write_text(body, encoding="utf-8")
        return path

    def test_uv_flags_with_values_are_consumed(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            df = self._write_dockerfile(tmp, 'RUN uv pip install --system --python 3.12 --index-url https://example.com/simple "crawl4ai==0.9.6" && echo done\n')
            pins = freshness.extract_pypi_pins(df)
            self.assertEqual([p.package for p in pins], ["crawl4ai"])

    def test_uv_unknown_flag_fails_closed_with_named_flag(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            df = self._write_dockerfile(tmp, 'RUN uv pip install --frobnicate "crawl4ai==0.9.6"\n')
            with self.assertRaises(freshness.PinParseError) as ctx:
                freshness.extract_pypi_pins(df)
            self.assertIn("--frobnicate", str(ctx.exception))

    def test_uv_requirement_file_flag_fails_closed(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            df = self._write_dockerfile(tmp, 'RUN uv pip install -r requirements.txt\n')
            with self.assertRaises(freshness.PinParseError):
                freshness.extract_pypi_pins(df)

    def test_github_release_url_in_env_is_checked(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            df = self._write_dockerfile(
                tmp,
                'ENV BUN_URL="https://github.com/oven-sh/bun/releases/download/bun-v1.4.5/bun-linux-x64.zip"\n',
            )
            pins = freshness.extract_github_release_pins(df)
            self.assertEqual([(p.package, p.pin) for p in pins], [("oven-sh/bun", "bun-v1.4.5")])

    def test_github_release_same_repo_two_assets_allowed(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            df = self._write_dockerfile(
                tmp,
                'RUN curl -fSL "https://github.com/oven-sh/bun/releases/download/bun-v1.4.5/bun-linux-x64.zip" -o /tmp/bun.zip \\\n'
                ' && curl -fSL "https://github.com/oven-sh/bun/releases/download/bun-v1.4.5/bun-profile-linux-x64.zip" -o /tmp/bun-profile.zip\n',
            )
            pins = freshness.extract_github_release_pins(df)
            self.assertEqual(len(pins), 2)

    def test_github_release_duplicate_asset_fails_closed(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            df = self._write_dockerfile(
                tmp,
                'RUN curl -fSL "https://github.com/oven-sh/bun/releases/download/bun-v1.4.5/bun-linux-x64.zip" -o /tmp/a \\\n'
                ' && curl -fSL "https://github.com/oven-sh/bun/releases/download/bun-v1.4.5/bun-linux-x64.zip" -o /tmp/b\n',
            )
            with self.assertRaises(freshness.PinParseError):
                freshness.extract_github_release_pins(df)

    def test_github_release_empty_tag_fails_closed(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            df = self._write_dockerfile(
                tmp,
                'RUN curl -fSL "https://github.com/oven-sh/bun/releases/download/" -o /tmp/bun.zip\n',
            )
            with self.assertRaises(freshness.PinParseError):
                freshness.extract_github_release_pins(df)

if __name__ == "__main__":
    unittest.main()
