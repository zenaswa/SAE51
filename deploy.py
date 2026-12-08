#!/usr/bin/env python3

from pathlib import Path
import sys
import yaml
from planner import load_catalog, resolve_dependencies, planner_gen
import subprocess as sp
import shutil


def main():
    plan = planner_gen()
    catalog=load_catalog()
    Path("build").mkdir(exist_ok=True)
    Path("build/docker-compose.yml").touch()
    services = {}
    print(plan)
    for name in plan:
        entry = catalog[name]
        services[name] = {
            "image": entry["image"],
            "ports": entry.get("ports", []),
            "volumes": [
                f"{f['host']}:{f['container']}"
                for f in entry.get("folders", [])
            ],
            "environment": entry.get("env", {}),
            "depends_on": entry.get("depends_on", []),
        }
    with open("build/docker-compose.yml", "w") as f:
        yaml.safe_dump({"services": services}, f)


    Path("srv/caddy/config").mkdir(parents=True, exist_ok=True)

    sp.run(["docker", "compose", "-f", "build/docker-compose.yml", "up", "-d"], check=True)
    shutil.copy("caddy/Caddyfile", "srv/caddy/config/Caddyfile")


if __name__ == "__main__":
    main()

#hey k
