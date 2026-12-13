# AI-használat

## Eszköz és szerep

A projekthez a Claude Code-ot (Anthropic, Claude Opus modell) használtam a helyi gépemen, terminál- és fájlhozzáféréssel. A témát, a komponenseket és a pontozáshoz igazított tervet közösen alakítottuk ki. A kód, a Helm chart, a workflow-k és a dokumentáció első változatát az AI írta. A döntéseket én hagytam jóvá, és minden állítást futtatással ellenőriztem, mielőtt bekerült a repóba.

## Hogyan ellenőriztem

Semmit nem fogadtam el pusztán a generált szöveg alapján. Minden résznél volt egy futtatható ellenőrzés:

| Rész | Ellenőrzés |
|---|---|
| Alkalmazás | pytest valódi Postgresszel, kézi `curl` a compose-os stacken |
| Image | Trivy-vizsgálat helyben és a CI-ban |
| Helm chart | `helm lint`, kubeconform, telepítés kind-klaszterre |
| GitOps | Argo CD szinkron a valódi repóból, verzióváltás és visszaállítás kipróbálva |
| SLO-szabályok | a Prometheus betöltötte őket, a dashboard valódi adatot mutat |
| Helyreállítás | adattörlés, majd visszaállítás mentésből, mérve |

## Hibák, amelyeket az ellenőrzés talált, és a javításuk

1. **Sérülékeny csomagok az image-ben.** Az első image-ben a Trivy öt HIGH sérülékenységet talált (msgpack, urllib3, setuptools), utána még kilencet a Debian-csomagokban (openssl, glibc, zstd). Egyik sem a mi függőségünk volt, hanem a base image-ben lévő pip és az elavult OS-csomagok hozták. A javítás: a pip és a setuptools eltávolítása a futtatókörnyezetből, valamint `apt-get upgrade` a buildben. Az előtte és utána készült riport az `evidence/` mappában van.
2. **Félrevezető tesztnév.** Az egyik teszt neve azt állította, hogy két párhuzamos workert vizsgál, valójában két egymás utáni ciklust futtatott. Átneveztem, hogy azt állítsa, amit tényleg ellenőriz. A párhuzamos lefoglalás helyességét a `FOR UPDATE SKIP LOCKED` adja, ezt az ADR 0001 indokolja.
3. **Crash loop a klaszterben.** Kubernetesben az API és a worker hamarabb indult, mint a Postgres. A migráció azonnal hibát dobott, ezért a podok néhányszor újraindultak. A javítás: újrapróbálkozó adatbázis-kapcsolódás induláskor, valamint `startupProbe`, hogy a liveness probe ne ölje meg a még induló podot.
4. **Hibás YAML-behúzás a Helm-sablonban.** Az `envFrom` blokk rossz szintre került a közös helperben. A `helm lint` elkapta, a blokkot áttettem a sablonokba.
5. **Duplikált riasztások.** Az SLO-szabályok eredetileg minden namespace-re szűrés nélkül számoltak. Mivel a dev és a prod is telepíti őket, minden riasztás kétszer tüzelt volna. Most mindkét példány csak a saját namespace-ét nézi.
6. **Beégetett jelszó.** A monitoring első változatában a Grafana admin jelszava a values fájlban volt. Ezt áttettem egy, a bootstrap által generált Secretbe (ADR 0003).
7. **A CI-ban nem futottak a tesztek.** Helyben `python -m pytest`-tel futtattam őket, ami a munkakönyvtárat is felveszi az import útvonalra. A CI sima `pytest`-et hív, ott `ModuleNotFoundError: No module named 'app'` lett az eredmény. A javítás a `pythonpath = ["."]` beállítás a `pyproject.toml`-ban. Ezt csak a CI első valódi futása hozta elő.
8. **Helyi portütközés.** A tesztek „password authentication failed” hibával nem tudtak kapcsolódni. Kiderült, hogy a gépen egy másik Postgres foglalja az 5432-es portot. A teszt-adatbázis ezért az 55432-es porton fut.
9. **Az első visszaállítási próba elbukott.** Windowson a Git Bash átírta a konténeren belüli útvonalat, a gyökér Argo CD alkalmazás pedig a visszaállítás közben visszakapcsolta a szinkront, és visszaskálázta a podokat. Mindkettőt javítottam, a második próba sikeres volt ([evidence/restore.md](../evidence/restore.md)).
10. **Egy kérés elveszett a gördülő frissítés alatt.** A klaszteren belüli mérés 274 kérésből 1 hibát mutatott, amikor egy régi pod leállt. A javítás egy `preStop` várakozás, utána 0 hiba volt ([evidence/rollback.md](../evidence/rollback.md)).
11. **30 másodpercig lógó kérések adatbázis-kiesésnél.** A hibakísérletben a kapcsolatkészlet alapértelmezett 30 s-os várakozása miatt a kérések lassan hibáztak, és ez a hibaarány-SLI-t is torzította. A javítás 5 s-os timeout és kapcsolatellenőrzés ([evidence/observability.md](../evidence/observability.md)).
12. **Versenyhelyzet a CI deploy-lépésében.** Két gyorsan egymás után pusholt commit CI-futása egyszerre írta volna a dev tagjét, és a második rebase-ütközéssel elbukott. A deploy-lépés most sorban fut, és mindig a friss `main`-re írja a taget.

## Amit nem bíztam az AI-ra

A GitHub-belépést és a jóváhagyásokat én végeztem. Az AI csak a helyi klaszterben generált demójelszavakat látta (például a Grafana képernyőképekhez), valódi hozzáférési adatot nem. A repóba nem került titok, ezt a CI-ban a gitleaks ellenőrzi.

## Felelősség

A beadott kódért és konfigurációért én felelek. Minden fájlt átnéztem, és a működést a fenti ellenőrzésekkel igazoltam.
