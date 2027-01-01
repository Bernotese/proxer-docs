"""The sample data of the scenes with a whole homelab (main, changes, replace, guide, lab, states), written through the API of
Proxer. What a check or a scan would have to go out for is put into the state files of the workspace."""
from __future__ import annotations

import json
import time
from pathlib import Path
from types import ModuleType

from fastapi.testclient import TestClient

HOUR, DAY, GB = 3600, 86400, 1 << 30
DOCS = Path(__file__).resolve().parents[2] / "src/content/docs"


def latest(d: ModuleType, app: str) -> str:
    """The version of an app in the hub of the demo."""
    return d.HUB_NEW["app_sets"][app]["latest"]


def mosquitto(d: ModuleType) -> dict[str, str]:
    """The module that the page "Write a module" builds, taken from that page."""
    text, out = (DOCS / "software/write-a-module.mdx").read_text(), {}
    for name in ("module.yaml", "templates/proxer.conf.j2"):
        out[name] = text.split(f'title="modules/mosquitto/{name}"\n', 1)[1].split("```", 1)[0]
    return out


def linkding(d: ModuleType, folder: Path) -> None:
    """The app set that the page "Write an app set" builds, taken from that page."""
    text = (DOCS / "software/write-an-app-set.mdx").read_text()
    for name in ("set.yaml", "compose.yaml"):
        body = text.split(f'```yaml title="{name}"', 1)[1]
        f = folder / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(body.split("\n", 1)[1].split("```", 1)[0])


QUESTIONS = ("Which machines need updates?", "Give web01 8 GB of memory")


def services(s, d: ModuleType) -> None:  # noqa: ANN001
    """What the scene services has on top: smart plugs in Home Assistant, the apps of a deployz, and a daily summary."""
    import math
    import random
    from fakedeployz import TOKEN, app
    from proxer.connectionchecks import heard, target_of
    from proxer.integrations import provider_class
    store, rnd = d.store, random.Random(4)
    end = int(d.NOW // HOUR * HOUR)
    plugs = (("server_plug", 71, 400), ("nas_plug", 46, 400), ("switch_plug", 12, 100))
    for name, watts, days in plugs:
        rows = {t: watts * (1 + .18 * math.sin(t % DAY / DAY * 2 * math.pi) + rnd.uniform(-.06, .1)) for t in range(end - days * DAY, end, HOUR)}
        if name == "nas_plug":  # the plug was offline for a few hours
            rows = {t: v for t, v in rows.items() if not end - 40 * HOUR < t <= end - 37 * HOUR}
        d.hass.sensor(f"{name}_power", state=round(watts * 1.04, 1), rows=rows)
        if name != "switch_plug":
            d.hass.sensor(f"{name}_energy", "energy", state=round(sum(rows.values()) / 1000, 2), unit="kWh", rows={t: v / 1000 for t, v in rows.items()})
    done = lambda version, hours: {"status": "succeeded", "version": version, "started_at": iso(d.NOW - hours * HOUR), "finished_at": iso(d.NOW - hours * HOUR + 40)}  # noqa: E731
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))  # noqa: E731
    one = lambda ident, name, env, text, version, hours, **more: app(env, id=f"{ident}:{env}", name=name, description=text, icon=None, version=version, last_deployment=done(version, hours),  # noqa: E731
                                                                 url=f"https://{ident}{'-dev' if env == 'dev' else ''}.home.arpa", manage_url=f"https://deployz.home.arpa/ui/apps/{ident}", **more)
    d.deployz.apps = [one("recipes", "Recipes", "prod", "What we cook", "v1.4.0", 74), one("recipes", "Recipes (dev)", "dev", "What we cook", "v1.5.0-rc1", 3),
                      one("chores", "Chores", "prod", "Who does what this week", "v0.9.2", 200, update={"available": True, "version": "v0.9.3"})]
    for name, value in (("homeassistant/token", d.hass.TOKEN), ("deployz/token", TOKEN)):
        s.post("/api/secrets", {"name": name, "value": value, "kind": "token"})
    s.put("/api/integrations/homeassistant", id="homeassistant", name="Home Assistant", type="homeassistant", endpoint="http://10.0.0.61:8123", credentials={"secret": "homeassistant/token"}, config={})
    s.put("/api/integrations/deployz", id="deployz", name="deployz", type="deployz", endpoint="https://deployz.home.arpa", credentials={"secret": "deployz/token"}, config={})
    s.put("/api/energy/config", price=.32, currency="EUR", meters=[
        {"id": "pve", "connection": "homeassistant", "power": "sensor.server_plug_power", "energy": "sensor.server_plug_energy", "measures": {"kind": "node", "id": "pve"}},
        {"id": "nas", "connection": "homeassistant", "power": "sensor.nas_plug_power", "energy": "sensor.nas_plug_energy", "measures": {"kind": "connection", "id": "nas"}},
        {"id": "switch", "name": "Switch in the rack", "connection": "homeassistant", "power": "sensor.switch_plug_power", "measures": {"kind": "other"}}])
    channels = s.c.get("/api/settings").json()["notifications"]
    channels[0]["events"].append("summary")
    s.settings(notifications=channels, summary={"enabled": True, "time": "07:30", "language": "en", "only_problems": False})
    for i in store.list_integrations():
        seen = provider_class(i)(i, TOKEN, None, d.integrations.TEST_TRANSPORT).look() if i.id == "deployz" else None
        heard(store, i, None, target=target_of(store, i), **({"apps": seen} if seen else {}))


def assistant(s, d: ModuleType) -> None:  # noqa: ANN001
    """What the scene assistant has on top: the AI mode with a conversation, and the secrets in two vaults of 1Password."""
    s.put("/api/onepassword", token="ops_fake", vault="main", shared="agents")
    s.put("/api/onepassword/sharing", kind="owner", key="web01", shared=True)
    s.put("/api/onepassword/sharing", kind="secret", key="db/main", shared=True)
    s.post("/api/onepassword/sync")
    s.post("/api/ai/on")
    ready = lambda: s.c.get("/api/ai").json()  # noqa: E731
    for _ in range(900):
        if (ai := ready())["state"] in ("ready", "failed"):
            break
        time.sleep(.1)
    ai["state"] == "ready" or print("PROBLEM AI mode", ai, flush=True)
    for question in QUESTIONS:
        s.post("/api/ai/chat", {"text": question})
        while (talk := s.c.get("/api/ai/chat").json())["busy"]:
            time.sleep(.1)
        talk["entries"][-1]["role"] == "error" and print("PROBLEM chat", talk["entries"][-1], flush=True)


def lab(s, d: ModuleType, survey: dict) -> None:  # noqa: ANN001
    """What the scene lab has on top: two more apps, an address that is only watched, and every connection answers."""
    from proxer.connectionchecks import heard, target_of
    store = d.store
    s.vm("photos01", description="Photos", cores=4, memory_mb=8192, disk={"size_gb": 64}, tags=["apps"], modules=[{"id": "docker"}])
    s.run("apply", "photos01")
    s.run("configure", "photos01")
    survey["photos01"] = {**survey["docs01"]}
    store.save_survey(survey)
    s.post("/api/hub/app-sets/immich/install", {"version": latest(d, "immich"), "replace": False})
    for ident, name, kind, machine, values in (("immich", "Immich", "immich", "photos01", {"photos": "nas:nas:/mnt/tank/photos"}), ("linkding", "linkding", "linkding", "web01", {})):
        s.post("/api/apps", {"app": {"id": ident, "name": name, "set": kind, "version": latest(d, kind) if kind == "immich" else "1.0.0", "machine": machine, "values": values,
                                     "address": {"name": {"immich": "pictures", "linkding": "links"}[ident] + ".home.arpa", "dns": "dns", "proxy": "npm", "certificate": "certs/home"}}, "install_modules": True})
        s.run("app-install", ident)
    s.put("/api/integrations/router", id="router", name="Router", type="web", endpoint="http://10.0.0.1", config={})
    s.run("deploy")
    for i in store.list_integrations():
        heard(store, i, None, target=target_of(store, i))
    places = {"widget:clock": (0, 0, 3, 2), "widget:changes": (0, 2, 3, 2), "widget:attention": (3, 0, 6, 4), "widget:nodes": (9, 0, 3, 4),
              "group:Media": (0, 4, 6, 1), "app:immich": (0, 5, 3, 4), "app:paperless": (3, 5, 3, 2), "app:linkding": (3, 7, 3, 2),
              "group:Web": (6, 4, 3, 1), "host:photos.home.arpa": (6, 5, 3, 2), "host:www.home.arpa": (6, 7, 3, 2),
              "widget:services": (9, 4, 3, 3), "widget:note": (9, 7, 3, 2), "group:Infrastructure": (0, 9, 12, 1), "proxmox": (0, 10, 3, 2),
              "service:nas": (3, 10, 3, 2), "service:npm": (6, 10, 3, 2), "service:dns": (9, 10, 3, 2), "service:pbs": (0, 12, 3, 2),
              "service:public": (3, 12, 3, 2), "service:router": (6, 12, 3, 2), "widget:runs": (9, 12, 3, 2)}
    note = {"title": "Wi-Fi for guests", "text": "Network: lab-guests"}
    s.put("/api/dashboard", title="Homelab", tiles=[{"id": "host:www.home.arpa", "name": "Website"}],
          widgets=[{"id": p, "kind": p[7:], **(note if p == "widget:note" else {})} for p in places if p.startswith("widget:")],
          layout=[{"id": p, "x": x, "y": y, "w": w, "h": h} for p, (x, y, w, h) in places.items()])


def states(s, d: ModuleType, web: list) -> None:  # noqa: ANN001
    """What the scene states has on top: users, and a machine in each of several states."""
    key = lambda who, at="laptop": f"ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAI{(who.title() + at.title() + 'Example' * 7)[:43]} {who}@{at}"  # noqa: E731
    d.World.down = set()
    d.pve.vms[next(i for i, v in d.pve.vms.items() if v["config"].get("name") == "lab01")]["status"] = "running"
    s.vm("lab01", description="For trying things out", cores=2, memory_mb=2048, disk={"size_gb": 20}, modules=[], tags=["lab"])
    s.run("deploy")
    time.sleep(1.2)  # the commits after it need another second
    b = s.c.get("/api/baseline").json()["baseline"]
    s.put("/api/baseline", **{**b, "users": [{"name": "alice", "ssh_keys": [key("alice")], "sudo": True}]})
    s.run("configure", machines=["db01", "dns01"], part="baseline")
    # docs01 stops halfway: another program holds the lock of apt
    s.vm("docs01", description="Documents", cores=4, memory_mb=8192, disk={"size_gb": 64}, tags=["apps"], modules=[{"id": "docker"}, {"id": "node-exporter"}])
    d.World.missing["docs01"], d.World.broken_apt = {"prometheus-node-exporter"}, {"docs01"}
    s.run("deploy", "docs01", fails=True)
    # these are saved and wait
    s.vm("web01", description="Web server", cores=4, memory_mb=4096, disk={"size_gb": 32}, tags=["web"], modules=[*web, {"id": "mosquitto"}, {"id": "node-exporter"}],
         users=[{"name": "bob", "ssh_keys": [key("bob"), key("bob", "desktop")], "sudo": True}])
    s.vm("photos01", description="Photos", cores=4, memory_mb=8192, disk={"size_gb": 64}, tags=["apps"], modules=[{"id": "docker"}])
    s.post("/api/apps", {"app": {"id": "linkding", "name": "linkding", "set": "linkding", "version": "1.0.0", "machine": "web01", "values": {},
                                 "address": {"name": "links.home.arpa", "dns": "dns", "proxy": "npm", "certificate": "certs/home"}}, "install_modules": True})
    s.put("/api/drafts/a1b2c3d4e5f60718", kind="machine", data={"name": "games01", "cores": 6, "memory_mb": 16384})


def fill(s, d: ModuleType) -> None:  # noqa: ANN001, C901, PLR0915 - one long list on purpose
    c, store, pve, now, scene = s.c, d.store, d.pve, d.NOW, d.SCENE
    ws = Path(store.root)
    state = ws / ".proxer"
    with_docs = scene != "changes"  # there docs01 is new and not rolled out

    # --- building blocks ---------------------------------------------------------------------------------
    for m in ("docker", "nginx", "compose-app", "postgresql", "database-dumps", "node-exporter", "firewall", "users", "nfs"):
        s.post(f"/api/hub/modules/{m}/install")
    for i in ("home-assistant-os", *{"replace": ["ubuntu-26.04"], "guide": ["debian-13"]}.get(scene, [])):
        s.post(f"/api/hub/images/{i}/add")
    s.settings(default_image="ubuntu-24.04", notifications=[], public_url="https://proxer.home.arpa", acme_email="admin@example.org", updates_interval_hours=24)
    img = c.get("/api/images").json()
    img = next(i for i in (img if isinstance(img, list) else img["images"]) if i["id"] == "ubuntu-24.04")
    s.put("/api/images/ubuntu-24.04", **{k: v for k, v in img.items() if k not in ("versions", "hub")} | {"schedule": "0 4 * * 0"})
    for name, text in mosquitto(d).items():
        f = ws / "modules/mosquitto" / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
    linkding(d, ws / "sets/linkding/1.0.0")
    store.commit("Add the module mosquitto and the app set linkding")

    # --- secrets --------------------------------------------------------------------------------------------
    s.post("/api/secret-envs", {"id": "agents", "name": "AI agents", "description": "What the agents may use", "color": "purple", "jobs": True, "access": []})
    s.post("/api/secret-envs", {"id": "infra", "name": "Infrastructure", "description": "Keys of the systems around the machines", "color": "green", "jobs": True, "access": []})
    for name, kind, value, more in (
            ("connections/technitium", "token", "sample-token", {"env": "infra"}), ("connections/cloudflare", "token", "sample-cf-token", {"env": "infra"}),
            ("connections/npm", "password", "sample-npm-password", {"env": "infra"}), ("connections/nas", "token", d.nas.KEY, {"env": "infra"}),
            ("connections/pbs", "password", d.pbs.PASSWORD, {"env": "infra"}), ("db/main", "password", "sample-database-password", {"description": "Owner of the database app on db01"}),
            ("db/reports", "password", "sample", {}), ("db/archive", "password", "sample", {}),
            ("agents/openai", "token", "sample-key", {"env": "agents"}), ("notify/discord", "url", "https://discord.com/api/webhooks/1/sample", {}),
            ("apps/linkding/admin", "password", "sample", {}), ("proxy/basic-auth", "password", "sample", {})):
        s.post("/api/secrets", {"name": name, "kind": kind, "value": value, **more})
    crt, key = d.pem(["home.arpa", "*.home.arpa"], 62, 28, "R12")
    s.post("/api/secrets", {"name": "certs/home", "kind": "certificate", "value": crt, "fields": {"private_key": key}})
    crt, key = d.pem(["example.org", "*.example.org"], 71, 19, "R12")
    s.post("/api/secrets", {"name": "certs/web", "kind": "certificate", "value": crt, "fields": {"private_key": key}})
    crt, key = d.pem(["old.example.org"], 9, 81, "R12")
    s.post("/api/secrets", {"name": "certs/old", "kind": "certificate", "value": crt, "fields": {"private_key": key}})
    s.put("/api/secrets/db/main", value="sample-database-password-2", kind="password", description="Owner of the database app on db01")

    # --- networks and machines --------------------------------------------------------------------------------
    s.put("/api/subnets/lan", id="lan", name="LAN", cidr="10.0.0.0/24", gateway="10.0.0.1", bridge="vmbr0", ranges=["10.0.0.20-99"], dhcp=["10.0.0.150-199"],
          reserved=[{"address": "10.0.0.5", "note": "Printer"}, {"address": "10.0.0.20", "note": "Proxer"}, {"address": "10.0.0.10", "note": "NAS"}, {"address": "10.0.0.30", "note": "Nginx Proxy Manager"}])
    b = c.get("/api/baseline").json()
    b = b.get("baseline", b)
    for m in b["modules"]:
        if m["id"] == "timezone":
            m["inputs"] = {"timezone": "Europe/Berlin"}
        if m["id"] == "journald":
            m["inputs"] = {"max_use": "300M"}
    s.put("/api/baseline", **{k: b[k] for k in ("enabled", "modules", "exclude") if k in b})
    web = [{"id": "nginx", "inputs": {"server_name": "web01.home.arpa", "proxy_pass": "http://127.0.0.1:8080"}}, {"id": "docker"}]
    db = [{"id": "postgresql", "inputs": {"db_name": "app", "db_user": "app", "listen_all": True, "allow_from": "10.0.0.0/24", "db_password": "${secret:db/main}"}},
          {"id": "database-dumps"}]
    s.vm("web01", description="Web server", cores=2, memory_mb=4096, disk={"size_gb": 32}, tags=["web"], modules=web)
    s.vm("db01", description="PostgreSQL for the apps", cores=4, memory_mb=8192, disk={"size_gb": 32}, tags=["db"], guest_drift=True, modules=db,
         disks=[{"size_gb": 50, "partitions": [{"mount": "/var/lib/postgresql", "fs": "ext4", "size_gb": 30}, {"mount": "/var/log", "fs": "ext4", "size_gb": 10}, {"mount": "/srv", "fs": "ext4"}]},
                {"size_gb": 100, "partitions": [{"mount": "/var/backups", "fs": "xfs"}]}])
    docs = {"description": "Documents", "cores": 4, "memory_mb": 8192, "disk": {"size_gb": 64}, "tags": ["apps"], "modules": [{"id": "docker"}]}
    if with_docs:
        s.vm("docs01", **docs)
    s.vm("dns01", type="container", image="debian-13-standard", description="DNS filter", cores=1, memory_mb=512, disk={"size_gb": 8}, modules=[], tags=["infra"])
    s.vm("lab01", description="For trying things out", cores=2, memory_mb=2048, disk={"size_gb": 20}, modules=[], started=False, tags=["lab"])
    s.put("/api/hosts/pi01", name="pi01", address="10.0.0.60", description="Sensors in the rack", tags=["rack"], modules=[{"id": "node-exporter"}])
    names = [n for n in ("web01", "db01", "docs01", "dns01", "lab01") if with_docs or n != "docs01"]
    for n in names:
        s.run("apply", n)
    ids = {v["config"].get("name") or v["config"].get("hostname"): i for i, v in pve.vms.items()}
    for n in names:
        pve.agent_ips[ids[n]] = [d.ADDRESS[n]]
    pve.vms[ids["lab01"]]["status"] = "stopped"
    for n in names:
        if n != "lab01":
            s.run("configure", n)
    s.post("/api/hosts/pi01/check")
    s.run("configure", "pi01")
    s.post("/api/hosts/pi01/analyze")

    # a module that was changed by hand after its first rollout: the approvals for it wait for a decision
    pg = lambda name: [{"id": "postgresql", "inputs": {"db_name": name, "db_user": name, "db_password": f"${{secret:db/{name}}}"}}]  # noqa: E731
    more = lambda *names: s.put("/api/job-defs/more-databases", id="more-databases", name="More databases", stages=[{"name": "Databases", "steps": [  # noqa: E731
        {"name": f"Database {x}", "action": "configure", "hosts": {"names": ["db01"]}, "modules": pg(x)} for x in names]}])
    more("reports")
    p = ws / "modules/postgresql/module.yaml"
    p.write_text(p.read_text().replace("default: app, label: Database", "default: main, label: Database"))
    store.commit("postgresql: another default name for the database")
    f = ws / "jobs/more-databases.yaml"
    f.write_text(f.read_text().replace("  - name: Database reports", "  - name: Database archive\n    action: configure\n    hosts:\n      names: [db01]\n    modules:\n"
                                       "    - id: postgresql\n      inputs: {db_name: archive, db_user: archive, db_password: '${secret:db/archive}'}\n  - name: Database reports"))
    store.commit("A second database, written by hand")
    use = next(u for u in c.get("/api/secret-approvals").json() if u["place"] == "db01")
    s.post("/api/secret-approvals/approve", {k: use[k] for k in ("place", "module", "secret", "version")})
    s.run("configure", "db01")

    # the first rollout of mosquitto on web01
    d.World.missing["web01"] = {"mosquitto", "mosquitto-clients", "mosquitto.active", "mosquitto.enabled"}
    s.vm("web01", description="Web server", cores=2, memory_mb=4096, disk={"size_gb": 32}, tags=["web"], modules=[*web, {"id": "mosquitto"}])
    first = s.run("configure", "web01")

    # --- connections --------------------------------------------------------------------------------------------
    A = lambda name, ip: {"name": f"{name}.home.arpa", "type": "A", "ttl": 3600, "disabled": False, "comments": "", "rData": {"ipAddress": ip}}  # noqa: E731, N806
    d.dns.zones["home.arpa"] += [A("printer", "10.0.0.9"), A("nas", "10.0.0.10"), A("router", "10.0.0.1")]
    s.put("/api/integrations/dns", id="dns", name="Technitium", type="technitium", endpoint="http://10.0.0.53:5380", credentials={"secret": "connections/technitium"},
          config={"zone": "home.arpa", "machines": {"enabled": True, "pattern": "{name}.{zone}"}, "records": [{"name": "proxer", "type": "A", "value": "10.0.0.20"}, {"name": "www", "type": "CNAME", "value": "web01.home.arpa"}]})
    s.put("/api/integrations/public", id="public", name="Cloudflare", type="cloudflare", endpoint="https://api.cloudflare.com/client/v4", credentials={"secret": "connections/cloudflare"},
          config={"zone": "example.org", "records": []})
    s.put("/api/integrations/npm", id="npm", name="Nginx Proxy Manager", type="npm", endpoint="http://10.0.0.30:81", credentials={"secret": "connections/npm", "username": "proxer@home.arpa"},
          config={"proxy_hosts": [{"domains": ["www.home.arpa"], "vm": "web01", "forward_port": 80, "certificate": "certs/home", "ssl_forced": True}]})
    d.fill_nas()
    s.put("/api/integrations/nas", id="nas", name="NAS", type="truenas", endpoint="https://10.0.0.10", credentials={"secret": "connections/nas", "username": "proxer"}, tls={"ca": d.nas_crt},
          config={"datasets": [{"name": "tank/proxer", "comment": "Backups of Proxer itself", "quota_gib": 50}, {"name": "tank/vm-disk", "kind": "volume", "size_gib": 100}],
                  "nfs": [{"path": "/mnt/tank/proxer", "clients": ["10.0.0.20"]}], "smb": []})
    keep = {"last": 3, "daily": 7, "weekly": 4, "monthly": 6, "yearly": 0}
    if scene != "guide":
        s.put("/api/integrations/pbs", id="pbs", name="Backup server", type="pbs", endpoint="https://10.0.0.50:8007", credentials={"secret": "connections/pbs", "username": "proxer@pbs"},
              config={"storage": "pbs", "keep": keep})
        s.run("pbs-apply", "pbs")
    for a, t in (("dns-apply", "dns"), ("proxy-apply", "npm"), ("nas-apply", "nas")):
        s.run(a, t)

    # --- jobs ----------------------------------------------------------------------------------------------------
    step = lambda name, action, **k: {"name": name, "action": action, **k}  # noqa: E731
    job = lambda i, name, stages, sched=(), **k: s.put(f"/api/job-defs/{i}", id=i, name=name, stages=stages, triggers={"schedules": list(sched)}, **k)  # noqa: E731
    pve.storages += [{"storage": "pbs", "content": "backup", "type": "pbs", "enabled": 1, "active": 1, "total": 5000 * GB, "used": 900 * GB, "resource": {"shared": 1, "disk": 900 * GB, "maxdisk": 5000 * GB}}] \
        if scene != "guide" else []
    s.settings(notifications=[{"type": "discord", "name": "Homelab", "secret": "notify/discord", "events": ["run_failed", "backup_failed", "service", "space_low", "deletion_waiting", "certificate_failed"]},
                              {"type": "ntfy", "name": "Phone", "url": "https://ntfy.home.arpa", "topic": "homelab", "events": ["backup_failed", "drift"]}])
    job("weekly-upgrade", "Weekly upgrade", [
        {"name": "Back up", "steps": [step("Disk space", "space-check"), step("Back up the machines", "vm-backup", hosts={"tags": ["web", "db"]})]},
        {"name": "Upgrade", "steps": [step("Upgrade packages", "upgrade", hosts={"tags": ["web", "db"]}, options={"docker": False}), step("Ask the services", "service-check", hosts={"tags": ["web", "db"]})]}],
        ["30 4 * * 6"], description="Backs up, installs the updates and asks the services", notify={"channels": [{"channel": "Homelab", "on": ["failure"]}]})
    job("nightly", "Nightly check", [{"name": "Check", "steps": [step("Look for drift", "drift"), step("Disk space", "space-check")]}], ["0 3 * * *"])
    scene == "guide" or job("backup-machines", "Back up the machines", [{"name": "Back up", "steps": [step("All machines", "vm-backup")]}], ["30 22 * * *"])
    job("dns-records", "DNS records", [{"name": "Records", "steps": [step("Printer", "dns-record", target="dns", options={"name": "printer", "value": "10.0.0.5"}),
                                                                       step("Photos", "dns-record", target="dns", options={"name": "photos", "value": "10.0.0.24"})]}])
    job("nas-media", "Folders on the NAS", [{"name": "Folders", "steps": [
        step("Media", "nas-share", target="nas", options={"path": "/mnt/tank/media", "comment": "Films and music", "quota_gib": 500, "nfs": {"machines": ["web01"], "networks": ["10.0.0.0/24"], "readonly": True}, "smb": {"name": "Media"}}),
        step("Database dumps", "nas-share", target="nas", options={"path": "/mnt/tank/dumps", "comment": "Dumps of db01", "nfs": {"machines": ["db01"]}})]}])

    s.wait(s.post("/api/job-defs/nas-media/run"), "nas-media")

    # --- an app ----------------------------------------------------------------------------------------------------
    look = lambda free, mem, docker="29.1.3", **k: {"asked": now - 300, "cpus": 4, "memory_mb": mem * 2, "memory_free_mb": mem, "databases": [], "error": "",  # noqa: E731
        "docker": {"version": docker, "free_gb": free, "official": True, "containers": []} if docker else None,
        "storage": [{"mount": "/", "source": "/dev/sda1", "kind": "disk", "free_gb": free, "size_gb": free * 2}], **k}
    survey = {"web01": look(19, 2300), "db01": look(21, 3000, None, databases=[{"engine": "postgresql", "version": "17.5", "container": "", "port": 5432, "reach": "network", "databases": 1, "extensions": ["pg_trgm", "unaccent"]}])}
    if with_docs:
        survey["docs01"] = look(41, 5400)
    d.main.engine.survey = lambda names: {n: {**survey[n], "asked": time.time()} for n in names if n in survey}
    store.save_survey(survey)
    s.post("/api/hub/app-sets/paperless-ngx/install", {"version": latest(d, "paperless-ngx"), "replace": False})
    if with_docs and scene != "replace":
        database = {"use": "existing", "machine": "db01", "engine": "postgresql"} if scene == "lab" else {"use": "bundled"}
        s.post("/api/apps", {"app": {"id": "paperless", "name": "Paperless-ngx", "set": "paperless-ngx", "version": latest(d, "paperless-ngx"), "machine": "docs01", "values": {"timezone": "Europe/Berlin"},
                                     "needs": {"database": database}, "address": {"name": "docs.home.arpa", "dns": "dns", "proxy": "npm", "certificate": "certs/home"}}, "install_modules": True})
        s.run("app-install", "paperless")

    # --- backups -----------------------------------------------------------------------------------------------------
    if scene != "guide":
        for n, ages in (("web01", (5, 29, 53, 77)), ("db01", (77, 101)), ("docs01", (5, 29, 53) if scene == "main" else ()), ("dns01", (5, 29))):
            for a in ages:
                if n in ids:
                    pve.add_backup(ids[n], now - a * HOUR, "pbs", size=(3 + a % 4) * GB, verification={"state": "ok"})
        d.pbs.config["gc-schedule"] = "daily"
    archives = d.VAR / "backups"
    for i in range(3):
        t = now - i * DAY - 3 * HOUR
        f = archives / (time.strftime("proxer-%Y%m%d-%H%M%S", time.localtime(t)) + ".tar.gz.enc")
        f.write_bytes(b"0" * 1_900_000)
        __import__("os").utime(f, (t, t))
        newest = f.name if i == 0 else newest  # noqa: F821
    s.settings(own_backup={"nfs": "10.0.0.10:/mnt/tank/proxer", "keep": 30})
    (state / "own-backup.json").write_text(json.dumps({"target": "10.0.0.10:/mnt/tank/proxer", "checked": now - 3 * HOUR + 4, "ok": True, "error": None, "file": newest, "size": 1_900_000, "copies": 14}))

    # --- runs that already happened -------------------------------------------------------------------------------------
    if scene == "main":
        s.wait(s.post("/api/job-defs/nightly/run"), "nightly")
        d.World.broken_apt = {"web01"}
        s.wait(s.post("/api/job-defs/weekly-upgrade/run"), "weekly-upgrade", fails=True)
        d.World.broken_apt = set()
        pve.storage_content["pbs"][:] = [b for b in pve.storage_content["pbs"] if b["ctime"] < now - HOUR]

    # --- updates and known vulnerabilities, as the last check left them ---------------------------------------------------
    pkg = lambda n, cur, new, sec=False: {"name": n, "current": cur, "candidate": new, "origin": "noble-security" if sec else "noble-updates", "security": sec}  # noqa: E731
    base = {"checked": now - 2 * HOUR, "ok": True, "error": None, "os": "Ubuntu 24.04.3 LTS", "apt_supported": True, "apt_error": None, "packages": [], "held": [], "reboot_required": False,
            "reboot_packages": [], "docker": False, "docker_error": None, "stacks": [], "containers": []}
    up = {n: {**base, "vm": n, "host": d.ADDRESS.get(n, "10.0.0.60")} for n in ("web01", "db01", "docs01", "dns01", "pi01") if with_docs or n != "docs01"}
    up["dns01"]["os"] = up["pi01"]["os"] = "Debian GNU/Linux 13 (trixie)"
    up["web01"].update(reboot_required=True, reboot_packages=["linux-image-6.8.0-90-generic"], packages=[
        pkg("openssl", "3.0.13-0ubuntu3.5", "3.0.13-0ubuntu3.6", True), pkg("libssl3t64", "3.0.13-0ubuntu3.5", "3.0.13-0ubuntu3.6", True), pkg("nginx", "1.24.0-2ubuntu7.4", "1.24.0-2ubuntu7.5", True),
        *(pkg(n, "1.0-1", "1.0-2") for n in ("apparmor", "base-files", "cloud-init", "curl", "libcurl4t64", "python3-apt", "snapd", "tzdata", "vim-common"))])
    up["pi01"]["packages"] = [pkg(n, "1.0-1", "1.0-2") for n in ("raspi-firmware", "tzdata", "curl")]
    if with_docs:
        box = lambda n, image, status, note="", **k: {"name": f"paperless-{n}-1", "image": image, "image_id": "sha256:" + n[0] * 64, "project": "paperless", "service": n, "state": "running", "status": status, "note": note, **k}  # noqa: E731
        up["docs01"].update(docker=True, containers=[
            box("webserver", "ghcr.io/paperless-ngx/paperless-ngx:2.19.6", "current", newer=[{"tag": "2.20.3", "major": False}]), box("broker", "docker.io/library/redis:8", "outdated"),
            box("db", "docker.io/library/postgres:17", "current")],
            stacks=[{"name": "paperless", "status": "running(3)", "working_dir": "/opt/stacks/paperless", "config_files": ["/opt/stacks/paperless/compose.yaml"], "containers": ["paperless-webserver-1", "paperless-broker-1", "paperless-db-1"], "outdated": 1}])
    up["web01"]["docker"] = True
    for r in up.values():
        r["summary"] = {"packages": len(r["packages"]), "security": sum(p["security"] for p in r["packages"]), "reboot": r["reboot_required"],
                        "images_outdated": sum(x["status"] == "outdated" for x in r["containers"]), "images_unknown": 0, "images_newer": sum(bool(x.get("newer")) for x in r["containers"])}
    if scene != "states":
        store._save_json("updates.json", up)
    find = lambda i, cve, sev, score, text, p, ver, fixed, fix, **k: {"id": i, "cve": cve, "severity": sev, "score": score, "summary": text, "package": p, "binaries": [p], "version": ver, "fixed": fixed,  # noqa: E731
        "candidate": fixed if fix == "fixable" else None, "fix": fix, "target": "host", "modules": [], "published": "2026-12-11T09:00:00Z", **k}
    scan = lambda n, found: {"vm": n, "checked": now - 2 * HOUR, "error": None, "os": up[n]["os"], "ecosystem": "Ubuntu:24.04:LTS", "packages_scanned": 612, "findings": found, "images": [], "new": [],  # noqa: E731
        "summary": {**{k: sum(f["severity"] == k for f in found) for k in ("critical", "high", "medium", "low", "negligible", "unknown")}, "total": len(found), "fixable": sum(f["fix"] == "fixable" for f in found)}}
    ex = lambda n: (f"CVE-2099-{n}",) * 2  # noqa: E731 - identifiers of no real vulnerability
    vulns = {"web01": scan("web01", [
        find(*ex("10001"), "high", 8.1, "Sample finding: a crafted certificate stops the server", "openssl", "3.0.13-0ubuntu3.5", "3.0.13-0ubuntu3.6", "fixable", binaries=["openssl", "libssl3t64"]),
        find(*ex("10002"), "medium", 5.9, "Sample finding: a request is passed on twice", "nginx", "1.24.0-2ubuntu7.4", "1.24.0-2ubuntu7.5", "fixable", modules=["nginx"]),
        find(*ex("10003"), "medium", 5.3, "Sample finding: a file name is not escaped", "vim", "2:9.1.0016-1ubuntu7.9", None, "none"),
        find(*ex("10005"), "low", 3.3, "Sample finding: the log shows a path", "tar", "1.35+dfsg-3build1", "1.35+dfsg-3ubuntu1", "pending")]),
        "db01": scan("db01", [find(*ex("10003"), "medium", 5.3, "Sample finding: a file name is not escaped", "vim", "2:9.1.0016-1ubuntu7.9", None, "none")])}
    if with_docs:
        vulns["docs01"] = scan("docs01", [find(*ex("10004"), "high", 7.5, "Sample finding: a long header fills the memory", "redis", "8.0.3", "8.0.5", "image-update", target="image", image="docker.io/library/redis:8")])
        vulns["docs01"]["images"] = [{"image": "docker.io/library/redis:8", "image_id": "sha256:" + "b" * 64, "containers": ["paperless-broker-1"], "stacks": ["paperless"], "os": "Debian 12",
                                      "ecosystem": "Debian:12", "packages_scanned": 104, "status": "outdated", "error": None, "summary": vulns["docs01"]["summary"]}]
    store._save_json("vulns.json", vulns)

    # --- certificates --------------------------------------------------------------------------------------------------------
    for i, dom in (("web", ["example.org", "*.example.org"]), ("old", ["old.example.org"]), ("test", ["test.example.org"])):
        s.put(f"/api/certificates/{i}", id=i, domains=dom, dns="public", staging=i == "test")
    t = lambda a, b, **k: {"not_before": now - a * DAY, "not_after": now + b * DAY, "last_attempt": now - a * DAY, "last_success": now - a * DAY, "result": "issued", **k}  # noqa: E731
    store.save_certificate_state({"web": t(19, 71, result="renewed"), "test": t(2, 88, staging=True), "old": t(
        81, 9, last_attempt=now - 5 * HOUR, result="failed", error="Certbot failed to authenticate some domains: the TXT record _acme-challenge.old.example.org was not found")})

    # --- the service checks of the last day ------------------------------------------------------------------------------------
    if scene == "lab":
        lab(s, d, survey)
    else:
        d.World.down = {("web01", "curl")} | ({("docs01", "docs.home.arpa")} if with_docs else set())
    s.run("service-check", fails=scene != "lab")
    b, end = 900, int(now // 900 * 900)
    for f in (state / "service-checks").glob("*.json"):
        x = json.loads(f.read_text())
        for n, r in enumerate(x["results"].values()):
            bad = range(6) if r["status"] == "failed" else ()
            ms = r["ms"] or 12
            r.update(since=end - 5 * b if bad else now - 9 * DAY, history=[[end - i * b, 0 if i in bad else 3, 3 if i in bad else 0, 0, None if i in bad else ms + (i * 7 + n) % 5] for i in range(95, -1, -1)])
        f.write_text(json.dumps(x))

    # --- differences: drift, DNS, proxy, NAS --------------------------------------------------------------------------------------
    if scene in ("main", "guide"):
        pve.vms[ids["web01"]]["config"]["memory"] = "2048"
        tags = pve.vms[ids["web01"]]["config"]["tags"]
        pve.vms[ids["web01"]]["config"]["tags"] = ";".join(x for x in tags.split(";") if x != "web")
        for (n, path), text in list(d.World.files.items()):
            if n == "db01" and "journald" in path:
                d.World.files[n, path] = text.replace(b"SystemMaxUse=", b"SystemMaxUse=4G\n# was: ")
        s.run("drift")
    rec = next(r for r in d.dns.zones["home.arpa"] if r["name"] == "db01.home.arpa")
    rec["rData"] = {"ipAddress": "10.0.0.99"}
    d.npm.add_host(["photos.home.arpa"], "10.0.0.40", 2342)
    if with_docs:
        s.put("/api/job-defs/proxy-hosts", id="proxy-hosts", name="Proxy hosts", stages=[{"name": "Hosts", "steps": [
            step("Photos", "proxy-host", target="npm", options={"domains": ["photos.home.arpa"], "forward_host": "10.0.0.24", "forward_port": 2342})]}])
        d.npm.host_by_domain("www.home.arpa").update(forward_port=8080, allow_websocket_upgrade=True)
    d.nas.datasets["tank/media"]["quota"] = 400 * GB
    for a, tg in (("dns-check", "dns"), ("proxy-check", "npm"), ("nas-check", "nas")):
        s.run(a, tg)

    # --- the addresses, a restore test, accounts, tokens and what waits ----------------------------------------------------------------
    pve.add_restore_net()
    row = lambda n, st, de="", sec=None: {"name": n, "status": st, "detail": de, **({"seconds": sec} if sec else {})}  # noqa: E731
    if "db01" in ids and scene == "main":
        store_tests = d.main.engine.restores
        rep = store_tests.new(machine="db01", job=None, actor="user:admin")
        rep.update(state="done", result="partial", started=now - 26 * HOUR, finished=now - 26 * HOUR + 214, ready_seconds=151, backup={"time": now - 77 * HOUR, "storage": "pbs", "volid": f"pbs:backup/vm/{ids['db01']}/1"},
                   copy={"vmid": 99000}, summary="The copy started and 7 of 8 checks are fine. 1 could not be checked in a copy without a network",
                   steps=[row("Look at the backup", "ok", "", 2), row("Restore the copy", "ok", "VM ID 99000", 96), row("Take it off the network", "ok", "", 3), row("Start it", "ok", "", 50), row("Check it", "ok", "8 checks", 41), row("Delete the copy", "ok", "", 6)],
                   checks=[row("systemd", "ok", "running"), row("File system /", "ok", "ext4, writable"), row("File system /var/lib/postgresql", "ok", "ext4, writable"), row("File system /var/log", "ok", "ext4, writable"),
                           row("File system /srv", "ok", "ext4, writable"), row("PostgreSQL", "ok", "version 17.5, 1 database"), row("postgresql: PostgreSQL", "ok", "answers"),
                           row("database-dumps: Last dump", "skipped", "it needs the network, which the copy does not have")])
        store_tests.save(rep)
        store_tests.active.discard(rep["id"])
    for n, role, show in (("ops", "operator", "Operations"), ("family", "viewer", "Family")):
        s.post("/api/users", {"name": n, "password": d.PASSWORD, "role": role, "display_name": show})
        with TestClient(d.main.app) as other:
            other.post("/api/auth/login", json={"user": n, "username": n, "password": d.PASSWORD})
    tokens = {n: s.post("/api/tokens", {"name": n, "scope": scope, **k}).get("token") for n, scope, k in (
        ("agent", "write", {"expires_days": 90, "approve_deletes": True}), ("report", "read", {"expires_days": 365}), ("ci-secrets", "secrets", {}))}
    s.put("/api/secret-envs/agents", name="AI agents", description="What the agents may use", color="purple", jobs=True, access=[{"subject": "token:ci-secrets", "level": "read"}, {"subject": "token:agent", "level": "read"}])
    if with_docs and scene != "states":
        s.put("/api/machine-groups/family", name="Family", machines=["docs01"], access=[{"subject": "user:family", "rights": ["read"]}])
        agent = TestClient(d.main.app, headers={"Authorization": f"Bearer {tokens['agent']}"})
        r = agent.delete("/api/vms/lab01")
        s.post(f"/api/deletions/{r.json()['id']}/reject")
        r = agent.post("/api/jobs", json={"action": "destroy", "target": "docs01", "options": {}})
        r.status_code == 202 or print("PROBLEM deletion", r.status_code, r.text[:300])
        for t_ in ("report", "ci-secrets"):
            TestClient(d.main.app, headers={"Authorization": f"Bearer {tokens[t_]}"}).get("/api/vms")

    # --- the git remote ---------------------------------------------------------------------------------------------------------------
    g = d.main.git_sync if hasattr(d.main, "git_sync") else d.main.gitsync
    g._push = lambda *a, **k: None
    g.home.mkdir(parents=True, exist_ok=True)
    g.known_hosts.write_text("github.com ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl\n")
    s.settings(git_remote={"url": "git@github.com:example/homelab.git", "branch": "main"})

    # --- the hub moves on ----------------------------------------------------------------------------------------------------------------
    (d.HUB / "index.json").write_text(json.dumps(d.HUB_NEW))
    s.post("/api/hub/refresh")

    if scene == "guide":  # the setup of the backup server, up to the step on the Proxmox host
        s.post("/api/backups/setup", {"id": "pbs", "machine": {"name": "pbs", "address": "10.0.0.50/24", "gateway": "10.0.0.1"}, "nas": "nas", "dataset": "tank/pbs", "quota_gib": 2000, "schedule": "30 22 * * *"})
        d.nas.used["tank/pbs"] = 1
        d.pbs.PASSWORD = s.post("/api/secrets/pbs/proxer/reveal")["value"]
        s.wait(s.post("/api/job-defs/backup-setup/run"), "backup-setup")
        s.run("nas-check", "nas")
    if scene == "changes":
        down, d.World.down = d.World.down, set()
        s.run("deploy")  # everything is rolled out, then two machines are saved
        d.World.down = down
        time.sleep(1.2)  # the commits after it need another second
        s.vm("web01", description="Web server", cores=4, memory_mb=4096, disk={"size_gb": 32}, tags=["web"], modules=[*web, {"id": "mosquitto"}])
        s.vm("docs01", **docs)
    if scene == "services":
        services(s, d)
    if scene == "assistant":
        assistant(s, d)
    if scene == "states":
        states(s, d, web)
    if scene == "replace":
        s.vm("web01", description="Web server", cores=2, memory_mb=4096, disk={"size_gb": 32}, tags=["web"], modules=[*web, {"id": "mosquitto"}], image="ubuntu-26.04",
             disks=[])
    runs = {j["job_def"]: j["id"] for j in c.get("/api/jobs").json() if j["job_def"]}
    past = lambda age, status="succeeded", **k: {"due": now - age, "at": now - age, "finished": now - age + 40, "status": status, **k}  # noqa: E731
    mine = lambda i: {"job": runs[i]} if i in runs else {}  # noqa: E731
    store.save_schedule_state({"job:nightly:0": past(22 * HOUR, **mine("nightly")), "job:backup-machines:0": past(5 * HOUR), "job:weekly-upgrade:0": past(2 * DAY, "failed", **mine("weekly-upgrade")),
                               "image:ubuntu-24.04": past(DAY), "updates": past(2 * HOUR), "drift": past(600), "certificates": past(21 * HOUR, "failed")})
    # what the machines said about their memory in the last 30 days
    slot = 6 * 3600
    (state / "sizing.json").write_text(json.dumps({vm.name: {"checked": now - 400, "error": None, "read": now - 400, "oom": {"count": 0, "last": None}, "points": [
        [int(now // slot - n) * slot, int(high := vm.memory_mb * 2 ** 20 * d.MONTH[vm.name][2] * (.8 + .2 * d.wave((120 - n) * 12 + 36))), int(high * .85 * 24), 24, vm.memory_mb * 2 ** 20, 0]
        for n in range(119, -1, -1)]} for vm in store.list_vms() if vm.name in d.MONTH and vm.vmid}))
    c.post("/api/update/check")
    c.get("/api/update?lookup=true")
    print("first rollout of mosquitto:", first.get("id"), flush=True)
