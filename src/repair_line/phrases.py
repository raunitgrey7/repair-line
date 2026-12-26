"""Everything the agents say, in English and in Hindi. Fixed text, so nothing can be invented."""

SLOT_NAMES = {
    "en": {"09-11": "9 to 11 AM", "11-13": "11 AM to 1 PM",
           "14-16": "2 to 4 PM", "16-18": "4 to 6 PM"},
    "hi": {"09-11": "सुबह 9 से 11 बजे", "11-13": "सुबह 11 से दोपहर 1 बजे",
           "14-16": "दोपहर 2 से 4 बजे", "16-18": "शाम 4 से 6 बजे"},
}
APPLIANCES_HI = {
    "refrigerator": "फ्रिज", "washing machine": "वॉशिंग मशीन", "air conditioner": "एसी",
    "microwave": "माइक्रोवेव", "water purifier": "वॉटर प्यूरीफायर", "television": "टीवी",
    "geyser": "गीज़र", "dishwasher": "डिशवॉशर",
}

PHRASES = {
    "menu": {
        "en": "Hello {name}, this is the repair service about your {appliance}, tomorrow {slot}."
              " Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.",
        "hi": "नमस्ते {name}, आपके {appliance} की मरम्मत कल {slot} के लिए तय है।"
              " कल की विज़िट पक्की करने के लिए 1, रद्द करने के लिए 2, समय बदलने के लिए 3 दबाएँ।",
    },
    "wrong_key": {
        "en": "That key is not an option."
              " Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.",
        "hi": "यह विकल्प मौजूद नहीं है।"
              " विज़िट पक्की करने के लिए 1, रद्द करने के लिए 2, समय बदलने के लिए 3 दबाएँ।",
    },
    "wrong_key_end": {
        "en": "I could not read your choice. A colleague will call you.",
        "hi": "मैं आपका विकल्प समझ नहीं पाया। हमारे सहकर्मी आपको फ़ोन करेंगे।",
    },
    "cancelled": {
        "en": "Your visit is cancelled, free of charge. Thank you for telling us.",
        "hi": "आपकी विज़िट बिना किसी शुल्क के रद्द कर दी गई है। बताने के लिए धन्यवाद।",
    },
    "ask_all_confirm": {
        "en": "Thank you. What is wrong with the {appliance}, which landmark is near your home,"
              " and does {slot} suit you?",
        "hi": "धन्यवाद। {appliance} में क्या खराबी है, घर के पास कौन सी पहचान की जगह है,"
              " और क्या {slot} का समय ठीक है?",
    },
    "ask_all_reschedule": {
        "en": "Sure. What is wrong with the {appliance}, which landmark is near your home,"
              " and which time tomorrow suits you?",
        "hi": "ज़रूर। {appliance} में क्या खराबी है, घर के पास कौन सी पहचान की जगह है,"
              " और कल कौन सा समय ठीक रहेगा?",
    },
    "ask_problem": {
        "en": "What is wrong with the {appliance}?",
        "hi": "{appliance} में क्या खराबी है?",
    },
    "ask_landmark": {
        "en": "Which landmark is near your home?",
        "hi": "आपके घर के पास कौन सी पहचान की जगह है?",
    },
    "ask_slot": {
        "en": "Which of these times should I book: {free}?",
        "hi": "इनमें से कौन सा समय रखूँ: {free}?",
    },
    "slot_full": {
        "en": "{wanted} is already full.",
        "hi": "{wanted} का समय भर चुका है।",
    },
    "urgent": {
        "en": "Please switch the appliance off, unplug it and do not use it."
              " I am passing this to a colleague now, who will call you.",
        "hi": "कृपया उपकरण बंद करें, प्लग निकाल दें और उसका इस्तेमाल न करें।"
              " मैं यह अभी अपने सहकर्मी को दे रहा हूँ, वे आपको फ़ोन करेंगे।",
    },
    "not_home": {
        "en": "Understood, no technician will come tomorrow."
              " A colleague will call you to find another day.",
        "hi": "ठीक है, कल कोई टेक्नीशियन नहीं आएगा।"
              " दूसरा दिन तय करने के लिए हमारे सहकर्मी आपको फ़ोन करेंगे।",
    },
    "stop_calls": {
        "en": "Understood. We will not call you again. Goodbye.",
        "hi": "ठीक है। हम आपको दोबारा फ़ोन नहीं करेंगे। नमस्ते।",
    },
    "unknown_answer": {
        "en": "I do not know that. I am passing your question to a colleague.",
        "hi": "यह मुझे नहीं पता। मैं आपका सवाल अपने सहकर्मी को दे रहा हूँ।",
    },
    "to_human": {
        "en": "I will let a colleague settle this with you. Your current time stays reserved.",
        "hi": "यह हमारे सहकर्मी आपके साथ तय करेंगे। तब तक आपका मौजूदा समय सुरक्षित है।",
    },
    "goodbye": {
        "en": "Thank you. The technician comes tomorrow, {slot}. Goodbye.",
        "hi": "धन्यवाद। टेक्नीशियन कल {slot} आएँगे। नमस्ते।",
    },
}


def slot_name(slot: str, language: str) -> str:
    return SLOT_NAMES[language][slot]


def phrase(key: str, language: str, visit: dict | None = None, **values) -> str:
    if visit:
        appliance = visit["appliance"]
        if language == "hi":
            appliance = APPLIANCES_HI.get(appliance, appliance)
        values.setdefault("appliance", appliance)
        values.setdefault("name", visit["customer"].split()[0])
        if visit.get("slot"):
            values.setdefault("slot", slot_name(visit["slot"], language))
    return PHRASES[key][language].format(**values)
