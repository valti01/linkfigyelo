# CI-bizonyítékok

Minden futás nyilvános: https://github.com/valti01/linkfigyelo/actions

## Egy teljes, sikeres futás

[ci #49131256778](https://github.com/valti01/linkfigyelo/actions/runs/49131256778) a `a88aa00` commitra:

| Job | Eredmény |
|---|---|
| test | ruff és formázás rendben, 23 teszt, 0 hiba ([junit.xml](ci/junit.xml)), 81% sorlefedettség |
| secret-scan | gitleaks a teljes Git-történeten: nincs találat |
| manifests | `helm lint` és kubeconform a dev és a prod renderelt manifestjeire |
| image | build, Trivy: 0 javítható HIGH/CRITICAL ([trivy.txt](ci/trivy.txt)), SPDX SBOM 110 csomaggal ([sbom.spdx.json](ci/sbom.spdx.json)), kind-os füstteszt, push `ghcr.io/valti01/linkfigyelo:sha-a88aa00` |
| deploy-dev | commit: `deploy(dev): sha-a88aa00` |

Az image első push-a „unknown blob” hibával elbukott a GHCR oldalán. Az újrafuttatott job sikeres volt. Ezt átmeneti registry-hibának tartom, mert a kód nem változott.

Az SBOM-ból néhány tétel: `fastapi 0.168.0`, `psycopg 3.3.10`, `httpx 0.29.0`, `uvicorn 0.56.0`, `prometheus-client 0.26.0`, `python 3.13.18`, `openssl 3.5.10-1~deb13u1`.

## Hibák, amelyeket a CI fogott meg

| Futás | Mi történt | Javítás |
|---|---|---|
| [49126855629](https://github.com/valti01/linkfigyelo/actions/runs/49126855629) | `ModuleNotFoundError: No module named 'app'`: a sima `pytest` nem találta a csomagot | `pythonpath = ["."]` (`9235492`) |
| [49127931673](https://github.com/valti01/linkfigyelo/actions/runs/49127931673) | deploy-dev: két futás egyszerre írta a dev tagjét, és rebase-ütközés lett | sorba állított deploy-lépés, mindig a friss `main`-re ír (`a88aa00`) |
| Dependabot PR-ok #1–#5 | az Actionök új főverzióit a CI ellenőrizte. Elbuktak, mert a pytest-hiba javítása előtti `main`-re épültek | a frissítéseket a `a88aa00` commitban vettem át, ezután a CI zöld |

## A felhasználói folyamatok automatikus ellenőrzése

- `tests/test_flows.py`: mindhárom folyamat valódi Postgresszel, egy ki-be kapcsolható HTTP-céllal. A 3. folyamat a hibaútvonal: kiesés, incidensnyitás, helyreállás, zárás.
- `scripts/ci-kind-smoke.sh`: minden image-buildnél egy friss kind-klaszterre telepíti a chartot a kész image-dzsel, és a valódi API-n végigviszi az 1. folyamatot (regisztráció, majd `up` állapot).

## Kiadások és visszaállítás

A `promote` workflow futásai és a Git-revertes visszaállítás: [rollback.md](rollback.md).
