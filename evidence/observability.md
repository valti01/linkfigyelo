# Megfigyelhetőség: eredmények és hibakísérlet

**Környezet:** kind-klaszter, kube-prometheus-stack (Argo CD telepíti), a két környezetben folyamatos demóforgalommal (`scripts/demo-traffic.sh`).
**Nyers kimenet:** [chaos-run.log](chaos-run.log)

## A rendszer normál működés közben (prod)

![Grafana, prod](screenshots/grafana-prod.jpg)

- Rendelkezésre állás 100%, minden kérés 250 ms alatt teljesült.
- A „Nyitott incidensek” panel 1-et mutat. Ez szándékos: a demóforgalom egy nem létező oldalt (`/missing-page`) is figyel, amely 404-et ad. A rendszer ezt helyesen kiesésként kezeli.
- A Prometheus mind a hat app-podot (2 API és 2 worker a prodban, 1-1 a devben) gyűjti, és mindkét környezet SLO-szabálycsoportja betöltődött.

## Hibakísérlet: a dev adatbázisa leáll

A cél annak ellenőrzése volt, hogy egy adatbázis-kiesés látszik-e a metrikákban, beélesednek-e a megfelelő riasztások, és a rendszer beavatkozás nélkül helyreáll-e. A kísérlet idejére az Argo CD automatikus szinkronja szünetelt, különben azonnal visszaindította volna a Postgrest.

### 1. kísérlet (15:39–15:47 UTC)

| Megfigyelés | Eredmény |
|---|---|
| API-válasz | 500, de **30 s** várakozás után |
| `LinkfigyeloWorkerStalled` (critical) | beélesedett (aktív 15:40:24-től) |
| `LinkfigyeloTargetDown` | beélesedett |
| Hibaarány-riasztás | nem élesedett be, mert a 30 s-os várakozás miatt alig jutott át kérés, így a mért hibaarány is alacsony maradt |
| Helyreállás az adatbázis visszatérése után | **104 s**, 0 pod-újraindulás |

A kísérlet két valódi gyengeséget mutatott meg: a kérés 30 s-ig lógott (a psycopg-pool alapértelmezett várakozási ideje), és ez az SLI-t is torzította. A javítás (`319b1cf`): 5 s-os pool timeout, 3 s-os kapcsolódási timeout, és a kapcsolat ellenőrzése kiadás előtt.

### 2. kísérlet a javítás után (15:55–15:59 UTC)

![Grafana, dev, adatbázis-kiesés](screenshots/grafana-dev-db-outage.jpg)

| Megfigyelés | Eredmény |
|---|---|
| API-válasz | 500 **5 s** után, a `/readyz` 503-at ad, és a Kubernetes kiveszi az API podot a Service mögül (`0/1 Running`) |
| `LinkfigyeloWorkerStalled` | beélesedett (aktív 15:56:24-től, a 2 perces `for` után firing) |
| Helyreállás | **34 s** alatt az API ismét ready, és a worker újra dolgozik, 0 pod-újraindulással |

![Prometheus riasztások](screenshots/prometheus-alerts-dev-outage.jpg)

A két kísérlet nem teljesen azonos (az első kiesés 8 perces, a második 4 perces volt), ezért a 104 s és a 34 s nem pontos összehasonlítás. A 30 s-ról 5 s-ra csökkent hibaválaszidő viszont közvetlenül a javításból következik.

## Miért nem élesedett be a hibakeret-riasztás?

Szándékosan nem. A 99%-os, 30 napos SLO hibakerete kb. 7,2 óra. Egy 4 perces teljes dev-kiesés ennek kb. 1%-át használja el. A gyors égésű riasztás akkor szól, ha az 1 órás hibaarány meghaladja a 14,4%-ot, vagyis ha egy óra alatt a havi keret 2%-a elfogy. Egy rövid, egyszeri kiesésre ezért a `WorkerStalled` szól (ez közvetlen tünet), a hibakeret-riasztás pedig a tartós, felhasználót érintő hibákra van hangolva. A dashboard „Hibaarány” paneljén látszik, hogy az 5 perces hibaarány a kiesés alatt 100%-ra ugrott.
