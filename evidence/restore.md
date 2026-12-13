# Helyreállítási próba: adatbázis visszaállítása mentésből

**Időpont:** 2026-12-13, 15:27–15:28 UTC
**Környezet:** `linkfigyelo-prod` (kind-klaszter, Argo CD által kezelve, közben folyamatos API-forgalommal)
**Nyers kimenet:** [restore-run.log](restore-run.log)

## Forgatókönyv

Kezelői hiba: valaki `TRUNCATE targets CASCADE` parancsot futtat a prod adatbázisán. Minden cél, ellenőrzés és incidens elveszik.

## Lépések és eredmények

| Lépés | Eredmény |
|---|---|
| 1. Kiinduló állapot | 5 cél, 25 ellenőrzés, 1 nyitott incidens (a szándékosan hibás `/missing-page` cél) |
| 2. Mentés: `kubectl create job --from=cronjob/lf-backup` | `linkfigyelo-20261213T152710Z.dump`, 21 KB |
| 3. Adatvesztés | 0 cél, 0 ellenőrzés, az API `[]`-t ad vissza |
| 4. Első visszaállítási próba | **sikertelen**, lásd lent |
| 5. Második próba: `scripts/restore.sh linkfigyelo-prod <dump>` | sikeres, **10 s** |
| 6. Ellenőrzés | 5 cél és az incidens visszaállt, a worker 20 s alatt 5 új ellenőrzést végzett, az API helyes választ ad, minden Argo CD alkalmazás `Synced` és `Healthy` |

**Mért értékek ebben a próbában:**
- A helyreállítás ideje (RTO) a szkript indításától a működő API-ig 10 s. Ebben nincs benne a hiba észlelése.
- Adatvesztés (RPO): a mentés és a hiba közötti 11 s ellenőrzései, itt 2 sor. Az ütemezett mentés 6 óránként fut, így a legrosszabb esetben 6 órányi ellenőrzési előzmény veszhet el. A célok listája ritkán változik, ezt a gyakoriságot ehhez a rendszerhez elfogadhatónak tartom.

## Mit tanultam az első, sikertelen próbából

Az első futás két hibát hozott elő a szkriptben. Mindkettő csak valódi futtatáskor derült ki.

1. **Útvonal-átírás Windowson.** A Git Bash a `kubectl exec ... cat /backups/<fájl>` argumentumát Windows-útvonallá alakította (`C:/Program Files/Git/backups/...`), ezért a `pg_restore` üres bemenetet kapott. Javítás: `export MSYS_NO_PATHCONV=1` a szkript elején.
2. **A GitOps visszacsinálta a karbantartási lépést.** A szkript kikapcsolta a `linkfigyelo-prod` alkalmazás automatikus szinkronját, hogy leskálázhassa az API-t és a workert. A gyökér „app of apps” alkalmazás azonban a Gitből azonnal visszaírta a szinkronbeállítást, és az Argo CD visszaskálázta a podokat. Javítás: a szkript a visszaállítás idejére a gyökéralkalmazás szinkronját is szünetelteti, és egy `trap` gondoskodik róla, hogy hiba esetén is visszakapcsolja.

A sikertelen próba nem rontott a helyzeten: a mentés érintetlen maradt, a második futás abból állította vissza az adatot.
