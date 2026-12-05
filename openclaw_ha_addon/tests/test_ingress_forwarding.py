#!/usr/bin/env python3
"""Regression tests for the HA-ingress forwarded-header contract.

Background (2026-12): HA Core >= 2026.11 sends `X-Forwarded-Prefix` on every
ingress request. The add-on's nginx used to strip ALL forwarded headers, so
the gateway saw loopback traffic with a forwarded-header "smell" but no
X-Forwarded-For to attribute an identity -> 403 proxy_attribution_required on
all gateway-authenticated routes. The fix forwards the HA-built XFF chain
(extended by the supervisor peer) and ensures the base trusted proxies
(loopback + hassio range) are present in gateway.trustedProxies.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock
import sys

ADDON_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ADDON_DIR))

import oc_config_helper as config_helper  # noqa: E402

NGINX_TPL = ADDON_DIR / "nginx.conf.tpl"


class NginxIngressForwardingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tpl = NGINX_TPL.read_text(encoding="utf-8")

    def test_no_empty_x_forwarded_for_anywhere(self) -> None:
        self.assertNotIn('proxy_set_header X-Forwarded-For ""', self.tpl)
        self.assertNotIn("proxy_set_header X-Forwarded-For ''", self.tpl)

    def test_ingress_locations_forward_the_client_chain(self) -> None:
        self.assertGreaterEqual(
            self.tpl.count("proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;"),
            5,
            "all gateway-proxying ingress locations must forward the XFF chain",
        )

    def test_ingress_locations_forward_host_and_proto_when_present(self) -> None:
        self.assertIn("proxy_set_header X-Forwarded-Host $http_x_forwarded_host;", self.tpl)
        self.assertIn("proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;", self.tpl)


class TrustedProxiesEnsureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.config_path = Path(self.temp.name) / "openclaw.json"
        patcher = mock.patch.object(config_helper, "CONFIG_PATH", self.config_path)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_apply(self, existing_proxies):
        cfg = {
            "gateway": {
                "mode": "local",
                "port": 18790,
                "bind": "loopback",
                "auth": {"mode": "token"},
            }
        }
        if existing_proxies is not None:
            cfg["gateway"]["trustedProxies"] = existing_proxies
        self.config_path.write_text(json.dumps(cfg), encoding="utf-8")
        ok = config_helper.apply_network_settings(
            network_mode="lan_https",
            mode="local",
            remote_url="",
            bind_mode="loopback",
            port=18789,
            internal_port=18790,
            enable_openai_api=False,
            auth_mode="token",
            trusted_proxies_csv="",
            tls_enabled_str="false",
            tls_auto_str="false",
            tailscale_mode="",
        )
        self.assertTrue(ok)
        return json.loads(self.config_path.read_text(encoding="utf-8"))["gateway"]["trustedProxies"]

    def test_base_proxies_added_when_missing(self) -> None:
        result = self.run_apply(None)
        for required in ("127.0.0.1", "::1", "172.30.32.0/23"):
            self.assertIn(required, result)

    def test_existing_proxies_preserved_and_extended(self) -> None:
        result = self.run_apply(["192.168.178.68", "172.16.0.0/12"])
        self.assertIn("192.168.178.68", result)
        self.assertIn("172.16.0.0/12", result)
        for required in ("127.0.0.1", "::1", "172.30.32.0/23"):
            self.assertIn(required, result)

    def test_idempotent(self) -> None:
        first = self.run_apply(["127.0.0.1", "::1", "172.30.32.0/23"])
        self.assertEqual(first.count("127.0.0.1"), 1)
        second = self.run_apply(first)
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
