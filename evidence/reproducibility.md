# Reprodukálhatóság tiszta klónból

**Időpont:** 2026-12-13 16:07 UTC, commit `b337314`
**Nyers kimenet:** [reproducibility-run.log](reproducibility-run.log)

A README „Gyors indítás” lépései egy friss `git clone`-on, egy üres mappában:

```bash
git clone https://github.com/valti01/linkfigyelo.git && cd linkfigyelo
cp .env.example .env
docker compose up -d --build
```

| Lépés | Eredmény |
|---|---|
| A stack indítása | az API `healthy`, a worker elindult |
| 1. folyamat | `POST /targets`, 8 s múlva `"status": "up"`, `uptime_24h: 1.0` |
| 3. folyamat, kiesés | `demo-target` leállítva 16:08:05-kor, a 3. sikertelen ellenőrzés után (16:08:31) `"status": "down"`, incidens nyitva, ok: `ConnectError` |
| 3. folyamat, helyreállás | `demo-target` újraindítva, 16:08:37-kor `"status": "up"`, az incidens `closed_at` mezője kitöltve |
| Napló | a worker JSON-sorokban naplózta az incidens nyitását és zárását |

A gépen lévő Docker-cache miatt a build itt gyors volt. A cache nélküli, nulláról induló buildet minden CI-futás igazolja: a GitHub runner üres gépen építi az image-et, és egy friss kind-klaszterre telepíti ([ci.md](ci.md)).

A Kubernetes-környezet egy paranccsal (`./scripts/bootstrap.sh`) épül fel a kind-klasztertől a monitoringig. A titkokat a szkript generálja, minden más a Gitből jön (ADR 0002, ADR 0003).
