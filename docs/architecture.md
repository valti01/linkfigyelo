# Architektúra

## Mit csinál a rendszer

A Linkfigyelő HTTP-végpontok elérhetőségét figyeli. A felhasználó a webes felületen vagy REST API-n regisztrál egy URL-t. Egy háttérfolyamat a megadott időközönként lekéri, és tárolja az eredményt. Ha egy cél egymás után többször hibát ad, a rendszer incidenst nyit, a helyreállás után pedig lezárja.

## Komponensek

```mermaid
flowchart LR
  user([Böngésző / kliens]) -->|HTTP, REST| api[API és webes felület<br/>FastAPI]
  api --> db[(Postgres)]
  worker[Worker] --> db
  worker -->|HTTP GET| targets([Figyelt célok])
  prom[Prometheus] -->|/metrics| api
  prom -->|/metrics| worker
  graf[Grafana] --> prom
```

| Komponens | Feladat |
|---|---|
| API (`app/api.py`) | Célok kezelése, állapot, előzmények és incidensek lekérdezése. `/healthz`, `/readyz`, `/metrics`. |
| Webes felület (`app/static/index.html`) | Egyetlen statikus oldal, amelyet az API szolgál ki a `/` címen. Csak a nyilvános REST végpontokat hívja, ezért nem kell hozzá külön szolgáltatás, build-lépés vagy telepítési változtatás. |
| Worker (`app/worker.py`) | Kiveszi az esedékes célokat, lekéri őket, menti az eredményt, kezeli az incidensek állapotát. |
| Postgres | Egyetlen tartós tároló. A célok táblája egyben a feladatsor is (ADR 0001). |
| Prometheus, Grafana | Metrikák, SLO-szabályok, dashboard. |

Az API és a worker ugyanabból az image-ből indul, csak a parancs különbözik. Mindkettő állapotmentes, ezért tetszőleges számú példányban futhat.

## Adatmodell

- `targets`: URL, ellenőrzési időköz, aktuális állapot (`unknown`, `up`, `down`), egymást követő hibák száma, következő esedékesség.
- `checks`: minden ellenőrzés eredménye (siker, HTTP-kód, válaszidő, hiba). 14 nap után törlődik.
- `incidents`: kiesések nyitási és zárási ideje. Célonként legfeljebb egy nyitott incidens lehet, ezt egy részleges egyedi index biztosítja.

## Az incidenslogika

Az állapotgép a `app/checker.py` `evaluate` függvényében van, adatbázis nélkül tesztelhető.

- Sikeres ellenőrzés: az állapot `up`, a hibaszámláló nullázódik. Ha addig `down` volt, az incidens lezárul.
- Sikertelen ellenőrzés: a számláló nő. Ha eléri a küszöböt (`FAIL_THRESHOLD`, alapból 3), az állapot `down` lesz, és új incidens nyílik.

A küszöb miatt egyetlen időtúllépés még nem okoz riasztást.

## Felhasználói folyamatok

| # | Folyamat | Lépések | Automatikus teszt |
|---|---|---|---|
| 1 | Cél regisztrálása és állapota | `POST /targets`, majd `GET /targets/{id}` | `test_flow1_register_and_see_status`, és a kind-os füstteszt a CI-ban |
| 2 | Előzmények | `GET /targets/{id}/checks`, `GET /targets/{id}` (24 órás rendelkezésre állás) | `test_flow2_history` |
| 3 | Kiesés és helyreállás (hibaútvonal) | A cél 503-at ad, és a küszöb elérésekor incidens nyílik. A `GET /targets?status=down` listázza. A cél helyreállása után az incidens lezárul. | `test_flow3_outage_opens_and_recovery_closes_incident` |

A hibás bemenetet (rossz séma, túl rövid időköz, ismételt regisztráció, nem létező cél) a `tests/test_api.py` ellenőrzi.

## Telepítési nézet

```mermaid
flowchart TB
  dev[Fejlesztő] -->|push / PR| gh[GitHub]
  gh --> ci[GitHub Actions<br/>teszt, scan, SBOM, image]
  ci -->|image| ghcr[(GHCR)]
  ci -->|dev image-tag commit| gh
  subgraph kind[kind klaszter]
    argo[Argo CD] --> devns[linkfigyelo-dev]
    argo --> prodns[linkfigyelo-prod]
    argo --> mon[monitoring]
  end
  argo -->|figyeli| gh
  devns -.->|húzza| ghcr
  prodns -.->|húzza| ghcr
```

A CI soha nem nyúl a klaszterhez. A kívánt állapot (melyik image-verzió fut melyik környezetben) a `deploy/envs/*/values.yaml` fájlokban van, és az Argo CD húzza be a klaszterbe.

A döntések indoklása a [`docs/adr`](adr) mappában van.
