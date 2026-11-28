# Go Pay

API de démonstration pour la gestion de wallets et les transferts d'argent. Le projet utilise FastAPI, un dépôt en mémoire, un service de change HTTP simulé et un service anti-fraude gRPC.

> **Données de démonstration uniquement.** Le stockage est en mémoire et disparaît au redémarrage. N'utilisez pas ce projet pour traiter de vrais paiements ou des données personnelles réelles.

## Prérequis

- Python 3.12 ou plus récent
- [uv](https://docs.astral.sh/uv/)

## Installation et configuration

Depuis la racine du dépôt, sous PowerShell :

```powershell
uv sync
Copy-Item .env.example .env
```

Remplacez les valeurs d'exemple dans `.env` avant de lancer l'application :

- `GOPAY_JWT_SECRET` : clé aléatoire longue utilisée pour signer les jetons. Vous pouvez en générer une avec :

  ```powershell
  uv run python -c "import secrets; print(secrets.token_urlsafe(48))"
  ```

- `GOPAY_MDP_DEMO` : mot de passe commun aux comptes de démonstration. Choisissez une valeur forte et ne la commitez pas.

Le fichier `.env` est ignoré par Git. Ne publiez pas son contenu. Les comptes de démonstration ne sont créés au démarrage que si `GOPAY_MDP_DEMO` est défini.

## Démarrer les services

Ouvrez quatre terminaux dans la racine du dépôt. Gardez-les ouverts pendant l'utilisation.

**Terminal 1 — API Go Pay (port 8000)**

```powershell
uv run --env-file .env fastapi dev src/gopay/main.py --port 8000
```

**Terminal 2 — service de change simulé (port 8001)**

```powershell
uv run --env-file .env fastapi dev mock_change.py --port 8001
```

Ce service peut volontairement répondre avec une erreur ou être lent pour permettre de tester la résilience.

**Terminal 3 — FraudCheck gRPC (port 50051)**

```powershell
uv run --env-file .env python -m gopay.fraude.serveur
```

**Terminal 4 — facultatif : marchand de démonstration (port 8002)**

Configurez `MARCHAND_SECRET` avec le secret renvoyé lors de la configuration du webhook, puis lancez :

```powershell
$env:MARCHAND_SECRET = "<secret-du-webhook>"
uv run --env-file .env fastapi dev marchand_demo.py --port 8002
```

L'API est disponible à <http://127.0.0.1:8000>. La documentation interactive Swagger se trouve à <http://127.0.0.1:8000/docs>, et l'interface GraphQL à <http://127.0.0.1:8000/graphql>.

## Comptes de démonstration

Tous les comptes utilisent la valeur de `GOPAY_MDP_DEMO` :

| Login | Rôle |
| --- | --- |
| `awa` | Agent |
| `moussa` | Agent |
| `ibrahima` | Analyste |
| `fatou` | Administrateur |

Les agents ne peuvent accéder qu'aux wallets qui leur sont attribués. L'administrateur peut accéder à tous les wallets. Les opérations protégées demandent un jeton Bearer.

Pour se connecter depuis PowerShell, remplacez le mot de passe d'exemple par la valeur configurée dans `.env` :

```powershell
$jetons = Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/auth/token" `
  -Method Post `
  -ContentType "application/x-www-form-urlencoded" `
  -Body @{ username = "awa"; password = "<mot-de-passe-demo>" }

$entetes = @{ Authorization = "Bearer $($jetons.access_token)" }
Invoke-RestMethod -Uri "http://127.0.0.1:8000/v1/moi" -Headers $entetes
```

Dans PowerShell, utilisez `curl.exe` si vous préférez curl : `curl` seul est généralement un alias de `Invoke-WebRequest`.

## Principales routes

| Méthode | Route | Accès |
| --- | --- | --- |
| `POST` | `/auth/token` | Connexion avec un formulaire `username` / `password` |
| `POST` | `/auth/refresh` | Renouvellement avec un `refresh_token` |
| `POST` | `/auth/logout` | Déconnexion, jeton Bearer requis |
| `GET` | `/v1/moi` | Profil du compte connecté |
| `POST` | `/v1/admin/utilisateurs` | Création de compte, administrateur |
| `POST` | `/v1/admin/utilisateurs/{login}/desactiver` | Désactivation de compte, administrateur |
| `POST` | `/v1/wallets` | Création de wallet, agent ou administrateur |
| `GET` | `/v1/wallets/{wallet_id}` | Consultation selon les droits d'accès |
| `POST` | `/v1/wallets/{wallet_id}/depots` | Dépôt, agent ou administrateur |
| `GET` | `/v1/wallets/{wallet_id}/transactions` | Historique paginé et filtrable |
| `POST` | `/v1/transferts` | Transfert, agent ou administrateur |
| `POST` | `/v1/retraits` | Retrait, agent ou administrateur |
| `POST` | `/v1/transferts-diaspora` | Transfert en EUR ou USD, agent ou administrateur |
| `POST` | `/v1/paiements` | Paiement marchand, agent ou administrateur |
| `GET` | `/v1/transferts/{transfert_id}/suivi` | Suivi SSE, limité aux transferts autorisés |
| `PUT` | `/v1/marchands/{marchand_id}/webhook` | Configuration de webhook, administrateur |
| `POST` | `/graphql` | Lecture GraphQL, analyste ou administrateur |

Les transferts et paiements exigent l'en-tête `Idempotency-Key` (8 à 100 caractères) afin d'éviter de traiter plusieurs fois une même requête. Les erreurs de l'API utilisent le format Problem Details.

### Exemple : créer un wallet

Ajoutez un en-tête `Authorization` comme dans l'exemple de connexion :

```powershell
$wallet = Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/v1/wallets" `
  -Method Post `
  -Headers $entetes `
  -ContentType "application/json" `
  -Body '{"nom":"Client Démo","telephone":"+221770000001","type":"client"}'

$wallet
```

Un wallet créé par un agent lui est attribué. Un administrateur peut gérer les wallets de tous les agents.

## Fonctionnalités

- Authentification par mot de passe avec empreintes Argon2 et jetons JWT d'accès et de renouvellement.
- Rotation des jetons de renouvellement, révocation à la déconnexion et limitation des tentatives de connexion.
- Autorisations par rôle et contrôle de propriété des wallets pour limiter les accès BOLA.
- Transferts avec frais, retraits à code unique, paiements marchands et opérations diaspora.
- Idempotence des transferts et paiements, verrous par wallet et historique paginé.
- Contrôle anti-fraude gRPC avec refus des opérations risquées en cas d'indisponibilité du service.
- Suivi de transfert en Server-Sent Events, notifications WebSocket destinées aux agents et webhooks marchands signés en HMAC-SHA256.
- API GraphQL en lecture seule pour les analystes et administrateurs.

## Tests et qualité

```powershell
uv run pytest -q
uv run ruff check .
uv run mypy src/gopay
```

## Scripts de démonstration

- `essai_concurrence.py` : démontre la protection contre les transferts concurrents.
- `essai_flux.py` : exemple de flux temps réel.
- `essai_graphql.py` : exemple d'utilisation de GraphQL.
- `charge.py` : essais de charge ; les services API et change doivent tourner.
- `agent_demo.py` : écoute les alertes WebSocket avec un compte agent.
- `marchand_demo.py` : reçoit les webhooks du marchand de démonstration.
- `attaque_bola.py` : démonstration de tentatives d'accès à des ressources d'un autre agent ; à exécuter uniquement contre l'instance locale de démonstration.

## Configuration facultative

- `GOPAY_FRAUDE_ADRESSE` : adresse du serveur FraudCheck, par défaut `localhost:50051`.
- `CHANGE_PANNE` et `CHANGE_LENTEUR` : probabilités de panne et de réponse lente du service de change simulé.
- `MARCHAND_SECRET` : secret utilisé par le marchand de démonstration pour vérifier les webhooks.

Les services et le dépôt sont en mémoire : les wallets, comptes créés en cours d'exécution, transferts, webhooks et jetons sont perdus au redémarrage.
