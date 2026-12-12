# 0002: Helm chart és Argo CD (GitOps), egy chart két környezetre

**Állapot:** elfogadva

## Kontextus

Kell legalább két elkülönített környezet, ellenőrizhető verzióváltás és visszaállítás. A CI nem érheti el közvetlenül a helyi klasztert, és nem is kell ismernie a hozzáférését.

## Döntés

- Egy Helm chart (`deploy/chart`), környezetenként egy rövid values fájl (`deploy/envs/dev`, `deploy/envs/prod`). A különbségek: replikaszám, hibaküszöb, naplózási szint, mentés, PodDisruptionBudget, dashboard.
- A környezetek külön namespace-ben futnak, saját adatbázissal és saját titokkal.
- Az Argo CD „app of apps” mintával kezeli az alkalmazás két példányát és a monitoring-stacket is. Kézzel csak a `deploy/argocd/root.yaml` kerül fel.
- A dev automatikusan követi a `main` ágat: a CI a sikeres build után commitolja az új image-taget a dev values fájlba.
- A prodba a `promote` workflow emel. Ez a dev-ben futó taget írja be a prod values fájlba, és a GitHub `production` environmentjén keresztül jóváhagyáshoz köthető.

## Visszaállítás

A visszaállítás a kívánt állapot visszaállítása Gitben: `git revert` a deploy-commitra, és az Argo CD egy percen belül szinkronizál. Ennek megvan a nyoma a Git-történetben, és nem tér el a klaszter a repótól. A sürgős esetre az `argocd app rollback` is működik, de ekkor az automatikus szinkront ki kell kapcsolni, különben az Argo CD visszaírja a Gitben lévő állapotot.

## Alternatívák

- Kustomize overlay-ek: a két környezet közti eltérés kevés értékből áll, erre a Helm values-fájl egyszerűbb.
- Push alapú telepítés a CI-ból (`helm upgrade` a pipeline-ban): ehhez klaszter-hozzáférést kellene adni a CI-nak, és a klaszter állapota eltérhetne a repótól.
