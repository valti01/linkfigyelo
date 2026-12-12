# 0004: Sémamigráció induláskor, csak visszafelé kompatibilis változtatásokkal

**Állapot:** elfogadva

## Kontextus

A rollback csak akkor biztonságos, ha az előző image-verzió is működik az újabb sémával.

## Döntés

- A migrációk sima SQL-fájlok (`migrations/NNN_*.sql`). Az API és a worker induláskor futtatja őket, egy Postgres advisory lock alatt, így párhuzamosan induló podok sem ütköznek.
- Egy kiadás csak bővíthet (új tábla, új nullable oszlop). Oszlop törlése vagy átnevezése két kiadásra bomlik („expand / contract”): előbb az új kód áll át, és csak a következő kiadás törli a régi oszlopot.
- Emiatt a visszaállítás egy image-tag visszaírása. Lefelé irányuló migráció nincs.

## Következmények

Nincs külön migrációs Job vagy Argo CD hook, ami egyszerűbbé teszi a telepítést. Ha mégis visszafordíthatatlan sémaváltás kell, előtte mentés készül (lásd `docs/runbook.md`).
