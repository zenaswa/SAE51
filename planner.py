#!/usr/bin/env python3

from pathlib import Path
import sys
import yaml
import os, shutil


CATALOG_DIR=Path(__file__).parent/"catalog"

def load_catalog():
    if not CATALOG_DIR.is_dir():
        sys.exit(f"Catalog directory not found: {CATALOG_DIR}")
    
    catalog={}
    for file in sorted(CATALOG_DIR.glob("*.yml")):
        with open(file, encoding="utf-8") as f:
            data=yaml.safe_load(f)
            
        if not isinstance(data, dict):
            sys.exit(f"Invalid catalog file (expected a mapping): {file.name}")
        
        for name, entry in data.items():
            if name in catalog:
                sys.exit(f"Duplicate service '{name}'")
            catalog[name] = entry
    
    return catalog
    
def describe_service(name, entry):
    print(f"{name}")
    print(f"    description : {entry['description']}")
    print(f"    image       : {entry['image']}")
    deps = entry.get("depends_on") or []
    if deps:
        print(f"      depends on  : {', '.join(deps)}")

def resolve_dependencies(selection, catalog):
    plan = set(selection)
    queue = list(selection)

    while queue:
        current = queue.pop(0)

        if current not in catalog:
            print(f"  [WARN] Service '{current}' not found in catalog.")
            continue

        deps = catalog[current].get("depends_on") or []
        for dep in deps:
            if dep not in plan:
                print(f"  [INFO] Adding '{dep}' because '{current}' depends on it.")
                plan.add(dep)
                queue.append(dep)
    return plan

def check_resources(plan, catalog):
    mem = os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 1024**3
    disk = shutil.disk_usage(Path.home()).free / 1024**3
    need_ram = sum(catalog[n].get("resources", {}).get("ram_mb", 0) for n in plan) / 1024
    need_disk = sum(catalog[n].get("resources", {}).get("disk_gb", 0) for n in plan)
    if need_ram > mem:
        print(f"  [WARN] RAM: need {need_ram:.1f} GiB, have {mem:.1f} GiB")
    if need_disk > disk:
        print(f"  [WARN] Disk: need {need_disk:.1f} GiB, have {disk:.1f} GiB")


def planner_gen():
    catalog = load_catalog()
    user_request = []
    print(f"Loaded {len(catalog)} service(s) from {CATALOG_DIR.name}")
    for name, entry in catalog.items():
        describe_service(name, entry)

    print("\nEnter the services you want to deploy, separated by spaces.")
    print("Example: vaultwarden nextcloud")
    user_input = input("> ")
    user_request = user_input.split()
    if not user_request:
        user_request = ["vaultwarden"]

    final_plan = resolve_dependencies(user_request, catalog)
    check_resources(final_plan, catalog)


    return final_plan
        
#if __name__ == "__main__":
#    main()
