#!/usr/bin/env python3

from pathlib import Path
import sys
import yaml
from planner import load_catalog, resolve_dependencies, planner_gen
import subprocess as sp



def main():
    plan = planner_gen()
    catalog=load_catalog()
    subprocess.run(["mkdir", "build", "-p"], check=True)
    subprocess.run(["cd", "build"], check=True)
    subprocess.run(["touch", "docker-compose.yml"], check=True)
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
    with open("build/docker-compose.yml", "r+") as f:
        data=yaml.safe_load(f)


if __name__ == "__main__":
    main()

#hey k
