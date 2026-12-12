# 0001: Postgres a feladatsor is, nincs külön üzenetsor

**Állapot:** elfogadva

## Kontextus

A worker-nek tudnia kell, melyik célt mikor ellenőrizze. Több worker-példány esetén egy célt egyszerre csak egy dolgozhat fel. A szokásos megoldás egy üzenetsor (Redis, RabbitMQ) és egy ütemező.

## Döntés

A `targets` tábla `next_check_at` oszlopa maga a sor. A worker egyetlen `UPDATE ... FROM (SELECT ... FOR UPDATE SKIP LOCKED)` utasítással lefoglalja az esedékes célokat, és ugyanabban a lépésben ki is tolja a következő esedékességüket.

## Következmények

- Eggyel kevesebb állapottartó komponenst kell üzemeltetni, menteni és megfigyelni.
- Ha egy worker ellenőrzés közben leáll, a cél a következő időköznél újra sorra kerül. Ez egy ellenőrzés kiesése, ami ennél a feladatnál elfogadható.
- Több ezer cél felett, másodperces időközöknél, már külön sor kellene. Egy fő által üzemeltetett rendszernél ez nem cél.
- A `test_claimed_targets_are_not_picked_again` teszt ellenőrzi, hogy a lefoglalt célt a következő ciklus nem veszi fel újra.
