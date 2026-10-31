# Tawjeeh CRM — Guide complet pour la soutenance

*Explication depuis zéro du projet, de son architecture, de ses outils, du déploiement et des questions possibles à l’oral.*

## Comment utiliser ce guide

Lis d’abord les sections 1 à 3 pour comprendre le besoin et l’architecture, puis les outils, le déploiement et les questions-réponses. Les comparaisons avec d’autres technologies sont des arbitrages raisonnés à partir du dépôt, et non nécessairement les justifications originales des développeurs.

# 1. Le projet en une minute

**Tawjeeh CRM est un CRM auto-hébergé pour des organismes d’éducation ou de conseil.** Il gère le parcours entre une campagne et une vente : publier une page, recevoir une candidature et son consentement, qualifier le prospect, l’attribuer à un conseiller, recommander un service, suivre les échanges et enregistrer la vente.

Sans système central, les formulaires, tableurs, courriels et notes personnelles sont dispersés. On peut perdre des informations, ne pas savoir qui doit rappeler un candidat, avoir du mal à prouver le consentement ou calculer les résultats d’une campagne. Tawjeeh rassemble ces opérations et conserve leurs données au même endroit.

**Parcours principal :** page de campagne → formulaire → prospect → score → conseiller → recommandation → suivi → achat, remboursement ou annulation.

### Pitch court

> « Tawjeeh CRM est une plateforme auto-hébergée qui gère le parcours entre une campagne d’éducation et une vente. Elle recueille les candidatures par des pages publiques configurables, enregistre le consentement, évalue et attribue les prospects, recommande des services et suit les ventes. Elle associe une interface React, une API FastAPI, PostgreSQL, Keycloak pour l’identité et Redis pour les tâches en arrière-plan. Docker Compose déploie les services ensemble. L’IA est facultative et dispose d’un moteur de règles de secours. »

Le projet est volontairement ciblé : il n’intègre pas Grafana, Prometheus, WhatsApp ou SMS. Il utilise des contrôles de santé, des journaux et une limitation simple des requêtes publiques par adresse IP.

# 2. Architecture expliquée simplement

L’architecture est la carte des composants et de leurs échanges.

    Navigateur candidat/conseiller
                |
          port public 3000
                v
        Nginx (conteneur frontend)
        |             |            |
        |             |            +--> /auth/ --> Keycloak
        |             +--------------> /api/ --> FastAPI
        +----------------------------> /media/ --> backend
        +----------------------------> autres chemins --> fichiers React

        FastAPI --> PostgreSQL (données permanentes)
        FastAPI --> Redis (limitation et file de tâches)
        Redis/RQ --> worker --> endpoint IA facultatif
        FastAPI vérifie les jetons émis par Keycloak

Seul le frontend publie un port vers l’hôte : le port 3000 dirige vers le port 80 de Nginx. PostgreSQL et Redis ne sont pas directement exposés. Docker Compose relie les services par des réseaux internes.

### Un conseiller ouvre une page CRM

1. Le navigateur télécharge l’application React depuis Nginx.
2. Le conseiller se connecte par Keycloak, avec le protocole OIDC.
3. Le navigateur joint un jeton d’accès à ses requêtes API.
4. Nginx transmet les requêtes /api à FastAPI.
5. FastAPI vérifie la signature, l’émetteur et l’application visée par le jeton.
6. Le backend contrôle le rôle et, pour un conseiller, l’attribution du prospect.
7. SQLAlchemy lit les données dans PostgreSQL.
8. FastAPI renvoie une réponse JSON que React affiche.

L’interface peut masquer un bouton, mais la sécurité doit être appliquée côté backend : le code du navigateur peut être modifié.

### Un candidat envoie son formulaire

1. Il ouvre une page de campagne publiée.
2. Le navigateur obtient sa configuration auprès de l’API publique.
3. Il remplit le formulaire et donne son consentement.
4. L’API valide les informations et vérifie que la page est active et publiée.
5. Redis contrôle la fréquence des demandes provenant de son adresse IP.
6. Le backend calcule le score, choisit un conseiller actif et enregistre le prospect dans PostgreSQL.
7. Une tâche de recommandation est ajoutée à la file Redis/RQ.
8. Le worker séparé produit et enregistre les recommandations.
9. Le conseiller prend en charge le prospect.

### Pourquoi un worker ?

Un appel réseau ou IA peut être lent ou échouer. La file permet à l’API de répondre sans faire attendre le formulaire. Un processus séparé, le worker, effectue ensuite la recommandation. Son état peut être « en cours », « terminé » ou « échoué ».

# 3. Chaque outil et son rôle

## Interface web

### React 19
**En général :** bibliothèque JavaScript pour créer des interfaces interactives à partir de composants réutilisables.
**Dans Tawjeeh :** affiche le tableau de bord, les prospects, produits, campagnes, utilisateurs, compte, chat et formulaires publics.
**Pourquoi :** utile pour une application composée de nombreux écrans interactifs. Vue ou Angular auraient également convenu.

### Vite
**En général :** outil de développement et de compilation frontend.
**Dans Tawjeeh :** sert l’application pendant le développement et produit les fichiers statiques de production, ensuite servis par Nginx.
**Pourquoi :** rapide et simple pour une application monopage. Webpack ou un framework avec rendu serveur sont d’autres choix, mais le projet n’a pas besoin de rendu serveur.

### React Router
**En général :** associe les URL aux écrans sans recharger tout le site.
**Dans Tawjeeh :** relie les pages CRM et les pages publiques et participe à la protection des routes.
**Pourquoi :** permet plusieurs écrans dans une seule application web.

### Axios
**En général :** client HTTP JavaScript pour communiquer avec des API.
**Dans Tawjeeh :** envoie les demandes du frontend aux endpoints FastAPI sous /api/v1.
**Pourquoi :** facilite la configuration des requêtes. La fonction fetch du navigateur aurait aussi fonctionné.

## Backend

### Python 3.12
**En général :** langage polyvalent, fréquent pour les services web et le traitement de données.
**Dans Tawjeeh :** implémente API, règles métier, score, attribution, IA, tâches en arrière-plan et scripts.
**Pourquoi :** règles lisibles et écosystème web/IA mature. Node.js aurait également pu servir de backend.

### FastAPI
**En général :** framework Python de création d’API HTTP.
**Dans Tawjeeh :** fournit les endpoints pour prospects, produits, campagnes, utilisateurs, ventes, tableaux de bord, soumissions publiques et santé. Documentation automatique sur /api/docs.
**Pourquoi :** API typée et documentation générée automatiquement. Django REST Framework est plus complet ; Flask est plus léger mais demande plus de structure manuelle.

### Pydantic
**En général :** valide les données selon des types et contraintes.
**Dans Tawjeeh :** vérifie les demandes et réponses API avant le traitement métier.
**Pourquoi :** s’intègre à FastAPI et évite de réécrire la validation.

### SQLAlchemy
**En général :** bibliothèque Python d’accès aux bases et ORM ; elle associe les lignes de la base aux objets Python.
**Dans Tawjeeh :** gère les modèles et requêtes des prospects, campagnes, produits, achats et conseillers.
**Pourquoi :** structure l’accès à la base tout en conservant le contrôle SQL. SQL direct et ORM Django sont possibles aussi.

### Uvicorn
**En général :** serveur ASGI qui exécute des applications web Python.
**Dans Tawjeeh :** lance FastAPI dans le conteneur backend sur le port interne 8000.
**Pourquoi :** serveur adapté à FastAPI/ASGI. Nginx reste le point d’entrée public.

### Alembic
**En général :** outil de migrations versionnées de schéma de base.
**Dans Tawjeeh :** applique les changements de structure avant le démarrage du backend.
**Pourquoi :** rend les évolutions de base reproductibles plutôt que manuelles.

## Données et tâches

### PostgreSQL 17
**En général :** base relationnelle où les données sont stockées dans des tables liées, avec transactions et contraintes.
**Dans Tawjeeh :** conserve prospects, consentements, historiques, produits, recommandations, achats et une base distincte Keycloak.
**Pourquoi :** les données CRM sont liées et doivent rester cohérentes. SQLite est pratique pour tests/usages locaux mais n’est pas la base de production prévue ; MySQL est une autre option valable.

### Redis 7.4
**En général :** magasin clé-valeur rapide, utilisé pour compteurs, cache ou files.
**Dans Tawjeeh :** conserve les compteurs de limitation et les données de file RQ. Compose configure un mot de passe et une persistance append-only.
**Pourquoi :** adapté aux petits éléments opérationnels fréquemment consultés. PostgreSQL reste la source de vérité CRM.

### RQ (Redis Queue)
**En général :** système Python de tâches en arrière-plan basé sur Redis.
**Dans Tawjeeh :** met les recommandations dans une file qu’un worker séparé dépile.
**Pourquoi :** simple et réutilise Redis. Celery offre plus de fonctions mais davantage de complexité. Un traitement synchrone ferait attendre l’API.

## Identité et routage

### Keycloak 26
**En général :** système de gestion d’identités, connexions, sessions et rôles.
**Dans Tawjeeh :** gère les connexions OIDC et émet des jetons. FastAPI vérifie ces jetons et les rôles. Des scripts créent realm, client et administrateur initial.
**Pourquoi :** évite de construire soi-même la gestion des mots de passe et les protocoles de connexion. Un fournisseur cloud est possible mais dépend d’un service externe ; une authentification maison augmente les responsabilités de sécurité.

### Nginx
**En général :** serveur web et proxy inverse, qui reçoit les requêtes et les transmet au bon service.
**Dans Tawjeeh :** sert les fichiers React et dirige /api vers FastAPI, /auth vers Keycloak et /media vers le backend. Il ajoute des en-têtes de sécurité.
**Pourquoi :** léger et largement utilisé pour les fichiers statiques et le proxy. Caddy, Traefik ou une passerelle cloud auraient aussi convenu. Une exposition Internet exige TLS.

## Packaging et déploiement

### Docker
**En général :** empaquette une application et ses dépendances en images exécutées comme conteneurs isolés.
**Dans Tawjeeh :** exécute frontend, backend, base, Redis, Keycloak, worker et tâches ponctuelles de migration/configuration. Le backend utilise un utilisateur non privilégié.
**Pourquoi :** rend l’environnement plus reproductible que l’installation manuelle de chaque service sur l’hôte.

### Docker Compose
**En général :** décrit et lance plusieurs conteneurs, réseaux, volumes et contrôles de santé.
**Dans Tawjeeh :** le fichier docker-compose.yml définit les services, dépendances, volumes et réseaux.
**Pourquoi :** le projet vise un seul serveur Ubuntu. Kubernetes convient à une orchestration multi-nœuds mais ajoute beaucoup de complexité ici. On pourrait réévaluer ce choix si l’échelle évolue.

### Ubuntu et Bash
**En général :** Ubuntu est un système Linux ; Bash est un shell permettant d’exécuter et d’automatiser des commandes.
**Dans Tawjeeh :** les scripts vérifient le serveur, installent les dépendances/Docker, génèrent la configuration, démarrent la stack et contrôlent sa santé.
**Pourquoi :** le dépôt standardise l’installation sur Ubuntu. Les scripts ne sont pas destinés à PowerShell Windows natif.

## IA facultative : LM Studio et modèle compatible

**En général :** LM Studio peut exécuter certains modèles localement et exposer une API compatible OpenAI.
**Dans Tawjeeh :** un endpoint facultatif (modèle par défaut configuré : llama-3.2-3b-instruct) suggère des produits à partir du profil et du catalogue. Les résultats sont validés et des règles déterministes servent de secours.
**Pourquoi :** ne rend pas un fournisseur cloud obligatoire et laisse le CRM fonctionner si l’IA est indisponible. Une IA hébergée réduit le matériel local mais ajoute coût, dépendance réseau et transfert potentiel de données. Les règles seules sont plus prévisibles mais moins flexibles.
**Déploiement :** l’installateur principal configure l’endpoint, mais n’installe pas LM Studio automatiquement. Il faut l’installer séparément ou renseigner un endpoint compatible existant. Ne prétends pas que le modèle a été déployé sans avoir vérifié son fonctionnement.

# 4. Logique métier

## Calcul du score

Le score est une formule déterministe pondérée, pas une prédiction d’apprentissage automatique. Six facteurs sont pris en compte :

| Facteur | Signal |
| --- | --- |
| Académique | Note ramenée à une échelle sur 20 |
| Budget | Tranches configurées |
| Langue | Niveaux CECRL de français et d’anglais |
| Motivation | Longueur du texte et termes d’urgence sélectionnés |
| Compatibilité | Programme et capacité/budget de financement |
| Intention | Termes d’achat et coordonnées disponibles |

Poids par défaut : académique 25, budget 20, langue 15, motivation 15, compatibilité 15, intention 10, soit 100. Les paramètres peuvent être modifiés ; le backend conserve le détail de chaque facteur.

Présente le score comme une aide à la priorisation, pas comme un jugement objectif. Les facteurs doivent être révisés pour leur pertinence et leur équité.

## Attribution du conseiller

Le système applique un tourniquet (round robin) parmi les conseillers actifs, classés par nom d’utilisateur. Il mémorise le dernier conseiller et choisit le suivant. Un verrou sur une ligne de base réduit les conflits si plusieurs candidatures arrivent simultanément. La méthode ne prend pas en compte la charge de travail ou les spécialités.

## Recommandation et vente

Le worker charge le prospect et les produits actifs, marque la tâche en cours, appelle le service IA disponible, vérifie les propositions avec le catalogue ou applique les règles de secours. Il enregistre le classement et l’origine/version. Le conseiller peut ensuite relancer, modifier le statut, écrire une note et enregistrer un achat.

# 5. Déploiement

Cette section décrit le déploiement prévu par le dépôt ; elle ne prouve pas que ce projet précis est déjà installé en production.

Le README vise Ubuntu, Docker Engine et Docker Compose. Il recommande 8 Go de RAM et 15 Go d’espace libre pour le socle principal. Une exposition Internet doit prévoir un nom DNS et un proxy TLS.

Commandes prévues :

    ./scripts/preflight.sh
    ./scripts/install.sh

L’installateur effectue les étapes principales suivantes :

1. Vérifie Ubuntu et les prérequis.
2. Installe les paquets et Docker s’ils manquent.
3. Valide le code et exécute les contrôles préalables.
4. Génère .env avec l’URL publique et les secrets. Ce fichier ne doit pas être partagé ou commité.
5. Valide la configuration Compose.
6. Exécute les contrôles qualité backend/frontend par défaut.
7. Récupère les images et construit celles de l’application.
8. Démarre les services selon leurs dépendances.
9. Applique les migrations Alembic, initialise les paramètres et configure Keycloak.
10. Attend les contrôles de santé, puis lance les tests de fumée.
11. Enregistre les journaux horodatés dans logs/.

| Service Compose | Rôle |
| --- | --- |
| postgres | Bases relationnelles CRM et Keycloak |
| redis | Compteurs et file RQ |
| keycloak | Connexion, identité et rôles |
| keycloak-config | Configure realm, client, rôles et administrateur |
| migrate | Met à jour le schéma |
| seed | Initialise des paramètres/données |
| backend | API FastAPI et règles métier |
| worker | Exécute les recommandations en file |
| frontend | Sert React avec Nginx et relaie les requêtes |
| backend-test | Service de test activé pour QA |

Les volumes Docker conservent base, Redis et fichiers téléversés après le remplacement des conteneurs. Un volume n’est pas une sauvegarde : les copies doivent être stockées hors du serveur.

Commandes d’exploitation :
- make help : commandes disponibles.
- make status : état des services et endpoints.
- make logs : journaux.
- make test / make smoke : contrôles automatisés/parcours.
- make demo-data : données de démonstration.
- make backup : sauvegarde des bases et fichiers.
- make update : sauvegarde, mise à jour, migration et validation.
- make down : arrête les conteneurs en préservant les volumes.
- make clean : supprime les volumes et donc les données.
- make uninstall : supprime les ressources Docker Tawjeeh via script interactif.

Limites à connaître : scripts Ubuntu/Bash, TLS nécessaire pour Internet, endpoint et matériel nécessaires à l’IA, et architecture mono-serveur plutôt que haute disponibilité multi-nœuds.

# 6. Pourquoi ces outils plutôt que d’autres ?

| Besoin | Choix | Arbitrage |
| --- | --- | --- |
| Interface | React | Vue/Angular sont possibles ; React convient aux nombreux écrans |
| Build frontend | Vite | Webpack/Next.js ont d’autres fonctions ; pas besoin de rendu serveur ici |
| API | FastAPI | Django REST est plus complet ; Flask est plus minimal mais demande plus de structure |
| Base | PostgreSQL | SQLite est plus simple mais pas prévu pour la concurrence de production ; MySQL est également possible |
| Identité | Keycloak | Fournisseur externe = dépendance ; auth maison = responsabilité de sécurité accrue |
| Tâches de fond | Redis + RQ | Celery est plus riche mais complexe ; synchrone bloque les requêtes |
| Proxy | Nginx | Caddy/Traefik/passerelle cloud sont valables ; Nginx suffit à cette stack |
| Déploiement | Compose | Kubernetes est plus adapté au multi-nœuds, excessif pour un serveur unique |
| Recommandations | IA facultative + règles | IA cloud peut coûter et transférer des données ; règles seules moins flexibles |
| Supervision | Santé + journaux | Prometheus/Grafana ajoutent métriques, services et maintenance |

Réponse générale : **« Nous avons choisi les outils adaptés aux besoins actuels : un déploiement mono-serveur maintenable, des données relationnelles, une authentification standard, le traitement asynchrone des tâches lentes et une IA facultative. D’autres outils seraient justifiés si les exigences changeaient. »**

# 7. Sécurité et fiabilité

- **Authentification** : « Qui est l’utilisateur ? » Keycloak gère la connexion.
- **Autorisation** : « Que peut-il faire ? » FastAPI contrôle rôle et attribution.
- **OIDC** : protocole standard de connexion ; **JWT** : jeton signé contenant des déclarations d’identité/rôle.
- Le consentement est enregistré avec sa date et la version du texte.
- La limitation réduit les requêtes répétées. Si Redis échoue, le système laisse passer les requêtes : disponibilité préservée, protection anti-spam temporairement réduite.
- Les contrôles de santé déterminent si les services sont prêts.
- Les identifiants de requête et journaux aident au diagnostic ; les détails internes ne doivent pas être envoyés au navigateur.
- Les réseaux Docker gardent base et Redis en interne ; seul Nginx publie un port.

# 8. Questions possibles du jury

### Quel problème le projet résout-il ?
Il remplace le suivi dispersé des candidats par un parcours central et traçable, du formulaire à la vente.

### Qui utilise l’application ?
Les candidats utilisent les formulaires publics. Les conseillers traitent les prospects attribués. Les managers supervisent campagnes, prospects, produits et ventes. Les administrateurs gèrent les paramètres et utilisateurs.

### Explique l’architecture simplement.
React est l’interface, Nginx le point d’entrée, FastAPI les règles métier, PostgreSQL les données, Keycloak la connexion et les rôles. Redis et un worker RQ gèrent la limitation et les recommandations lentes. Compose lance l’ensemble.

### Pourquoi un backend si vous avez React ?
Le navigateur n’est pas fiable pour appliquer les permissions ou accéder à la base. Le backend valide, autorise, calcule et écrit les données.

### Que se passe-t-il lors d’une soumission ?
L’API valide le formulaire et la campagne, contrôle le débit, enregistre le consentement et les données, calcule le score, attribue le prospect et met la recommandation en file.

### Pourquoi PostgreSQL ?
Les données sont relationnelles et nécessitent cohérence, contraintes et transactions. PostgreSQL est une base relationnelle mature adaptée à ce besoin.

### Pourquoi Redis avec PostgreSQL ?
PostgreSQL conserve les données métier. Redis gère rapidement les compteurs temporaires et la file de tâches.

### Pourquoi un worker ?
Un appel au modèle peut être lent. Le worker maintient le formulaire réactif et sépare la recommandation du traitement immédiat.

### Le score est-il fait par IA ?
Non. Il s’agit d’une formule pondérée déterministe à six facteurs. L’IA est facultative pour les recommandations de produits.

### Le score est-il équitable ?
La transparence facilite l’audit, mais ne garantit pas l’équité. Il faut examiner les facteurs et poids pour détecter d’éventuels biais et utiliser le score comme aide, pas comme décision finale.

### Comment attribuez-vous les conseillers ?
Par tourniquet parmi les actifs, avec état mémorisé et verrou de base pour limiter les conflits. La charge de travail n’est pas prise en compte.

### Comment empêcher un conseiller de consulter les prospects d’un autre ?
Le backend vérifie les rôles du jeton et l’attribution pour chaque route protégée. Masquer un bouton ne sécurise pas l’API.

### Pourquoi Keycloak ?
Il fournit une identité standard sans développer toute la gestion de mots de passe en interne. Le backend vérifie quand même les jetons et applique les permissions.

### Pourquoi Nginx ?
Il sert les fichiers frontend et dirige API, authentification et médias depuis un seul point public.

### Pourquoi Compose plutôt que Kubernetes ?
Le projet vise un serveur et peu de conteneurs. Compose suffit avec moins de maintenance. Kubernetes devient intéressant pour un cluster multi-nœuds ou des exigences de disponibilité plus élevées.

### Comment le projet est-il déployé ?
Sur Ubuntu : préflight, génération des secrets/configuration, validation, QA, construction/récupération des images, démarrage des dépendances, migrations, configuration Keycloak, contrôles de santé puis tests de fumée.

### L’installateur installe-t-il le modèle IA ?
Non. Il configure l’endpoint ; l’installation locale LM Studio est séparée. Il faut vérifier le modèle avant de dire qu’il est déployé.

### Que se passe-t-il si l’IA ne répond pas ?
Le moteur peut revenir aux règles déterministes. Le CRM principal continue de fonctionner.

### Que se passe-t-il si Redis tombe ?
La file peut être perturbée. La limitation laisse passer les demandes en cas d’erreur Redis, donc la disponibilité reste meilleure mais la protection anti-spam diminue temporairement.

### Comment les changements de base sont-ils appliqués ?
Alembic versionne les migrations ; le service Compose les applique avant le backend.

### Comment sauvegarder ?
Le projet fournit des scripts de sauvegarde pour bases et fichiers. Les volumes ne sont pas des sauvegardes : il faut des copies hors serveur et tester la restauration.

### Quelles sont les limites ?
Mono-serveur, attribution simple, limitation IP basique, endpoint nécessaire à l’IA et absence volontaire d’intégrations de messagerie/supervision complète.

### Que pourrais-tu améliorer ?
À partir des besoins et mesures réels : supervision, automatisation TLS, attribution selon la charge, évaluation des recommandations et revue de confidentialité/équité.

# 9. Plan d’exposé de 7 à 10 minutes

1. **Problème et utilisateurs (1 min)** : dispersion et rôles.
2. **Parcours (1 min)** : campagne → prospect → score → conseiller → recommandation → vente.
3. **Architecture (2 min)** : navigateur, Nginx, React, API, identité, base, file/worker.
4. **Détail technique (2 min)** : score/attribution ou recommandations asynchrones.
5. **Déploiement et sécurité (1–2 min)** : Ubuntu, Compose, jetons, consentement, sauvegardes.
6. **Choix et limites (1 min)** : Compose, IA facultative, limites du score/attribution.
7. **Démonstration/conclusion** : montrer un formulaire allant au CRM seulement si l’environnement fonctionne.

### Explication à mémoriser

> « Le navigateur se connecte à Nginx sur le port public. Nginx sert React et dirige les requêtes API et de connexion. FastAPI vérifie les jetons Keycloak, les permissions et applique les règles. PostgreSQL conserve les données. Redis gère la limitation et la file. Un worker traite les recommandations. Docker Compose relie les services sur Ubuntu. »

# 10. Glossaire

- **API** : interface définie permettant à des programmes d’échanger données et actions.
- **Backend** : partie serveur qui valide et applique les règles.
- **Frontend** : partie visible dans le navigateur.
- **Conteneur** : processus isolé avec ses dépendances.
- **Image** : modèle de création d’un conteneur.
- **Volume** : stockage Docker persistant.
- **Proxy inverse** : serveur qui dirige les requêtes vers les services internes.
- **ORM** : associe objets du programme et tables de base.
- **Migration** : modification versionnée du schéma de données.
- **OIDC** : protocole standard de connexion.
- **JWT** : jeton signé contenant des données d’identité et d’autorisation.
- **Limitation de débit** : plafond de requêtes pendant une période.
- **File** : tâches en attente.
- **Worker** : processus qui exécute les tâches en arrière-plan.
- **Contrôle de disponibilité** : vérifie qu’un service est prêt.
- **Secours/fallback** : comportement alternatif si la méthode principale échoue.

## Note de précision

Ce guide s’appuie sur le README, Docker Compose, l’installateur et les réglages backend/frontend du dépôt. Les comparaisons sont des arbitrages raisonnés. Vérifie le déploiement réel, les tests, le modèle et les exigences de confidentialité de l’organisation avant la soutenance.
