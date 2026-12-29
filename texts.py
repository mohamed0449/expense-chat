"""Every sentence the app itself says to a technician, in both languages."""

ARABIC, ENGLISH = "العربية", "English"

TEXTS = {
    ENGLISH: {
        "title": "Send an expense",
        "intro": "Write what you paid, attach a photo of the receipt, or both.",
        "name": "Your name",
        "name_first": "Write your name on the left first, so finance knows who to pay back.",
        "input": "For example: paid 120 for fuel",
        "reading": "Reading your message...",
        "retrying": "The service isn't answering. Trying again ({attempt} of {tries})...",
        "try_again": "Try again",
        "open_questions": "Not saved yet. I need an answer from you:",
        "saved": "✅ Saved:",
        "asking": "❓ Not saved yet. I need an answer:",
        "used_today": "no date given, so I used the day of the message",
        "ask_amount": "How much did you pay? Please write the amount in digits.",
        "ask_confirm": "I understood {amount} {currency}. Is that right? Write yes, or the correct amount.",
        "nothing": "I found no expense in this message, so nothing was saved. "
                   "Write what you bought and how much you paid.",
        "change": "⚠️ I can't change an expense that is already saved. "
                  "I passed your message to finance, and they will correct it.",
        "duplicate": "⚠️ This photo was already saved before, so I saved nothing from this message. "
                     "If it's a different expense, send it again without that photo.",
        "fail_busy": "NOT saved: the service didn't answer after several tries. "
                     "Your message is kept. Press \"Try again\" in a few minutes.",
        "fail_setup": "NOT saved: the app has a settings problem, for example the API key. "
                      "Your message is kept. Please tell finance.",
        "fail_reading": "NOT saved: I couldn't read this message properly. "
                        "Your message is kept. Press \"Try again\", or write it in another way.",
        "fail_photo": "NOT saved: I couldn't open the photo. Please take it again and send it as JPG or PNG.",
        "fail_unknown": "NOT saved: something went wrong in the app. "
                        "Your message is kept. Press \"Try again\", and tell finance if it happens again.",
        "unfinished": "NOT saved: reading this message was interrupted. Press \"Try again\".",
        "not_kept": "NOT saved, and your message could NOT be kept. "
                    "Keep the receipt, send it again later, and tell finance.",
        "fuel": "Fuel", "parking": "Parking", "spare_parts": "Spare parts", "meals": "Meals", "other": "Other",
    },
    ARABIC: {
        "title": "ابعت مصروف",
        "intro": "اكتب دفعت إيه، أو ارفق صورة الإيصال، أو الاتنين مع بعض.",
        "name": "اسمك",
        "name_first": "اكتب اسمك الأول في القائمة الجانبية، عشان الحسابات تعرف ترجّع الفلوس لمين.",
        "input": "مثلًا: دفعت 120 بنزين",
        "reading": "بقرا رسالتك...",
        "retrying": "الخدمة مش بترد. بحاول تاني ({attempt} من {tries})...",
        "try_again": "حاول تاني",
        "open_questions": "لسه ما اتسجلش، ومحتاج منك إجابة:",
        "saved": "✅ اتسجل:",
        "asking": "❓ لسه ما اتسجلش، ومحتاج منك إجابة:",
        "used_today": "مفيش تاريخ، فاستخدمت يوم الرسالة",
        "ask_amount": "دفعت كام؟ اكتب المبلغ بالأرقام من فضلك.",
        "ask_confirm": "فهمت إن المبلغ {amount} {currency}. صح كده؟ اكتب أيوه، أو اكتب المبلغ الصحيح.",
        "nothing": "ما لقيتش مصروف في الرسالة دي، فما سجلتش حاجة. اكتب اشتريت إيه ودفعت كام.",
        "change": "⚠️ مش بقدر أعدّل مصروف اتسجل قبل كده. وصّلت رسالتك للحسابات، وهم هيصلحوه.",
        "duplicate": "⚠️ الصورة دي اتسجلت قبل كده، فما سجلتش حاجة من الرسالة دي. "
                     "لو ده مصروف مختلف، ابعته تاني من غير الصورة دي.",
        "fail_busy": "ما اتسجلش: الخدمة ما ردتش بعد كذا محاولة. رسالتك محفوظة. دوس \"حاول تاني\" كمان كام دقيقة.",
        "fail_setup": "ما اتسجلش: فيه مشكلة في إعدادات البرنامج، زي الـ API key. رسالتك محفوظة. بلّغ الحسابات من فضلك.",
        "fail_reading": "ما اتسجلش: ما قدرتش أقرا الرسالة صح. رسالتك محفوظة. دوس \"حاول تاني\"، أو اكتبها بطريقة تانية.",
        "fail_photo": "ما اتسجلش: ما قدرتش أفتح الصورة. صوّرها تاني وابعتها JPG أو PNG.",
        "fail_unknown": "ما اتسجلش: حصلت مشكلة في البرنامج. رسالتك محفوظة. دوس \"حاول تاني\"، ولو اتكررت بلّغ الحسابات.",
        "unfinished": "ما اتسجلش: قراية الرسالة اتقطعت. دوس \"حاول تاني\".",
        "not_kept": "ما اتسجلش، ورسالتك ما اتحفظتش. خلّي الإيصال معاك، وابعته تاني بعدين، وبلّغ الحسابات.",
        "fuel": "بنزين", "parking": "ركنة", "spare_parts": "قطع غيار", "meals": "أكل", "other": "حاجة تانية",
    },
}
