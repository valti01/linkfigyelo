# Linkfigyelő

[![ci](https://github.com/valti01/linkfigyelo/actions/workflows/ci.yml/badge.svg)](https://github.com/valti01/linkfigyelo/actions/workflows/ci.yml)

Egyszerű uptime-monitor. Webes felületen vagy REST API-n lehet URL-eket regisztrálni, egy háttér-worker rendszeresen lekéri őket, Postgresben tárolja az eredményt, és tartós kiesésnél incidenst nyit, majd a helyreállás után lezárja.

Az alkalmazás szándékosan kicsi. A projekt súlypontja a köré épített fejlesztési és üzemeltetési folyamat: tesztek és CI, image-vizsgálat és SBOM, Helm és Argo CD alapú GitOps két környezettel, Prometheus-metrikák SLO-kkal, valamint egy kipróbált mentés-visszaállítás.

| Dokumentum | Tartalom |
|---|---|
| [docs/architecture.md](docs/architecture.md) | komponensek, adatmodell, a három felhasználói folyamat |
| [docs/adr/](docs/adr) | döntések és indoklásuk |
| [docs/slo.md](docs/slo.md) | metrikák, naplózás, SLI/SLO, riasztások |
| [docs/runbook.md](docs/runbook.md) | kiadás, visszaállítás, mentés és helyreállítás, hibaelhárítás |
| [docs/ai-usage.md](docs/ai-usage.md) | az AI-eszköz használata és ellenőrzése |
| [evidence/](evidence) | CI-futások, scan, SBOM, megfigyelhetőség, helyreállítási próba |

## Hol mit találni

| Értékelési terület | Hol |
|---|---|
| Rendszer és architektúra | [architecture.md](docs/architecture.md), [ADR-ek](docs/adr) |
| Reprodukálható helyi környezet | lent, illetve [reproducibility.md](evidence/reproducibility.md) |
| Tesztek és CI | [`tests/`](tests), [`ci.yml`](.github/workflows/ci.yml), [ci.md](evidence/ci.md) |
| Artifact, scan, SBOM, titkok | [ci.md](evidence/ci.md), [ADR 0003](docs/adr/0003-titkok-git-on-kivul.md), [ADR 0005](docs/adr/0005-ci-eszkozok-kontenerben.md) |
| Telepítés, környezetek, rollback | [`deploy/chart`](deploy/chart), [`deploy/envs`](deploy/envs), [rollback.md](evidence/rollback.md) |
| CD/GitOps | [`deploy/argocd`](deploy/argocd), [ADR 0002](docs/adr/0002-gitops-argo-cd-helm.md), [`promote.yml`](.github/workflows/promote.yml) |
| IaC és konfiguráció | [`scripts/bootstrap.sh`](scripts/bootstrap.sh), [`deploy/kind`](deploy/kind), [`deploy/platform`](deploy/platform) |
| Metrikák, naplók, dashboard, SLO | [slo.md](docs/slo.md), [observability.md](evidence/observability.md) |
| Megbízhatóság és helyreállítás | [restore.md](evidence/restore.md), [observability.md](evidence/observability.md) (hibakísérlet), [runbook.md](docs/runbook.md) |
| AI-használat | [ai-usage.md](docs/ai-usage.md) |

## Gyors indítás (Docker Compose)

Előfeltétel: Docker (Compose v2).

```bash
cp .env.example .env          # PowerShell: Copy-Item .env.example .env
docker compose up -d --build
```

| Cím | Mi |
|---|---|
| http://localhost:8000/ | webes felület |
| http://localhost:8000/docs | API (OpenAPI felület) |
| http://localhost:8000/metrics | API metrikák |
| http://localhost:9100/metrics | worker metrikák |

A webes felületen fel lehet venni és törölni címeket, és látszik az állapotuk, a válaszidejük és az incidenseik ([képernyőkép](evidence/screenshots/web-ui.jpg)). Ugyanez API-ból, az 1. és a 3. felhasználói folyamat kézzel kipróbálva (a compose egy `demo-target` nginx-et is indít):

```bash
curl -X POST localhost:8000/targets -H 'content-type: application/json' \
     -d '{"url": "http://demo-target/", "name": "demo", "interval_s": 10}'
curl localhost:8000/targets/1                 # néhány másodperc múlva: "status": "up"

docker compose stop demo-target               # kiesés
sleep 35; curl localhost:8000/targets/1       # "status": "down", open_incident_id kitöltve
docker compose start demo-target              # helyreállás
sleep 15; curl localhost:8000/targets/1/incidents   # closed_at kitöltve
```

## Tesztek

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
docker run -d --name lf-testdb -p 55432:5432 -e POSTGRES_USER=linkfigyelo \
  -e POSTGRES_PASSWORD=linkfigyelo -e POSTGRES_DB=linkfigyelo_test postgres:17-alpine
ruff check . && pytest --cov=app
```

A tesztek valódi Postgreshez kapcsolódnak (`TEST_DATABASE_URL`). Ha nincs adatbázis, helyben kimaradnak, a CI-ban viszont hibát adnak. A `tests/test_flows.py` a három felhasználói folyamatot futtatja végig egy helyi HTTP-céllal, amelyet a teszt ki-be kapcsol.

## CI/CD

A [`ci.yml`](.github/workflows/ci.yml) minden PR-on és a `main` ágon fut:

1. **test**: ruff, pytest Postgres service-szel, JUnit és coverage riport artifactként.
2. **secret-scan**: gitleaks a teljes Git-történeten.
3. **manifests**: `helm lint` és kubeconform mindkét környezet renderelt manifestjeire.
4. **image**: build, Trivy-vizsgálat (javítható HIGH/CRITICAL esetén a build elbukik), SPDX SBOM Syfttel, kind-os füstteszt a kész image-dzsel, majd push a GHCR-be `sha-<commit>` taggel.
5. **deploy-dev** (csak `main`): beírja az új taget a `deploy/envs/dev/values.yaml` fájlba, és commitolja. A klaszterbe az Argo CD húzza be.

A prodba a [`promote`](.github/workflows/promote.yml) workflow emel (Actions fül, „Run workflow”). Ez a dev-ben futó taget írja be a prod values fájlba.

## Kubernetes és GitOps (helyi kind-klaszter)

Előfeltétel: Docker, `kind` (v0.33), `kubectl`, `helm` (v4), Bash (Windowson Git Bash).

```bash
./scripts/bootstrap.sh
```

A szkript létrehozza a kind-klasztert, telepíti az Argo CD-t, legenerálja a titkokat (ezek nincsenek a repóban), és felrakja a gyökér Argo CD alkalmazást. Ettől kezdve minden más a Gitből jön:

| Argo CD alkalmazás | Namespace | Forrás |
|---|---|---|
| `linkfigyelo-dev` | `linkfigyelo-dev` | `deploy/chart` + `deploy/envs/dev/values.yaml` |
| `linkfigyelo-prod` | `linkfigyelo-prod` | `deploy/chart` + `deploy/envs/prod/values.yaml` |
| `monitoring` | `monitoring` | kube-prometheus-stack + `deploy/platform/monitoring-values.yaml` |

Elérés port-forwarddal: a szkript a végén kiírja a parancsokat (Argo CD a 8080-as, Grafana a 3000-es, API a 8000-es porton).

Verzióváltás, visszaállítás és adatbázis-helyreállítás: [docs/runbook.md](docs/runbook.md).

## Repó szerkezete

```
app/            API, webes felület, worker, incidens-állapotgép
migrations/     SQL-migrációk (induláskor futnak)
tests/          unit, API és folyamattesztek
deploy/chart    Helm chart (API, worker, Postgres, mentés, SLO-szabályok, dashboard)
deploy/envs     környezetenkénti értékek, ez a GitOps kívánt állapota
deploy/argocd   Argo CD alkalmazások (app of apps)
deploy/platform Argo CD és monitoring beállításai
scripts/        bootstrap, kind füstteszt, adatbázis-visszaállítás
docs/           architektúra, ADR-ek, SLO, runbook, AI-használat
evidence/       ellenőrizhető eredmények
```
