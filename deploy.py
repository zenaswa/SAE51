#!/usr/bin/env python3

from pathlib import Path
import sys
import yaml
from planner import load_catalog, resolve_dependencies, planner_gen
import subprocess as sp
import shutil
import secrets, string
import socket

def gen_pw(n=24):
    pw=""
    for i in range (n):
        pw+=secrets.choice(string.ascii_letters + string.digits)
    return pw

def generate_caddyfile(plan, catalog):
    blocks=[]
    for name in plan:
        domain=catalog[name].get("domain")
        port = catalog[name].get("ports")
        if not domain:
            continue
        blocks.append(
                f"{domain}  {{\n"
                f"      tls internal\n"
                f"      reverse_proxy {name}:{port[0].split(':')[0]}\n"
                f"}}\n"
        )
    return "\n".join(blocks)

def main():
    plan = planner_gen()
    catalog=load_catalog()
    Path("build").mkdir(exist_ok=True)
    Path("build/docker-compose.yml").touch()

    services={}
    db_info={}
    secrets_env={}
    sql_init=["FLUSH PRIVILEGES;"]
    #print(plan)

    for name in plan:
        entry = catalog[name]
        if "database" in entry.get("depends_on",[]):
            db_info[name]={
                "db":   f"{name}_db",
                "user": f"{name}_user",
                "pass": gen_pw(),
            }

    for name in plan:
        entry = catalog[name]
        svc= {
            "image": entry["image"],
            "ports": entry.get("ports", []),
            "volumes": [
                f"{f['host']}:{f['container']}"
                for f in entry.get("folders", [])
            ],
            "environment": entry.get("env", {}),
            "depends_on": entry.get("depends_on", []),
            "healthcheck": entry.get("healthcheck", {}),
            "user": entry.get("user", ""),
        }
        if name in db_info:
            cred = db_info[name]
            svc["environment"].update({
                "MYSQL_HOST": "database",
                "MYSQL_DATABASE": cred["db"],
                "MYSQL_USER": cred["user"],
                "MYSQL_PASSWORD": f"${name.upper()}_DB_PASS",
            })
            secrets_env[f"{name.upper()}_DB_PASS"]=f"{cred['pass']}"
            sql_init += [
                f"CREATE DATABASE IF NOT EXISTS `{cred['db']}`;",
                f"CREATE USER IF NOT EXISTS '{cred['user']}'@'%' IDENTIFIED BY '{cred['pass']}';",
                f"GRANT ALL PRIVILEGES ON `{cred['db']}`.* TO '{cred['user']}'@'%';",
            ]

        if name == "database":
            svc["volumes"].append(
            "./init:/docker-entrypoint-initdb.d:ro"
        )

        services[name] = svc

        for key, val in services[name]["environment"].items():
            if "PASSWORD" in key and val == "change-me":
                pw = gen_pw()
                secrets_env[f"{key}"]=pw
                services[name]["environment"][f"{key}"]=f"${key}"

    if "database" in plan:
        sql_init.append("FLUSH PRIVILEGES;")
        Path("build/init").mkdir(parents=True, exist_ok=True)
        with open("build/init/init.sql", "w") as f:
            f.write("\n".join(sql_init) + "\n")

    with open("build/docker-compose.yml", "w") as f:
        yaml.safe_dump({"services": services}, f)

    with open("build/.env", "w") as f:
        for var, secret in secrets_env.items():
            f.write(f"{var}={secret}\n")
    sp.run(["chmod", "600", "build/.env"])


    caddyfile=generate_caddyfile(plan, catalog)
    Path("srv/caddy/config").mkdir(parents=True, exist_ok=True)
    with open("srv/caddy/config/Caddyfile", "w") as f:
        f.write(caddyfile)


    sp.run(["docker", "compose", "-f", "build/docker-compose.yml", "up", "-d"], check=True)

    ip=socket.gethostbyname(socket.gethostname())
    print("\nAll services are set, you can use them at the following links from your browser")
    for name in plan:
        port = catalog[name].get("ports")
        dom = catalog[name].get("domain")
        if dom and port:
            print(f"  http://{ip}:{port[0].split(':')[0]}")

    print("\nIf you want to use their domain names you will need to add those lines in /etc/hosts")

    for name in plan:
        dom = catalog[name].get("domain")
        if dom:
            print(f"  {ip}  {dom}")

if __name__ == "__main__":
    main()

#hey k
