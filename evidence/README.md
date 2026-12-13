# Bizonyítékok

Minden állítás mellett ott van, hol lehet ellenőrizni.

| Terület | Bizonyíték |
|---|---|
| Reprodukálhatóság | [reproducibility.md](reproducibility.md): friss klón, compose, 1. és 3. folyamat |
| CI | [ci.md](ci.md): futások linkjei, a tesztek és a scan eredménye, a CI által talált hiba |
| Biztonsági vizsgálat | [trivy-before-fix.txt](trivy-before-fix.txt) (a javítás előtt), [ci/trivy.txt](ci/trivy.txt) (a CI-ban, javítás után), [ci/sbom.spdx.json](ci/sbom.spdx.json) |
| GitOps, verzióváltás, rollback | [rollback.md](rollback.md) |
| Megfigyelhetőség, hibakísérlet | [observability.md](observability.md), képernyőképek a `screenshots/` mappában |
| Helyreállítás | [restore.md](restore.md): mentés, adatvesztés, visszaállítás, mért idővel |
| Webes felület | [screenshots/web-ui.jpg](screenshots/web-ui.jpg): egy lezárt incidens és egy duplikált cím hibaüzenete |
