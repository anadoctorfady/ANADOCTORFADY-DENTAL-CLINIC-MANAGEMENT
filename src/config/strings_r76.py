"""About version + manual update check + GitHub
star (button in About, one-time prompt after an update).
EN/AR dicts merged into src.config.strings. Every key needs
EN + AR. Language purity: the AR tab carries no Latin UI text
so the Arabic star button names no Latin service."""

EN = {
    "about.version": "Version {version}",
    "about.check_updates": "Check for updates",
    "about.checking": "Checking for updates…",
    "about.up_to_date": "You have the latest version ({version}).",
    "about.update_ready": "Version {version} is available.",
    "about.check_failed": ("Could not check for updates. "
                           "Please check your internet connection "
                           "and try again."),
    "about.star_btn": "⭐ Star on GitHub",
    "star.title": "Thank you for updating",
    "star.body": ("ANADOCTORFADY is free for every clinic. If it "
                  "helps your clinic, a star on GitHub helps "
                  "other clinics find it. It takes one click "
                  "and means a lot."),
    "star.star": "⭐ Star",
    "star.later": "Later",
    "star.never": "Don't ask again",
}

AR = {
    "about.version": "الإصدار {version}",
    "about.check_updates": "البحث عن تحديث جديد",
    "about.checking": "جارٍ البحث عن تحديث…",
    "about.up_to_date": "لديك أحدث إصدار ({version}).",
    "about.update_ready": "يتوفر الإصدار {version}.",
    "about.check_failed": ("تعذّر البحث عن تحديث. "
                           "تحقق من اتصالك بالإنترنت "
                           "وحاول مرة أخرى."),
    "about.star_btn": "⭐ امنح التطبيق نجمة",
    "star.title": "شكراً لتحديثك التطبيق",
    "star.body": ("ANADOCTORFADY مجاني لكل عيادة. إن كان يفيد "
                  "عيادتك، فنجمة واحدة تساعد عيادات أخرى على "
                  "العثور عليه. ضغطة واحدة وتعني الكثير."),
    "star.star": "⭐ نجمة",
    "star.later": "لاحقاً",
    "star.never": "لا تسأل مرة أخرى",
}


def tr(key, lang="en"):
    """Translated string for `key`: this module first, then t."""
    table = AR if lang == "ar" else EN
    if key in table:
        return table[key]
    from src.config.strings import t
    return t(key, lang)
