# 0003: Titkok Giten kívül, a klaszterben generálva

**Állapot:** elfogadva

## Kontextus

A repó publikus. Az adatbázis-jelszó és a Grafana admin jelszava nem kerülhet bele, a GitOps viszont azt várja, hogy minden a repóból jöjjön.

## Döntés

- A chart csak egy Secret nevére hivatkozik (`dbSecretName`), jelszót nem tartalmaz.
- A `scripts/bootstrap.sh` környezetenként véletlen jelszót generál, és csak akkor hozza létre a Secretet, ha még nem létezik. Újrafuttatáskor nem írja felül.
- A CI csak a GitHub által adott, rövid életű `GITHUB_TOKEN`-t használja (GHCR push, deploy-commit). Más titok nincs a pipeline-ban.
- A `docker-compose.yml` és a `.env.example` értékei kizárólag helyi fejlesztésre szolgáló, nem valódi jelszavak.
- A CI minden futásnál gitleaks-szel átvizsgálja a teljes Git-történetet.

## Következmények

A Secret nem reprodukálható Gitből. Ha a klaszter elveszik, új jelszó keletkezik, ami helyi környezetben nem okoz gondot. Valódi üzemben ugyanerre a helyre External Secrets Operator vagy Sealed Secrets kerülne, a chartot ehhez nem kellene módosítani.
