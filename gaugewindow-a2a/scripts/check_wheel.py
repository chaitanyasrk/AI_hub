"""Verify the installed coordinator against two separately running A2A HTTP servers."""

import json
import socket
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path

import httpx


def stop(process):
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def ready(http, port, process):
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise SystemExit("Calendar service exited before discovery")
        try:
            http.get(f"http://127.0.0.1:{port}/.well-known/agent-card.json").raise_for_status()
            return
        except httpx.ConnectError:
            time.sleep(0.1)
    raise SystemExit("Calendar service did not become ready")


def main():
    reports = Path(sys.argv[1])
    cli = str(Path(sys.executable).with_name("gaugewindow"))
    with socket.socket() as a, socket.socket() as b:
        for sock in [a, b]:
            sock.bind(("127.0.0.1", 0))
        ports = [str(sock.getsockname()[1]) for sock in (a, b)]
    with ExitStack() as stack, httpx.Client(trust_env=False, timeout=2) as http:
        for role, port in zip(("line", "gauge"), ports, strict=True):
            agent = subprocess.Popen([cli, "serve", role, "--port", port], stdout=sys.stderr)
            stack.callback(stop, agent)
            ready(http, port, agent)
        command = [cli, "ask", "--line-port", ports[0], "--gauge-port", ports[1]]
        answer = json.loads(
            subprocess.check_output(
                [*command, "--description", "inspect the pressure control body"], timeout=40
            )
        )
        rejection = json.loads(subprocess.check_output([*command, "--sku", "HUB"], timeout=40))
        if answer["slot"] != {
            "bay": "B",
            "start": 90,
            "end": 135,
            "line_offer": "L-B1",
            "gauge_offer": "G-B1",
        }:
            raise SystemExit("Installed agents failed to identify the joint window")
        if rejection["slot"] is not None or rejection["reason"] != "different_bays":
            raise SystemExit("Installed agents combined offers from different bays")
        stop(agent)
        failed = subprocess.run(
            [*command, "--sku", "VALVE"], check=False, capture_output=True, timeout=40
        )
        if failed.returncode != 2 or failed.stdout:
            raise SystemExit("Missing specialist must produce an error without a proposed slot")
        (reports / "loopback.json").write_text(
            json.dumps(
                {
                    "available": answer,
                    "different_bays": rejection,
                    "unavailable_agent_exit": failed.returncode,
                },
                indent=2,
            )
        )
    result = json.loads(subprocess.check_output([cli, "bench"], timeout=60))
    if (
        result["exact_slot_matches"] != 18
        or result["methods"]["both_have_offers"]["false_available"] != 4
    ):
        raise SystemExit("Installed benchmark diverges from the labeled shift")
    (reports / "benchmark.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
