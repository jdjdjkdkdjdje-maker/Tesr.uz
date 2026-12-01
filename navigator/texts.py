"""Foydalanuvchiga ko'rsatiladigan matnlar (o'zbek tilida)."""
from __future__ import annotations

from datetime import datetime
from html import escape

from .config import (
    ACHIEVEMENT_XP,
    DAILY_BONUS_XP,
    DAILY_TASKS,
    LEVEL_XP,
    OPTION_LETTERS,
    POINTS_PER_CORRECT,
    XP_PER_CORRECT,
)
from .content.catalog import LEVELS
from .quiz import AnswerResult, QuestionView, TestSummary

# ------------------------------------------------------------------ tugmalar
BTN_START_TEST = "📝 Test ishlash"
BTN_SCHOOL = "📚 Maktab fanlari"
BTN_ABIT = "🎓 Abituriyentlar uchun"
BTN_UNI = "🏛 Universitet va institutlar"
BTN_MATERIALS = "📖 Darsliklar va qo'llanmalar"
BTN_EN = "🌍 Ingliz tili"
BTN_MATH = "🧮 Matematika"
BTN_GEO = "🌎 Geografiya"
BTN_HISTORY_SUBJ = "🏺 Tarix"
BTN_CHEM = "🧪 Kimyo"
BTN_PHYS = "⚛️ Fizika"
BTN_BIO = "🧬 Biologiya"
BTN_IT = "💻 Informatika va IT"
BTN_LANG = "🇺🇿 Ona tili va adabiyot"
BTN_LAW = "📜 Huquq va konstitutsiya"
BTN_LOGIC = "🧠 Mantiqiy savollar"
BTN_RATING = "🏆 Reyting va musobaqalar"
BTN_RESULTS = "📊 Mening natijalarim"
BTN_DAILY = "🎯 Kunlik vazifalar"
BTN_BONUS = "⭐ Bonus va yutuqlar"

BTN_MISTAKES = "🔁 Xatolarim ustida ishlash"
BTN_PROFILE = "👤 Profil"
BTN_HISTORY = "📜 Test tarixi"
BTN_HELP = "ℹ️ Yordam"
BTN_HOME = "🏠 Bosh menyu"

CORRECT_HEADLINE = f"🎉 Barakalla! To'g'ri javob! +{POINTS_PER_CORRECT} ball"
WRONG_HEADLINE = "🙂 Afsus, bu safar xato. To'g'ri javob:"

# Kategoriya tugmalari (reply-klavishatura) → kategoriya kaliti
BTN_CAT_STEM = "📐 Aniq fanlar"
BTN_CAT_NATURE = "🌿 Tabiat fanlari"
BTN_CAT_LANG = "🔤 Til va adabiyot"
BTN_CAT_SOCIAL = "🏛 Ijtimoiy fanlar"
BTN_CAT_LOGIC = "🧠 Mantiq va masalalar"

CATEGORY_BUTTONS: list[tuple[str, str]] = [
    (BTN_CAT_STEM, "stem"),
    (BTN_CAT_NATURE, "nature"),
    (BTN_CAT_LANG, "lang"),
    (BTN_CAT_SOCIAL, "social"),
    (BTN_CAT_LOGIC, "logic"),
]

# To'g'ridan-to'g'ri fan tugmalari (eski bog'liqlik saqlanadi)
SUBJECT_BUTTONS: list[tuple[str, str]] = [
    (BTN_MATH, "Matematika"),
    (BTN_PHYS, "Fizika"),
    (BTN_CHEM, "Kimyo"),
    (BTN_IT, "Informatika"),
    (BTN_BIO, "Biologiya"),
    (BTN_GEO, "Geografiya"),
    (BTN_EN, "Ingliz tili"),
    (BTN_LANG, "Ona tili"),  # maxsus handler: Ona tili + Adabiyot
    (BTN_HISTORY_SUBJ, "Tarix"),
    (BTN_LAW, "Huquq"),
    (BTN_LOGIC, "Mantiqiy savollar"),
]

CATEGORY_TITLES: dict[str, str] = {
    "stem": "📐 Aniq fanlar",
    "nature": "🌿 Tabiat fanlari",
    "lang": "🔤 Til va adabiyot",
    "social": "🏛 Ijtimoiy fanlar",
    "logic": "🧠 Mantiq va masalalar",
}


def e(s) -> str:
    return escape(str(s), quote=False)


def welcome(name: str) -> str:
    return (
        f"👋 Assalomu alaykum, <b>{e(name)}</b>!\n\n"
        "🧭 <b>ZUKKO SINOV</b> — maktab o'quvchilari, abituriyentlar va talabalar uchun "
        "katta ta'lim platformasi.\n\n"
        f"📝 Har bir to'g'ri javob — <b>+{POINTS_PER_CORRECT} ball</b> va <b>+{XP_PER_CORRECT} XP</b> 🎆\n"
        "📚 Maktab fanlari, abituriyentlik sinov testlari (30/60/90 savol, taymer bilan)\n"
        "🏛 Universitetlar va darsliklar ma'lumotlari\n"
        "🏆 Reyting, kunlik vazifalar va yutuqlar\n\n"
        "Pastdagi menyudan bo'limni tanlang yoki «📝 Test ishlash» ni bosing."
    )


HELP = (
    "ℹ️ <b>Qanday ishlaydi?</b>\n\n"
    "1️⃣ Bo'limni tanlang: maktab fanlari, abituriyentlar, fanlar, reyting...\n"
    "2️⃣ Fan → mavzu → darajani tanlang va testni boshlang.\n"
    "3️⃣ Har bir savolga faqat <b>bir marta</b> javob berish mumkin — "
    "ball faqat birinchi javob uchun hisoblanadi.\n"
    f"4️⃣ To'g'ri javob: <b>+{POINTS_PER_CORRECT}</b> ball va <b>+{XP_PER_CORRECT} XP</b> 🎆. "
    "Noto'g'ri: 0 ball, izoh va to'g'ri javob.\n"
    "5️⃣ Test oxirida batafsil natija: foiz, vaqt, mavzular bo'yicha tahlil va xatolar izohi.\n"
    "6️⃣ «🔁 Xatolarim ustida ishlash» — xato qilingan savollarni qayta ishlash.\n"
    "7️⃣ «🎯 Kunlik vazifalar»ni bajarib bonus XP to'plang, «⭐ Bonus va yutuqlar»da darajangizni ko'ring.\n\n"
    "Buyruqlar: /start, /test, /profile, /history, /mistakes, /rating, /result, /daily, /help"
)


def level_name(level: int | None) -> str:
    return LEVELS.get(level or 0, "🎲 Aralash")


def progress_bar(done: int, total: int, width: int = 10) -> str:
    filled = round(width * done / total) if total else 0
    return "▰" * filled + "▱" * (width - filled)


def score_line(score: int, correct: int, wrong: int, answered: int, total: int) -> str:
    return f"⭐ Ball: <b>{score}</b>  ·  ✅ {correct}  ·  ❌ {wrong}  ·  {answered}/{total}"


def mmss(sec: int) -> str:
    sec = max(0, int(sec))
    m, s = divmod(sec, 60)
    return f"{m:02d}:{s:02d}"


def question_text(q: QuestionView) -> str:
    title = "🔁 Xatolar ustida ishlash" if q.kind == "mistakes" else f"{e(q.subject)} › {e(q.topic)}"
    lines = [
        f"📝 <b>Savol {q.position}/{q.total}</b>  ·  {title}  ·  {level_name(q.level)}",
        f"{progress_bar(q.position - 1, q.total)}",
        score_line(q.score, q.correct_count, q.wrong_count, q.correct_count + q.wrong_count, q.total),
    ]
    if q.time_left is not None:
        lines.append(f"⏳ <b>Qolgan vaqt:</b> {mmss(q.time_left)}")
    lines += ["", f"<b>{e(q.text)}</b>", ""]
    lines += [f"<b>{OPTION_LETTERS[i]})</b> {e(opt)}" for i, opt in enumerate(q.options)]
    return "\n".join(lines)


def answered_question_text(q: QuestionView, r: AnswerResult) -> str:
    """Javob berilgandan keyin savol xabari (tugmalarsiz) qanday ko'rinishi."""
    title = "🔁 Xatolar ustida ishlash" if q.kind == "mistakes" else f"{e(q.subject)} › {e(q.topic)}"
    lines = [f"📝 <b>Savol {q.position}/{q.total}</b>  ·  {title}  ·  {level_name(q.level)}", "",
             f"<b>{e(q.text)}</b>", ""]
    for i, opt in enumerate(q.options):
        mark = ""
        if i == r.correct_display_index:
            mark = " ✅"
        elif i == r.chosen_display_index:
            mark = " ❌"
        lines.append(f"<b>{OPTION_LETTERS[i]})</b> {e(opt)}{mark}")
    lines.append("")
    lines.append(f"Sizning javobingiz: <b>{OPTION_LETTERS[r.chosen_display_index]}</b>"
                 + (" — to'g'ri 🎉" if r.is_correct else " — xato"))
    return "\n".join(lines)


def correct_feedback(r: AnswerResult) -> str:
    return (f"<b>{CORRECT_HEADLINE}</b>\n🎆🎉🥳\n\n"
            + score_line(r.test_score, r.correct_count, r.wrong_count, r.answered_count, r.total)
            + f"\n🏅 Umumiy ballingiz: <b>{r.user_total_score}</b>")


def wrong_feedback(r: AnswerResult) -> str:
    letter = OPTION_LETTERS[r.correct_display_index]
    lines = [f"{WRONG_HEADLINE} <b>{letter}) {e(r.correct_text)}</b>"]
    if r.explanation:
        lines.append(f"\n💡 <b>Izoh:</b> {e(r.explanation)}")
    if r.kind == "mistakes":
        lines.append("\n📌 Bu savol «Xatolarim ustida ishlash» ro'yxatida qoladi — keyinroq yana urinib ko'ring.")
    else:
        lines.append("\n📌 Savol «🔁 Xatolarim ustida ishlash» bo'limiga qo'shildi.")
    lines.append("Ball ayirilmadi — davom etamiz! 💪\n")
    lines.append(score_line(r.test_score, r.correct_count, r.wrong_count, r.answered_count, r.total))
    return "\n".join(lines)


def encouragement(correct: int, total: int) -> str:
    """Faqat rag'batlantirish uchun."""
    if total <= 0:
        return ""
    if correct * 10 >= total * 9:
        return "🏆 Ajoyib natija! Siz juda yaxshi tayyorlangansiz!"
    if correct * 10 >= total * 7:
        return "🎉 Juda yaxshi! Yana ozgina mashq qiling!"
    if correct * 10 >= total * 5:
        return "💪 Yaxshi harakat! Xatolar ustida ishlashni davom ettiring!"
    return "📚 Tushkunlikka tushmang! Mavzularni qayta o'rganib, yana urinib ko'ring!"


def duration(sec: int) -> str:
    h, rem = divmod(int(sec), 3600)
    m, s = divmod(rem, 60)
    parts = []
    if h:
        parts.append(f"{h} soat")
    if h or m:
        parts.append(f"{m} daqiqa")
    parts.append(f"{s} soniya")
    return " ".join(parts)


def summary_text(s: TestSummary) -> str:
    if s.label:
        title = "🎓 Sinov testi yakunlandi!"
        scope = e(s.label)
        if s.expired:
            title = "⏱ <b>Vaqt tugadi!</b> Test yakunlandi."
    elif s.kind == "mistakes":
        title = "🔁 Xatolar ustida ishlash yakunlandi!"
        scope = "Xato qilingan savollar"
    else:
        title = "🏁 Test yakunlandi!"
        scope = f"{e(s.subject)} › {e(s.topic or '🎲 Aralash (barcha mavzular)')} · {level_name(s.level)}"
    lines = [
        f"<b>{title}</b>",
        scope,
        "",
        f"📋 Jami savollar: <b>{s.total} ta</b>",
        f"✅ To'g'ri javoblar: <b>{s.correct}</b>",
        f"❌ Noto'g'ri javoblar: <b>{s.wrong}</b>",
    ]
    if s.unanswered:
        lines.append(f"⏭ Javob berilmagan: <b>{s.unanswered}</b>")
    lines += [
        f"⭐ To'plangan ball: <b>{s.score}</b>",
        f"📊 Natija: <b>{s.percent}%</b>  {progress_bar(s.correct, s.total)}",
        f"⏱ Davomiylik: <b>{duration(s.duration_sec)}</b>",
    ]
    if s.time_limit:
        lines.append(f"⏳ Test limiti: <b>{duration(s.time_limit)}</b>"
                     + (" — vaqt tugadi" if s.expired else ""))
    lines += [
        f"🏅 Umumiy ballingiz: <b>{s.user_total_score}</b>",
        f"✨ XP: <b>{s.user_xp}</b> · Daraja: <b>{s.user_level}</b>",
        "",
        f"<b>{encouragement(s.correct, s.total)}</b>",
    ]
    if s.by_topic:
        lines += ["", "📚 <b>Mavzular bo'yicha natija:</b>"]
        for topic, ok, n in s.by_topic:
            pct = round(100 * ok / n) if n else 0
            icon = "🟢" if pct >= 80 else "🟡" if pct >= 50 else "🔴"
            lines.append(f"{icon} {e(topic)}: {ok}/{n} ({pct}%)")
    return "\n".join(lines)


def mistakes_blocks(s: TestSummary) -> list[str]:
    """Xato qilingan savollar va izohlar (bir nechta xabarga bo'linadi)."""
    if not s.mistakes:
        return ["🌟 <b>Bironta ham xato yo'q!</b> Zo'r natija! 🎆"] if s.correct == s.total else []
    items = []
    for m in s.mistakes:
        block = (f"<b>{m['position']}. {e(m['text'])}</b>\n"
                 f"   ❌ Sizning javobingiz: {e(m['chosen'])}\n"
                 f"   ✅ To'g'ri javob: {e(m['correct'])}")
        if m["explanation"]:
            block += f"\n   💡 {e(m['explanation'])}"
        items.append(block)
    return chunk_messages("🧐 <b>Xato qilingan savollar va izohlar:</b>", items)


def chunk_messages(header: str, items: list[str], limit: int = 3800) -> list[str]:
    out, cur = [], header
    for it in items:
        if len(cur) + len(it) + 2 > limit:
            out.append(cur)
            cur = it
        else:
            cur += "\n\n" + it
    out.append(cur)
    return out


def not_enough_text(available: int, required: int, subject: str, topic: str | None, level: int,
                    can_generate: bool) -> str:
    lines = [
        "⚠️ <b>Savollar yetarli emas</b>",
        "",
        f"{e(subject)} › {e(topic or 'Aralash')} · {level_name(level)} bo'limida hozircha "
        f"<b>{available} ta</b> noyob savol bor, test uchun esa kamida <b>{required} ta</b> kerak.",
        "",
        "Testlar sifati uchun savollarni takrorlab to'ldirmaymiz.",
    ]
    if can_generate:
        lines.append("\n🤖 «Yangi savollar yaratish» tugmasini bosing — bot bu mavzu uchun yangi noyob savollar yaratadi.")
    lines.append("📥 Yoki «Bazani to'ldirish» orqali yangi savollar qo'shing (adminlar JSON fayl yuborishi mumkin).")
    lines.append("🔙 Yoki boshqa mavzu/darajani tanlang.")
    return "\n".join(lines)


IMPORT_HELP = (
    "📥 <b>Bazani to'ldirish</b>\n\n"
    "Admin quyidagi formatdagi <b>.json</b> faylni <code>/import</code> izohi bilan yuborishi mumkin:\n\n"
    "<pre>[\n  {\"subject\": \"Tarix\", \"topic\": \"O'zbekiston tarixi\",\n"
    "   \"level\": \"oson\", \"question\": \"Savol matni?\",\n"
    "   \"options\": [\"A\", \"B\", \"C\", \"D\"], \"correct\": 0,\n"
    "   \"explanation\": \"Qisqa izoh\"}\n]</pre>\n\n"
    "• <code>level</code>: oson / o'rta / qiyin\n"
    "• <code>correct</code>: to'g'ri variant indeksi (0 dan) yoki matni\n"
    "• Dublikat savollar avtomatik o'tkazib yuboriladi."
)


def profile_text(p: dict) -> str:
    acc = round(100 * p["total_correct"] / p["total_answered"]) if p["total_answered"] else 0
    goal = f"\n🎯 Maqsad: <b>{e(p['goal'])}</b>" if p.get("goal") else ""
    cls = f"\n🏫 Sinf: <b>{p['class_no']}-sinf</b>" if p.get("class_no") else ""
    return (
        f"👤 <b>{e(p['name'])}</b>  (ID: <code>{p.get('user_id', '')}</code>)\n\n"
        f"🏅 Umumiy ball: <b>{p['total_score']}</b>\n"
        f"✨ XP: <b>{p['xp']}</b> · 📈 Daraja: <b>{p['level']}</b> "
        f"({progress_bar(p['xp'] % 500, 500, 8)} {p['xp'] % 500}/500)\n"
        f"🔥 Streak: <b>{p['streak']} kun</b>\n"
        f"🥇 Reyting: <b>{p['rank']}-o'rin</b> ({p['users']} ta foydalanuvchi orasida)\n"
        f"📝 Yakunlangan testlar: <b>{p['tests_finished']}</b>\n"
        f"✅ To'g'ri javoblar: <b>{p['total_correct']}</b> / {p['total_answered']} ({acc}%)\n"
        f"🏆 Eng yaxshi natija: <b>{p['best_correct']}/30</b>\n"
        f"⭐ Yutuqlar: <b>{p['achievements']}/{p['achievements_total']}</b>\n"
        f"🔁 Ishlanmagan xatolar: <b>{p['open_mistakes']}</b>"
        f"{cls}{goal}"
    )


def history_text(items: list[dict]) -> str:
    if not items:
        return "📜 Hali yakunlangan testlar yo'q. «📝 Test ishlash» bilan boshlang!"
    lines = ["📜 <b>Oxirgi testlaringiz:</b>", ""]
    for t in items:
        date = datetime.fromtimestamp(t["started_at"]).strftime("%d.%m.%Y %H:%M")
        if t.get("label"):
            scope = f"🎓 {e(t['label'])}"
        elif t["kind"] == "mistakes":
            scope = "🔁 Xatolar ustida ishlash"
        else:
            scope = f"{e(t['subject'])} › {e(t['topic'] or 'Aralash')} · {level_name(t['level'])}"
        pct = round(100 * t["correct_count"] / t["total_questions"]) if t["total_questions"] else 0
        dur = duration((t["finished_at"] or t["started_at"]) - t["started_at"])
        lines.append(f"#{t['id']} · {date}\n{scope}\n✅ {t['correct_count']}/{t['total_questions']} · "
                     f"⭐ {t['score']} ball · {pct}% · ⏱ {dur}\n")
    return "\n".join(lines)


# ================================================================== yangi bo'limlar
def section_home(name: str, desc: str) -> str:
    return f"<b>{name}</b>\n\n{desc}"


SCHOOL_INTRO = (
    "📚 <b>Maktab fanlari</b>\n\n"
    "1–11-sinfni tanlang, so'ng fan → mavzu → daraja ketma-ketligida testni boshlang.\n\n"
    "Savollar doimiy yangilanib boradi. Omad! 🍀"
)


def school_class_text(class_no: int, subjects: list[dict]) -> str:
    names = " · ".join(f"{s['emoji']} {e(s['name'])}" for s in subjects)
    return (f"🏫 <b>{class_no}-sinf</b>\n\n"
            f"Bu sinfda quyidagi fanlar mavjud:\n{names}\n\n"
            "Fanni tanlang — mavzular ro'yxati ochiladi.")


ABIT_INTRO = (
    "🎓 <b>Abituriyentlar uchun</b>\n\n"
    "Kirish imtihonlariga tayyorgarlik uchun bo'lim:\n\n"
    "• 📋 <b>Majburiy fanlar</b> — haqiqiy qabul tartibi haqida ma'lumot\n"
    "• 📚 <b>Fan majmuasini tanlash</b> — yo'nalish bo'yicha 3 fan bilan test\n"
    "• ⏱ <b>Sinov testlari</b> — 30 / 60 / 90 savol, umumiy taymer bilan\n"
    "• 🏆 <b>Abituriyent reytingi</b> — boshqalar bilan raqobat\n\n"
    "Har bir savolga o'rtacha 1 daqiqa beriladi. Tayyormisiz? 💪"
)

ABIT_MANDATORY = (
    "📋 <b>Majburiy fanlar</b>\n\n"
    "O'zbekiston oliy ta'lim muassasalariga kirish imtihonlarida "
    "<b>Ona tili</b> va <b>Matematika</b> ko'pchilik yo'nalishlarda majburiy fan sifatida "
    "belgilanadi.\n\n"
    "Aniq fanlar majmuasi har yili O'zbekiston Respublikasi Vazirlar Mahkamasi qarori bilan "
    "e'lon qilinadi va tanlangan yo'nalishga qarab farq qiladi.\n\n"
    "⚠️ Bu bo'limdagi ma'lumotlar o'quv yili uchun rasmiy qabul qoidalarini kutilayotgan "
    "holda umumiy ma'lumot sifatida beriladi. Aniq majmuani "
    "<b>ta'lim vazirligi rasmiy e'lonlarida</b> tekshiring.\n\n"
    "Tayyorgarlik uchun «📚 Fan majmuasini tanlash» tugmasini bosing."
)


def abit_combo_text(combo: dict, available: int, level: int) -> str:
    subs = " + ".join(e(s) for s in combo["subjects"])
    return (f"🎓 <b>{e(combo['name'])}</b>\n\n"
            f"Fanlar: <b>{subs}</b>\n"
            f"Daraja: {level_name(level)}\n"
            f" bazada: <b>{available} ta</b> savol\n\n"
            "Test hajmini tanlang:")


ABIT_SIZE_TEXT = (
    "⏱ <b>Sinov testi</b>\n\n"
    "Qaysi hajmda ishlaysiz?\n\n"
    "• <b>30 savol</b> — 30 daqiqa\n"
    "• <b>60 savol</b> — 60 daqiqa\n"
    "• <b>90 savol</b> — 90 daqiqa\n\n"
    "Umumiy taymer har bir savolda ko'rsatiladi. Vaqt tugasa test avtomatik yakunlanadi."
)


def abit_not_enough(available: int, required: int) -> str:
    return (f"⚠️ <b>Savollar yetarli emas</b>\n\n"
            f"Bazada shu darajada <b>{available} ta</b> savol bor, "
            f"test uchun esa aynan <b>{required} ta</b> kerak.\n\n"
            "Boshqa darajani tanlang yoki admin orqali savollar qo'shing.")


UNI_INTRO = (
    "🏛 <b>Universitet va institutlar</b>\n\n"
    "O'zbekiston oliy ta'lim muassasalari ro'yxati, yo'nalishlar va qabul haqida ma'lumot.\n\n"
    "⚠️ Kontrakt narxlari va kirish ballari tasdiqlanmagan holda ko'rsatilmaydi — "
    "ularni faqat rasmiy manbalar va admin panelida kiritilgan ma'lumotlar orqali toping.\n\n"
    "Bo'limni tanlang:"
)


def uni_detail(u: dict) -> str:
    lines = [f"🏛 <b>{e(u['name'])}</b>", "",
             f"📍 Shahar: <b>{e(u['city'] or '—')}</b>",
             f"🏢 Turi: <b>{e(u['kind'])}</b>"]
    if u.get("description"):
        lines += ["", e(u["description"])]
    dcount = u.get("dcount", 0)
    lines += ["", f"📚 Yo'nalishlar: <b>{dcount} ta</b>" if dcount else
              "📚 Yo'nalishlar hozircha kiritilmagan (admin panelida qo'shiladi).",
              "", "Pastdan yo'nalishni tanlang." if dcount else ""]
    return "\n".join(x for x in lines if x is not None)


def dir_detail(d: dict) -> str:
    forms = e(d["forms"]) or "—"
    entrance = e(d["entrance"]) or "ma'lumot kiritilmagan"
    lines = [f"📚 <b>{e(d['name'])}</b>",
             f"🏛 {e(d['uni'])}", ""]
    lines.append(f"🎓 Ta'lim shakli: <b>{forms}</b>")
    lines.append(f"📝 Kirish fanlari: <b>{entrance}</b>")
    if d.get("description"):
        lines += ["", e(d["description"])]
    lines += ["", "ℹ️ Qabul narxi va ballari bo'yicha ma'lumot rasmiy e'lonlarda e'lon qilinadi."]
    return "\n".join(lines)


MATERIALS_INTRO = (
    "📖 <b>Darsliklar va qo'llanmalar</b>\n\n"
    "Sinfni tanlang — o'sha sinf uchun asosiy darsliklar ro'yxati chiqadi.\n\n"
    "ℹ️ Darsliklar ro'yxati O'zbekiston Respublikasi maktab ta'limi davlat umumiy "
    "standartiga muvofiq tuzilgan. Aniq nashrlar va narxlar maktab kutubxonalari hamda "
    "rasmiy nashriyotlarida aniqlanadi."
)

# sinf → darsliklar ro'yxati
MATERIALS: dict[int, list[str]] = {
    1: ["O'zbek tili (lotin alifbosi)", "Matematika", "Atrofimizdagi dunyo", "Ingliz tili"],
    2: ["O'zbek tili", "Matematika", "Atrofimizdagi dunyo", "Ingliz tili"],
    3: ["O'zbek tili", "Matematika", "Tabiat atrofimizda", "Ingliz tili", "Musika", "Rasm va mehnat"],
    4: ["O'zbek tili", "Matematika", "Tabiat atrofimizda", "Ingliz tili", "Tarix (vodiy tarihi)"],
    5: ["O'zbek tili va adabiyot", "Matematika", "Ingliz tili", "Tarix", "Biologiya", "Informatika"],
    6: ["O'zbek tili va adabiyot", "Matematika", "Ingliz tili", "Tarix", "Geografiya", "Biologiya"],
    7: ["O'zbek tili va adabiyot", "Algebra", "Geometriya", "Ingliz tili", "Tarix", "Fizika", "Biologiya"],
    8: ["O'zbek tili va adabiyot", "Algebra", "Geometriya", "Ingliz tili", "Tarix", "Fizika",
        "Kimyo", "Biologiya"],
    9: ["O'zbek tili va adabiyot", "Algebra", "Geometriya", "Ingliz tili", "Tarix", "Geografiya",
        "Fizika", "Kimyo", "Biologiya"],
    10: ["O'zbek tili va adabiyot", "Algebra", "Geometriya", "Ingliz tili", "Tarix", "Fizika",
         "Kimyo", "Biologiya", "Huquq asoslari"],
    11: ["O'zbek tili va adabiyot", "Algebra", "Geometriya", "Ingliz tili", "Tarix", "Fizika",
         "Kimyo", "Biologiya", "Huquq asoslari"],
}


def materials_text(class_no: int) -> str:
    books = MATERIALS.get(class_no, [])
    lines = [f"📖 <b>{class_no}-sinf darsliklari</b>", ""]
    lines += [f"• {e(b)}" for b in books]
    lines += ["", "ℹ️ Aniq nashr va narxlar maktabingiz kutubxonasi hamda rasmiy nashriyotlarda."]
    return "\n".join(lines)


def rating_text(rows: list[dict], me: dict | None, period: str = "Umumiy") -> str:
    lines = [f"🏆 <b>Reyting va musobaqalar</b> ({period})", ""]
    if not rows:
        lines.append("Hali reydat yo'q — birinchi bo'ling! 💪")
    medals = ["🥇", "🥈", "🥉"]
    for i, r in enumerate(rows):
        name = e(r["first_name"] or r["username"] or str(r["id"]))
        mark = medals[i] if i < 3 else f"{i + 1}."
        streak = f" 🔥{r['streak']}" if r.get("streak") else ""
        lines.append(f"{mark} {name} — ⭐ {r['total_score']} · ✨ {r['xp']} XP{streak}")
    if me:
        lines += ["", f"👉 Siz: <b>{me['rank']}-o'rin</b> · ⭐ {me['total_score']} ball · ✨ {me['xp']} XP"]
    return "\n".join(lines)


def results_text(p: dict, today: dict) -> str:
    acc = round(100 * p["total_correct"] / p["total_answered"]) if p["total_answered"] else 0
    return (
        "📊 <b>Mening natijalarim</b>\n\n"
        f"🏅 Umumiy ball: <b>{p['total_score']}</b>\n"
        f"✨ XP: <b>{p['xp']}</b> · 📈 Daraja: <b>{p['level']}</b>\n"
        f"📝 Yakunlangan testlar: <b>{p['tests_finished']}</b>\n"
        f"✅ To'g'ri: <b>{p['total_correct']}</b> / {p['total_answered']} ({acc}%)\n"
        f"🏆 Eng yaxshi natija: <b>{p['best_correct']}/30</b>\n"
        f"🥇 Reyting: <b>{p['rank']}-o'rin</b>\n"
        f"🔁 Ishlanmagan xatolar: <b>{p['open_mistakes']}</b>\n\n"
        f"📅 <b>Bugun:</b> {today['answered']} ta javob · {today['correct']} ta to'g'ri · "
        f"{today['tests']} ta test\n\n"
        "Natijangiz quyidagi grafikda 👇"
    )


def daily_text(progress: dict[str, tuple[int, int]], claimed: set[str]) -> str:
    lines = ["🎯 <b>Kunlik vazifalar</b>", "",
             "Vazifani bajaring va bonus XP to'plang!", ""]
    texts_map = {k: t for k, t, _ in DAILY_TASKS}
    for key, (cur, target) in progress.items():
        done = cur >= target
        mark = "✅" if key in claimed else ("🟢" if done else "⬜")
        lines.append(f"{mark} <b>{texts_map[key]}</b>")
        lines.append(f"   {progress_bar(cur, target, 8)} {cur}/{target}"
                     + (" — da'vo qilindi" if key in claimed else
                        (" — +bonus!" if done else "")))
    lines += ["", f"💎 Har bir bajarilgan vazifa: <b>+{DAILY_BONUS_XP} XP</b>",
              "Vazifalar har kuni 00:00 da yangilanadi."]
    return "\n".join(lines)


def achievements_text(unlocked_keys: set[str], all_ach: list[dict], p: dict) -> str:
    lines = ["⭐ <b>Bonus va yutuqlar</b>", "",
             f"📈 Daraja: <b>{p['level']}</b> · ✨ XP: <b>{p['xp']}</b> "
             f"({progress_bar(p['xp'] % 500, 500, 8)} {p['xp'] % 500}/500 keyingi darajagacha)",
             f"🔥 Streak: <b>{p['streak']} kun</b>",
             f"🏅 Yutuqlar: <b>{len(unlocked_keys)}/{len(all_ach)}</b>", ""]
    for a in all_ach:
        got = a["key"] in unlocked_keys
        mark = "✅" if got else "🔒"
        lines.append(f"{mark} {a['emoji']} <b>{e(a['name'])}</b> — {e(a['description'])} "
                     f"(+{a['xp']} XP)")
    lines += ["", "Yutuq ochilganda XP avtomatik qo'shiladi! 🎉"]
    return "\n".join(lines)


def achievements_message(achs: list[dict]) -> str:
    lines = ["🎉 <b>Yangi yutuq ochildi!</b>", ""]
    for a in achs:
        lines.append(f"{a['emoji']} <b>{e(a['name'])}</b> — {e(a['description'])} (+{a['xp']} XP)")
    return "\n".join(lines)


def goal_text(goal: str, class_no: int) -> str:
    return (f"🎯 <b>Ta'lim maqsadingiz</b>\n\n"
            f"Maqsad: <b>{e(goal) or 'tanlanmagan'}</b>\n"
            f"Sinf: <b>{class_no or '—'}</b>\n\n"
            "Maqsadni tanlang — natijalar shunga mos tahlil qilinadi.")


# ------------------------------------------------------------------ admin
ADMIN_PANEL = (
    "🛠 <b>Admin panel</b>\n\n"
    "👤 Foydalanuvchilar: <b>{users}</b> (bugun faol: {active_today})\n"
    "📝 Yakunlangan testlar: <b>{tests}</b>\n"
    "📚 Savollar: <b>{questions}</b> · Fanlar: <b>{subjects}</b>\n"
    "💬 Jami javoblar: <b>{answers}</b>\n\n"
    "Amalni tanlang:"
)


def admin_qadded(subject: str, topic: str, level: int) -> str:
    return f"✅ Savol qo'shildi: {e(subject)} › {e(topic)} · {level_name(level)}"


ADMIN_NEED_ADMIN = "⛔ Bu buyruq faqat admin uchun."
ADMIN_BLOCKED_OK = "🚫 Foydalanuvchi bloklandi: {uid}"
ADMIN_UNBLOCKED_OK = "✅ Foydalanuvchi ochildi: {uid}"
ADMIN_BROADCAST_DONE = "📨 Xabar {n} ta foydalanuvchiga yuborildi."
ADMIN_QDELETED = "🗑 Savol o'chirildi: #{qid}"
ADMIN_QNOTFOUND = "❌ Savol topilmadi: #{qid}"

BLOCKED_NOTICE = "⛔ Siz admin tomonidan bloklangansiz. Savol uchun murojaat qiling."

TIME_UP_NOTICE = "⏱ <b>Vaqt tugadi!</b> Test yakunlandi — natijalar quyida 👇"
