# Verzióváltás és visszaállítás (GitOps)

**Időpont:** 2026-12-13, 15:31–15:38 UTC, környezet: `linkfigyelo-prod`
**Nyers kimenet:** [rollback-run.log](rollback-run.log), [availability-probe.log](availability-probe.log)

A rendelkezésre állást egy klaszteren belüli pod mérte. Félmásodpercenként lekérte a `http://lf-api/healthz` címet a Service-en keresztül, 2 s időkorláttal. A válaszban szerepel a futó verzió, így látszik, mikor melyik verzió szolgált ki.

## Lefolyás

| Idő (UTC) | Esemény | Git-commit / Argo CD |
|---|---|---|
| 15:31:59 | `promote` workflow: `sha-9235492` → `sha-db022c8` | `3c90c9e deploy(prod): sha-db022c8` |
| 15:32:19 | Az Argo CD átvette a változást | history #2 |
| 15:32:26 | Gördülő frissítés kész, 27 s a workflow indításától | Synced, Healthy |
| 15:32:37 | **Hibás kiadás**: nem létező tag (`sha-0000bad`) | `d0b9782 deploy(prod): sha-0000bad` |
| 15:32:53 | Az új pod `ErrImagePull` állapotban, a két régi pod tovább szolgál ki | Synced, Progressing |
| 15:33:53 | **Visszaállítás**: `git revert d0b9782` és push | `bb636e6 Revert "deploy(prod): sha-0000bad"` |
| 15:33:58 | Az Argo CD visszaállt `sha-db022c8`-ra, 5 s a push után | history #4, Synced, Healthy |
| 15:37:50 | `sha-f4c0048` kiadása (a lent leírt javítással), 27 s alatt kész | history #6 |

## Eredmények

- **A hibás kiadás nem okozott kiesést.** Az API `maxUnavailable: 0` stratégiával frissül, és az új pod csak akkor kap forgalmat, ha a `/readyz` sikeres. Mivel a hibás pod el sem indult, a régi podok végig kiszolgáltak. A hibás kiadás és a revert alatt minden kérés sikeres volt.
- **A visszaállítás egy Git-revert.** A revert pusholásától 5 s telt el, amíg a klaszter újra a jó verziót futtatta. A Git-történetből és az Argo CD history-ból is visszakövethető, mi, mikor és miért futott.
- **A mérés talált egy hibát.** Az első gördülő frissítés alatt 1 kérés elbukott (15:32:27, időtúllépés). Ekkor egy régi pod már leállt, de a Service még küldött neki forgalmat. A javítás egy 5 s-os `preStop` várakozás az API-ban (`f4c0048`). A következő kiadás alatt 54 mért kérésből 0 hibázott. A minta kicsi, de a hiba oka ismert, és a javítás a Kubernetes szokásos megoldása erre a helyzetre.
- A teljes mérés alatt 797 kérésből 3 bukott el. Ebből 1 az első kiadás, 2 a javítás telepítése alatt történt, amikor a leálló podok még a régi, `preStop` nélküli sablonból jöttek.

![Argo CD alkalmazások](screenshots/argocd-applications.jpg)

![A prod alkalmazás az Argo CD-ben](screenshots/argocd-prod.jpg)

## Az Argo CD history

```
1 2026-12-13T15:25:15Z a4a2664  deploy(prod): sha-9235492
2 2026-12-13T15:32:19Z 3c90c9e  deploy(prod): sha-db022c8
3 2026-12-13T15:32:52Z d0b9782  deploy(prod): sha-0000bad   (hibás)
4 2026-12-13T15:33:58Z bb636e6  Revert "deploy(prod): sha-0000bad"
5 2026-12-13T15:34:35Z f4c0048  chart: preStop sleep on the API
6 2026-12-13T15:38:07Z 139f516  deploy(prod): sha-f4c0048
```

## Ismert korlát

A chart közös a két környezetben, ezért egy chart-változás (mint a `preStop`) a `main`-re kerülve egyszerre jut el a devbe és a prodba. Csak az image-tag emelése lépcsőzetes. Nagyobb csapatnál a prod a chart egy rögzített verzióját (Git-taget) követné. Egy fős projektnél ezt nem tartottam indokoltnak, a PR-on futó CI és a kind-os füstteszt elkapja a hibás chartot.
