"""Test va ball tizimining biznes-logikasi (to'liq server tomonda).

Asosiy kafolatlar:
* To'g'ri javob = +10 ball (+10 XP), noto'g'ri = 0 (ayirilmaydi).
* Ball faqat savol BIRINCHI marta tekshirilganda hisoblanadi: ``UPDATE ...
  WHERE chosen_index IS NULL`` atomar tranzaksiyada — takroriy bosish,
  eski tugmalar yoki parallel so'rovlar ballni ikki marta bera olmaydi.
* Oddiy testda 30 ta noyob savol; savol kam bo'lsa (kamida 10 ta) —
  mavjudlar bilan boshlanadi (mavjud xatti-harat saqlangan).
* Abituriyentlik sinov testlari: 30/60/90 savol, umumiy taymer bilan.
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field

from .config import (
    ACHIEVEMENTS,
    ACHIEVEMENT_XP,
    DAILY_BONUS_XP,
    DAILY_TASKS,
    MIN_TEST_QUESTIONS,
    POINTS_PER_CORRECT,
    POINTS_PER_WRONG,
    QUESTIONS_PER_TEST,
    XP_PER_CORRECT,
)
from .db import Database, day_start, now, today_day


class QuizError(Exception):
    pass


class NotEnoughQuestions(QuizError):
    def __init__(self, available: int, required: int):
        super().__init__(f"Faqat {available} ta noyob savol bor, {required} ta kerak")
        self.available = available
        self.required = required


class ActiveTestExists(QuizError):
    def __init__(self, test_id: int):
        super().__init__("Faol test mavjud")
        self.test_id = test_id


class TestNotActive(QuizError):
    __test__ = False  # pytest uchun
    pass


class TimeExpired(QuizError):
    """Test taymeri tugagan."""
    def __init__(self, test_id: int):
        super().__init__("Vaqt tugadi")
        self.test_id = test_id


@dataclass
class QuestionView:
    test_id: int
    position: int
    total: int
    question_id: int
    text: str
    options: list[str]          # ko'rsatiladigan tartibda
    subject: str
    topic: str
    level: int
    score: int
    correct_count: int
    wrong_count: int
    answered: bool
    kind: str
    time_left: int | None = None   # qolgan vaqt (soniya) — taymerli testda


@dataclass
class AnswerResult:
    already_answered: bool
    is_correct: bool
    points: int
    correct_display_index: int
    chosen_display_index: int
    correct_text: str
    explanation: str
    test_score: int
    correct_count: int
    wrong_count: int
    answered_count: int
    total: int
    user_total_score: int
    is_last: bool
    kind: str


@dataclass
class TestSummary:
    test_id: int
    kind: str
    subject: str | None
    topic: str | None
    level: int | None
    total: int
    correct: int
    wrong: int
    unanswered: int
    score: int
    percent: int
    duration_sec: int
    user_total_score: int
    by_topic: list[tuple[str, int, int]] = field(default_factory=list)       # (mavzu, to'g'ri, jami)
    mistakes: list[dict] = field(default_factory=list)
    label: str | None = None          # abituriyentlik testi nomi
    time_limit: int | None = None     # umumiy taymer (soniya)
    expired: bool = False             # vaqt tugaganimi
    user_xp: int = 0
    user_level: int = 1


class QuizService:
    def __init__(self, db: Database, rng: random.Random | None = None, test_size: int = QUESTIONS_PER_TEST):
        self.db = db
        self.rng = rng or random.SystemRandom()
        self.test_size = test_size

    # ------------------------------------------------------------ users
    def ensure_user(self, user_id: int, first_name: str | None = None, username: str | None = None) -> None:
        t = now()
        self.db.execute(
            "INSERT INTO users (id, first_name, username, created_at, updated_at) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET first_name = excluded.first_name, username = excluded.username, "
            "updated_at = excluded.updated_at",
            (user_id, first_name, username, t, t),
        )

    @staticmethod
    def level_of(xp: int) -> int:
        return max(1, xp // 500 + 1)

    def profile(self, user_id: int) -> dict:
        u = self.db.one("SELECT * FROM users WHERE id = ?", (user_id,))
        if not u:
            return {}
        stats = self.db.one(
            "SELECT COUNT(*) n, MAX(correct_count) best, COALESCE(SUM(total_questions),0) q "
            "FROM tests WHERE user_id = ? AND status = 'finished' AND kind = 'normal'", (user_id,))
        rank = self.db.user_rank(user_id)
        users = self.db.one("SELECT COUNT(*) c FROM users")["c"]
        xp = u["xp"] if "xp" in u.keys() else 0
        return {
            "name": u["first_name"] or u["username"] or str(user_id),
            "user_id": user_id,
            "total_score": u["total_score"],
            "total_correct": u["total_correct"],
            "total_answered": u["total_answered"],
            "tests_finished": stats["n"],
            "best_correct": stats["best"] or 0,
            "open_mistakes": self.count_mistakes(user_id),
            "rank": rank,
            "users": users,
            "xp": xp,
            "level": self.level_of(xp),
            "streak": u["streak"] or 0,
            "class_no": u["class_no"] or 0,
            "goal": u["goal"] or "",
            "achievements": len(self.db.achievements_of(user_id)),
            "achievements_total": len(ACHIEVEMENTS),
        }

    def history(self, user_id: int, limit: int = 10) -> list[dict]:
        rows = self.db.all(
            "SELECT t.*, s.name subject, tp.name topic FROM tests t "
            "LEFT JOIN subjects s ON s.id = t.subject_id LEFT JOIN topics tp ON tp.id = t.topic_id "
            "WHERE t.user_id = ? AND t.status = 'finished' ORDER BY t.id DESC LIMIT ?", (user_id, limit))
        return [dict(r) for r in rows]

    # ------------------------------------------------------------ catalog
    def subjects(self) -> list[dict]:
        return [dict(r) for r in self.db.all(
            "SELECT s.*, (SELECT COUNT(*) FROM questions q WHERE q.subject_id = s.id) qcount "
            "FROM subjects s ORDER BY s.sort, s.name")]

    def topics(self, subject_id: int) -> list[dict]:
        return [dict(r) for r in self.db.all(
            "SELECT t.*, (SELECT COUNT(*) FROM questions q WHERE q.topic_id = t.id) qcount "
            "FROM topics t WHERE t.subject_id = ? ORDER BY t.sort, t.name", (subject_id,))]

    def subject(self, subject_id: int) -> dict | None:
        r = self.db.one("SELECT * FROM subjects WHERE id = ?", (subject_id,))
        return dict(r) if r else None

    def topic(self, topic_id: int) -> dict | None:
        r = self.db.one("SELECT * FROM topics WHERE id = ?", (topic_id,))
        return dict(r) if r else None

    def subject_by_name(self, name: str) -> dict | None:
        r = self.db.one("SELECT * FROM subjects WHERE name = ?", (name,))
        return dict(r) if r else None

    # ------------------------------------------------------------ tests
    def active_test(self, user_id: int) -> dict | None:
        r = self.db.one("SELECT * FROM tests WHERE user_id = ? AND status = 'active'", (user_id,))
        return dict(r) if r else None

    def is_expired(self, test: dict) -> bool:
        return bool(test.get("time_limit") and now() >= test["started_at"] + test["time_limit"])

    def expire_if_needed(self, user_id: int) -> TestSummary | None:
        """Faol test vaqt tugagan bo'lsa — yakunlaydi va natijani qaytaradi."""
        active = self.active_test(user_id)
        if active and self.is_expired(active):
            return self.finish_test(user_id, active["id"])
        return None

    def abandon_test(self, user_id: int, test_id: int) -> bool:
        cur = self.db.execute(
            "UPDATE tests SET status = 'abandoned', finished_at = ? WHERE id = ? AND user_id = ? AND status = 'active'",
            (now(), test_id, user_id))
        return cur.rowcount > 0

    def _last_seen_sql(self) -> str:
        return ("(SELECT MAX(t.started_at) FROM test_questions tq JOIN tests t ON t.id = tq.test_id "
                "              WHERE tq.question_id = q.id AND t.user_id = ?) AS last_seen")

    def _pick_questions(self, user_id: int, subject_id: int, topic_id: int | None, level: int,
                        size: int | None = None) -> list[int]:
        where = "q.topic_id = ?" if topic_id else "q.subject_id = ?"
        rows = self.db.all(
            f"SELECT q.id, {self._last_seen_sql()} "
            f"FROM questions q WHERE {where} AND q.level = ?",
            (user_id, topic_id or subject_id, level))
        if len(rows) < MIN_TEST_QUESTIONS:
            # Savollarni takrorlab to'ldirmaymiz (mavjud qoida saqlangan).
            raise NotEnoughQuestions(len(rows), MIN_TEST_QUESTIONS)
        n = min(size or self.test_size, len(rows))
        return self._select_unique(rows, n)

    def _pick_combo(self, user_id: int, subject_ids: list[int], level: int, size: int) -> list[int]:
        """Abituriyentlik testi: bir nechta fandan aynan ``size`` ta noyob savol."""
        marks = ",".join("?" * len(subject_ids))
        rows = self.db.all(
            f"SELECT q.id, {self._last_seen_sql()} "
            f"FROM questions q WHERE q.subject_id IN ({marks}) AND q.level = ?",
            (user_id, *subject_ids, level))
        if len(rows) < size:
            raise NotEnoughQuestions(len(rows), size)
        return self._select_unique(rows, size)

    def _select_unique(self, rows: list, n: int) -> list[int]:
        unseen = [r["id"] for r in rows if r["last_seen"] is None]
        self.rng.shuffle(unseen)
        picked = unseen[:n]
        if len(picked) < n:
            # Avval eng uzoq vaqt oldin ko'rilganlari (imkon qadar qayta bermaslik).
            seen = [r for r in rows if r["last_seen"] is not None]
            self.rng.shuffle(seen)
            seen.sort(key=lambda r: r["last_seen"])
            picked += [r["id"] for r in seen[: n - len(picked)]]
        self.rng.shuffle(picked)
        assert len(set(picked)) == n
        return picked

    def _create_test(self, user_id: int, kind: str, subject_id: int | None, topic_id: int | None,
                     level: int | None, question_ids: list[int],
                     time_limit: int | None = None, combo: list[int] | None = None,
                     label: str | None = None) -> int:
        with self.db.tx() as c:
            active = c.execute("SELECT id FROM tests WHERE user_id = ? AND status = 'active'",
                               (user_id,)).fetchone()
            if active:
                raise ActiveTestExists(active["id"])
            cur = c.execute(
                "INSERT INTO tests (user_id, kind, subject_id, topic_id, level, total_questions, "
                "started_at, time_limit, combo, label) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (user_id, kind, subject_id, topic_id, level, len(question_ids), now(),
                 time_limit, json.dumps(combo) if combo else None, label))
            test_id = cur.lastrowid
            for pos, qid in enumerate(question_ids, 1):
                n_opts = len(json.loads(c.execute("SELECT options FROM questions WHERE id = ?", (qid,))
                                          .fetchone()["options"]))
                order = list(range(n_opts))
                self.rng.shuffle(order)
                c.execute("INSERT INTO test_questions (test_id, position, question_id, option_order) "
                          "VALUES (?, ?, ?, ?)", (test_id, pos, qid, json.dumps(order)))
        return test_id

    def start_test(self, user_id: int, subject_id: int, topic_id: int | None, level: int,
                   size: int | None = None) -> int:
        active = self.active_test(user_id)
        if active:
            raise ActiveTestExists(active["id"])
        ids = self._pick_questions(user_id, subject_id, topic_id, level, size)
        return self._create_test(user_id, "normal", subject_id, topic_id, level, ids)

    def start_combo_test(self, user_id: int, subject_ids: list[int], level: int, size: int,
                         time_limit: int, label: str) -> int:
        """Abituriyentlik sinov testi: fanlar majmuasi + umumiy taymer."""
        active = self.active_test(user_id)
        if active:
            raise ActiveTestExists(active["id"])
        ids = self._pick_combo(user_id, subject_ids, level, size)
        return self._create_test(user_id, "normal", None, None, level, ids,
                                 time_limit=time_limit, combo=subject_ids, label=label)

    def combo_available(self, subject_ids: list[int], level: int) -> int:
        marks = ",".join("?" * len(subject_ids))
        return self.db.one(
            f"SELECT COUNT(*) c FROM questions WHERE subject_id IN ({marks}) AND level = ?",
            (*subject_ids, level))["c"]

    # --- Xatolarim ustida ishlash
    def count_mistakes(self, user_id: int) -> int:
        return self.db.one("SELECT COUNT(*) c FROM mistakes WHERE user_id = ? AND resolved_at IS NULL",
                           (user_id,))["c"]

    def mistakes_overview(self, user_id: int) -> list[dict]:
        return [dict(r) for r in self.db.all(
            "SELECT s.name subject, tp.name topic, COUNT(*) n FROM mistakes m "
            "JOIN questions q ON q.id = m.question_id JOIN subjects s ON s.id = q.subject_id "
            "JOIN topics tp ON tp.id = q.topic_id WHERE m.user_id = ? AND m.resolved_at IS NULL "
            "GROUP BY s.name, tp.name ORDER BY n DESC", (user_id,))]

    def start_mistakes_test(self, user_id: int, limit: int | None = None) -> int:
        active = self.active_test(user_id)
        if active:
            raise ActiveTestExists(active["id"])
        rows = self.db.all(
            "SELECT question_id FROM mistakes WHERE user_id = ? AND resolved_at IS NULL "
            "ORDER BY wrong_count DESC, last_wrong_at ASC LIMIT ?", (user_id, limit or self.test_size))
        ids = [r["question_id"] for r in rows]
        if not ids:
            raise NotEnoughQuestions(0, 1)
        self.rng.shuffle(ids)
        return self._create_test(user_id, "mistakes", None, None, None, ids)

    # --- savollar
    def next_position(self, test_id: int) -> int | None:
        r = self.db.one("SELECT MIN(position) p FROM test_questions WHERE test_id = ? AND chosen_index IS NULL",
                        (test_id,))
        return r["p"] if r and r["p"] is not None else None

    def get_question(self, user_id: int, test_id: int, position: int) -> QuestionView:
        r = self.db.one(
            "SELECT t.user_id, t.total_questions, t.score, t.correct_count, t.wrong_count, t.kind, t.status, "
            "       t.started_at, t.time_limit, "
            "       tq.option_order, tq.chosen_index, q.id qid, q.text, q.options, q.level, "
            "       s.name subject, tp.name topic "
            "FROM tests t JOIN test_questions tq ON tq.test_id = t.id "
            "JOIN questions q ON q.id = tq.question_id JOIN subjects s ON s.id = q.subject_id "
            "JOIN topics tp ON tp.id = q.topic_id WHERE t.id = ? AND tq.position = ?", (test_id, position))
        if not r or r["user_id"] != user_id:
            raise QuizError("Savol topilmadi")
        opts = json.loads(r["options"])
        order = json.loads(r["option_order"])
        time_left = None
        if r["time_limit"]:
            time_left = max(0, r["started_at"] + r["time_limit"] - now())
        return QuestionView(
            test_id=test_id, position=position, total=r["total_questions"], question_id=r["qid"],
            text=r["text"], options=[opts[i] for i in order], subject=r["subject"], topic=r["topic"],
            level=r["level"], score=r["score"], correct_count=r["correct_count"], wrong_count=r["wrong_count"],
            answered=r["chosen_index"] is not None, kind=r["kind"], time_left=time_left)

    def answer(self, user_id: int, test_id: int, position: int, display_index: int) -> AnswerResult:
        """Javobni tekshiradi va ballni ATOMAR hisoblaydi (faqat birinchi marta)."""
        with self.db.tx() as c:
            t = c.execute("SELECT * FROM tests WHERE id = ?", (test_id,)).fetchone()
            if not t or t["user_id"] != user_id:
                raise QuizError("Test topilmadi")
            # Umumiy taymer tugagan bo'lsa — javob qabul qilinmaydi.
            if t["time_limit"] and now() >= t["started_at"] + t["time_limit"]:
                raise TimeExpired(test_id)
            row = c.execute(
                "SELECT tq.*, q.options, q.correct_index, q.explanation FROM test_questions tq "
                "JOIN questions q ON q.id = tq.question_id WHERE tq.test_id = ? AND tq.position = ?",
                (test_id, position)).fetchone()
            if not row:
                raise QuizError("Savol topilmadi")
            opts = json.loads(row["options"])
            order = json.loads(row["option_order"])
            correct_display = order.index(row["correct_index"])

            def result(already: bool, is_correct: bool, points: int, chosen_display: int, tt) -> AnswerResult:
                answered = c.execute("SELECT COUNT(*) FROM test_questions WHERE test_id = ? AND chosen_index "
                                     "IS NOT NULL", (test_id,)).fetchone()[0]
                urow = c.execute("SELECT total_score, xp FROM users WHERE id = ?", (user_id,)).fetchone()
                return AnswerResult(
                    already_answered=already, is_correct=is_correct, points=points,
                    correct_display_index=correct_display, chosen_display_index=chosen_display,
                    correct_text=opts[row["correct_index"]], explanation=row["explanation"] or "",
                    test_score=tt["score"], correct_count=tt["correct_count"], wrong_count=tt["wrong_count"],
                    answered_count=answered, total=tt["total_questions"],
                    user_total_score=urow["total_score"],
                    is_last=answered >= tt["total_questions"], kind=tt["kind"])

            if row["chosen_index"] is not None:
                # Takroriy javob — ball BERILMAYDI.
                return result(True, bool(row["is_correct"]), 0, order.index(row["chosen_index"]), t)
            if t["status"] != "active":
                raise TestNotActive("Bu test yakunlangan")
            if not 0 <= display_index < len(order):
                raise QuizError("Noto'g'ri variant")

            chosen = order[display_index]
            is_correct = chosen == row["correct_index"]
            points = POINTS_PER_CORRECT if is_correct else POINTS_PER_WRONG
            ts = now()
            cur = c.execute(
                "UPDATE test_questions SET chosen_index = ?, is_correct = ?, points = ?, answered_at = ? "
                "WHERE test_id = ? AND position = ? AND chosen_index IS NULL",
                (chosen, int(is_correct), points, ts, test_id, position))
            if cur.rowcount == 0:  # parallel so'rov ulgurib qoldi
                return result(True, is_correct, 0, display_index, t)
            c.execute("UPDATE tests SET score = score + ?, correct_count = correct_count + ?, "
                      "wrong_count = wrong_count + ? WHERE id = ?",
                      (points, int(is_correct), int(not is_correct), test_id))
            # Ball va XP birga o'sadi (faqat birinchi javob uchun).
            c.execute("UPDATE users SET total_score = total_score + ?, total_correct = total_correct + ?, "
                      "total_answered = total_answered + 1, xp = xp + ?, updated_at = ? WHERE id = ?",
                      (points, int(is_correct), points if is_correct else 0, ts, user_id))
            if is_correct:
                c.execute("UPDATE mistakes SET resolved_at = ? WHERE user_id = ? AND question_id = ? "
                          "AND resolved_at IS NULL", (ts, user_id, row["question_id"]))
            else:
                c.execute(
                    "INSERT INTO mistakes (user_id, question_id, wrong_count, last_wrong_at) VALUES (?, ?, 1, ?) "
                    "ON CONFLICT(user_id, question_id) DO UPDATE SET wrong_count = wrong_count + 1, "
                    "last_wrong_at = excluded.last_wrong_at, resolved_at = NULL",
                    (user_id, row["question_id"], ts))
            t2 = c.execute("SELECT * FROM tests WHERE id = ?", (test_id,)).fetchone()
            return result(False, is_correct, points, display_index, t2)

    def finish_test(self, user_id: int, test_id: int) -> TestSummary:
        """Testni yakunlaydi (idempotent) va to'liq natijani qaytaradi."""
        row = self.db.one("SELECT * FROM tests WHERE id = ? AND user_id = ?", (test_id, user_id))
        if not row:
            raise QuizError("Test topilmadi")
        expired = self.is_expired(dict(row))
        self.db.execute(
            "UPDATE tests SET status = 'finished', finished_at = ? WHERE id = ? AND user_id = ? AND status = 'active'",
            (now(), test_id, user_id))
        # Streak (ketma-ket kunlar) — faqat test birinchi marta yakunlanganda.
        if row["status"] == "active":
            self._bump_streak(user_id)
        s = self.summary(user_id, test_id)
        s.expired = expired
        return s

    def _bump_streak(self, user_id: int) -> None:
        day = today_day()
        u = self.db.one("SELECT streak, last_day FROM users WHERE id = ?", (user_id,))
        if not u:
            return
        if u["last_day"] == day:
            return
        streak = (u["streak"] + 1) if u["last_day"] == day - 1 else 1
        self.db.execute("UPDATE users SET streak = ?, last_day = ? WHERE id = ?", (streak, day, user_id))

    def summary(self, user_id: int, test_id: int) -> TestSummary:
        t = self.db.one(
            "SELECT t.*, s.name subject, tp.name topic FROM tests t LEFT JOIN subjects s ON s.id = t.subject_id "
            "LEFT JOIN topics tp ON tp.id = t.topic_id WHERE t.id = ? AND t.user_id = ?", (test_id, user_id))
        if not t:
            raise QuizError("Test topilmadi")
        rows = self.db.all(
            "SELECT tq.position, tq.option_order, tq.chosen_index, tq.is_correct, q.text, q.options, "
            "       q.correct_index, q.explanation, tp.name topic "
            "FROM test_questions tq JOIN questions q ON q.id = tq.question_id JOIN topics tp ON tp.id = q.topic_id "
            "WHERE tq.test_id = ? ORDER BY tq.position", (test_id,))
        by_topic: dict[str, list[int]] = {}
        mistakes = []
        for r in rows:
            stat = by_topic.setdefault(r["topic"], [0, 0])
            stat[1] += 1
            if r["is_correct"]:
                stat[0] += 1
            elif r["chosen_index"] is not None:
                opts = json.loads(r["options"])
                mistakes.append({"position": r["position"], "text": r["text"], "chosen": opts[r["chosen_index"]],
                                 "correct": opts[r["correct_index"]], "explanation": r["explanation"] or "",
                                 "topic": r["topic"]})
        total = t["total_questions"]
        end = t["finished_at"] or now()
        urow = self.db.one("SELECT total_score, xp FROM users WHERE id = ?", (user_id,))
        return TestSummary(
            test_id=test_id, kind=t["kind"], subject=t["subject"], topic=t["topic"], level=t["level"],
            total=total, correct=t["correct_count"], wrong=t["wrong_count"],
            unanswered=total - t["correct_count"] - t["wrong_count"], score=t["score"],
            percent=round(100 * t["correct_count"] / total) if total else 0,
            duration_sec=max(0, end - t["started_at"]), user_total_score=urow["total_score"],
            by_topic=[(k, v[0], v[1]) for k, v in by_topic.items()], mistakes=mistakes,
            label=t["label"] if "label" in t.keys() else None,
            time_limit=t["time_limit"] if "time_limit" in t.keys() else None,
            user_xp=urow["xp"], user_level=self.level_of(urow["xp"]))

    # ------------------------------------------------------------ yutuqlar
    def check_achievements(self, user_id: int) -> list[dict]:
        """Yutuqlarni tekshiradi; yangi ochilganlarini qaytaradi (XP bir marta)."""
        for a in ACHIEVEMENTS:
            self.db.ensure_achievement(a["key"], a["name"], a["emoji"], a["desc"], a["xp"])
        have = self.db.achievements_of(user_id)
        st = self.db.one(
            "SELECT COUNT(*) n, SUM(CASE WHEN wrong_count = 0 AND correct_count = total_questions "
            "THEN 1 ELSE 0 END) perfect FROM tests WHERE user_id = ? AND status = 'finished' "
            "AND kind = 'normal' AND total_questions >= 10", (user_id,))
        combo = self.db.one(
            "SELECT COUNT(*) n FROM tests WHERE user_id = ? AND status = 'finished' AND combo IS NOT NULL",
            (user_id,))["n"]
        u = self.db.one("SELECT total_score, streak FROM users WHERE id = ?", (user_id,))
        daily = self.daily_progress(user_id)
        preds: dict[str, bool] = {
            "first_test": (st["n"] or 0) >= 1,
            "tests_10": (st["n"] or 0) >= 10,
            "tests_50": (st["n"] or 0) >= 50,
            "perfect": (st["perfect"] or 0) >= 1,
            "score_500": (u["total_score"] or 0) >= 500,
            "score_1000": (u["total_score"] or 0) >= 1000,
            "streak_3": (u["streak"] or 0) >= 3,
            "abit_done": combo >= 1,
            "daily_all": all(p >= t for p, t in daily.values()),
        }
        unlocked = []
        for key, ok in preds.items():
            if ok and key not in have and self.db.unlock_achievement(user_id, key):
                row = self.db.one("SELECT * FROM achievements WHERE key = ?", (key,))
                if row:
                    unlocked.append(dict(row))
        return unlocked

    # ------------------------------------------------------------ kunlik vazifalar
    def today_stats(self, user_id: int) -> dict:
        start = day_start(today_day())
        r = self.db.one(
            "SELECT COALESCE(SUM(tq.answered_at IS NOT NULL), 0) answered, "
            "       COALESCE(SUM(CASE WHEN tq.is_correct = 1 THEN 1 ELSE 0 END), 0) correct "
            "FROM test_questions tq JOIN tests t ON t.id = tq.test_id "
            "WHERE t.user_id = ? AND tq.answered_at >= ?", (user_id, start))
        tests = self.db.one(
            "SELECT COUNT(*) c FROM tests WHERE user_id = ? AND status = 'finished' AND finished_at >= ?",
            (user_id, start))["c"]
        return {"answered": r["answered"] or 0, "correct": r["correct"] or 0, "tests": tests}

    def daily_progress(self, user_id: int) -> dict[str, tuple[int, int]]:
        """{kalit: (joriy, maqsad)}"""
        st = self.today_stats(user_id)
        out = {}
        for key, _text, target in DAILY_TASKS:
            cur = {"answer10": st["answered"], "correct5": st["correct"], "test1": st["tests"]}[key]
            out[key] = (min(cur, target), target)
        return out

    def claim_daily(self, user_id: int, task: str) -> bool:
        """Vazifa bajarilgan bo'lsa bonus XP beradi. Takroriy False."""
        target = {k: t for k, _m, t in DAILY_TASKS}.get(task)
        if target is None:
            return False
        cur, _ = self.daily_progress(user_id)[task]
        if cur < target:
            return False
        return self.db.claim_daily(user_id, today_day(), task, DAILY_BONUS_XP)

    def daily_claimed(self, user_id: int) -> set[str]:
        return self.db.daily_claimed(user_id, today_day())
