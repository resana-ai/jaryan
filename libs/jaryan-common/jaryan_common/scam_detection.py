"""
Scam Detection Heuristic Engine & Operator Queue Routing

Implements multi-pattern heuristic analysis for fraudulent and suspicious job postings
with risk scoring and automatic operator queue routing.
"""

import re
from typing import Any


class ScamRule:
    def __init__(self, name: str, pattern: str, weight: float, description: str):
        self.name = name
        self.regex = re.compile(pattern, re.IGNORECASE)
        self.weight = weight
        self.description = description


class ScamDetector:
    """
    Evaluates job postings for scam and fraud signals per FR-004.
    - score >= 0.7: High risk / Auto-hide ('scam')
    - 0.4 <= score < 0.7: Borderline / Route to operator queue ('flagged')
    - score < 0.4: Safe / Normal flow ('clear')
    """

    def __init__(self):
        self.rules: list[ScamRule] = [
            # Upfront fees & payments
            ScamRule("advance_fee", r"پرداخت\s*هزینه\s*اولیه", 0.35, "درخواست پرداخت هزینه اولیه"),
            ScamRule(
                "deposit_required",
                r"واریز\s*وجه\s*(جهت|برای)?\s*(استخدام|ثبت\s*نام)",
                0.40,
                "درخواست واریز وجه جهت استخدام",
            ),
            ScamRule("interview_fee", r"هزینه\s*(مصاحبه|تشکیل\s*پرونده)", 0.35, "درخواست هزینه مصاحبه یا پرونده"),
            ScamRule(
                "buy_package", r"خرید\s*پکیج\s*(آموزشی|شروع\s*به\s*کار)", 0.30, "اجبار به خرید پکیج برای شروع کار"
            ),
            ScamRule("deposit_bond", r"واریز\s*(بیعانه|ودیعه)", 0.30, "درخواست بیعانه"),
            ScamRule(
                "fee_en",
                r"(registration|training|application|processing)\s+fee|deposit\s+(is\s+)?required|pay\s+a\s+(fee|deposit)",
                0.35,
                "درخواست پول به انگلیسی",
            ),
            ScamRule(
                "identity_papers",
                r"(ارسال|فرستادن|بفرستید|ارائه)[^.\n]{0,30}(کارت\s*ملی|شناسنامه|کارت\s*بانکی|رمز)"
                r"|(تصویر|عکس|کپی|اسکن)\s*(از\s*)?(کارت\s*ملی|شناسنامه|کارت\s*بانکی)"
                r"|(copy|photo|scan)\s+of\s+(your\s+)?(passport|national\s+id|id\s+card|bank\s+card)",
                0.25,
                "درخواست مدرک هویتی پیش از استخدام",
            ),
            # Unrealistic earnings & pyramid claims
            ScamRule("guaranteed_millions", r"درآمد\s*میلیونی\s*تضمینی", 0.35, "وعده درآمد میلیونی تضمینی"),
            ScamRule(
                "daily_millions", r"میلیون\s*(در|روزانه)\s*روز\s*بدون\s*سابقه", 0.35, "وعده میلیونی در روز بدون سابقه"
            ),
            ScamRule("fixed_daily_profit", r"سود\s*(قطعی|تضمینی)\s*روزانه", 0.35, "ادعای سود قطعی روزانه"),
            ScamRule(
                "easy_dollar_income",
                r"کسب\s*درآمد\s*دلاری\s*(آسان|راحت)\s*در\s*خانه",
                0.30,
                "کسب درآمد دلاری آسان در خانه",
            ),
            ScamRule("pyramid_commission", r"پورسانت\s*تصاعدی\s*بدون\s*فعالیت", 0.30, "طرح‌های هرمی و پورسانت تصاعدی"),
            # High pay with no skill
            ScamRule(
                "no_skill_high_income",
                r"بدون\s*نیاز\s*به\s*(تخصص|مهارت|مدرک).*درآمد",
                0.30,
                "درآمد بالا بدون نیاز به تخصص",
            ),
            ScamRule(
                "easy_home_job",
                r"کار\s*(بسیار\s*)?آسان\s*در\s*منزل\s*با\s*حقوق\s*(بالا|نجومی)",
                0.30,
                "کار آسان در منزل با حقوق نجومی",
            ),
            ScamRule(
                "phone_only_millions",
                r"فقط\s*با\s*(گوشی|موبایل)\s*روزی\s*\d+\s*میلیون",
                0.35,
                "کسب درآمد نجومی فقط با گوشی",
            ),
            # Untraceable contacts
            ScamRule(
                "telegram_only",
                r"ارتباط\s*(فقط|تنها)\s*(در|از\s*طریق)?\s*(تلگرام|telegram|t\.me)",
                0.20,
                "ارتباط بدون احراز هویت صرفاً در تلگرام",
            ),
            ScamRule(
                "whatsapp_only",
                r"پیام\s*(فقط|تنها)\s*(در|به)?\s*(واتساپ|whatsapp)",
                0.15,
                "ارتباط صرفاً در واتساپ بدون تلفن ثابت",
            ),
            ScamRule(
                "no_contract",
                r"بدون\s*نیاز\s*به\s*قرارداد\s*و\s*(سفته|ضمانت)",
                0.20,
                "استخدام بدون قرارداد و ضمانت رسمی",
            ),
            # Crypto / Ponzi schemes
            ScamRule(
                "crypto_mining_scam",
                r"سرمایه\s*گذاری\s*و\s*استخراج\s*ارز\s*دیجیتال",
                0.30,
                "طرح‌های مشکوک استخراج ارز دیجیتال",
            ),
            ScamRule(
                "free_tether_tron", r"(تتر|ترون)\s*رایگان\s*با\s*ثبت\s*نام", 0.35, "وعده تتر یا ترون رایگان با ثبت‌نام"
            ),
        ]

    def process(self, job_text: str) -> dict[str, Any]:
        """
        Evaluate a job posting for scam signals based on FR-004 logic.
        Returns risk score from 0.0 to 1.0, triggered rules, and operator routing.
        """
        if not job_text:
            return {"score": 0.0, "status": "clear", "requires_review": False, "matched_rules": [], "routing": None}

        score = 0.0
        matched_rules = []

        for rule in self.rules:
            if rule.regex.search(job_text):
                score += rule.weight
                matched_rules.append({"rule": rule.name, "description": rule.description, "weight": rule.weight})

        final_score = min(round(score, 2), 1.0)

        if final_score >= 0.70:
            status = "scam"
            requires_review = True
            routing = {
                "queue": "operator_review",
                "priority": "high",
                "action": "auto_hide",
                "risk_level": "critical",
                "matched_count": len(matched_rules),
            }
        elif final_score >= 0.40:
            status = "flagged"
            requires_review = True
            routing = {
                "queue": "operator_review",
                "priority": "medium",
                "action": "hold_for_inspection",
                "risk_level": "moderate",
                "matched_count": len(matched_rules),
            }
        else:
            status = "clear"
            requires_review = False
            routing = None

        return {
            "score": final_score,
            "status": status,
            "requires_review": requires_review,
            "matched_rules": matched_rules,
            "routing": routing,
        }


_DETECTOR = ScamDetector()


def warnings(text: str) -> list[dict[str, str]]:
    """Each rule that speaks and the words of the posting that made it: ``[{rule, quote}]``."""
    plain = (text or "").replace("\u200c", " ")
    found = []
    for rule in _DETECTOR.rules:
        if match := rule.regex.search(plain):
            found.append({"rule": rule.name, "quote": " ".join(match.group(0).split())[:160]})
    return found
