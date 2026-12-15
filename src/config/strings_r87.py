"""Round-87 strings: edit/delete a payment in Payments review.
EN/AR merged into src.config.strings; EN has no Arabic, AR has
no Latin words (placeholders and digits are data)."""

EN = {
    "pay.edit_payment": "Edit payment",
    "pay.delete_payment": "Delete payment",
    "pay.edit_amount_prompt": "New amount ({currency}):",
    "pay.delete_confirm": (
        "Delete this standalone payment of {amount} {currency} "
        "dated {date}? Only this payment is removed; the "
        "patient balance changes by that amount."),
    "pay.delete_confirm_session": (
        "Delete this payment of {amount} {currency} dated "
        "{date} together with its whole session (charge "
        "{total} {currency})? Both the session and its payment "
        "are removed, so this session leaves the patient with "
        "no debt and no credit."),
    "pay.select_first": "Select a payment first.",
    "pay.err_no_permission": (
        "You do not have permission to edit payment amounts. "
        "Nothing was changed."),
    "pay.err_amount_positive": (
        "The amount must be a positive number. To remove the "
        "payment, use Delete payment. Nothing was changed."),
    "pay.err_amount_negative": (
        "The amount cannot be negative. Nothing was changed."),
    "pay.err_over_cap": (
        "This payment is more than the patient owes. The most "
        "that can be paid here is {cap}. Nothing was changed."),
    "pay.err_no_rate": (
        "This payment is in a foreign currency with no stored "
        "exchange rate, so its amount cannot be edited safely. "
        "Nothing was changed."),
    "pay.err_not_found": "That payment no longer exists.",
}

AR = {
    "pay.edit_payment": "تعديل الدفعة",
    "pay.delete_payment": "حذف الدفعة",
    "pay.edit_amount_prompt": "المبلغ الجديد ({currency}):",
    "pay.delete_confirm": (
        "حذف هذه الدفعة المستقلة بمبلغ {amount} {currency} "
        "بتاريخ {date}؟ تُزال هذه الدفعة فقط، ويتغير رصيد "
        "المريض بمقدارها."),
    "pay.delete_confirm_session": (
        "حذف هذه الدفعة بمبلغ {amount} {currency} بتاريخ "
        "{date} مع جلستها كاملة (كلفتها {total} {currency})؟ "
        "تُزال الجلسة ودفعتها معاً، فلا يبقى على المريض من "
        "هذه الجلسة دين ولا له رصيد."),
    "pay.select_first": "اختر دفعة أولاً.",
    "pay.err_no_permission": (
        "ليست لديك صلاحية تعديل مبالغ المدفوعات. "
        "لم يتغير شيء."),
    "pay.err_amount_positive": (
        "يجب أن يكون المبلغ عدداً موجباً. لإزالة الدفعة "
        "استعمل حذف الدفعة. لم يتغير شيء."),
    "pay.err_amount_negative": (
        "لا يمكن أن يكون المبلغ سالباً. لم يتغير شيء."),
    "pay.err_over_cap": (
        "هذه الدفعة أكبر مما على المريض. أكبر مبلغ يمكن "
        "دفعه هنا هو {cap}. لم يتغير شيء."),
    "pay.err_no_rate": (
        "هذه الدفعة بعملة أجنبية دون سعر صرف محفوظ، لذلك "
        "لا يمكن تعديل مبلغها بأمان. لم يتغير شيء."),
    "pay.err_not_found": "هذه الدفعة لم تعد موجودة.",
}


def r87_t(key, lang="en"):
    table = AR if lang == "ar" else EN
    return table.get(key) or EN.get(key) or key
