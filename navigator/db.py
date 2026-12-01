"""SQLite ma'lumotlar bazasi: sxema, migratsiyalar va umumiy yordamchilar.

Barcha holat (ballar, testlar, javoblar, xatolar, XP, yutuqlar) bazada
saqlanadi — bot qayta ishga tushganda hech narsa yo'qolmaydi.

MUHIM: mavjud foydalanuvchilar/natijalar SAQLANADI. Yangi jadvallar va
ustunlar faqat qo'shiladi (CREATE TABLE IF NOT EXISTS / ALTER TABLE ADD
COLUMN), hech qanday jadvallar o'chirilmaydi yoki qayta yaratilmaydi.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Sequence

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY,          -- Telegram user id
    first_name      TEXT,
    username        TEXT,
    total_score     INTEGER NOT NULL DEFAULT 0,   -- umumiy ball (profil)
    total_correct   INTEGER NOT NULL DEFAULT 0,
    total_answered  INTEGER NOT NULL DEFAULT 0,
    created_at      INTEGER NOT NULL,
    updated_at      INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS subjects (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    name    TEXT NOT NULL UNIQUE,
    emoji   TEXT NOT NULL DEFAULT '📘',
    sort    INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS topics (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id  INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    generator   TEXT,                             -- avtomatik savol generatori kaliti
    sort        INTEGER NOT NULL DEFAULT 0,
    UNIQUE (subject_id, name)
);

CREATE TABLE IF NOT EXISTS questions (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,  -- yagona savol ID
    subject_id     INTEGER NOT NULL REFERENCES subjects(id),
    topic_id       INTEGER NOT NULL REFERENCES topics(id),
    level          INTEGER NOT NULL CHECK (level IN (1, 2, 3)),
    text           TEXT NOT NULL,
    options        TEXT NOT NULL,                      -- JSON ro'yxat
    correct_index  INTEGER NOT NULL,
    explanation    TEXT NOT NULL DEFAULT '',
    content_hash   TEXT NOT NULL UNIQUE,               -- dublikatlarga qarshi
    source         TEXT NOT NULL DEFAULT 'seed',
    created_at     INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_questions_topic_level ON questions (topic_id, level);
CREATE INDEX IF NOT EXISTS idx_questions_subject_level ON questions (subject_id, level);

CREATE TABLE IF NOT EXISTS tests (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id          INTEGER NOT NULL REFERENCES users(id),
    kind             TEXT NOT NULL DEFAULT 'normal' CHECK (kind IN ('normal', 'mistakes')),
    subject_id       INTEGER REFERENCES subjects(id),
    topic_id         INTEGER REFERENCES topics(id),   -- NULL = aralash
    level            INTEGER,
    total_questions  INTEGER NOT NULL,
    status           TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'finished', 'abandoned')),
    score            INTEGER NOT NULL DEFAULT 0,
    correct_count    INTEGER NOT NULL DEFAULT 0,
    wrong_count      INTEGER NOT NULL DEFAULT 0,
    started_at       INTEGER NOT NULL,
    finished_at      INTEGER
);
CREATE INDEX IF NOT EXISTS idx_tests_user ON tests (user_id, started_at);
-- Har bir foydalanuvchida bir vaqtda faqat bitta faol test
CREATE UNIQUE INDEX IF NOT EXISTS idx_tests_one_active ON tests (user_id) WHERE status = 'active';

CREATE TABLE IF NOT EXISTS test_questions (
    test_id       INTEGER NOT NULL REFERENCES tests(id) ON DELETE CASCADE,
    position      INTEGER NOT NULL,                -- 1..N
    question_id   INTEGER NOT NULL REFERENCES questions(id),
    option_order  TEXT NOT NULL,                   -- JSON: ko'rsatilgan tartib -> asl indeks
    chosen_index  INTEGER,                         -- asl indeks; NULL = javob berilmagan
    is_correct    INTEGER,
    points        INTEGER NOT NULL DEFAULT 0,
    answered_at   INTEGER,
    PRIMARY KEY (test_id, position),
    UNIQUE (test_id, question_id)                  -- bir test ichida savol takrorlanmaydi
);
CREATE INDEX IF NOT EXISTS idx_tq_question ON test_questions (question_id);

CREATE TABLE IF NOT EXISTS mistakes (
    user_id        INTEGER NOT NULL REFERENCES users(id),
    question_id    INTEGER NOT NULL REFERENCES questions(id),
    wrong_count    INTEGER NOT NULL DEFAULT 1,
    last_wrong_at  INTEGER NOT NULL,
    resolved_at    INTEGER,                        -- NULL = hali ishlanmagan
    PRIMARY KEY (user_id, question_id)
);

CREATE TABLE IF NOT EXISTS kv (
    key    TEXT PRIMARY KEY,
    value  TEXT NOT NULL
);
"""

# ---------------------------------------------------------------- yangi jadvallar
# (faqat qo'shiladi — mavjud ma'lumotlarga ta'sir qilmaydi)
NEW_SCHEMA = """
CREATE TABLE IF NOT EXISTS achievements (
    key         TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    emoji       TEXT NOT NULL DEFAULT '🏅',
    description TEXT NOT NULL DEFAULT '',
    xp          INTEGER NOT NULL DEFAULT 50,
    sort        INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS user_achievements (
    user_id     INTEGER NOT NULL REFERENCES users(id),
    ach_key     TEXT NOT NULL,
    unlocked_at INTEGER NOT NULL,
    PRIMARY KEY (user_id, ach_key)
);

CREATE TABLE IF NOT EXISTS daily_claims (
    user_id     INTEGER NOT NULL REFERENCES users(id),
    day         INTEGER NOT NULL,                 -- kun (86400 bo'linadi)
    task        TEXT NOT NULL,
    claimed_at  INTEGER NOT NULL,
    PRIMARY KEY (user_id, day, task)
);

CREATE TABLE IF NOT EXISTS universities (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE,
    city        TEXT NOT NULL DEFAULT '',
    kind        TEXT NOT NULL DEFAULT 'Universitet',  -- Universitet | Institut | Akademiya
    description TEXT NOT NULL DEFAULT '',
    sort        INTEGER NOT NULL DEFAULT 0,
    created_at  INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS directions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    uni_id      INTEGER NOT NULL REFERENCES universities(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    forms       TEXT NOT NULL DEFAULT '',         -- ta'lim shakllari
    entrance    TEXT NOT NULL DEFAULT '',         -- kirish fanlari (admin kiritadi)
    description TEXT NOT NULL DEFAULT '',
    sort        INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_directions_uni ON directions (uni_id);
"""

# users ustunlari (migratsiya)
USER_COLUMNS: list[tuple[str, str]] = [
    ("class_no", "INTEGER"),                      # sinf
    ("goal", "TEXT NOT NULL DEFAULT ''"),         # ta'lim maqsadi
    ("xp", "INTEGER NOT NULL DEFAULT 0"),         # to'plangan XP
    ("streak", "INTEGER NOT NULL DEFAULT 0"),     # ketma-ket kunlar
    ("last_day", "INTEGER NOT NULL DEFAULT 0"),   # oxirgi faol kun
    ("blocked", "INTEGER NOT NULL DEFAULT 0"),    # bloklanganmi
]

# tests ustunlari (migratsiya)
TEST_COLUMNS: list[tuple[str, str]] = [
    ("time_limit", "INTEGER"),                    # umumiy vaqt chegarasi (soniya)
    ("combo", "TEXT"),                            # abituriyent: JSON fan id ro'yxati
    ("label", "TEXT"),                            # ko'rsatiladigan nomi
]


def now() -> int:
    return int(time.time())


def today_day() -> int:
    """Bugungi kun raqami (UTC)."""
    return now() // 86400


def day_start(day: int) -> int:
    return day * 86400


def content_hash(subject: str, topic: str, level: int, text: str) -> str:
    norm = " ".join(text.lower().split())
    raw = f"{subject.strip().lower()}|{topic.strip().lower()}|{level}|{norm}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


class Database:
    """Yupqa sqlite3 o'rami. Yozuv tranzaksiyalari qulf bilan ketma-ket bajariladi."""

    def __init__(self, path: str | Path):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode = WAL")
        self.conn.execute("PRAGMA synchronous = NORMAL")
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        self._lock = threading.RLock()
        self._migrate()

    # ------------------------------------------------------------- migratsiya
    def _columns(self, table: str) -> set[str]:
        return {r[1] for r in self.conn.execute(f"PRAGMA table_info({table})")}

    def _migrate(self) -> None:
        """Mavjud bazaga yangi ustun/jadvallarni QO'SHADI (ma'lumot saqlanadi)."""
        with self._lock:
            uc = self._columns("users")
            for name, decl in USER_COLUMNS:
                if name not in uc:
                    self.conn.execute(f"ALTER TABLE users ADD COLUMN {name} {decl}")
            tc = self._columns("tests")
            for name, decl in TEST_COLUMNS:
                if name not in tc:
                    self.conn.execute(f"ALTER TABLE tests ADD COLUMN {name} {decl}")
            self.conn.executescript(NEW_SCHEMA)

    def close(self) -> None:
        self.conn.close()

    @contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        """Atomar tranzaksiya (BEGIN IMMEDIATE) — ballarni hisoblash shu ichida."""
        with self._lock:
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                yield self.conn
            except BaseException:
                self.conn.execute("ROLLBACK")
                raise
            else:
                self.conn.execute("COMMIT")

    def one(self, sql: str, params: Sequence = ()) -> sqlite3.Row | None:
        with self._lock:
            return self.conn.execute(sql, params).fetchone()

    def all(self, sql: str, params: Sequence = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self.conn.execute(sql, params).fetchall()

    def execute(self, sql: str, params: Sequence = ()) -> sqlite3.Cursor:
        with self._lock:
            return self.conn.execute(sql, params)

    # --- kv (masalan, yuklangan GIF file_id keshi) ---
    def kv_get(self, key: str) -> str | None:
        row = self.one("SELECT value FROM kv WHERE key = ?", (key,))
        return row["value"] if row else None

    def kv_set(self, key: str, value: str) -> None:
        self.execute(
            "INSERT INTO kv (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )

    def kv_delete(self, key: str) -> None:
        self.execute("DELETE FROM kv WHERE key = ?", (key,))

    # --- katalog ---
    def ensure_subject(self, name: str, emoji: str = "📘", sort: int = 0) -> int:
        self.execute(
            "INSERT INTO subjects (name, emoji, sort) VALUES (?, ?, ?) "
            "ON CONFLICT(name) DO UPDATE SET emoji = excluded.emoji",
            (name, emoji, sort),
        )
        return self.one("SELECT id FROM subjects WHERE name = ?", (name,))["id"]

    def ensure_topic(self, subject_id: int, name: str, generator: str | None = None, sort: int = 0) -> int:
        self.execute(
            "INSERT INTO topics (subject_id, name, generator, sort) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(subject_id, name) DO UPDATE SET generator = COALESCE(excluded.generator, topics.generator)",
            (subject_id, name, generator, sort),
        )
        return self.one("SELECT id FROM topics WHERE subject_id = ? AND name = ?", (subject_id, name))["id"]

    def insert_question(
        self,
        subject_id: int,
        topic_id: int,
        level: int,
        text: str,
        options: list[str],
        correct_index: int,
        explanation: str = "",
        source: str = "seed",
    ) -> int | None:
        """Savol qo'shadi. Dublikat bo'lsa None qaytaradi (savollar takrorlanmaydi)."""
        if level not in (1, 2, 3):
            raise ValueError("level 1, 2 yoki 3 bo'lishi kerak")
        if len(options) < 2 or len(set(o.strip().lower() for o in options)) != len(options):
            raise ValueError("Kamida 2 ta, o'zaro farqli javob varianti kerak")
        if not 0 <= correct_index < len(options):
            raise ValueError("To'g'ri javob indeksi noto'g'ri")
        names = self.one(
            "SELECT s.name AS s, t.name AS t FROM topics t JOIN subjects s ON s.id = t.subject_id "
            "WHERE t.id = ? AND s.id = ?",
            (topic_id, subject_id),
        )
        if names is None:
            raise ValueError("Fan yoki mavzu topilmadi")
        h = content_hash(names["s"], names["t"], level, text)
        cur = self.execute(
            "INSERT OR IGNORE INTO questions (subject_id, topic_id, level, text, options, correct_index, "
            "explanation, content_hash, source, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (subject_id, topic_id, level, text, json.dumps(options, ensure_ascii=False), correct_index,
             explanation, h, source, now()),
        )
        return cur.lastrowid if cur.rowcount else None

    # --- yutuqlar ---
    def ensure_achievement(self, key: str, name: str, emoji: str, description: str,
                           xp: int = 50, sort: int = 0) -> None:
        self.execute(
            "INSERT OR IGNORE INTO achievements (key, name, emoji, description, xp, sort) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (key, name, emoji, description, xp, sort),
        )

    def achievements_all(self) -> list[dict]:
        return [dict(r) for r in self.all("SELECT * FROM achievements ORDER BY sort, key")]

    def achievements_of(self, user_id: int) -> set[str]:
        return {r["ach_key"] for r in self.all("SELECT ach_key FROM user_achievements WHERE user_id = ?",
                                               (user_id,))}

    def unlock_achievement(self, user_id: int, key: str) -> bool:
        """Yutuqni ochadi. Avval ochilgan bo'lsa False (XP bir marta beriladi)."""
        row = self.one("SELECT xp FROM achievements WHERE key = ?", (key,))
        if not row:
            return False
        with self.tx() as c:
            cur = c.execute(
                "INSERT OR IGNORE INTO user_achievements (user_id, ach_key, unlocked_at) VALUES (?, ?, ?)",
                (user_id, key, now()),
            )
            if cur.rowcount == 0:
                return False
            c.execute("UPDATE users SET xp = xp + ?, updated_at = ? WHERE id = ?",
                      (row["xp"], now(), user_id))
        return True

    # --- kunlik vazifalar ---
    def daily_claimed(self, user_id: int, day: int) -> set[str]:
        return {r["task"] for r in self.all(
            "SELECT task FROM daily_claims WHERE user_id = ? AND day = ?", (user_id, day))}

    def claim_daily(self, user_id: int, day: int, task: str, bonus_xp: int) -> bool:
        """Vazifani da'vo qiladi. Takroriy da'vo False qaytaradi."""
        with self.tx() as c:
            cur = c.execute(
                "INSERT OR IGNORE INTO daily_claims (user_id, day, task, claimed_at) VALUES (?, ?, ?, ?)",
                (user_id, day, task, now()))
            if cur.rowcount == 0:
                return False
            c.execute("UPDATE users SET xp = xp + ?, updated_at = ? WHERE id = ?",
                      (bonus_xp, now(), user_id))
        return True

    # --- foydalanuvchi ---
    def set_blocked(self, user_id: int, blocked: bool) -> None:
        self.execute("UPDATE users SET blocked = ?, updated_at = ? WHERE id = ?",
                     (1 if blocked else 0, now(), user_id))

    def is_blocked(self, user_id: int) -> bool:
        row = self.one("SELECT blocked FROM users WHERE id = ?", (user_id,))
        return bool(row and row["blocked"])

    def set_profile(self, user_id: int, class_no: int | None = None, goal: str | None = None) -> None:
        sets, params = [], []
        if class_no is not None:
            sets.append("class_no = ?")
            params.append(class_no)
        if goal is not None:
            sets.append("goal = ?")
            params.append(goal)
        if not sets:
            return
        sets.append("updated_at = ?")
        params.extend([now(), user_id])
        self.execute(f"UPDATE users SET {', '.join(sets)} WHERE id = ?", tuple(params))

    def leaderboard(self, limit: int = 10) -> list[dict]:
        return [dict(r) for r in self.all(
            "SELECT id, first_name, username, total_score, xp, streak FROM users "
            "WHERE blocked = 0 ORDER BY total_score DESC, xp DESC LIMIT ?", (limit,))]

    def user_rank(self, user_id: int) -> int:
        row = self.one("SELECT total_score FROM users WHERE id = ?", (user_id,))
        if not row:
            return 0
        return self.one("SELECT COUNT(*) + 1 r FROM users WHERE total_score > ? AND blocked = 0",
                        (row["total_score"],))["r"]

    # --- statistika (admin) ---
    def stats_overview(self) -> dict:
        day = day_start(today_day())
        users = self.one("SELECT COUNT(*) c FROM users")["c"]
        active_today = self.one(
            "SELECT COUNT(DISTINCT t.user_id) c FROM tests t "
            "WHERE COALESCE(t.finished_at, t.started_at) >= ?", (day,))["c"]
        tests = self.one("SELECT COUNT(*) c FROM tests WHERE status = 'finished'")["c"]
        questions = self.one("SELECT COUNT(*) c FROM questions")["c"]
        subjects = self.one("SELECT COUNT(*) c FROM subjects")["c"]
        answers = self.one("SELECT COALESCE(SUM(total_answered), 0) c FROM users")["c"]
        return {"users": users, "active_today": active_today, "tests": tests,
                "questions": questions, "subjects": subjects, "answers": answers}

    # --- savollar boshqaruvi (admin) ---
    def recent_questions(self, limit: int = 10) -> list[dict]:
        return [dict(r) for r in self.all(
            "SELECT q.id, q.text, q.level, s.name subject, t.name topic FROM questions q "
            "JOIN subjects s ON s.id = q.subject_id JOIN topics t ON t.id = q.topic_id "
            "ORDER BY q.id DESC LIMIT ?", (limit,))]

    def question_admin(self, qid: int) -> dict | None:
        r = self.one(
            "SELECT q.*, s.name subject, t.name topic FROM questions q "
            "JOIN subjects s ON s.id = q.subject_id JOIN topics t ON t.id = q.topic_id "
            "WHERE q.id = ?", (qid,))
        return dict(r) if r else None

    def delete_question(self, qid: int) -> bool:
        with self.tx() as c:
            c.execute("DELETE FROM test_questions WHERE question_id = ?", (qid,))
            cur = c.execute("DELETE FROM questions WHERE id = ?", (qid,))
            return cur.rowcount > 0

    # --- universitetlar ---
    def universities(self, kind: str | None = None) -> list[dict]:
        if kind:
            return [dict(r) for r in self.all(
                "SELECT u.*, (SELECT COUNT(*) FROM directions d WHERE d.uni_id = u.id) dcount "
                "FROM universities u WHERE u.kind = ? ORDER BY u.sort, u.name", (kind,))]
        return [dict(r) for r in self.all(
            "SELECT u.*, (SELECT COUNT(*) FROM directions d WHERE d.uni_id = u.id) dcount "
            "FROM universities u ORDER BY u.sort, u.name")]

    def university(self, uni_id: int) -> dict | None:
        r = self.one("SELECT * FROM universities WHERE id = ?", (uni_id,))
        return dict(r) if r else None

    def directions(self, uni_id: int) -> list[dict]:
        return [dict(r) for r in self.all(
            "SELECT * FROM directions WHERE uni_id = ? ORDER BY sort, name", (uni_id,))]

    def direction(self, dir_id: int) -> dict | None:
        r = self.one("SELECT d.*, u.name uni FROM directions d JOIN universities u ON u.id = d.uni_id "
                     "WHERE d.id = ?", (dir_id,))
        return dict(r) if r else None

    def add_university(self, name: str, city: str, kind: str, description: str = "") -> int | None:
        try:
            cur = self.execute(
                "INSERT INTO universities (name, city, kind, description, created_at) VALUES (?, ?, ?, ?, ?)",
                (name.strip(), city.strip(), kind.strip() or "Universitet", description.strip(), now()))
            return cur.lastrowid
        except sqlite3.IntegrityError:
            return None  # bunday nom allaqachon mavjud

    def add_direction(self, uni_id: int, name: str, forms: str, entrance: str,
                      description: str = "") -> int | None:
        try:
            cur = self.execute(
                "INSERT INTO directions (uni_id, name, forms, entrance, description) VALUES (?, ?, ?, ?, ?)",
                (uni_id, name.strip(), forms.strip(), entrance.strip(), description.strip()))
            return cur.lastrowid
        except sqlite3.IntegrityError:
            return None
