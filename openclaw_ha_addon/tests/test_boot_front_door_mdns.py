#!/usr/bin/env python3
"""v0.7.13.57 regression guards: watchdog-safe nginx boot + mDNS backend wiring.

Static checks on run.sh/config.yaml/Dockerfile plus a behavioural check of the
options flattening (mdns_backend) using the jq program embedded in run.sh.
"""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ADDON_DIR = Path(__file__).resolve().parents[1]
RUN_SH = (ADDON_DIR / "run.sh").read_text()
CONFIG = yaml.safe_load((ADDON_DIR / "config.yaml").read_text())
DOCKERFILE = (ADDON_DIR / "Dockerfile").read_text()


def line_of(needle: str) -> int:
    return RUN_SH[: RUN_SH.index(needle)].count("\n") + 1


class NginxFrontDoor(unittest.TestCase):
    def test_nginx_start_is_defined_before_slow_boot_steps(self):
        start = line_of("start_nginx_front_door() {")
        for later in (
            "openclaw_exec_with_image_node openclaw --version",  # Node cold start
            'CERT_DIR="/config/certs"',  # TLS work
            'echo "Starting D-Bus system bus',  # D-Bus/Avahi
            "start_ttyd\n",  # terminal (up to 30 s wait)
            "configure_avahi_mdns() {",
        ):
            self.assertLess(start, line_of(later), f"nginx must start before: {later}")

    def test_early_start_gated_on_lan_https_only(self):
        early = RUN_SH.index('NGINX_FRONT_DOOR_STARTED="false"')
        gate = RUN_SH.index('if [ "$ENABLE_HTTPS_PROXY" != "true" ]; then', early)
        self.assertLess(early, gate)
        # late start path kept for lan_https
        self.assertIn('if [ "$NGINX_FRONT_DOOR_STARTED" != "true" ]; then', RUN_SH)

    def test_ingress_port_known_before_early_start(self):
        self.assertLess(line_of("INGRESS_PORT=49200"), line_of("  start_nginx_front_door || echo"))

    def test_nginx_pid_survives_shutdown_state_reset(self):
        self.assertIn('GW_RELAY_PID=""\n# v0.7.13.57: nginx is already running', RUN_SH)
        self.assertNotIn('\nNGINX_PID=""\n', RUN_SH)

    def test_boot_timing_marker_and_non_fatal_start(self):
        self.assertIn('echo "INFO: nginx front door bound to :${INGRESS_PORT} after ${SECONDS}s of boot', RUN_SH)
        self.assertIn("start_nginx_front_door || echo \"WARN: early nginx start failed", RUN_SH)

    def test_render_landing_reloads_running_nginx_and_passes_tab_flags(self):
        self.assertIn('SHOW_WEBUI="${SHOW_WEBUI:-$ENABLE_WEBUI}" SHOW_TERMINAL="true" SHOW_DOCS="${SHOW_DOCS:-$ENABLE_DOCS}"', RUN_SH)
        self.assertIn('if [ "$label" != "startup" ] || [ "$_nginx_running" = true ]; then', RUN_SH)

    def test_healthcheck_probes_front_door_only(self):
        # 0.7.13.59: the HEALTHCHECK must prove the nginx front door only.
        # The gateway is supervised by run.sh (restart+doctor), and a long
        # image-activation/doctor window used to mark the container unhealthy,
        # at which point the Supervisor SIGTERMed it mid-doctor (2026-12-25).
        self.assertIn("HEALTHCHECK --interval=30s --timeout=10s --start-period=120s --retries=4", DOCKERFILE)
        self.assertIn("wget --no-verbose --tries=1 --spider http://localhost:49200/api/health || exit 1", DOCKERFILE)
        self.assertNotIn("18790/healthz", DOCKERFILE)
        self.assertNotIn("${GW_PORT}/healthz", DOCKERFILE)


class MdnsBackend(unittest.TestCase):
    def test_config_schema_and_default(self):
        schema = CONFIG["schema"]["gateway_ext"]["mdns_backend"]
        default = CONFIG["options"]["gateway_ext"]["mdns_backend"]
        self.assertEqual(schema, "list(avahi|bonjour)?")
        self.assertEqual(default, "avahi")

    def test_dockerfile_installs_avahi(self):
        zone1 = DOCKERFILE[: DOCKERFILE.index("Zone 2")]
        self.assertRegex(zone1, r"\bavahi-daemon \\\n")
        self.assertRegex(zone1, r"\bavahi-utils \\\n")

    def test_run_sh_wires_backend(self):
        self.assertIn("mdns_backend: .gateway_ext.mdns_backend,", RUN_SH)
        self.assertIn('MDNS_BACKEND=$(jq -r \'.mdns_backend // "avahi"\' "$OPTIONS_FILE")', RUN_SH)
        self.assertIn("|MDNS_MODE|MDNS_BACKEND|", RUN_SH)  # reserved from gateway_env_vars
        # avahi mode disables the bundled ciao advertiser
        self.assertIn('MDNS_USE_AVAHI="true"\n    export OPENCLAW_DISABLE_BONJOUR="true"', RUN_SH)
        # roll-back path keeps ciao, no avahi
        self.assertIn('INFO: mDNS via bonjour (mdns_backend=$MDNS_BACKEND), skipping Avahi start', RUN_SH)
        # mdns_mode=off still wins
        self.assertIn('if [ "$MDNS_MODE" = "off" ]; then\n  export OPENCLAW_DISABLE_BONJOUR="true"', RUN_SH)

    def test_avahi_service_and_interface_selection(self):
        self.assertIn("<type>_openclaw-gw._tcp</type>", RUN_SH)
        self.assertIn("<port>${GATEWAY_PORT}</port>", RUN_SH)
        self.assertIn("use-ipv6=no", RUN_SH)
        self.assertIn("lan_ifaces=\"allow-interfaces=${lan_iface}\"", RUN_SH)
        self.assertIn("lan_ifaces=\"deny-interfaces=docker0,hassio,homeassistant\"", RUN_SH)
        for txt in ("role=gateway", "gatewayPort=", "lanHost=", "displayName=", "transport=gateway"):
            self.assertIn(f"<txt-record>{txt}", RUN_SH)

    def test_flatten_program_carries_mdns_backend(self):
        # Extract the jq program run.sh uses for sectioned options layouts.
        m = re.search(r"\n  jq '\n(.*?)\n  ' \"\$OPTIONS_FILE\"", RUN_SH, re.S)
        self.assertIsNotNone(m, "flatten jq program not found")
        program = m.group(1)
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump({"gateway_ext": {"mdns_backend": "bonjour"}}, fh)
            path = fh.name
        out = subprocess.run(["jq", program, path], capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(out.stdout)["mdns_backend"], "bonjour")

    def test_ciao_guard_untouched(self):
        self.assertIn("COPY ciao-mdns-guard /openclaw_ha_addon/ciao-mdns-guard", DOCKERFILE)


if __name__ == "__main__":
    unittest.main()
