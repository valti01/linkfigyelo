# Megfigyelhetőség, SLI és SLO

## Mit mérünk

| Forrás | Metrika | Mire jó |
|---|---|---|
| API | `linkfigyelo_http_requests_total{method,route,status}` | forgalom, hibaarány |
| API | `linkfigyelo_http_request_duration_seconds` (hisztogram) | késleltetés |
| Worker | `linkfigyelo_checks_total{result}` | ellenőrzések száma, sikeressége |
| Worker | `linkfigyelo_check_duration_seconds` | a figyelt célok válaszideje |
| Worker | `linkfigyelo_open_incidents`, `linkfigyelo_incidents_total{action}` | kiesések |
| Worker | `linkfigyelo_worker_last_cycle_timestamp_seconds` | a worker életjele |
| Worker | `linkfigyelo_worker_cycle_errors_total` | sikertelen ciklusok, például adatbázis-kiesés miatt |

A route címkén az útvonal sablonja szerepel (`/targets/{target_id}`), nem a konkrét URL, így a címkék száma nem nő a célok számával.

## Naplózás

Mindkét folyamat egysoros JSON-naplót ír a standard kimenetre. Az API minden kéréshez naplóz egy `request_id` mezőt, és ezt az `x-request-id` válaszfejlécben is visszaadja, így egy hibás kérés a naplóban visszakereshető. A worker külön naplósort ír az incidensek nyitásáról és zárásáról. A naplók `kubectl logs` paranccsal olvashatók. Központi naplógyűjtő (például Loki) egy helyi, egygépes klaszteren nem hozott volna arányos hasznot.

## SLI-k és SLO-k

| SLI | Definíció | SLO | Riasztás |
|---|---|---|---|
| Rendelkezésre állás | nem 5xx API-válaszok aránya | 99%, 30 napos ablak | gyors égés: 1 órás és 5 perces hibaarány > 14,4 × 1% (critical); lassú égés: 6 órás és 30 perces > 6 × 1% (warning) |
| Késleltetés | 250 ms alatt kiszolgált API-kérések aránya | 95% | 30 perces arány < 95%, 10 percen át |
| Frissesség | a worker utolsó befejezett ciklusa óta eltelt idő | < 60 s | 60 s felett 2 percen át, vagy ha a metrika hiányzik |

A hibakeret 1%, ami 30 nap alatt kb. 7,2 óra teljes kiesésnek felel meg. A kétablakos burn rate riasztás a Google SRE Workbook ajánlását követi: a hosszabb ablak szűri a rövid tüskéket, a rövidebb gondoskodik róla, hogy a riasztás a hiba megszűnése után gyorsan elhallgasson.

A szabályok a `deploy/chart/templates/monitoring.yaml` fájlban vannak, és környezetenként a saját namespace-re szűrnek. A dashboard a `deploy/chart/dashboards/linkfigyelo.json`, a Grafana sidecar tölti be.

A mért eredmények és a képernyőképek: [`evidence/observability.md`](../evidence/observability.md).
