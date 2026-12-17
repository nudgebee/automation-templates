"""The uptime pack's parse and the server's list of targets agree.

The server reads the same `urls` setting to decide which hosts a run of
check_urls may reach (only those it declares under `egress`). This test runs
the pack's own parse step over the server's fixture of setting values
(fixtures/uptime_targets.json, a copy of the server's
internal/egress/testdata/extract_targets.json) and checks both name the same
targets. A target only the pack reads would be probed and refused; one only
the server reads would be allowed but never probed.
"""

import json
import os
import shutil
import subprocess
import unittest

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTOMATION = os.path.join(ROOT, "bees", "uptime_monitor", "automations", "check_urls.yaml")
FIXTURE = os.path.join(ROOT, "tests", "fixtures", "uptime_targets.json")
DEFAULT_PORTS = {"http": 80, "https": 443}


def parse_expression():
    with open(AUTOMATION) as f:
        doc = yaml.safe_load(f)
    for task in doc["definition"]["tasks"]:
        if task["id"] == "parse":
            return task["params"]["expression"]
    raise AssertionError("check_urls has no parse step")


def run_parse(expression, urls):
    script = "var data = %s;\nprocess.stdout.write(JSON.stringify(%s));" % (
        json.dumps({"urls": urls, "timeout_seconds": 10, "retries": 2}),
        expression.strip(),
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def as_server_target(t):
    """A parsed pack target in the server's form: scheme, host (ASCII), port."""
    scheme = t["scheme"] if t["probe_type"] == "http" else t["probe_type"]
    host = t["host"].strip("[]").rstrip(".").lower()
    host = host.encode("idna").decode("ascii") if not host.replace(".", "").replace(":", "").isalnum() or any(ord(c) > 127 for c in host) else host
    target = {"scheme": scheme, "host": host}
    if scheme != "dns":
        target["port"] = int(t["port"]) if str(t["port"]) else DEFAULT_PORTS[scheme]
    return target


@unittest.skipUnless(shutil.which("node"), "node runs the pack's parse")
class UptimeTargetsMatchTheServer(unittest.TestCase):
    def test_every_fixture_value(self):
        expression = parse_expression()
        with open(FIXTURE) as f:
            cases = json.load(f)
        self.assertTrue(cases)
        for case in cases:
            with self.subTest(case["name"]):
                parsed = run_parse(expression, case["value"])
                got = [as_server_target(t) for t in parsed["targets"]]
                self.assertEqual(case["targets"], got)


if __name__ == "__main__":
    unittest.main()
