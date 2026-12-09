BEGIN TRANSACTION;
CREATE TABLE accounts (
          id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, phone TEXT NOT NULL,
          role TEXT NOT NULL, salt BLOB NOT NULL, digest BLOB NOT NULL, generation INTEGER NOT NULL DEFAULT 0);
CREATE TABLE activity_history (
            id INTEGER PRIMARY KEY, account_id INTEGER NOT NULL
                REFERENCES accounts(id) ON DELETE CASCADE,
            created_at TEXT NOT NULL, kind TEXT NOT NULL,
            detail TEXT NOT NULL, result TEXT NOT NULL
        );
CREATE TABLE clients (
          id INTEGER PRIMARY KEY, name TEXT NOT NULL, rate_id INTEGER NOT NULL REFERENCES rates,
          start TEXT NOT NULL, end TEXT NOT NULL, status TEXT NOT NULL, price INTEGER NOT NULL,
          days INTEGER NOT NULL, created TEXT NOT NULL);
INSERT INTO "clients" VALUES(1,'Айдана Серік',1,'2026-11-11','2026-12-10','Белсенді',18000,30,'2026-12-09');
INSERT INTO "clients" VALUES(2,'Дана Омар',1,'2026-11-10','2026-12-09','Белсенді',18000,30,'2026-12-09');
INSERT INTO "clients" VALUES(3,'Алия Бек',2,'2026-11-12','2026-12-11','Белсенді',30000,30,'2026-11-12');
INSERT INTO "clients" VALUES(4,'Нұрбек Әли',1,'2026-11-19','2026-12-18','Белсенді',18000,30,'2026-11-19');
INSERT INTO "clients" VALUES(5,'Әсел Мұрат',2,'2026-11-26','2026-12-25','Белсенді',30000,30,'2026-11-26');
INSERT INTO "clients" VALUES(6,'Санжар Еркін',1,'2026-11-30','2026-12-29','Белсенді',18000,30,'2026-11-30');
INSERT INTO "clients" VALUES(7,'Мадина Асқар',1,'2026-12-05','2027-01-03','Белсенді',18000,30,'2026-12-01');
INSERT INTO "clients" VALUES(8,'Арман Болат',1,'2026-11-09','2026-12-08','Мерзімі біткен',18000,30,'2026-11-09');
INSERT INTO "clients" VALUES(9,'Меруерт Асан',2,'2026-11-07','2026-12-06','Мерзімі біткен',30000,30,'2026-11-07');
INSERT INTO "clients" VALUES(10,'Ерлан Омар',1,'2026-11-05','2026-12-04','Мерзімі біткен',18000,30,'2026-11-05');
CREATE TABLE rates (
          id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, description TEXT NOT NULL,
          price INTEGER NOT NULL CHECK(price >= 0), days INTEGER NOT NULL CHECK(days > 0), coaching INTEGER NOT NULL DEFAULT 0 CHECK(coaching>=0));
INSERT INTO "rates" VALUES(1,'Стандарт','Өз бетінше тұрақты жаттығуға арналған',18000,30,0);
INSERT INTO "rates" VALUES(2,'Премиум','Барлық қызметтер және жаттықтырушы қолдауы',30000,30,4);
CREATE TABLE resets (account INTEGER PRIMARY KEY REFERENCES accounts ON DELETE CASCADE,
          salt BLOB NOT NULL, digest BLOB NOT NULL, sent INTEGER NOT NULL, remaining INTEGER NOT NULL);
CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
INSERT INTO "settings" VALUES('initialized','1');
CREATE INDEX history_by_account
                  ON activity_history(account_id, id DESC);
COMMIT;
