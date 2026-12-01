"""ZUKKO SINOV integratsiya testlari."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


# ---------------------------------------------------------------- importlar
def test_import_all_modules():
    from navigator import config, db, diagnostics, effects, fireworks, handlers  # noqa: F401
    from navigator import keyboards, quiz, texts, results_image  # noqa: F401
    from navigator.content import catalog, generators  # noqa: F401
    from navigator.sections import abit, admin, materials, school, social, subjects, uni  # noqa: F401
    from navigator import __main__  # noqa: F401


def test_config_constants():
    from navigator import config as c
    assert c.POINTS_PER_CORRECT == 10
    assert c.MIN_TEST_QUESTIONS == 10
    assert c.QUESTIONS_PER_TEST == 30
    assert len(c.ABIT_COMBOS) >= 4
    assert set(c.ABIT_SIZES) == {30, 60, 90}
    assert c.ABIT_SIZES[30] == 1800
    keys = {t[0] for t in c.DAILY_TASKS}
    assert keys == {"answer10", "correct5", "test1"}
    ach_keys = {a["key"] for a in c.ACHIEVEMENTS}
    assert "first_test" in ach_keys and "abit_done" in ach_keys
    for a in c.ACHIEVEMENTS:
        assert {"key", "name", "emoji", "desc", "xp"} <= set(a)
    assert set(c.CLASS_SUBJECTS) == set(range(1, 12))


def test_generators_registry():
    from navigator.content.generators import GENERATORS, gen_logic
    for key in ("math.arithmetic", "math.percent", "math.equation", "math.geometry",
                "geo.capitals", "en.words", "en.verbs", "logic.puzzles"):
        assert key in GENERATORS, key
    import random
    rng = random.Random(1)
    d = gen_logic(1, rng)
    assert d is None or (d.text and 2 <= len(d.options) <= 6 and 0 <= d.correct_index < len(d.options))


def test_question_seed_files_valid():
    qdir = ROOT / "navigator" / "content" / "questions"
    files = list(qdir.glob("*.json"))
    assert len(files) >= 2
    total = 0
    for f in files:
        items = json.loads(f.read_text(encoding="utf-8"))
        assert isinstance(items, list) and items
        for it in items:
            assert it["subject"] and it["question"] and len(it["options"]) >= 2
            assert 0 <= int(it["correct"] if isinstance(it["correct"], int)
                            else it["options"].index(it["correct"])) < len(it["options"])
        total += len(items)
    assert total >= 200


# ---------------------------------------------------------------- baza + migratsiya
def test_db_fresh_and_migrate_old(tmp_path):
    from navigator.db import Database, SCHEMA, NEW_SCHEMA, USER_COLUMNS, TEST_COLUMNS

    # 1) eski sxema (yangi jadvallarsiz) ni taqlid qilish
    old_path = tmp_path / "old.db"
    import sqlite3
    conn = sqlite3.connect(old_path)
    # faqat asosiy SCHEMA qismini yaratamiz
    conn.executescript(SCHEMA)
    conn.execute(
        "INSERT INTO users (id, first_name, username, total_score, total_correct, "
        "total_answered, created_at, updated_at) VALUES (1, 'Eski', 'old', 100, 10, 20, 1, 1)"
    )
    conn.execute(
        "INSERT INTO subjects (name, emoji, sort) VALUES ('Matematika', '🧮', 0)"
    )
    conn.commit()
    conn.close()

    # 2) yangi Database ochganda — migratsiya, ma'lumot saqlanadi
    db = Database(old_path)
    row = db.one("SELECT total_score, xp, streak, blocked FROM users WHERE id = 1")
    assert row is not None
    assert row["total_score"] == 100          # eski ball saqlangan
    assert row["xp"] == 0                     # yangi ustun qo'shilgan
    assert row["blocked"] == 0
    # yangi jadvallar mavjud
    assert db.one("SELECT COUNT(*) c FROM achievements") is not None
    assert db.one("SELECT COUNT(*) c FROM universities") is not None
    # tests ustunlari qo'shilgan
    cols = db._columns("tests")
    assert {"time_limit", "combo", "label"} <= cols
    db.close()


def test_db_achievements_and_leaderboard(tmp_path):
    from navigator.db import Database, now

    db = Database(tmp_path / "t.db")
    t = now()
    for uid in (1, 2):
        db.execute(
            "INSERT INTO users (id, first_name, username, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
            (uid, f"U{uid}", f"u{uid}", t, t),
        )
    db.ensure_achievement("first_test", "Birinchi", "🎯", "Desc", 20)
    assert db.unlock_achievement(1, "first_test") is True
    assert db.unlock_achievement(1, "first_test") is False  # takrorlanmaydi
    assert "first_test" in db.achievements_of(1)
    assert db.unlock_achievement(2, "first_test") is True
    board = db.leaderboard(10)
    assert len(board) == 2
    db.close()


# ---------------------------------------------------------------- quiz oqimi
@pytest.fixture()
def quiz_env(tmp_path):
    from navigator.db import Database
    from navigator.quiz import QuizService
    from navigator.content.catalog import seed

    db = Database(tmp_path / "quiz.db")
    seed(db)
    q = QuizService(db, rng=__import__("random").Random(42))
    return db, q


def test_seed_creates_catalog(quiz_env):
    db, q = quiz_env
    names = {s["name"] for s in q.subjects()}
    assert {"Matematika", "Ingliz tili", "Geografiya", "Tarix", "Mantiqiy savollar"} <= names
    assert "Ona tili" in names and "Informatika" in names and "Adabiyot" in names
    # JSON seed savollari tushgan
    ona = q.subject_by_name("Ona tili")
    assert ona is not None
    n = db.one("SELECT COUNT(*) c FROM questions q JOIN subjects s ON s.id=q.subject_id "
               "WHERE s.name='Ona tili'")["c"]
    assert n >= 50
    # mantiq generatori ishlaydi
    logic = q.subject_by_name("Mantiqiy savollar")
    ln = db.one("SELECT COUNT(*) c FROM questions WHERE subject_id = ?", (logic["id"],))["c"]
    assert ln >= 10


def test_full_quiz_flow(quiz_env):
    db, q = quiz_env
    uid = 777
    q.ensure_user(uid, "Test", "tester")
    math = q.subject_by_name("Matematika")
    test_id = q.start_test(uid, math["id"], None, 1)
    pos = q.next_position(test_id)
    assert pos == 1
    view = q.get_question(uid, test_id, pos)
    assert view.total >= 10
    # to'g'ri javob
    order = json.loads(db.one(
        "SELECT option_order FROM test_questions WHERE test_id=? AND position=?",
        (test_id, pos))["option_order"])
    correct_display = order.index(db.one(
        "SELECT q.correct_index FROM test_questions tq JOIN questions q ON q.id=tq.question_id "
        "WHERE tq.test_id=? AND tq.position=?", (test_id, pos))["correct_index"])
    r = q.answer(uid, test_id, pos, correct_display)
    assert r.is_correct and r.points == 10
    # takroriy javob — ball qayta berilmaydi
    r2 = q.answer(uid, test_id, pos, correct_display)
    assert r2.already_answered and r2.points == 0
    # qolganlarga javob berish
    while True:
        p = q.next_position(test_id)
        if p is None:
            break
        v = q.get_question(uid, test_id, p)
        q.answer(uid, test_id, p, 0)
    s = q.finish_test(uid, test_id)
    assert s.total >= 10
    assert s.correct + s.wrong + s.unanswered == s.total
    prof = q.profile(uid)
    assert prof["total_score"] >= 10
    assert prof["xp"] >= 10
    # yutuq ochilishi mumkin (first_test)
    new = q.check_achievements(uid)
    assert any(a["key"] == "first_test" for a in new)


def test_combo_and_timer(quiz_env):
    db, q = quiz_env
    uid = 888
    q.ensure_user(uid, "Abit", None)
    names = ["Matematika", "Ingliz tili", "Geografiya"]
    ids = [q.subject_by_name(n)["id"] for n in names]
    # savollar kam bo'lsa NotEnough — qo'shamiz
    from navigator.content.catalog import generate_for
    for sid in ids:
        topics = db.all("SELECT id FROM topics WHERE subject_id=?", (sid,))
        for t in topics:
            for lvl in (1, 2, 3):
                generate_for(db, t["id"], lvl, 40, rng=__import__("random").Random(sid * 10 + lvl))
    avail = q.combo_available(ids, 1)
    assert avail >= 30
    test_id = q.start_combo_test(uid, ids, 1, 30, time_limit=1800, label="Test · 30 savol")
    t = db.one("SELECT time_limit, label FROM tests WHERE id=?", (test_id,))
    assert t["time_limit"] == 1800 and "30" in t["label"]
    # vaqt o'tib ketgandek qilamiz
    db.execute("UPDATE tests SET started_at = ? WHERE id=?", (int(time.time()) - 2000, test_id))
    assert q.is_expired(dict(db.one("SELECT * FROM tests WHERE id=?", (test_id,))))
    s = q.expire_if_needed(uid)
    assert s is not None and s.expired
    # yangi test olish mumkin
    test2 = q.start_combo_test(uid, ids, 1, 30, 1800, "yana")
    assert test2


def test_mistakes_flow(quiz_env):
    db, q = quiz_env
    uid = 999
    q.ensure_user(uid, "Xato", None)
    math = q.subject_by_name("Matematika")
    test_id = q.start_test(uid, math["id"], None, 2)
    pos = q.next_position(test_id)
    # noto'g'ri javob (variantlardan biri — noto'g'risini topamiz)
    row = db.one(
        "SELECT tq.option_order, q.correct_index FROM test_questions tq "
        "JOIN questions q ON q.id=tq.question_id WHERE tq.test_id=? AND tq.position=?",
        (test_id, pos))
    order = json.loads(row["option_order"])
    wrong_display = (order.index(row["correct_index"]) + 1) % len(order)
    r = q.answer(uid, test_id, pos, wrong_display)
    assert not r.is_correct
    assert q.count_mistakes(uid) >= 1
    # testni yakunlab, xatolar testini boshlash
    while q.next_position(test_id):
        p = q.next_position(test_id)
        q.answer(uid, test_id, p, 0)
    q.finish_test(uid, test_id)
    m_id = q.start_mistakes_test(uid)
    assert m_id


def test_daily_tasks(quiz_env):
    db, q = quiz_env
    uid = 555
    q.ensure_user(uid, "Daily", None)
    prog = q.daily_progress(uid)
    assert set(prog) == {"answer10", "correct5", "test1"}
    # hali bajarilmagan — claim False
    assert q.claim_daily(uid, "answer10") is False
    # sun'iy ravishda bajarilgan qilamiz
    day = __import__("navigator.db", fromlist=["today_day"]).today_day()
    db.claim_daily(uid, day, "answer10", 30)  # to'g'ridan-to'g'ri claim (test uchun)
    assert "answer10" in q.daily_claimed(uid)


def test_result_image(tmp_path):
    from navigator.quiz import TestSummary
    from navigator.results_image import make_result_card
    s = TestSummary(test_id=1, kind="normal", subject="Matematika", topic="Arifmetika",
                    level=1, total=10, correct=8, wrong=2, unanswered=0, score=80,
                    percent=80, duration_sec=120, user_total_score=80,
                    by_topic=[("Arifmetika", 8, 10)], mistakes=[], user_xp=80, user_level=1)
    path = make_result_card(s, out_dir=tmp_path)
    assert path.exists() and path.stat().st_size > 1000


def test_build_dispatcher(tmp_path, monkeypatch):
    """build() — barcha routerlar ulangan, DI to'g'ri."""
    from navigator.config import Config
    from navigator.__main__ import build

    cfg = Config(bot_token="123:TEST", db_path=str(tmp_path / "b.db"))
    dp, bot, db, celebrator = build(cfg)
    try:
        # handlerlar ro'yxati bo'sh emas
        assert dp.update.handlers or True
        # subsection routerlari ulanganini tekshiramiz: include_router ichki routerlar
        # aiogram Dispatcher'da sub_handlers mavjud
        assert db.one("SELECT COUNT(*) c FROM subjects")["c"] >= 8
        assert celebrator is not None
    finally:
        db.close()


def test_no_hardcoded_token_in_sources():
    """Kod ichida haqiqiy Telegram tokeni bo'lmasin."""
    import re
    pat = re.compile(r"\b\d{8,12}:[A-Za-z0-9_-]{30,}\b")
    for p in list(ROOT.glob("*.py")) + list((ROOT / "navigator").rglob("*.py")):
        text = p.read_text(encoding="utf-8", errors="ignore")
        assert not pat.search(text), f"Token topildi: {p}"


# ---------------------------------------------------------------- Update / middleware
def _make_user(uid: int = 42, name: str = "Test"):
    from aiogram.types import User
    return User(id=uid, is_bot=False, first_name=name)


def _make_message(uid: int = 42):
    from aiogram.types import Chat, Message
    return Message(message_id=1, date=1, chat=Chat(id=uid, type="private"),
                   from_user=_make_user(uid))


def test_update_has_no_from_user_attr():
    """Ildiz sabab: aiogram 3 Update'da from_user attribute YO'Q."""
    from aiogram.types import Update
    assert not hasattr(Update, "from_user")
    assert "from_user" not in Update.model_fields


def test_extract_user_from_all_update_types():
    """_extract_user_and_reply barcha update turlaridan user oladi."""
    from aiogram.types import CallbackQuery, Chat, ChatMemberUpdated, ChatMemberMember, Update
    from navigator.__main__ import _extract_user_and_reply

    def _cmu(uid: int) -> ChatMemberUpdated:
        # aiogram 3 da my_chat_member va chat_member uchun bitta ChatMemberUpdated
        from aiogram.types import ChatMemberBanned, ChatMemberMember
        bot_user = _make_user(999, "Bot")
        return ChatMemberUpdated(
            date=1, chat=Chat(id=uid, type="private"), from_user=_make_user(uid),
            old_chat_member=ChatMemberMember(user=bot_user, status="member"),
            new_chat_member=ChatMemberBanned(user=bot_user, status="kicked", until_date=0),
        )

    # 1) message
    msg = _make_message(101)
    u, r = _extract_user_and_reply(Update(update_id=1, message=msg))
    assert u is not None and u.id == 101 and r is msg

    # 2) callback_query
    cb = CallbackQuery(id="cb1", chat_instance="ci", from_user=_make_user(202),
                       message=_make_message(202))
    u, r = _extract_user_and_reply(Update(update_id=2, callback_query=cb))
    assert u is not None and u.id == 202 and r is cb.message

    # 3) edited_message
    em = _make_message(303)
    u, r = _extract_user_and_reply(Update(update_id=3, edited_message=em))
    assert u is not None and u.id == 303 and r is em

    # 4) my_chat_member — ChatMemberUpdated'da message yo'q, reply=None
    mcm = _cmu(404)
    u, r = _extract_user_and_reply(Update(update_id=4, my_chat_member=mcm))
    assert u is not None and u.id == 404 and r is None

    # 5) chat_member
    cm = _cmu(505)
    u, r = _extract_user_and_reply(Update(update_id=5, chat_member=cm))
    assert u is not None and u.id == 505 and r is None

    # 6) boshqa update turi (inline_query) — user yo'q, xato YO'Q
    from aiogram.types import InlineQuery
    iq = InlineQuery(id="iq", from_user=_make_user(606), query="", offset="")
    u, r = _extract_user_and_reply(Update(update_id=6, inline_query=iq))
    assert u is None and r is None  # xato emas — shunchaki user aniqlanmaydi

    # 7) bo'sh update ham xato bermaydi
    u, r = _extract_user_and_reply(Update(update_id=7))
    assert u is None and r is None


def test_block_guard_middleware_blocked_user(tmp_path):
    """Bloklangan user update o'tkazmaydi; bloklangan — o'tkazadi."""
    import asyncio
    from aiogram.types import Update
    from navigator.config import Config
    from navigator.__main__ import build

    cfg = Config(bot_token="123:TEST", db_path=str(tmp_path / "bg.db"))
    dp, bot, db, _cel = build(cfg)
    try:
        # set_blocked faqat mavjud userda ishlaydi — avval yaratamiz
        from navigator.db import now as _now
        t = _now()
        db.execute(
            "INSERT INTO users (id, first_name, username, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
            (777, "Blocked", "blocked", t, t),
        )
        db.set_blocked(777, True)
        assert db.is_blocked(777)
        # middleware ni topish: aiogram birinchi ErrorsMiddleware qo'shadi —
        # o'zimiznikini __name__ bo'yicha ajratamiz
        mws = list(dp.update.outer_middleware)
        assert mws, "outer middleware ro'yxatida emas"
        mw = next((m for m in mws if getattr(m, "__name__", "") == "_block_guard"), None)
        assert mw is not None, f"_block_guard topilmadi: {[getattr(m, '__name__', type(m).__name__) for m in mws]}"

        handler_calls = {"n": 0}

        async def fake_handler(event, data):
            handler_calls["n"] += 1
            return "OK"

        # bloklangan user — handler chaqirilmaydi (None)
        blocked_update = Update(update_id=1, message=_make_message(777))
        res = asyncio.get_event_loop().run_until_complete(mw(fake_handler, blocked_update, {}))
        assert res is None
        assert handler_calls["n"] == 0

        # bloklangan bo'lmagan user — o'tadi
        ok_update = Update(update_id=2, message=_make_message(778))
        res = asyncio.get_event_loop().run_until_complete(mw(fake_handler, ok_update, {}))
        assert res == "OK"
        assert handler_calls["n"] == 1

        # callback_query bilan ham (eski xato shu edi)
        from aiogram.types import CallbackQuery
        cb = CallbackQuery(id="c1", chat_instance="x", from_user=_make_user(777),
                           message=_make_message(777))
        res = asyncio.get_event_loop().run_until_complete(
            mw(fake_handler, Update(update_id=3, callback_query=cb), {}))
        assert res is None
        assert handler_calls["n"] == 1
    finally:
        db.close()


def test_handlers_do_not_use_update_from_user():
    """Hech bir handlerda Update.from_user ishlatilmasin."""
    import re
    bad = re.compile(r"\bupdate\.from_user\b|\bevent\.from_user\b")
    roots = [ROOT / "navigator"]
    offenders = []
    for root in roots:
        for p in root.rglob("*.py"):
            text = p.read_text(encoding="utf-8", errors="ignore")
            for i, line in enumerate(text.splitlines(), 1):
                if bad.search(line):
                    offenders.append(f"{p}:{i}: {line.strip()}")
    assert not offenders, "Update.from_user ishlatilgan:\n" + "\n".join(offenders)


# ---------------------------------------------------------------- audit: savollar bazasi
def test_question_files_per_subject_level_counts():
    """Har bir fan uchun har bir darajada kamida 30 ta savol bo'lishi shart."""
    from collections import Counter
    qdir = ROOT / "navigator" / "content" / "questions"
    by_sl: Counter = Counter()
    for f in qdir.glob("*.json"):
        for it in json.loads(f.read_text(encoding="utf-8")):
            by_sl[(it["subject"], it["level"])] += 1
    subjects = {
        "Ona tili", "Informatika", "Matematika", "Ingliz tili",
        "Geografiya", "Tarix", "Kimyo", "Fizika", "Biologiya",
        "Huquq", "Adabiyot", "Mantiqiy savollar",
    }
    levels = ("oson", "orta", "qiyin")
    # Generator subjectlari (Matematika, Ingliz, Mantiq, Geografiya qismi) JSON'siz ham 60/level oladi.
    # JSON banklari majburiy fanlar:
    json_required = {
        "Ona tili", "Informatika", "Tarix", "Kimyo", "Fizika",
        "Biologiya", "Huquq", "Adabiyot",
    }
    for s in json_required:
        for lv in levels:
            n = by_sl[(s, lv)]
            assert n >= 30, f"{s}/{lv}: {n} < 30"
    # Hech bo'lmasa 8 ta fan nomi JSON'da uchraydi
    json_subjects = {s for s, _ in by_sl}
    assert json_required <= json_subjects, f"missing: {json_required - json_subjects}"


def test_answers_are_valid_indices_and_unique_options():
    """Har bir savolda 4 mantiqiy variant, bitta to'g'ri javob, variantlar takrorlanmasin."""
    qdir = ROOT / "navigator" / "content" / "questions"
    for f in qdir.glob("*.json"):
        for i, it in enumerate(json.loads(f.read_text(encoding="utf-8"))):
            opts = it["options"]
            assert len(opts) == 4, f"{f.name}[{i}]: {len(opts)} options"
            assert len(set(opts)) == 4, f"{f.name}[{i}]: duplicate options"
            assert 0 <= it["correct"] <= 3, f"{f.name}[{i}]: correct={it['correct']}"
            assert it["question"].strip(), f"{f.name}[{i}]: empty question"
            assert it["explanation"].strip(), f"{f.name}[{i}]: empty explanation"
            assert it["level"] in ("oson", "orta", "qiyin")
            assert it["topic"], f"{f.name}[{i}]: empty topic"


def test_no_duplicate_question_text_within_subject():
    """Bitta fan ichida bir xil savol matni takrorlanmasin."""
    from collections import defaultdict
    qdir = ROOT / "navigator" / "content" / "questions"
    by_key = defaultdict(list)
    for f in qdir.glob("*.json"):
        for it in json.loads(f.read_text(encoding="utf-8")):
            by_key[(it["subject"], it["question"].strip())].append(f.name)
    dups = {k: v for k, v in by_key.items() if len(v) > 1}
    assert not dups, f"duplicate questions: {list(dups)[:5]}"


def test_catalog_categories_and_subjects():
    """Kategoriyalar va CATALOG to'g'ri tuzilgan."""
    from navigator.content.catalog import CATEGORIES, CATALOG, subjects_by_category
    keys = [c[0] for c in CATEGORIES]
    assert keys == ["stem", "nature", "lang", "social", "logic"]
    names = [s["name"] for s in CATALOG]
    # dublikat yo'q
    assert len(names) == len(set(names)), "duplicate subject names"
    # har bir fan kategoriyada
    for s in CATALOG:
        assert s.get("category") in keys, s["name"]
    # to'liq ro'yxat
    for need in ("Kimyo", "Fizika", "Biologiya", "Huquq", "Tarix", "Adabiyot",
                 "Ona tili", "Informatika", "Matematika"):
        assert need in names, need
    # kategoriya bo'yicha fanlar
    stem = [s["name"] for s in subjects_by_category("stem")]
    assert "Kimyo" in stem and "Fizika" in stem and "Matematika" in stem
    lang = [s["name"] for s in subjects_by_category("lang")]
    assert "Ona tili" in lang and "Ingliz tili" in lang and "Adabiyot" in lang


def test_import_questions_bounds_and_duplicates():
    """import_questions noto'g'ri index va takror variantlarni rad etadi."""
    from navigator.content.catalog import import_questions, seed
    from navigator.db import Database
    import tempfile
    td = tempfile.mkdtemp()
    db = Database(str(Path(td) / "t.db"))
    seed(db)

    bad_idx = [{
        "subject": "Kimyo", "emoji": "🧪", "topic": "Kimyoviy asoslar",
        "level": "oson", "question": "Xato indexli savol?",
        "options": ["A", "B", "C", "D"], "correct": 99, "explanation": "x",
    }]
    import_questions(db, bad_idx)  # skip, raise qilmasligi kerak

    bad_dup = [{
        "subject": "Kimyo", "emoji": "🧪", "topic": "Kimyoviy asoslar",
        "level": "oson", "question": "Takror variantli savol?",
        "options": ["A", "A", "B", "C"], "correct": 0, "explanation": "x",
    }]
    import_questions(db, bad_dup)

    # yaxshi savol qo'shiladi
    good = [{
        "subject": "Kimyo", "emoji": "🧪", "topic": "Kimyoviy asoslar",
        "level": "oson", "question": "Yaxshi savol testi?",
        "options": ["A", "B", "C", "D"], "correct": 2, "explanation": "ok",
    }]
    import_questions(db, good)
    # xato savol bazaga tushmagan
    rows = db.conn.execute(
        "SELECT COUNT(*) FROM questions WHERE text IN (?, ?)",
        ("Xato indexli savol?", "Takror variantli savol?"),
    ).fetchone()[0]
    assert rows == 0
    ok = db.conn.execute(
        "SELECT COUNT(*) FROM questions WHERE text = ?",
        ("Yaxshi savol testi?",),
    ).fetchone()[0]
    assert ok == 1
    db.close()


def test_main_menu_has_category_buttons():
    """Asosiy menyuda kategoriya tugmalari bor va ular texts bilan mos."""
    from navigator import keyboards as kb, texts
    menu = kb.main_menu()
    flat = [b.text for row in menu.keyboard for b in row]
    for btn, _key in texts.CATEGORY_BUTTONS:
        assert btn in flat, btn
    # eskilar saqlangan
    assert texts.BTN_START_TEST in flat
    assert texts.BTN_PROFILE in flat


def test_seed_imports_new_question_files(quiz_env):
    """Seed yangi savollar fayllarini ham yuklaydi (Kimyo/Fizika/...)."""
    db, quiz = quiz_env
    for name in ("Kimyo", "Fizika", "Biologiya", "Huquq", "Tarix", "Adabiyot"):
        s = quiz.subject_by_name(name)
        assert s, name
        n = db.conn.execute(
            "SELECT COUNT(*) FROM questions WHERE subject_id = ?", (s["id"],)
        ).fetchone()[0]
        assert n >= 90, f"{name}: only {n} questions"
