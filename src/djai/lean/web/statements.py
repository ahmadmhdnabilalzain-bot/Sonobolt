"""The statements a customer accepts when ordering, and the notices shown with them, in English and Arabic.

Terms 21.6: the Arabic prevails. Each Arabic string is written from the English of TERMS.md, and the comment
above it is its back-translation into English, to check that the two say the same. Arabic terms used:
المزيج = the mix, الطلب = the job (Terms 1.3: each mix ordered), الشروط = the Terms, ترخيص = licence. The
trade names stay in Latin letters, as on the licence.

The order page renders these words from ``/api/config`` (B6: no copy of them anywhere else). Each job records
them verbatim with ``statements_sha256`` (``retention.write_attestation``), the hash the page sends back, so the
record shows which words were on screen. A change to any of them changes ``TERMS_VERSION`` too, and
``docs/legal`` carries the same version.
"""
from __future__ import annotations

import hashlib
import json

from .pricing import PRESETS          # the Services of Terms 2.2: "DJ mix", "Full songs"

TERMS_VERSION = "2026-11-08"          # recorded with each job; change it when the wording below changes

# Terms 6.2(a)-(f), 6.3 and 6.6 (B7: Copyright Decree-Law 38/2021 Art 9(1), a licence states right, purpose,
# duration and place).
# ``{service}`` is the Service chosen for the job (Terms 2.2), as CODE-CHANGES B7 and A4 ask.
RIGHTS_STATEMENT = ("For every file in this job, I own or hold written licences for every right needed, in the "
                    "composition, the lyrics, the recording and the performances, for the {service} service to copy, "
                    "separate, alter, cut, rearrange and combine it on my instructions to make my mix, and for my "
                    "own use of the mix. The authors and performers do not object to these edits. Buying, "
                    "downloading or streaming a song does not by itself give me these rights. I give Sonobolt the "
                    "licence in Terms 6.6, only to make and deliver this mix, until it is deleted under Terms 9.1, "
                    "on the App's servers and by email delivery.")
# Back-translation: "For every file in this order, I own every right needed, or hold written licences for it, in
# the musical work, the lyrics, the sound recording and the performances, for the "{service}" service to copy, separate,
# alter, cut, rearrange and combine it on my instructions to make my mix, and for my own use of the mix. The
# authors and performers do not object to these edits. Buying, downloading or streaming a song does not by itself
# give me these rights. I give Sonobolt the licence in clause 6.6 of the Terms, only to make and deliver this
# mix, until it is deleted under clause 9.1 of the Terms, on the App's servers and by delivery by email."
RIGHTS_STATEMENT_AR = ("لكل ملف في هذا الطلب، أملك كل حق لازم، أو أحوز تراخيص مكتوبة به، في المصنَّف الموسيقي "
                       "وكلمات الأغنية والتسجيل الصوتي والأداءات، لكي تنسخه خدمة «{service}» وتفصله وتعدّله وتقتطعه "
                       "وتعيد ترتيبه وتدمجه بناءً على تعليماتي لإعداد مزيجي، ولاستعمالي الخاص للمزيج. ولا يعترض "
                       "المؤلفون وفنانو الأداء على هذه التعديلات. ولا يمنحني شراء أغنية أو تنزيلها أو الاستماع "
                       "إليها بالبث هذه الحقوق بحد ذاته. وأمنح Sonobolt الترخيص الوارد في البند 6.6 من الشروط، "
                       "لإعداد هذا المزيج وتسليمه فقط، إلى حين حذفه وفقاً للبند 9.1 من الشروط، على خوادم "
                       "التطبيق وعن طريق التسليم بالبريد الإلكتروني.")

AGE_STATEMENT = "I confirm that I am 18 or older, or the age of majority where I live if that is higher."
# Back-translation: "I confirm that I am 18 years old or older, or the age of majority in the place where I live
# if it is higher."
AGE_STATEMENT_AR = "أؤكد أن عمري 18 عاماً أو أكثر، أو سن الرشد في المكان الذي أقيم فيه إن كان أعلى."

# Terms 4.4 and 4.5 (B5). The service area is ``Settings.service_area``: the whole UAE ("AE", the owner's
# decision of 8 Nov 2026), or Dubai residents in the UAE ("AE-DU") behind the same switch.
RESIDENCE_STATEMENT = ("I live in the United Arab Emirates and I am there now, and I am not named on a "
                       "sanctions list.")
# Back-translation: "I live in the United Arab Emirates and I am present there now, and I am not named on any
# sanctions list."
RESIDENCE_STATEMENT_AR = "أقيم في دولة الإمارات العربية المتحدة وأوجد فيها الآن، ولست مدرجاً في أي قائمة عقوبات."
RESIDENCE_STATEMENT_DUBAI = ("I live in the Emirate of Dubai and I am in the UAE now, and I am not named on a "
                             "sanctions list.")
# Back-translation: "I live in the Emirate of Dubai and I am present in the United Arab Emirates now, and I am
# not named on any sanctions list."
RESIDENCE_STATEMENT_DUBAI_AR = ("أقيم في إمارة دبي وأوجد في دولة الإمارات العربية المتحدة الآن، ولست مدرجاً في "
                                "أي قائمة عقوبات.")
RESIDENCE = {"AE": {"en": RESIDENCE_STATEMENT, "ar": RESIDENCE_STATEMENT_AR},
             "AE-DU": {"en": RESIDENCE_STATEMENT_DUBAI, "ar": RESIDENCE_STATEMENT_DUBAI_AR}}

# Terms 1.2. Separate from the ticks above, which Terms 6.1 requires to stay separate.
TERMS_STATEMENT = f"I accept the Terms of Service (version {TERMS_VERSION}) and have read the Privacy Policy."
# Back-translation: "I accept the Terms of Service (version ...) and I have read the Privacy Policy."
LRI, PDI = "\u2066", "\u2069"          # the version sits in a left-to-right isolate (U+2066 ... U+2069), or "2026-11-08" shows as "08-11-2026"
TERMS_STATEMENT_AR = f"أقبل شروط الخدمة (الإصدار {LRI}{TERMS_VERSION}{PDI}) وقد اطّلعت على سياسة الخصوصية."


def delivery_statement(hours: float) -> str:
    """Shown before the order, and recorded with it (Terms 9)."""
    return (f"Your mix comes as one private download link by email, open for {hours:g} hours. It is the only copy: we "
            "keep no backup, and a mix not downloaded in time cannot be restored, so another mix would be a new "
            "order. If the fault is ours, we send it again at no charge.")


def delivery_statement_ar(hours: float) -> str:
    # Back-translation: "Your mix reaches you as one private download link by email, available for ... hours. It
    # is the only copy: we keep no backup copy, and a mix not downloaded in time cannot be restored, so another
    # mix would be a new order. If the fault is on our side, we send it again at no charge."
    return (f"يصلك مزيجك في صورة رابط تنزيل خاص واحد بالبريد الإلكتروني، يبقى متاحاً لمدة {hours:g} ساعة. وهو "
            "النسخة الوحيدة: فنحن لا نحتفظ بأي نسخة احتياطية، ولا يمكن استعادة مزيج لم يُنزَّل في الوقت المحدد، "
            "ولذلك فإن أي مزيج آخر يُعدّ طلباً جديداً. وإذا كان الخطأ من جانبنا، نرسله مرة أخرى دون أي مقابل.")


def shown(retention_hours: float, area: str = "AE", preset: str = "dj") -> dict:
    """Every statement the order page shows, in both languages: what it renders and what each job records.
    ``area``: the service area of Terms 4.5, a key of ``RESIDENCE``; ``preset``: the Service of Terms 2.2."""
    service = PRESETS[preset]
    return {"rights": {"en": RIGHTS_STATEMENT.format(service=service["label"]),
                       "ar": RIGHTS_STATEMENT_AR.format(service=service["label_ar"])},
            "age": {"en": AGE_STATEMENT, "ar": AGE_STATEMENT_AR},
            "residence": RESIDENCE[area],
            "terms": {"en": TERMS_STATEMENT, "ar": TERMS_STATEMENT_AR},
            "delivery": {"en": delivery_statement(retention_hours), "ar": delivery_statement_ar(retention_hours)}}


def sha256(texts: dict) -> str:
    """The hash of exactly these words; the page sends back the one it was given."""
    return hashlib.sha256(json.dumps(texts, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
