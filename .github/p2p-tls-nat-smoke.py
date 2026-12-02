"""Verify Tritium TLS and plaintext peer separation on a fresh Linux network."""

import contextlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time


ENDPOINT = "192.168.100.2"
TRANSLATED = "192.168.100.1"


def command(*args):
    return subprocess.check_output(args, text=True, timeout=8)


def enter(pid):
    return ("nsenter", "--net", f"--target={pid}", "--")


@contextlib.contextmanager
def netns():
    with subprocess.Popen(
        ["unshare", "--net", "sh", "-c", "ip link set lo up && echo ready && exec sleep 180"],
        stdout=subprocess.PIPE,
        text=True,
    ) as proc:
        try:
            assert proc.stdout.readline() == "ready\n"
            yield proc.pid
        finally:
            proc.terminate()


def connect(pid, index):
    router, peer = f"rt{index}", f"p{index}"
    prefix = f"192.168.{index}"
    command("ip", "link", "add", router, "type", "veth", "peer", "name", peer)
    command("ip", "link", "set", peer, "netns", str(pid))
    command("ip", "addr", "add", f"{prefix}.1/24", "dev", router)
    command("ip", "link", "set", router, "up")
    command(*enter(pid), "ip", "addr", "add", f"{prefix}.2/24", "dev", peer)
    command(*enter(pid), "ip", "link", "set", peer, "up")
    command(*enter(pid), "ip", "route", "add", "default", "via", f"{prefix}.1")


def wait(check, description, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(0.25)
    raise AssertionError(description)


@contextlib.contextmanager
def node(pid, root, name, binary, *arguments):
    data = root / name
    data.mkdir(exist_ok=True)
    log = data / "console.log"
    with log.open("wb") as file, subprocess.Popen(
        [*enter(pid), binary, f"-datadir={data}", "-testnet=1", "-regtest=1", "-nodns=1",
         "-seedconnect=0", "-lookup=0", "-manager=0", "-mining=0", "-apiauth=0",
         "-apiddos=0", "-apiport=18080", "-apithreads=1", "-threads=1", "-verbose=3", *arguments],
        stdout=file, stderr=subprocess.STDOUT,
    ) as proc:
        try:
            wait(lambda: "Started up in" in log.read_text(errors="replace") or proc.poll() is not None,
                 f"{name} did not start")
            assert proc.poll() is None
            yield
        except Exception:
            lines = log.read_text(errors="replace").splitlines()
            print(f"{name}:\n" + "\n".join(line for line in lines if "ApplyKeepalive" not in line), file=sys.stderr)
            raise
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(12)
                except subprocess.TimeoutExpired:
                    proc.kill()


def inbound(pid):
    response = command(*enter(pid), "curl", "--max-time", "2", "-fsS",
                       "http://127.0.0.1:18080/system/list/peers")
    return [p for p in json.loads(response)["result"] if p["version"] > 0 and not p["outgoing"]]


def main(binary):
    assert Path("/proc/self/ns/net").readlink() != Path("/proc/1/ns/net").readlink()
    with tempfile.TemporaryDirectory(prefix="nexus-nat-") as directory:
        root = Path(directory)
        with netns() as server, netns() as secure, netns() as legacy:
            command("sysctl", "-qw", "net.ipv4.ip_forward=1")
            for index, pid in enumerate((server, secure, legacy), 100):
                connect(pid, index)
            command("iptables", "-t", "nat", "-A", "POSTROUTING", "-o", "rt100",
                    "-s", "192.168.100.0/22", "-j", "SNAT", "--to-source", TRANSLATED)
            command(*enter(secure), "ping", "-c", "1", "-W", "2", ENDPOINT)

            listen = ("-p2ptls=1", "-p2ptlsport=19777", "-port=19778",
                      f"-llpallowip={TRANSLATED}:19777", f"-llpallowip={TRANSLATED}:19778")
            dial = ("-listen=0", "-p2ptls=1", f"-connect={ENDPOINT}:19777")
            with node(server, root, "server", binary, *listen):
                with node(secure, root, "tls", binary, *dial):
                    wait(lambda: any(p["tls"] for p in inbound(server)), "TLS VERSION exchange failed")
                    with node(legacy, root, "legacy", binary, "-listen=0", "-ssl=0",
                              "-port=19778", f"-connect={ENDPOINT}"):
                        def coexist():
                            peers = inbound(server)
                            if len(peers) != 2:
                                return False
                            assert {p["tls"] for p in peers} == {True, False}, peers
                            assert {p["address"].rsplit(":", 1)[0] for p in peers} == {TRANSLATED}, peers
                            assert len({p["session"] for p in peers}) == 2, peers
                            return True

                        wait(coexist, "independent TLS and plaintext peers did not coexist")

            with node(server, root, "server", binary, *listen, "-p2ptlsrequired=1"):
                with node(secure, root, "tls", binary, *dial):
                    wait(lambda: any(p["tls"] for p in inbound(server)), "strict mode did not admit its TLS peer")
                    result = subprocess.run(
                        [*enter(legacy), sys.executable, "-c",
                         "import socket; socket.create_connection(('192.168.100.2', 19778), 2)"],
                        capture_output=True, text=True, timeout=5,
                    )
                    assert result.returncode and "ConnectionRefusedError" in result.stderr, result
    print("Routed NAT: independent TLS and plaintext peers shared one translated IP; strict mode rejected plaintext")


if __name__ == "__main__":
    main(str(Path(sys.argv[1]).resolve(strict=True)))
