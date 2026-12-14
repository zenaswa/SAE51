# SovereignBox — Journal de Bord

> Ce document a pour but de garder une tracabilité de toutes les réfléxions et prises de décisions.
> Celui-ci se verra être modifié tout au long du projet.
> Il permttra au développeur de pouvoir revenir sur des potentiels changements ou améliorations.


---

## Résumé du projet

SovereignBox est un outil de déploiement guidé qui transforme l'intention
d'un utilisateur non-expert en une pile de services auto-hébergés
fonctionnelle, sécurisée et documentée, sur une seule machine locale.

L'utilisateur sélectionne les services qu'il souhaite (par exemple Jellyfin,
Vaultwarden, Nextcloud). L'outil résout les dépendances, vérifie la
faisabilité, génère la configuration d'infrastructure et déploie le tout.
L'utilisateur n'a jamais besoin de comprendre Docker, YAML ou le réseau pour
obtenir un résultat fonctionnel.

---

## Architecture

Trois couches, chacune avec une responsabilité unique :

    ┌──────────────┐
    │  Catalogue   │  Fichiers YAML - données uniquement, pas de logique
    │   (YAML)     │  Une entrée par service, décrivant ses besoins
    └──────┬───────┘
           │
           ▼
    ┌──────────────┐
    │ Planificateur│  Code python - 
    │  (Python)    │  
    │              │  
    └──────┬───────┘
           │
           ▼
    ┌──────────────┐
    │  Exécuteur   │  
    │  (Python →   │  
    │   Docker)    │  
    └──────────────┘
---

## Support d'infrastructure (Docker)

**Décision :** déployer les services sous forme de conteneurs Docker sur
l'hôte. Aucun hyperviseur (Proxmox, VirtualBox) dans le chemin principal.

> Économie de ressources
> Expérience utilisateur moins lourde
> Simplicité de réalisation
> L'usage en réseau local réduit les risques de sécurite auquel Docker s'expose.

---

## Format du catalogue (YAML)

**Décision :** les entrées du catalogue de services sont écrites en YAML (contre JSON).

> Souplesse dans la syntaxe (commentaires, chaines multi-lignes)
> Lisibilité simple 

## Schéma du catalogue 

Chaque entrée de service doit contenir :

| Champ         | Type   | Requis | Rôle                                       |
|---------------|--------|--------|--------------------------------------------|
| `name`        | string | oui    | Nom lisible par un humain                  |
| `description` | string | oui    | Une ligne, ce que le service remplace      |
| `image`       | string | oui    | Image Docker (`nom:tag`)                   |
| `ports`       | liste  | oui    | Mappages de ports (`hôte:conteneur`)       |
| `domain`      | string | non    | Nom de domaine local, utile pour le proxy  |
| `depends_on`  | liste  | non    | Autres services requis ainsi que leur etat |
| `folders`     | liste  | non    | Mappages dossier hôte → conteneur          |
| `resources`   | dict   | oui    | `ram_mb`, `disk_gb`, utilisés par le planner |
| `env`         | dict   | non    | Variables d'environnement                  |
| `notes`       | string | non    | Justification libre                        |


---

## Choix du langage de programmation

**Décision :** le planificateur et l'exécuteur sont écrits en Python (contre bash).


> Manipulation des données mieux gérée
> Pytest sera utile au projet
> Potentielle extension sur d'autres OS simplifiée


---

## Séparation planner / exécuteur

**Décision :** le planificateur et l'exécuteur sont deux fichiers Python
distincts. `planner.py` décide *quoi* déployer (chargement du catalogue,
résolution des dépendances, plan ordonné). `deploy.py` décide *comment*
(génération du `docker-compose.yml`, création des dossiers, appel à Docker).

> Séparation des responsabilités : le planificateur est testable sans Docker,
> l'exécuteur est testable sans logique de catalogue???
> Flux à sens unique : planner → plan → deploy. Pas de retour en arrière.

**Contrat de passage :** `planner_gen()` retourne le plan (liste ordonnée
de noms de services). `deploy.py` recharge le catalogue pour récupérer les
entrées complètes, puis génère le compose.

---

## Choix d'implémentation : pas de Bash pour le déploiement

**Décision :** l'exécuteur est en Python, pas en Bash.

> Bash est adapté aux vérifications d'environnement et aux commandes
> système, mais le déploiement implique de la logique (itération sur les
> services, lecture du catalogue, génération de fichiers) qui est plus 
> souple à coder en python

---

## Génération du docker-compose.yml

**Décision :** le fichier `docker-compose.yml` n'est plus écrit à la main.
`deploy.py` itère sur le plan, transforme chaque entrée du catalogue en
service compose, et l'écrit via `yaml.safe_dump` dans `build/`.

> Un seul endroit à modifier (le catalogue) plutôt que le fichier compose.
> Les dossiers hôte → conteneur (`folders`) deviennent des bind mounts.

---

## Gestion des secrets (.env)

**Décision :** les mots de passe ne sont plus codés en dur dans le catalogue.
`deploy.py` génère des secrets aléatoires (`secrets` + `string`, 24
caractères alphanumériques) et les écrit dans `build/.env`, dont les
permissions sont forcées en `600`.

> Variables `change-me` du catalogue remplacées à la volée par des valeurs
> générées, référencées par `${NOM_VAR}` dans le compose.
> Le `.env` n'est lisible que par le propriétaire — personne d'autre ne voit
> les secrets, surtout pas le git.

---

## Une base MariaDB par service

**Décision :** chaque service ayant besoin d'une base obtient la sienne.
`deploy.py` déduit un nom de base/utilisateur/mot de passe unique
(`<service>_db`, `<service>_user`) et écrit un `init.sql` monté en lecture
seule dans `/docker-entrypoint-initdb.d`.

> Isolation totale : pas de base partagée, pas de conflit de noms.
> Le script d'init est monté en `:ro` — le conteneur ne peut pas modifier
> les fichiers de build.

---

## Caddy dynamique

**Décision :** le `Caddyfile` est généré par `generate_caddyfile()` à partir
des `domain` du catalogue. Plus aucun Caddyfile statique à maintenir.

> Chaque service avec un `domain` reçoit un bloc `reverse_proxy {nom}:80`.
> Pour les domaines `*.local`, Caddy utilise `tls internal` (certificat
> auto-signé, pas de Let's Encrypt sur un LAN privé).

---
