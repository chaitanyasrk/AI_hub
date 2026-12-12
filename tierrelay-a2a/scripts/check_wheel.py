"""Exercise the two installed console processes over a loopback TCP connection."""

import json
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx

cli = str(Path(sys.executable).with_name("tierrelay"))
with socket.socket() as reservation:
    reservation.bind(("127.0.0.1", 0))
    port = str(reservation.getsockname()[1])

server = subprocess.Popen([cli, "serve", "--port", port], stdout=sys.stderr)
try:
    card_url = f"http://127.0.0.1:{port}/.well-known/agent-card.json"
    deadline = time.monotonic() + 20
    with httpx.Client(timeout=1, trust_env=False) as http:
        while time.monotonic() < deadline:
            if server.poll() is not None:
                raise SystemExit("Pricing specialist exited before startup")
            try:
                http.get(card_url).raise_for_status()
                break
            except httpx.ConnectError:
                time.sleep(0.1)
        else:
            raise SystemExit("Pricing specialist did not become ready")
    output = subprocess.check_output([cli, "ask", "--port", port], timeout=20)
    result = json.loads(output)
    if result["cents"] != {
        "old_total": 80000,
        "new_total": 108000,
        "quantity_effect": 40000,
        "tier_effect": -12000,
        "total_change": 28000,
    }:
        raise SystemExit("The installed clients produced an incorrect price reconciliation")
    print(json.dumps(result, indent=2))
finally:
    server.terminate()
    server.wait(timeout=10)
