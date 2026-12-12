# 0005: Biztonsági eszközök rögzített verziójú konténerként, harmadik féltől származó Actionök nélkül

**Állapot:** elfogadva

## Kontextus

A Trivy, a Syft és a gitleaks mind elérhető GitHub Actionként is. Ezek egy változtatható taget futtatnak a pipeline jogosultságaival. A korábbi supply-chain támadások (például a `tj-actions/changed-files` 2025-ben) éppen ezt használták ki.

## Döntés

- A Trivy, a Syft, a gitleaks és a kubeconform rögzített verziójú Docker-image-ként fut (`ci.yml`, `env` blokk). Ugyanaz a parancs helyben is futtatható.
- GitHub Actionből csak a GitHub (`actions/*`), a Docker (`docker/*`) és a Helm (`azure/setup-helm`) hivatalos actionjeit használjuk.
- A Dependabot hetente frissítési PR-t nyit a pip-függőségekre, a base image-re és az actionökre.

## Következmények

A Trivy eredménye egyszerű szöveges riport, a GitHub Security fülén nem jelenik meg. Ennél a projektnél ez elég, mert a build eleve elbukik, ha javítható HIGH vagy CRITICAL sérülékenység van.
