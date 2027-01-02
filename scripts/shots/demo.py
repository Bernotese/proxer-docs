"""A Proxer with sample data, to take the screenshots of this documentation from.

It is the real Proxer of a checkout, with the stand-ins its own tests use for everything outside: Proxmox VE, the
guests, the DNS server, Nginx Proxy Manager, TrueNAS and the backup server. Nothing leaves this machine.

    <proxer>/backend/.venv/bin/python scripts/shots/demo.py --proxer <proxer> [--scene main] [--port 8790]

Prints "ready" when the data is there. The scenes are described in README.md. Login: admin / PASSWORD below.
"""
from __future__ import annotations

import argparse
import base64
import functools
import hashlib
import http.server
import io
import json
import math
import os
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

SCENES = ("empty", "fresh", "image", "first", "main", "changes", "replace", "guide", "lab", "states", "services", "assistant")
VERSION = "0.37.0"  # the version the documentation describes
PASSWORD = "sample-password-for-the-demo"
ap = argparse.ArgumentParser()
ap.add_argument("--proxer", default=os.environ.get("PROXER_SRC", "../proxer"))
ap.add_argument("--scene", choices=SCENES, default="main")
ap.add_argument("--port", type=int, default=8790)
args = ap.parse_args()
BE, SCENE = Path(args.proxer).resolve() / "backend", args.scene
sys.path[:0] = [str(BE), str(BE / "tests")]
FULL = SCENE in ("main", "changes", "replace", "guide", "lab", "states", "services", "assistant")
GB, HOUR, DAY = 1 << 30, 3600, 86400
NOW = time.time()

# --- the folders of an installation, in a temporary one ---------------------------------------------------
T = Path(tempfile.mkdtemp(prefix="proxer-demo-"))
ETC, VAR = T / "etc/proxer", T / "var/lib/proxer"
signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
for d in (ETC / "ssh", ETC / "tls", VAR / "backups", T / "opt/proxer/src/.git", T / "usr/local/bin", T / "run"):
    d.mkdir(parents=True)
os.chdir(T)


def pem(names: list[str], days: int, age: int = 1, issuer: str | None = None, ips: tuple[str, ...] = ()) -> tuple[str, str]:
    """(certificate, key), self-signed or with the name of another issuer."""
    from ipaddress import ip_address

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization as z
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    def name(s: str) -> x509.Name:
        return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, s)])
    key, now = ec.generate_private_key(ec.SECP256R1()), datetime.now(UTC)
    pub = x509.SubjectKeyIdentifier.from_public_key(key.public_key())
    cert = (x509.CertificateBuilder().subject_name(name(names[0])).issuer_name(name(issuer or names[0]))
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(days=age)).not_valid_after(now + timedelta(days=days))
            .add_extension(x509.BasicConstraints(ca=issuer is None, path_length=None), True)
            .add_extension(x509.KeyUsage(True, False, False, False, False, issuer is None, False, False, False), True)
            .add_extension(pub, False)
            .add_extension(x509.SubjectAlternativeName([*map(x509.DNSName, names), *(x509.IPAddress(ip_address(i)) for i in ips)]), False)
            .sign(key, hashes.SHA256()))
    return (cert.public_bytes(z.Encoding.PEM).decode(),
            key.private_bytes(z.Encoding.PEM, z.PrivateFormat.PKCS8, z.NoEncryption()).decode())


crt, key = pem(["proxer.home.arpa"], 240, 125, "Home CA")
(ETC / "tls/proxer.crt").write_text(crt)
(ETC / "tls/proxer.key").write_text(key)
(ETC / "ssh/id_ed25519").write_text("x")
(ETC / "ssh/id_ed25519.pub").write_text("ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIExampleExampleExampleExampleExampleExample00 proxer@proxer\n")
(ETC / "secrets.env").write_text("PROXMOX_VE_API_TOKEN=proxer@pve!proxer=00000000-0000-0000-0000-000000000000\nPROXMOX_VE_ENDPOINT=https://10.0.0.2:8006/\n")
(ETC / "backup.pass").write_text("sample-passphrase\n")
(ETC / "backup.pass").chmod(0o600)
MOUNT = T / "mnt/proxer-storage"
(MOUNT / "snippets").mkdir(parents=True)
ENV = {"PROXER_WORKSPACE": VAR / "workspace", "PROXER_CONFIG_DIR": ETC, "PROXER_BACKUP_DIR": VAR / "backups", "PROXER_PORT": 443,
       "PROXER_HTTP_REDIRECT_PORT": 80, "PROXER_HOST": "0.0.0.0", "PROXER_TLS_CERT": ETC / "tls/proxer.crt", "PROXER_TLS_KEY": ETC / "tls/proxer.key"}
(ETC / "proxer.env").write_text("".join(f"{k}={v}\n" for k, v in ENV.items()) + "PROXER_GIT_NAME=Proxer\nPROXER_GIT_EMAIL=proxer@home.arpa\n")
os.environ.update({k: str(v) for k, v in ENV.items()}, PROXER_GIT_NAME="Proxer", PROXER_GIT_EMAIL="proxer@home.arpa",
                  GIT_CONFIG_GLOBAL=str(T / "gitconfig"), GIT_CONFIG_NOSYSTEM="1", HOME=str(T), TZ="Europe/Berlin")
(T / "gitconfig").write_text("[user]\n\tname = Proxer\n\temail = proxer@home.arpa\n[init]\n\tdefaultBranch = main\n")
time.tzset()

import proxer  # noqa: E402

proxer.__version__ = VERSION

# --- the hub: the copy that comes with Proxer, first with an older nginx -------------------------------------
HUB = T / "hub"
shutil.copytree(BE / "proxer/hub_snapshot", HUB)
HUB_NEW = json.loads((HUB / "index.json").read_text())
HUB_OLD = json.loads(json.dumps(HUB_NEW))


def older(mid: str, version: str, *subs: tuple[str, str]) -> None:
    """An earlier version of a module, made from the present one, so that there is an update to show."""
    v, out = HUB_OLD["modules"][mid]["versions"][0], io.BytesIO()
    with tarfile.open(HUB / v["archive"]) as src, tarfile.open(fileobj=out, mode="w:gz") as dst:
        for m in src:
            data = src.extractfile(m).read() if m.isfile() else b""
            if m.name.endswith("module.yaml"):
                s = data.decode().replace(f"version: {v['version']}", f"version: {version}", 1)
                for a, b in subs:
                    assert a in s, a
                    s = s.replace(a, b)
                data = s.encode()
            m.size = len(data)
            dst.addfile(m, io.BytesIO(data))
    p = f"modules/{mid}/{mid}-{version}.tar.gz"
    (HUB / p).write_bytes(out.getvalue())
    e = {**v, "version": version, "archive": p, "sha256": hashlib.sha256(out.getvalue()).hexdigest(), "size": len(out.getvalue())}
    HUB_OLD["modules"][mid] = {**HUB_OLD["modules"][mid], "latest": version, "versions": [e]}
    HUB_NEW["modules"][mid]["versions"].append(e)


older("postgresql", "1.1.0", ("(scram-sha-256). Turning it off again switches back to\n  localhost.", "(scram-sha-256)."))
(HUB / "index.json").write_text(json.dumps(HUB_OLD if FULL else HUB_NEW))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a: object) -> None:
        pass


hub_server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(HUB)))
threading.Thread(target=hub_server.serve_forever, daemon=True).start()

# Nothing goes out: a notification is answered here, everything else has a stand-in below.
import httpx  # noqa: E402

_send = httpx.HTTPTransport.handle_request
httpx.HTTPTransport.handle_request = lambda self, q: _send(self, q) if q.url.host in ("127.0.0.1", "localhost") else httpx.Response(204)

# --- Proxmox VE -------------------------------------------------------------------------------------------
from fakepve import FakePVE  # noqa: E402

ADDRESS = {"web01": "10.0.0.21", "db01": "10.0.0.22", "docs01": "10.0.0.23", "dns01": "10.0.0.53", "lab01": "10.0.0.24", "photos01": "10.0.0.25", "pbs": "10.0.0.50"}
LOAD = {"web01": (.04, .38, 23.2), "db01": (.11, .63, 23.2), "docs01": (.07, .52, 9.4), "photos01": (.09, .47, 9.4), "dns01": (.02, .22, 41), "lab01": (.01, .31, 6.1),
        "media": (.05, .44, 41), "mqtt": (.01, .12, 41)}
# The load of the last 30 days for the page Optimization: share of the cores in the mean and at the most, share of the memory a VM needs
# at the most. What Proxmox counts as used is more, with the file cache.
MONTH = {"web01": (.05, .5, .52), "db01": (.12, .72, .66), "docs01": (.03, .28, .31), "photos01": (.1, .8, .58), "dns01": (.02, .3, .24), "lab01": (.01, .3, .42)}


def wave(n: int) -> float:
    """0..1, higher in the evening and different every day; n: half hours."""
    return (.25 + .5 * max(0, math.sin((n % 48 - 20) / 48 * 2 * math.pi)) + .25 * (n * 7919 % 101) / 101) * (.75 + .25 * (n // 48 * 31 % 11) / 11)


class PVE(FakePVE):
    def _row(self, vm: dict) -> dict:
        r = super()._row(vm)
        if vm["status"] == "running" and r["name"] in LOAD:
            c, m, d = LOAD[r["name"]]
            r.update(cpu=c, mem=int(r["maxmem"] * m), uptime=int(d * DAY))
        return r

    def route(self, method: str, path: str, data: dict, params: dict) -> object:
        for i, vm in self.vms.items():
            if (name := vm["config"].get("name")) in ADDRESS and FULL:
                self.agent_ips[i] = [ADDRESS[name]]
        if FULL and method == "GET" and (m := re.search(r"/lxc/(\d+)/interfaces$", path)):
            net = re.search(r"ip=([\d.]+/\d+)", str(self.vms[int(m[1])]["config"].get("net0", "")))
            return [{"name": "eth0", "hwaddr": "bc:24:11:0a:0b:0d", **({"inet": net[1]} if net else {})}]
        if FULL and method == "GET" and (m := re.search(r"/(\d+)/rrddata$", path)) and params.get("timeframe") == "month":
            row = self._row(self.vms[int(m[1])])
            mean, top, need = MONTH.get(row["name"], (.05, .5, .5))
            used = need if row["type"] == "lxc" else .93
            now = int(time.time()) // 1800 * 1800
            return [{"time": now - (1440 - n) * 1800, "maxcpu": row["maxcpu"], "maxmem": row["maxmem"], "mem": int(row["maxmem"] * used * (.8 + .2 * wave(n))),
                     "cpu": (top if params.get("cf") == "MAX" else 2 * mean) * wave(n)} for n in range(1441)]
        out = super().route(method, path, data, params)
        if path == "/cluster/resources":
            for r in out:
                if r["type"] == "node":
                    r.update(cpu=.14, maxcpu=16, maxmem=64 * GB, mem=27 * GB, uptime=41 * DAY, disk=22 * GB, maxdisk=94 * GB)
        return out


pve = PVE("pve")
if FULL:
    pve.permissions["/vms"] = {"VM.Audit": 1}  # Proxer may read every machine, not only those of its pool
pve.auto_ip = not FULL  # with fixed addresses the guests report those
pve.storages[0]["resource"] = {"disk": 310 * GB, "maxdisk": 930 * GB}
pve.storages[1]["content"] = "snippets,import,vztmpl"
pve.storages[1]["resource"] = {"disk": 38 * GB, "maxdisk": 94 * GB}
pve.storage_content["proxer"].append({"volid": "proxer:vztmpl/debian-13-standard_13.1-2_amd64.tar.zst", "content": "vztmpl"})
IMAGE = "ubuntu-24.04" if FULL else "ubuntu-26.04"
if SCENE not in ("empty", "fresh"):
    pve.add_image_template(9000, IMAGE, f"{IMAGE}-20261224-0400")
if FULL:
    pve.add_image_template(9001, "home-assistant-os", "home-assistant-os-20261220-1012")
    if SCENE == "replace":
        pve.add_image_template(9002, "ubuntu-26.04", "ubuntu-26.04-20261224-0412")
    if SCENE == "guide":
        pve.add_image_template(9003, "debian-13", "debian-13-20261224-0420")
    pve.add_vm(210, "media", status="running", cores=4, memory="8192", scsi1="local-lvm:vm-210-disk-1,size=200G",
               net0="virtio=BC:24:11:0A:0B:0C,bridge=vmbr0", ipconfig0="ip=10.0.0.40/24,gw=10.0.0.1", agent="0", tags="media", description="Films and music")
    pve.vms[210]["config"]["scsi0"] = "local-lvm:vm-210-disk-0,size=32G"
    pve.add_ct(211, "mqtt", status="running", cores=1, memory=512, net0="name=eth0,bridge=vmbr0,hwaddr=BC:24:11:0A:0B:0D,ip=10.0.0.41/24,gw=10.0.0.1,type=veth")

# --- the guests: files, packages and services are kept in memory, so a second run finds what the first did -----
from proxer.engine.ssh import Result  # noqa: E402

FACTS = ("uid=0\nos_id=debian\nos_version=13\nos_name=Debian GNU/Linux 13 (trixie)\narch=arm64\nkernel=6.12.47+rpt-rpi-v8\ncpus=4\nmemory_mb=3904\n"
         "hostname=pi01\nmodel=Raspberry Pi 4 Model B Rev 1.5\n")
COMPOSE = "services:\n  whoami:\n    image: traefik/whoami:v1.11\n    ports: ['8081:80']\n    restart: unless-stopped\n"


class World:
    files: dict[tuple[str, str], bytes] = {}
    missing: dict[str, set[str]] = {}  # packages and services that are not there yet
    down: set[tuple[str, str]] = set()  # (machine, words in the script of a check): does not answer
    broken_apt: set[str] = set()


def _docker(name: str, project: str, service: str, image: str) -> str:
    lab = {"com.docker.compose.project": project, "com.docker.compose.service": service, "com.docker.compose.project.working_dir": f"/srv/{project}",
           "com.docker.compose.project.config_files": f"/srv/{project}/compose.yaml"} if project else {}
    return " ".join(json.dumps(x) for x in (f"/{name}", image, "running", lab))


# What the model of the AI mode said to these questions, recorded: each round is a text or the tools it calls.
SAID: dict[str, list[str | list[tuple[str, dict]]]] = {
    "Which machines need updates?": [[("get_updates", {})], "pi01: 3 packages; web01: 12 packages, 3 security."],
    "Give web01 8 GB of memory": [[("propose_change_machine", {"name": "web01", "what": "memory_gb", "mode": "set_to", "value": 8})]],
}


def model(asked: dict) -> str:
    """The language model: the recorded answer, or with DEMO_MODEL=<url> that of a real one, printed to be recorded."""
    if url := os.environ.get("DEMO_MODEL"):
        r = subprocess.run(["curl", "-sS", "-H", "Content-Type: application/json", "--data-binary", "@-", "-w", "\n%{http_code}", f"{url}/v1/chat/completions"],
                           input=json.dumps(asked), capture_output=True, text=True)
        print("MODEL", r.stdout, flush=True)
        return r.stdout
    last = max(i for i, m in enumerate(asked["messages"]) if m["role"] == "user")
    said = SAID[asked["messages"][last]["content"]][sum(m["role"] == "assistant" for m in asked["messages"][last:])]
    message = {"content": said} if isinstance(said, str) else {"content": "", "tool_calls": [
        {"id": f"c{i}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}} for i, (name, args) in enumerate(said)]}
    return json.dumps({"choices": [{"message": message}]}) + "\n200"


class Guest:
    def __init__(self, vm: object, host: str):
        self.vm, self.host, self.name = vm, host, vm.name

    def unshare(self) -> None:
        pass

    def run(self, script: str, timeout: float = 900) -> Result:
        n, w, script = self.name, World, script.removeprefix("set -euo pipefail\n")
        out = functools.partial(Result, 0, err="")
        if "ask() {" in script and "base64 -d | timeout" in script:  # several questions in one call: one by one instead
            return out("")
        if "MemAvailable" in script:
            kb = getattr(self.vm, "memory_mb", 3904) * 1024
            return out(f"MemTotal: {kb} kB\nMemAvailable: {int(kb * (1 - MONTH.get(n, (0, 0, .5))[2] * .8))} kB\nSwapTotal: 0 kB\nSwapFree: 0 kB\noom_kill 0\nuptime {20 * DAY}\n")
        if "@@check" in script:
            if any(m == n and words in script for m, words in w.down):
                return out("@@check failed 3 connection refused\n")
            return out("@@check answer 12 200 1\n" if "curl" in script else "@@check ok 4 \n")
        if "df -PkT" in script:
            used = {"db01": 21, "web01": 11, "docs01": 34}.get(n, 5)
            return out(f"Filesystem Type 1024-blocks Used Available Capacity Mounted on\n/dev/sda1 ext4 {64 << 20} {used << 20} {(64 - used) << 20} 40% /\n")
        if script.startswith("cat ") and n == "pbs":
            return out(pbs_crt)
        if "one uid" in script:
            return out(FACTS)
        if "@@packages" in script:
            return out("\n".join(["@@packages", "docker-ce", "@@services", "docker.service", "ssh.service", "pihole-exporter.service", "@@ports",
                                  'tcp LISTEN 0 511 0.0.0.0:8081 0.0.0.0:* users:(("docker-proxy",pid=1,fd=6))',
                                  'tcp LISTEN 0 511 0.0.0.0:9617 0.0.0.0:* users:(("pihole-exporter",pid=2,fd=6))', "@@docker", "yes", "@@containers",
                                  _docker("whoami-whoami-1", "whoami", "whoami", "traefik/whoami:v1.11"),
                                  _docker("sensors-app-1", "sensors", "app", "sensors-app"), _docker("watchdog", "", "", "busybox:1.37")]))
        for p, text in (("/srv/whoami/compose.yaml", COMPOSE), ("/srv/sensors/compose.yaml", "services: {app: {build: ., volumes: ['./data:/data']}}\n")):
            if f"-f {p} ]" in script:
                return out(base64.b64encode(text.encode()).decode())
        if n == "pi01" and "] " in script and "/srv/" in script:
            return Result(1, "", "")
        if script.startswith("id -nG"):
            return out("proxer docker sudo\n/bin/bash\n")
        if "/etc/os-release" in script:
            os_ = "debian\n13\ntrixie\namd64" if n in ("dns01", "pi01", "pbs") else "ubuntu\n24.04\nnoble\namd64"
            return out(f"{os_}\n{n}\n{getattr(self.vm, 'cores', 4)}\n{getattr(self.vm, 'memory_mb', 3904)}\n")
        if any(x in script for x in ("is-failed", "docker.io", "dracut")):  # a guard: nothing to clean up
            return Result(1, "", "")
        if m := re.match(r"\[ -d (\S+) \] && stat", script):
            return out(w.files.get((n, m[1]), b"").decode())
        if m := re.match(r"install -d (\S+)\nchown (\S+):(\S+) \S+\nchmod 0?(\d+)", script):
            w.files[n, m[1]] = f"{m[2]} {m[3]} {m[4]}".encode()
            return out("")
        gone = w.missing.get(n, set())
        if m := re.match(r"for p in (.+); do\n.*dpkg-query", script):
            return out("\n".join(p for p in shlex.split(m[1]) if p not in gone))
        if "apt-get" in script and n in w.broken_apt and re.search(r"apt-get .*(upgrade|install )", script):
            return Result(100, "", "E: Could not get lock /var/lib/dpkg/lock-frontend. It is held by process 1842 (unattended-upgr)\n"
                                   "E: Unable to acquire the dpkg frontend lock (/var/lib/dpkg/lock-frontend), is another process using it?")
        if m := re.search(r"apt-get \$APT_OPTS install (.+)", script):
            gone -= set(shlex.split(m[1]))
            return out("")
        if m := re.match(r"systemctl is-(active|enabled) --quiet (\S+)", script):
            return Result(3 if f"{m[2]}.{m[1]}" in gone else 0, "", "")
        if m := re.search(r"systemctl start (\S+)", script):
            gone -= {f"{m[1]}.active", f"{m[1]}.enabled"}
            return out("")
        if m := re.match(r"if \[ -e (\S+) \]; then stat", script):
            data = w.files.get((n, m[1]))
            return out("") if data is None else out(f"root root {data[:4].decode().strip()} regular file\n{hashlib.sha256(data[4:]).hexdigest()}\n")
        if m := re.match(r"head -c \d+ (\S+)$", script):
            return out(w.files.get((n, m[1]), b"0644")[4:].decode())
        if (m := re.search(r"printf '%s' (\S+) \| base64 -d > \"\$tmp\"", script)) and (d := re.search(r"mv -fT? \"\$tmp\" (\S+)", script)):
            mode = re.search(r"chmod 0?(\d+)", script)
            w.files[n, d[1]] = (mode[1].rjust(4, " ") if mode else " 644").encode() + base64.b64decode(shlex.split(m[1])[0])
            return out("")
        if "[ -s /etc/apt/keyrings/" in script and "echo key" in script:
            return out("key\n" + World.files.get((n, "repo" + re.search(r"keyrings/(\S+)\.asc", script)[1]), b"").decode())
        if (m := re.search(r"printf '%s' (\S+) \| base64 -d > (/etc/apt/sources\.list\.d/(\S+)\.sources)", script)):
            w.files[n, "repo" + m[3]] = hashlib.sha256(base64.b64decode(shlex.split(m[1])[0])).hexdigest().encode()
            return out("")
        return out("")


# --- everything else outside ----------------------------------------------------------------------------------
from fakedeployz import FakeDeployz  # noqa: E402
from fakedns import FakeCloudflare, FakeTechnitium  # noqa: E402
from fakehass import FakeHass  # noqa: E402
from fakenpm import FakeNPM  # noqa: E402
from fakepbs import FakePBS  # noqa: E402
from faketruenas import FakeTrueNAS  # noqa: E402

dns = FakeTechnitium(token="sample-token", zones=("home.arpa",))
cloudflare = FakeCloudflare(token="sample-cf-token", zone="example.org")
npm = FakeNPM(identity="proxer@home.arpa", password="sample-npm-password")


class PBS(FakePBS):
    def route(self, method: str, path: str, data: dict, req_verbose: str | None) -> httpx.Response:
        r = super().route(method, path, data, req_verbose)
        if method == "GET" and r.status_code == 200:
            d = r.json()["data"]
            if path.startswith("/admin/") and isinstance(d, list):
                night = int(datetime.now().replace(hour=0, minute=0, second=0).timestamp())
                d = [{**j, "next-run": night + DAY + h * HOUR, "last-run-endtime": night - DAY + h * HOUR + 340, "last-run-state": "OK"} for h, j in enumerate(d, 21)]
            elif path == "/nodes/localhost/status":
                d["uptime"] = 23 * DAY
            elif path.endswith("/status") and "datastore" in path:
                d.update(total=5000 * GB, used=900 * GB, avail=4100 * GB)
                if "gc-status" in d:
                    d["gc-status"] = {"disk-bytes": 880 * GB, "index-data-bytes": 6400 * GB}
            r = self.ok(d)
        return r


pbs = PBS()
pbs_crt = pem(["pbs.home.arpa"], 700)[0]
HOSTS = {"10.0.0.53": dns.transport(), "api.cloudflare.com": cloudflare.transport(), "10.0.0.30": npm.transport(), "10.0.0.50": pbs.transport(),
         "10.0.0.1": httpx.MockTransport(lambda q: httpx.Response(200))}


deployz = FakeDeployz()
HOSTS["deployz.home.arpa"] = httpx.MockTransport(deployz)
hass = FakeHass()
_local = httpx.HTTPTransport()


def home_assistant(q: httpx.Request) -> httpx.Response:
    return _local.handle_request(httpx.Request(q.method, f"{hass.url}{q.url.raw_path.decode()}", headers={"Authorization": q.headers["Authorization"]}))


HOSTS["10.0.0.61"] = httpx.MockTransport(home_assistant)


def outside(q: httpx.Request) -> httpx.Response:
    if q.url.host not in HOSTS:
        raise httpx.ConnectError("no route to host", request=q)
    return HOSTS[q.url.host].handle_request(q)


nas_crt, nas_key = pem(["nas.home.arpa"], 400, ips=("10.0.0.10",))
(T / "nas.pem").write_text(nas_key + nas_crt)


class NAS(FakeTrueNAS):
    used = {"tank": 7000, "tank/media": 212, "tank/photos": 640, "tank/proxer": 3, "tank/vm-disk": 58, "tank/dumps": 17}

    def do_pool_dataset_query(self, filters: list, options: dict) -> list[dict]:
        rows = super().do_pool_dataset_query(filters, options)
        for r in rows:
            n = self.used.get(r["name"], 1) * GB
            r["used"] = {**r["used"], "parsed": n, "rawvalue": str(n), "value": str(n)}
            r["available"] = {**r["available"], "parsed": 5000 * GB, "rawvalue": str(5000 * GB), "value": str(5000 * GB)}
        return rows

    def do_alert_list(self) -> list[dict]:
        return []


nas = NAS(str(T / "nas.pem"))
def stay_inside(event: str, args: tuple) -> None:
    """Nothing of the demo reaches another machine, whatever a new version of Proxer asks by itself."""
    if event == "socket.connect" and isinstance(args[1], tuple):
        host = str(args[1][0])
    elif event == "socket.getaddrinfo":
        host = str(args[0] or "")
    else:
        return
    if host not in ("", "localhost", "0.0.0.0", "::", "::1") and not host.startswith("127."):
        raise OSError(113, f"the demo has no network ({host})")


sys.addaudithook(stay_inside)
_connect = socket.create_connection
socket.create_connection = lambda a, *x, **k: _connect(("127.0.0.1", {"10.0.0.10": nas.port, "10.0.0.61": hass.port}[a[0]]) if a[0] in ("10.0.0.10", "10.0.0.61") else a, *x, **k)


def fill_nas() -> None:
    t = int(time.time() * 1000)
    nas.answers["system.info"] = {"hostname": "nas", "physmem": 32 * GB, "model": "Intel N100", "cores": 4, "loadavg": [.4, .3, .2], "uptime_seconds": 12 * DAY,
                                  "system_product": "Mini server", "ecc_memory": True, "datetime": {"$date": t}}
    nas.answers["pool.query"] = [{"name": "tank", "status": "ONLINE", "healthy": True, "warning": False, "status_detail": None, "size": 12000 * GB,
                                  "allocated": 7000 * GB, "free": 5000 * GB, "fragmentation": "3",
                                  "scan": {"function": "SCRUB", "state": "FINISHED", "percentage": 100.0, "errors": 0, "end_time": {"$date": t - 5 * DAY * 1000}}}]
    nas.answers["disk.query"] = [{"name": f"sd{x}", "serial": f"SAMPLE-{i}", "model": "WDC WD40EFPX", "size": 4000 * GB, "type": "HDD", "pool": "tank"} for i, x in enumerate("abcd")]
    nas.answers["disk.temperatures"] = {"sda": 34, "sdb": 36, "sdc": 35, "sdd": 38}
    nas.add("tank/photos", comments="Made by hand")


from proxer.models import HUB_INDEX  # noqa: E402

if SCENE == "assistant":
    import fakeonepassword
    from types import SimpleNamespace
    vaults = fakeonepassword.install(SimpleNamespace(setattr=setattr))
    for v, title in (("main", "Homelab"), ("agents", "Homelab for agents")):
        vaults.vaults[v]["title"] = title

# --- Proxer itself ----------------------------------------------------------------------------------------------
from proxer import integrations, ipam, logos, main, restart, selfupdate, updatecheck  # noqa: E402

def logo(_self: object, url: str, _most: int, verify: bool = True) -> tuple[bytes, str]:
    """The one exception: the logos of the dashboard come from the public collection, through another program."""
    if not url.startswith("https://cdn.jsdelivr.net/"):
        raise httpx.ConnectError("the demo has no network")
    r = subprocess.run(["curl", "-sfL", "-m", "20", url], capture_output=True)
    if r.returncode:
        raise httpx.ConnectError("no such logo")
    return r.stdout, url


logos.Logos._get = logo
integrations.TEST_TRANSPORT = httpx.MockTransport(outside)
ipam.answering = lambda a: set()
main.status.transport = pve.transport()
main.engine.connect = lambda vm, host: Guest(vm, host)
# the model of the AI mode is a service of its own in Proxer's container
main.ai_switch.here.blocked = lambda: None
main.ai_switch.here.slow = lambda: None
main.ai_switch.here.on = main.ai_switch.here.off = main.ai_switch.here.start = lambda *_: None
main.ai_switch.here.status = lambda: ("running", "")
main.ask_model._here = lambda method, path, body, timeout: model(json.loads(body)) if body else "{}\n200"
main.scheduler.tick = 10 ** 9
restart.supervised = lambda: None
store = main.store

SRC = T / "opt/proxer/src"
(SRC / "install").mkdir()
(SRC / "install/proxer-install.sh").write_text("")
(SRC / ".git/config").write_text('[remote "origin"]\n\turl = https://github.com/Bernotese/proxer.git\n')
(SRC / ".git/HEAD").write_text("4d1f0a7c2b9e" + "0" * 28 + "\n")
(T / "usr/local/bin/proxer-update").write_text('if [[ -z "${PROXER_VERSION:-}" ]]; then export PROXER_VERSION=latest; fi\n')
(T / "opt/proxer/rollback-points").write_text("20261214-101502\t0.28.0\t2026-12-14T10:15:02Z\t48300032\n")
MINOR = int(VERSION.split(".")[1])  # the sample releases are always newer than VERSION
NOTES = {f"v0.{MINOR + 1}.0": ("## Breaking changes\n* The setting `sample_setting` is gone. Remove it from `proxer.yaml` before the update\n\n"
                     "## What's Changed\n* The list of machines can be sorted by memory\n* A job step can wait for a web page\n"
                     "* Faster checks of modules with many files\n* The hub shows when a module was published\n"),
         f"v0.{MINOR}.1": "## What's Changed\n* A run that was cancelled keeps its log\n* The update check reads Debian 13 again\n"}


def github(q: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json=[{"tag_name": t, "name": f"Proxer {t[1:]}", "published_at": "2026-12-26T10:54:45Z", "body": b,
                                      "html_url": f"https://github.com/Bernotese/proxer/releases/tag/{t}"} for t, b in NOTES.items()])


uc = main.update_check
uc.paths = updatecheck.Paths(src=SRC, wrapper=T / "usr/local/bin/proxer-update", rollback_list=T / "opt/proxer/rollback-points", rollback_dir=T / "var/lib/proxer-rollback", data=VAR)
uc.installed, uc.transport = VERSION, httpx.MockTransport(github)
uc.run_git = lambda a, cwd: "".join(f"{i:040x}\trefs/tags/{t}\n" for i, t in enumerate((f"v{VERSION}", *NOTES)))
(T / "wants").mkdir()
(T / "wants/unit").symlink_to(T / "run")
main.self_update.spots = selfupdate.Spots(requests=T / "run", state=T / "state", unit=T / "wants/unit")

from fastapi.testclient import TestClient  # noqa: E402

main.auth.set_password(PASSWORD)


def ok(r: httpx.Response, what: str = "") -> httpx.Response:
    if r.status_code >= 300:
        print("PROBLEM", what, r.status_code, r.text[:500], flush=True)
    return r


class Seed:
    def __init__(self, c: TestClient):
        self.c = c
        ok(c.post("/api/auth/login", json={"password": PASSWORD}), "login")

    def put(self, path: str, **body: object) -> dict:
        r = ok(self.c.put(path, json=body), path)
        return r.json() if r.content else {}

    def post(self, path: str, body: dict | None = None) -> dict:
        r = ok(self.c.post(path, json=body or {}), path)
        return r.json() if r.content else {}

    def settings(self, **change: object) -> None:
        self.put("/api/settings", **{**self.c.get("/api/settings").json(), **change})

    def wait(self, job: dict, what: str, fails: bool = False) -> dict:
        for _ in range(900):
            j = self.c.get(f"/api/jobs/{job.get('id')}").json()
            if j.get("status") not in ("running", "queued"):
                if (j.get("status") != "succeeded") != fails:
                    print("PROBLEM", what, j.get("status"), "\n".join(j.get("log", [])[-12:]), flush=True)
                return j
            time.sleep(.05)
        return {}

    def run(self, action: str, target: str | None = None, fails: bool = False, **options: object) -> dict:
        return self.wait(self.post("/api/jobs", {"action": action, "target": target, "options": options}), f"{action} {target}", fails)

    def vm(self, name: str, **more: object) -> None:
        net = [{"mode": "static", "address": f"{ADDRESS[name]}/24", "gateway": "10.0.0.1"}] if name in ADDRESS and FULL else [{"mode": "dhcp"}]
        self.put(f"/api/vms/{name}", **{"name": name, "networks": net, "image": IMAGE, **more})

    def start(self) -> None:
        store.save_settings(store.load_settings().model_copy(update={"storage_mount": str(MOUNT)}))
        self.settings(hub={"sources": [f"http://127.0.0.1:{hub_server.server_port}/index.json"], "refresh_hours": 24}, default_node="pve", proxmox_endpoint="https://10.0.0.2:8006/")
        self.post("/api/hub/refresh")


HERE = Path(__file__).resolve().parent


def seed(s: Seed) -> None:
    s.start()
    if SCENE == "empty":
        return
    s.post("/api/hub/sets/base/install", {"baseline": True})
    s.post(f"/api/hub/images/{IMAGE}/add")
    s.settings(default_image=IMAGE)
    if not FULL:
        for m in ("docker", "nginx"):
            s.post(f"/api/hub/modules/{m}/install")
        s.post("/api/secrets", {"name": "dns/technitium", "value": "sample-token", "kind": "token"})
        if SCENE == "first":
            s.vm("web01", cores=2, memory_mb=2048, disk={"size_gb": 20}, modules=[{"id": "docker"}, {"id": "nginx", "inputs": {"server_name": "web01.home.arpa", "proxy_pass": "http://127.0.0.1:8080"}}])
            s.put("/api/hosts/pi01", name="pi01", address="10.0.0.60", description="Sensors in the rack", tags=["rack"])
        return
    from seed_main import fill
    fill(s, sys.modules[__name__])


# --- served under the paths of an installation: the answers name /etc/proxer, not the temporary folder ---------------
class Paths:
    def __init__(self, app: object):
        self.app = app

    async def __call__(self, scope: dict, receive: object, send: object) -> None:
        if scope["type"] != "http" or not scope["path"].startswith("/api/") or scope["path"].endswith("/stream"):
            return await self.app(scope, receive, send)
        scope["headers"] = [h for h in scope["headers"] if h[0] != b"accept-encoding"]
        start: dict = {}
        body = b""

        async def keep(m: dict) -> None:
            nonlocal start, body
            if m["type"] == "http.response.start":
                start = m
                return
            if dict(start["headers"]).get(b"content-type", b"").startswith(b"text/event-stream"):
                if start.get("sent") is None:
                    start["sent"] = True
                    await send({k: v for k, v in start.items() if k != "sent"})
                return await send(m)
            body += m.get("body", b"")
            if not m.get("more_body"):
                for a, b in ((f"http://127.0.0.1:{hub_server.server_port}/index.json", HUB_INDEX), (str(BE), "/opt/proxer/venv"), (str(T), "")):
                    body = body.replace(a.encode(), b.encode())
                start["headers"] = [(k, str(len(body)).encode() if k == b"content-length" else v) for k, v in start["headers"]]
                await send(start)
                await send({**m, "body": body})
        await self.app(scope, receive, keep)


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    try:
        with TestClient(main.app) as client:
            seed(Seed(client))
        import uvicorn
        print("ready", flush=True)
        uvicorn.run(Paths(main.app), port=args.port, log_level="warning")
    finally:
        os.chdir("/")
        shutil.rmtree(T, ignore_errors=True)
