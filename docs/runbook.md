# Üzemeltetési kézikönyv

A parancsok a kind-klaszterre vonatkoznak (`kubectl config use-context kind-linkfigyelo`). A `$NS` értéke `linkfigyelo-dev` vagy `linkfigyelo-prod`.

## Kiadás

1. A PR átmegy a CI-n, majd a merge után a CI új image-et épít, és a taget commitolja a `deploy/envs/dev/values.yaml` fájlba.
2. Az Argo CD egy percen belül szinkronizál, és a dev gördülő frissítéssel átáll. Az API `maxUnavailable: 0` beállítással frissül, és az új pod csak a `/readyz` sikere után kap forgalmat.
3. Ha a dev rendben van: Actions, `promote`, „Run workflow”. Ez a dev tagjét beírja a prod values fájlba.

Ellenőrzés:

```bash
kubectl -n argocd get applications
kubectl -n $NS get deploy -o custom-columns=NAME:.metadata.name,IMAGE:.spec.template.spec.containers[0].image
```

## Visszaállítás előző verzióra

Elsődleges mód a Git:

```bash
git log --oneline -- deploy/envs/prod/values.yaml     # a hibás deploy-commit
git revert <commit> && git push
```

Az Argo CD szinkronizál, és visszaáll az előző tag. A séma visszafelé kompatibilis (ADR 0004), ezért adatbázis-műveletre nincs szükség.

Ha a Git nem érhető el, sürgős esetben:

```bash
kubectl -n argocd patch application linkfigyelo-prod --type merge -p '{"spec":{"syncPolicy":{"automated":null}}}'
argocd app rollback linkfigyelo-prod <history-id>     # vagy: kubectl -n $NS rollout undo deploy/lf-api
```

Ezután a Gitet is a futó állapothoz kell igazítani, és az automatikus szinkront vissza kell kapcsolni.

A kipróbált menet: [evidence/rollback.md](../evidence/rollback.md).

## Mentés és visszaállítás

A prodban a `lf-backup` CronJob 6 óránként `pg_dump`-ot készít a `lf-backups` kötetre, és az utolsó 8 mentést tartja meg.

Azonnali mentés:

```bash
kubectl -n $NS create job --from=cronjob/lf-backup backup-manual-$(date +%s)
```

Visszaállítás (alapból a legfrissebb mentésből):

```bash
./scripts/restore.sh linkfigyelo-prod [linkfigyelo-YYYYMMDDTHHMMSSZ.dump]
```

Ha a hiba után már lefutott egy ütemezett mentés, a legfrissebb mentés is hibás adatot tartalmaz. Ilyenkor meg kell adni a fájlnevet (a CronJob logja és a `ls /backups` listázza őket).

A szkript a visszaállítás idejére kikapcsolja az Argo CD automatikus szinkronját (a gyökéralkalmazásét is, különben az visszaírná a beállítást), leskálázza az API-t és a workert, futtatja a `pg_restore --clean` parancsot, majd mindent visszaállít.

A kipróbált menet: [evidence/restore.md](../evidence/restore.md).

## Riasztások

### API hibák

`LinkfigyeloErrorBudgetFastBurn` / `SlowBurn`: az API-válaszok túl nagy része 5xx.

1. `kubectl -n $NS logs deploy/lf-api | grep '"status": 5'`: a `request_id` és az útvonal megmutatja, mi hibázik.
2. `curl .../readyz`: ha 503, az adatbázis nem érhető el. Lásd lent.
3. Ha a hiba egy friss kiadással kezdődött, vissza kell állni az előző verzióra (lásd fent).

### Worker leállt

`LinkfigyeloWorkerStalled`: 60 másodpercnél régebben volt sikeres ciklus.

1. `kubectl -n $NS get pods -l app.kubernetes.io/component=worker`
2. `kubectl -n $NS logs deploy/lf-worker --tail 50`: a `worker cycle failed` sorok mutatják az okot, ez jellemzően adatbázis-kiesés.
3. A worker magától újrapróbálkozik, és a kapcsolatkészlet újrakapcsolódik, amint a Postgres visszajön. Beavatkozás csak akkor kell, ha a Postgres maga nem indul.

### Adatbázis nem érhető el

```bash
kubectl -n $NS get pod lf-postgres-0
kubectl -n $NS describe pod lf-postgres-0 | tail -20
kubectl -n $NS logs lf-postgres-0 --tail 50
```

Ha az adat sérült, a mentésből kell visszaállítani (lásd fent).
