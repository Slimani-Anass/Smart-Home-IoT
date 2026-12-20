# Smart Home – Maison connectée simulée

Projet de fin de module **Cloud Computing et Internet des Objets**, S5 Informatique Appliquée, année universitaire 2026–2027. Réalisé par **Anass Slimani et Reda Chinouf**.

## Présentation

Smart Home est une application IoT qui permet de surveiller et de commander les équipements d’un salon et d’une chambre. Les deux pièces disposent chacune de trois capteurs simulés et de deux actionneurs simulés.

- **Capteurs** — température, mouvement et ouverture de porte.
- **Actionneurs** — lampe et ventilateur.
- **Interface web** — surveillance des mesures, commandes manuelles, pilotage automatique, notifications, historiques et suivi de la disponibilité des équipements.

L’objectif du projet est de mettre en œuvre une architecture IoT distribuée, depuis la production des données jusqu’à leur exploitation dans une interface web, en passant par la communication MQTT, le traitement des événements et le stockage.

## Architecture

L’application est déployée avec Docker Compose et comporte **14 conteneurs**. Chaque objet IoT dispose de son propre conteneur et peut fonctionner indépendamment.

| Composant | Technologie | Rôle |
|---|---|---|
| 10 objets IoT | Python 3.12 et Paho MQTT | Simuler les capteurs et les actionneurs des deux pièces. |
| Broker MQTT | Eclipse Mosquitto 2 | Transmettre les mesures, les commandes, les retours d’état et les statuts de connexion sur TLS. |
| Passerelle et traitement | Node-RED | Filtrer les messages, appliquer les règles de décision, gérer les modes et les alertes. |
| Interface web | FlowFuse Dashboard 2.0 | Afficher les données et commander les équipements. |
| Base de données | PostgreSQL 17 | Conserver les mesures, les événements, les commandes et les alertes. |
| Administration de la base | Adminer | Consulter les tables PostgreSQL. |

Les échanges entre les objets et l’application passent par le broker MQTT. Par exemple, le capteur de température publie une mesure, Node-RED la reçoit et détermine si le ventilateur doit fonctionner. Le ventilateur exécute la commande et publie son état. Le tableau de bord affiche cet état et PostgreSQL conserve les données.

## Organisation du projet

| Fichier ou dossier | Contenu |
|---|---|
| [`Salon/`](Salon/) | Scripts Python des trois capteurs et des deux actionneurs du salon. |
| [`Chambre/`](Chambre/) | Scripts Python des trois capteurs et des deux actionneurs de la chambre. |
| [`Conception/`](Conception/) | Schémas de conception et des échanges MQTT. |
| [`docker-compose.yml`](docker-compose.yml) | Services, réseau, ports et volumes Docker. |
| [`flow-smarthome.json`](flow-smarthome.json) | Flux Node-RED des deux pièces et interface Smart Home. |
| [`settings.js`](settings.js) | Configuration et authentification de Node-RED. |
| [`config/mosquitto.conf`](config/mosquitto.conf) | Configuration TLS et authentification du broker. |
| [`init-db.sql`](init-db.sql) | Schéma PostgreSQL et initialisation des dix équipements. |
| [`.env.example`](.env.example) | Modèle des identifiants locaux pour préparer le fichier `.env`. |

## Prérequis

- Docker Desktop démarré, avec Docker Compose et les conteneurs Linux activés.
- PowerShell pour les commandes d’installation ci-dessous.
- OpenSSL 3 ou ultérieur pour générer les certificats TLS (la version fournie avec Git for Windows convient).
- Connexion Internet pour télécharger les images Docker et les dépendances à la première installation.
- Ports locaux `1880` et `8080` disponibles.

Ouvrir PowerShell dans le dossier contenant `docker-compose.yml`.

## Installation sur une nouvelle machine

Les étapes suivantes permettent de préparer les identifiants, les certificats, la base de données et les flux sur une installation vierge. Docker installe les dépendances Python dans les conteneurs.

### 1. Configurer les identifiants

Créer le fichier `.env` à la racine du projet à partir du modèle fourni.

```powershell
Copy-Item -LiteralPath .env.example -Destination .env
```

Les valeurs proposées pour la démonstration locale sont les suivantes.

```dotenv
MQTT_USERNAME=iot_mqtt
MQTT_PASSWORD=mqtt_demo_2026
POSTGRES_PASSWORD=postgres_demo_2026
NODE_RED_USERNAME=admin
NODE_RED_PASSWORD=admin
```

Le compte `admin/admin` permet d'accéder à l’éditeur Node-RED et au tableau de bord. Les mots de passe MQTT et PostgreSQL peuvent être choisis librement. Il faudra utiliser les mêmes valeurs dans les étapes de configuration des services.

Vérifier la configuration Compose.

```powershell
docker compose config -q
```

### 2. Générer les certificats TLS

Sur une installation déjà préparée, les fichiers `config/tls/ca.crt`, `config/tls/broker.crt` et `config/tls/broker.key` permettent d’utiliser le broker existant. Pour une nouvelle installation, exécuter les commandes suivantes pour créer un certificat serveur valide pour le nom Docker `broker`.

```powershell
$smartHomeOpenSSL = (Get-Command openssl -ErrorAction SilentlyContinue).Source
if (-not $smartHomeOpenSSL) {
    $smartHomeOpenSSL = 'C:/Program Files/Git/usr/bin/openssl.exe'
}
& $smartHomeOpenSSL version

New-Item -ItemType Directory -Force config/tls, tls-private | Out-Null
@(
    'subjectAltName=DNS:broker'
    'extendedKeyUsage=serverAuth'
    'keyUsage=critical,digitalSignature,keyEncipherment'
) | Set-Content -Encoding ascii tls-private/broker.ext

& $smartHomeOpenSSL req -x509 -newkey rsa:3072 -noenc -sha256 -days 3650 -subj '/CN=SmartHome-CA' -keyout tls-private/ca.key -out config/tls/ca.crt
& $smartHomeOpenSSL req -new -newkey rsa:2048 -noenc -sha256 -subj '/CN=broker' -keyout config/tls/broker.key -out tls-private/broker.csr
& $smartHomeOpenSSL x509 -req -in tls-private/broker.csr -CA config/tls/ca.crt -CAkey tls-private/ca.key -CAserial tls-private/ca.srl -CAcreateserial -days 825 -sha256 -extfile tls-private/broker.ext -out config/tls/broker.crt
& $smartHomeOpenSSL verify -CAfile config/tls/ca.crt -verify_hostname broker config/tls/broker.crt
```

La dernière commande doit afficher `config/tls/broker.crt: OK`.

### 3. Créer le compte MQTT

Si le fichier `config/passwd` est absent, créer le compte MQTT avec le même identifiant et le même mot de passe que dans `.env`. La commande ci-dessous utilise l’identifiant de l’exemple `iot_mqtt`. L’outil demande de saisir le mot de passe deux fois.

```powershell
$smartHomeConfig = (Resolve-Path -LiteralPath config).Path
docker run --rm -it --mount "type=bind,source=$smartHomeConfig,target=/work" --entrypoint sh eclipse-mosquitto:2 -c 'mosquitto_passwd -c /work/passwd iot_mqtt && chown mosquitto:mosquitto /work/passwd /work/tls/broker.key && chmod 600 /work/passwd /work/tls/broker.key'
```

Mosquitto utilise ce fichier de mots de passe hachés pour authentifier les clients MQTT. La commande attribue au compte système du broker les droits de lecture du fichier de mots de passe et de la clé privée TLS. Si un autre nom a été choisi dans `.env`, remplacer `iot_mqtt` dans la commande.

### 4. Démarrer les services principaux

```powershell
docker compose up -d broker postgres nodered adminer
docker compose ps -a
```

Le script `init-db.sql` est exécuté automatiquement par PostgreSQL lorsque son volume est vide. La configuration de PostgreSQL crée la base applicative, puis le script crée les six tables et enregistre les dix équipements.

Vérifier que PostgreSQL accepte les connexions avant de poursuivre. Répéter la première commande si la base est encore en cours de démarrage.

```powershell
docker compose exec -T postgres pg_isready -h postgres -U iot_user -d iot_db
docker compose exec -T postgres psql -X -U iot_user -d iot_db -c '\dt public.*'
```

### 5. Installer les modules Node-RED

Installer les modules du tableau de bord et de PostgreSQL dans le volume Node-RED, puis redémarrer le conteneur.

```powershell
docker compose exec -T nodered sh -c 'cd /data && npm install --save-exact @flowfuse/node-red-dashboard@1.38.0 node-red-contrib-postgresql@0.16.2'
docker compose restart nodered
```

### 6. Importer et configurer les flux Node-RED

1. Ouvrir [l’éditeur Node-RED](http://127.0.0.1:1880/) et se connecter avec les identifiants `NODE_RED_USERNAME` et `NODE_RED_PASSWORD` du fichier `.env` (par défaut `admin/admin` dans l’exemple).
2. Ouvrir le menu **Importer** ou utiliser `Ctrl+I`, sélectionner le fichier [`flow-smarthome.json`](flow-smarthome.json) et importer les flux **Salon** et **Chambre**.
3. Dans l’onglet **Salon**, ouvrir le nœud MQTT In abonné à `maison/salon/#`, puis éditer sa configuration de serveur MQTT. Renseigner :

   | Paramètre | Valeur |
   |---|---|
   | Serveur | `broker` |
   | Port | `8883` |
   | Connexion TLS | Activée |
   | Certificat de l’autorité (CA) | Charger le fichier `config/tls/ca.crt` |
   | Vérification du certificat serveur | Activée |
   | Identifiant et mot de passe | `MQTT_USERNAME` et `MQTT_PASSWORD` de `.env` |

   Les deux pièces et le suivi de disponibilité partagent cette configuration MQTT.

4. Ouvrir le nœud PostgreSQL **Enregistrer température**, puis éditer la connexion **PostgreSQL Smart Home**.

   | Paramètre | Valeur |
   |---|---|
   | Serveur | `postgres` |
   | Port | `5432` |
   | Base de données | `iot_db` |
   | Utilisateur | `iot_user` |
   | Mot de passe | `POSTGRES_PASSWORD` de `.env` |

   Cette connexion est partagée par les nœuds PostgreSQL des deux pièces.

5. Cliquer sur **Déployer** et vérifier que les nœuds MQTT affichent le statut **connecté**.

### 7. Démarrer les objets IoT

```powershell
docker compose up -d
docker compose ps -a
```

Les dix simulateurs démarrent une fois leurs dépendances installées. Vérifier que les 14 services sont actifs, puis ouvrir le tableau de bord. Les premières données des deux pièces apparaissent progressivement au cours des cycles de simulation.

## Accéder à l’application

| Interface | Adresse | Authentification |
|---|---|---|
| Smart Home | [http://127.0.0.1:1880/dashboard/smarthome](http://127.0.0.1:1880/dashboard/smarthome) | `admin/admin` dans l’exemple |
| Éditeur Node-RED | [http://127.0.0.1:1880/](http://127.0.0.1:1880/) | Même compte que Smart Home |
| Adminer | [http://127.0.0.1:8080/](http://127.0.0.1:8080/) | Serveur `postgres`, système PostgreSQL, utilisateur `iot_user`, base `iot_db`, mot de passe de `.env` |

Après la première installation, les flux, modules et données sont conservés par Docker. Pour démarrer une installation déjà configurée, lancer les services principaux, attendre que le broker et PostgreSQL soient prêts, puis lancer les objets.

```powershell
docker compose up -d broker postgres nodered adminer
docker compose up -d
```

Pour arrêter les conteneurs en conservant les données, utiliser la commande suivante.

```powershell
docker compose stop
```

## Fonctionnement de Smart Home

### Modes de fonctionnement

Les modes s’appliquent à l’ensemble de la maison. Chaque pièce possède ses propres capteurs, actionneurs et topics MQTT.

| Mode | Comportement |
|---|---|
| **Présence + Automatique** | Un mouvement allume la lampe. Après 30 secondes sans mouvement, la lampe s’éteint. Le ventilateur démarre à partir de 27 °C et s’arrête à 24 °C ou moins. Entre les deux seuils, il conserve son état. |
| **Présence + Manuel** | L’utilisateur commande directement les lampes et les ventilateurs. L’état affiché est confirmé par les actionneurs via MQTT. |
| **Absence** | Les équipements allumés sont éteints au passage en absence. Les commandes manuelles sont désactivées. Une détection de mouvement ou une ouverture de porte peut produire une alerte. |

La température est publiée toutes les 60 secondes. Les mouvements sont simulés toutes les 30 ou 60 secondes. Les portes restent fermées de 30 à 60 secondes, puis s’ouvrent environ 5 secondes.

### Vues du tableau de bord

| Vue | Fonction |
|---|---|
| **Dashboard** | Afficher les mesures et états de chaque pièce, sélectionner les modes et commander les actionneurs. |
| **Historique des données** | Choisir une pièce et un intervalle pour consulter la température moyenne, les mesures, les mouvements, les commandes et les événements de porte. |
| **Historique des alertes** | Consulter les dix alertes les plus récentes, les alertes d’une journée ou celles d’un intervalle choisi. |
| **État actuel par équipement** | Consulter la disponibilité **Online/Offline**, la dernière mesure ou le dernier état enregistré et son horodatage. |

Les alertes sont triées de la plus récente à la plus ancienne. Le bouton **Actualiser** relit la sélection en cours. Le bouton **Réinitialiser** rétablit les dix dernières alertes.

## Communication MQTT

Les messages utilisent la convention `maison/<piece>/<equipement>/<type>`.

| Exemple de topic | Description |
|---|---|
| `maison/salon/temperature/mesure` | Température du salon. |
| `maison/chambre/mouvement/etat` | Détection ou absence de mouvement (`ON/OFF`). |
| `maison/chambre/porte/etat` | Porte ouverte ou fermée (`ON/OFF`). |
| `maison/salon/eclairage/commande` | Commande de la lampe du salon (`ON/OFF`). |
| `maison/salon/eclairage/etat` | État confirmé par la lampe. |
| `maison/chambre/ventilateur/statut` | Disponibilité du ventilateur (`online/offline`). |

Les mesures, commandes et retours d’état sont transmis en JSON et horodatés en UTC. Exemple de mesure de température :

```json
{
  "id": "temperature_salon",
  "horodatage": "2026-12-16T10:30:00Z",
  "valeur": 27.4,
  "unite": "°C"
}
```

Le broker conserve les messages de statut et publie le statut `offline` lorsqu’un équipement se déconnecte de manière inattendue grâce au mécanisme MQTT Last Will.

## Stockage des données

| Table PostgreSQL | Contenu |
|---|---|
| `equipements` | Dernier état ou dernière mesure de chaque équipement. |
| `mesures_temperature` | Historique des températures. |
| `evenements_mouvement` | Historique des changements d’état des détecteurs de mouvement. |
| `evenements_porte` | Historique des ouvertures et fermetures des portes. |
| `commandes_actionneurs` | Historique des commandes envoyées aux actionneurs. |
| `alertes` | Notifications de mouvement ou d’ouverture de porte avec leur pièce et leur horodatage. |

Les flux et modules Node-RED sont conservés dans le volume `nodered_data`. Les données PostgreSQL utilisent le volume `postgres_data`.

## Sécurité

- **MQTT sur TLS** — le broker écoute sur le port interne `8883`. Les clients vérifient le certificat serveur à l'aide de `ca.crt`.
- **Authentification MQTT** — Mosquitto exige un compte et vérifie son mot de passe à partir de `config/passwd`.
- **Authentification web** — l’éditeur Node-RED et le Dashboard utilisent le compte configuré dans `.env`. Node-RED calcule un hachage bcrypt au démarrage. La connexion Socket.IO du Dashboard exige également une authentification.
- **Validation des commandes** — les actionneurs vérifient le JSON, l’identifiant, l’horodatage et la valeur `ON` ou `OFF`.
- **Isolation du déploiement** — les interfaces web sont accessibles sur `127.0.0.1`, en HTTP pour la démonstration locale. Le broker et PostgreSQL communiquent sur le réseau Docker interne.

Les identifiants de démonstration sont à personnaliser pour une autre installation. Le fichier `.env`, les clés privées et le fichier `config/passwd` sont propres à chaque machine.

## Scénarios de démonstration

| Test | Manipulation | Résultat attendu |
|---|---|---|
| Commande manuelle | Sélectionner **Présence + Manuel**, allumer puis éteindre une lampe. | Son état confirmé est visible sur le Dashboard. |
| Pilotage automatique | Sélectionner **Présence + Automatique** et attendre une détection de mouvement. | La lampe s’allume, puis s’éteint après 30 secondes sans mouvement. |
| Alerte en absence | Sélectionner **Absence** et attendre une ouverture de porte ou un mouvement. | Une notification apparaît et l'événement figure dans l’historique. |
| Historique des alertes | Tester la vue récente, le filtre par date, puis le filtre par intervalle. | Les résultats correspondent à la période choisie. |
| Disponibilité | Arrêter puis redémarrer un capteur. | Son statut passe à **Offline**, puis à **Online**, tandis que les autres équipements continuent de fonctionner. |
| Commande invalide | Déclencher le nœud **Test message invalid** dans le flux Salon. | La lampe rejette la commande et conserve son état. |
| Authentification web | Ouvrir les interfaces sans identifiants. | L’authentification est demandée. |

Commandes utiles pendant les démonstrations.

```powershell
docker compose logs --tail 15 lampe-salon
docker compose stop capteur-temperature-salon
docker compose start capteur-temperature-salon
curl.exe -s -o NUL -w "%{http_code}\n" http://127.0.0.1:1880/flows
curl.exe -s -o NUL -w "%{http_code}\n" http://127.0.0.1:1880/dashboard/smarthome
```

Les deux requêtes HTTP sans identifiants doivent renvoyer `401`.

## Diagnostic

| Symptôme | Vérification |
|---|---|
| Un service ne démarre pas | Exécuter `docker compose ps -a` puis `docker compose logs --tail 30 NOM_DU_SERVICE`. |
| Nœuds MQTT déconnectés | Vérifier le serveur `broker:8883`, TLS, les identifiants MQTT, `config/passwd` et le certificat CA chargé dans Node-RED. |
| Erreur de connexion PostgreSQL | Vérifier la connexion **PostgreSQL Smart Home**, le mot de passe et la disponibilité de la base `iot_db`. |
| Tableau de bord introuvable | Vérifier les modules Node-RED, l’import et le déploiement des flux, puis ouvrir `/dashboard/smarthome`. |
| Capteur Offline | Vérifier son conteneur et ses journaux, puis le redémarrer si nécessaire. |

## Documentations

- [Node-RED](https://nodered.org/docs/)
- [FlowFuse Dashboard 2.0](https://dashboard.flowfuse.com/)
- [Eclipse Mosquitto](https://mosquitto.org/documentation/)
- [PostgreSQL 17](https://www.postgresql.org/docs/17/)
- [Docker Compose](https://docs.docker.com/compose/)

