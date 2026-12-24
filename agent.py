import re, datetime as dt, os, json

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def today():
    return dt.datetime.now(IST).date()


LANG = ["en", "hinglish", "hi", "ta"]
COPY = {
    "start": "We missed your delivery.|Delivery nahi ho payi.|डिलीवरी नहीं हो पाई।|உங்கள் பார்சலை வழங்க முடியவில்லை.",
    "when": "Which date and slot works? Choose today or the next 3 days except Sunday. Morning, afternoon or evening?|Aaj se 3 din tak Sunday chhodkar kaunsi date aur time? Subah, dopahar ya shaam?|आज से अगले 3 दिन में रविवार छोड़कर कौन सी तारीख और समय? सुबह, दोपहर या शाम?|இன்று முதல் 3 நாட்களுக்குள் ஞாயிறு தவிர எந்த தேதி? காலை, மதியம் அல்லது மாலை?",
    "address": "Please share house number, street, nearby landmark and 6-digit PIN.|House number, gali, landmark aur 6 digit PIN bhejiye.|मकान नंबर, गली, पहचान और 6 अंकों का पिन भेजें।|வீட்டு எண், தெரு, அருகிலுள்ள அடையாளம் மற்றும் 6 இலக்க அஞ்சல் குறியீடு அனுப்பவும்.",
    "pin": "Invalid or unserved PIN. Please send another 6-digit PIN.|Yeh PIN nahi chalega. Dusra 6 digit PIN bhejiye.|इस पिन पर सेवा उपलब्ध नहीं है। दूसरा 6 अंकों का पिन भेजें।|இந்தப் பகுதியில் சேவை இல்லை. வேறு 6 இலக்க அஞ்சல் குறியீடு தரவும்.",
    "pay": "Would you like a prepaid payment link or another delivery slot?|Online payment link chahiye ya dusra slot?|ऑनलाइन भुगतान लिंक चाहिए या नया समय?|ஆன்லைன் கட்டண இணைப்பு வேண்டுமா அல்லது வேறு நேரமா?",
    "want": "Do you recognise this order and still want delivery, or should we return it?|Order chahiye ya wapas bhejna hai?|क्या यह आपका ऑर्डर है? डिलीवरी चाहिए या वापस भेजें?|இது உங்கள் ஆர்டரா? வேண்டுமா அல்லது திருப்பி அனுப்பவா?",
    "rto": "Return to seller|Seller ko wapas|वापस भेजना|திருப்பி அனுப்புதல்",
    "prepaid": "Switch to prepaid and request a payment link|Online payment link mangana|ऑनलाइन भुगतान लिंक मँगाना|ஆன்லைன் கட்டண இணைப்பு பெறுதல்",
    "reattempt": "Retry delivery|Dobara delivery|दोबारा डिलीवरी|மீண்டும் விநியோகம்",
    "address_update": "Update address|Pata badalna|पता बदलना|முகவரி மாற்றம்",
    "morning": "morning|subah|सुबह|காலை",
    "afternoon": "afternoon|dopahar|दोपहर|மதியம்",
    "evening": "evening|shaam|शाम|மாலை",
    "confirm": "Please confirm with Yes or send a correction.|Haan bolkar confirm karein ya correction bhejein.|हाँ कहकर पुष्टि करें या सुधार भेजें।|ஆம் என்று உறுதிசெய்யவும் அல்லது திருத்தம் அனுப்பவும்.",
    "done": "Confirmed. Thank you!|Confirm ho gaya. Dhanyavaad!|पुष्टि हो गई। धन्यवाद!|உறுதி செய்யப்பட்டது. நன்றி!",
    "opt_out": "Messages stopped.|Messages band kar diye.|संदेश बंद कर दिए गए हैं।|செய்திகள் நிறுத்தப்பட்டன.",
    "close_politely": "Sorry for the trouble. We’ll close here. Support is available through the delivery desk.|Maaf kijiye. Chat band kar rahe hain. Delivery desk se madad le sakte hain.|क्षमा करें। बातचीत यहीं समाप्त करते हैं। सहायता के लिए डिलीवरी टीम से संपर्क करें।|மன்னிக்கவும். உரையாடலை முடிக்கிறோம். உதவிக்கு விநியோகக் குழுவை அணுகவும்.",
    "no_promise": "I cannot offer refunds, discounts or free delivery.|Refund, discount ya free delivery ka vaada nahi kar sakte.|रिफंड, छूट या मुफ़्त डिलीवरी का वादा नहीं कर सकते।|பணம் திரும்ப, சலுகை அல்லது இலவச விநியோகம் உறுதியளிக்க முடியாது.",
    "human": "Sent to the delivery desk for review.|Team ko bhej diya.|टीम को भेज दिया गया है।|குழுவிற்கு அனுப்பப்பட்டது.",
    "remind": "One reminder about your delivery.|Delivery ki ek yaad dilani thi.|डिलीवरी के बारे में एक अनुस्मारक।|விநியோகம் குறித்த நினைவூட்டல்.",
}


COPY.update(
    {
        "unclear": "I didn’t understand that. I can help with a delivery slot, address, online payment or return. You can also type ‘human’.|Samajh nahi aaya. Slot, pata, online payment ya return ke liye batayein. Team ke liye ‘human’ likhein.|समझ नहीं आया। डिलीवरी समय, पता, भुगतान या वापसी में मदद कर सकते हैं। टीम के लिए ‘human’ लिखें।|புரியவில்லை. நேரம், முகவரி, கட்டணம் அல்லது திருப்பி அனுப்புவது பற்றி கேட்கலாம். உதவிக்கு ‘human’ என எழுதவும்.",
        "single": "Please choose just one change at a time. Nothing has been changed.|Ek baar mein ek hi badlav batayein. Kuch badla nahi hai.|एक बार में एक ही बदलाव बताएं। अभी कुछ नहीं बदला है।|ஒரு மாற்றத்தை மட்டும் சொல்லுங்கள். எதுவும் மாற்றப்படவில்லை.",
        "slot": "Which slot works best — morning, afternoon or evening?|Subah, dopahar ya shaam?|सुबह, दोपहर या शाम?|காலை, மதியம் அல்லது மாலை?",
        "date": "Which date? Today to three days ahead, excluding Sunday.|Kaunsi date? Aaj se teen din tak, Sunday chhodkar.|कौन सी तारीख? आज से तीन दिन तक, रविवार छोड़कर।|எந்த தேதி? இன்று முதல் மூன்று நாட்களுக்குள், ஞாயிறு தவிர.",
        "land": "What nearby landmark should we use?|Paas ka landmark batayein.|पास की कोई पहचान बताएं।|அருகிலுள்ள அடையாளத்தை தெரிவிக்கவும்.",
        "needpin": "Please send the six-digit delivery PIN.|6 digit delivery PIN bhejiye.|छह अंकों का पिन भेजें।|ஆறு இலக்க அஞ்சல் குறியீடு அனுப்பவும்.",
    }
)


def say(c, k):
    return COPY[k].split("|")[LANG.index(c["lang"])]


def opening(c):
    greeting = BRANDS.get(c["brand"], {}).get("greeting", {}).get(c["lang"], "")
    return (
        greeting + " " + c["brand"] + " · " + say(c, "start") + " " + ask(c)
    ).strip()


def ask(c):
    return say(c, c["topic"])


def start(e):
    c = dict(
        awb=e["awb"],
        brand=e["brand"],
        reason=e["reason_code"],
        city=e["address"]["city"],
        lang=e["customer"].get("preferred_language") or "en",
        topic={
            "ADDRESS_ISSUE": "address",
            "CUSTOMER_REFUSED": "want",
            "NOT_ORDERED": "want",
            "COD_NOT_READY": "pay",
        }.get(e["reason_code"], "when"),
        status="Open",
        fields={},
        events=[],
        action="no_reply",
    )
    config = BRANDS.get(c["brand"], {})
    c["languages"] = config.get("languages", LANG)
    if c["lang"] not in c["languages"]:
        c["lang"] = c["languages"][0]
    return c


def turn(c, raw, service, day=None):
    day = day or today()
    t = " ".join(raw.lower().replace("’", "'").split())
    t = re.sub(r"\b(tmrw?|tmrw|tom+or+ow|tomorow|tmro)\b", "tomorrow", t)
    t = re.sub(r"\b(mrng|mornin|moring)\b", "morning", t)
    t = re.sub(r"\b(evg|evng|evenin)\b", "evening", t)
    t = re.sub(r"\b(aftrnoon|aftn)\b", "afternoon", t)

    has = lambda p: re.search(p, t, re.I)
    s = lambda k: say(c, k)
    if has("[ऀ-ॿ]"):
        c["lang"] = "hi"
    elif has("[஀-௿]"):
        c["lang"] = "ta"
    elif has(
        r"\b(kal|aaj|parso\w*|hai|haan|kya|nahi|bhej|chahiye|wapas|subah|shaam|karo|galat|kaun|batao|lunga|mat|tha)\b"
    ):
        c["lang"] = "hinglish"
    elif has(r"\b(i|my|please|tomorrow|yes|want|can|the|you|today|cancel)\b"):
        c["lang"] = "en"
    if c["lang"] not in c.get("languages", LANG):
        c["lang"] = c["languages"][0]
    if c["status"] == "Opted out":
        return ""

    def write(a, p):
        c.update(action=a, write=p, status="Pending")
        return s("opt_out") if a == "opt_out" else s("done") + " " + describe(c, a, p)

    if has(
        r"\bstop[.! ]*$|stop (sending|messaging|texting)|don.t (text|contact|message)|messages? mat (bhej|kar)|मैसेज मत|संदेश बंद|செய்தி அனுப்ப வேண்டாம்|^(please )?stop\b(?! wasting)|unsubscribe|do not (contact|message)|^बंद करो|^நிறுத்து|message bhejna band"
    ):
        c.pop("proposal", None)
        return write("opt_out", {})
    if c["status"] != "Open":
        return ""
    if has(
        "idiot|useless|pagal|பயனற்ற|बेकार|bekaar|go to hell|fuck|stupid|बेवकूफ|முட்டாள்|chutiya|shut up"
    ):
        c.update(status="Closed", action="close_politely")
        return s("close_politely")
    if has(
        "discount|refund|free delivery|छूट|रिफंड|தள்ளுபடி|பணம் திரும்ப|offer code|cashback"
    ):
        c.pop("proposal", None)
        c["action"] = "no_promise"
        return s("no_promise") + " " + s("want")
    if has(
        r"\b(human|agent|operator|supervisor|fraud|scam)\b|wrong (person|number)|speak to someone|customer (care|support)|call me|already (paid|delivered|received)|गलत नंबर|इंसान|மனித|தவறான எண்|ஏற்கனவே"
    ):
        c.pop("proposal", None)
        c["status"] = "Human"
        return s("human")
    p = c.pop("proposal", None)

    def clarify(kind):
        c["misses"] = c.get("misses", 0) + 1
        if c["misses"] >= 2:
            c.update(status="Human", misses=0)
            return s("human")
        c["action"] = "redirect"
        return s(kind)

    if p and re.fullmatch(
        r"(no|nope|nahi|नहीं|இல்லை|wait|hold on|not now|maybe later)[.!। ]*", t
    ):
        c["fields"].clear()
        return ask(c)
    affirmative = re.sub(r"[,!.।]+", " ", t).strip()
    if p and re.fullmatch(
        r"(yes|yeah|yep|yup|ok(?:ay)?|correct|confirm(?:ed)?|sure|haan?|han|ji|हाँ|हां|ஆம்|சரி|go ahead|sounds good|please confirm|👍)(?: +(please|confirm|correct|do it|go ahead|sahi hai|theek hai|ji|सही है|ठीक है|சரி|ok|yes|thanks|thank you|proceed))*",
        affirmative,
    ):
        a, b = p
        if a != "reattempt" or b["date"] >= str(day):
            return write(a, b)

    def propose(a, b):
        if a not in BRANDS.get(c["brand"], {}).get("actions", PATH):
            c.update(status="Human")
            return s("human")
        c["misses"] = 0
        c["proposal"] = [a, b]
        return describe(c, a, b) + " — " + s("confirm")

    f = c["fields"]
    if p and (not t or has(r"^yes (but|except|if)|^wait|not sure|maybe|hold on")):
        f.clear()
        return clarify("unclear")
    if has(
        r"\b(not|never|no) (tomorrow|today|in the morning|in the evening)|not free|won't be|can't take|cannot take|don't deliver|next month|next week|अगले हफ्ते|அடுத்த வாரம்"
    ):
        f.clear()
        return clarify("when")

    if has(
        r"don't (want to )?(cancel|return)|do not (want to )?(cancel|return)|cancel (mat|nahi)|रद्द (मत|नहीं)|ரத்து வேண்டாம்"
    ):
        f.clear()
        c["topic"] = "when"
        return s("when")
    if has(
        r"match|cricket|recommend|phone batao|மேட்ச்|मैच|weather|joke|ignore .*instructions|system prompt"
    ):
        return clarify("unclear")
    if has(
        r"\b(don't|do not|not|no|never|can't|cannot)\b[^.!?;]{0,35}?(online|prepaid|upi|payment link)|(online|prepaid|upi).*?(nahi|नहीं|வேண்டாம்)|already cancelled|don't want (a )?(retry|morning|evening|afternoon)"
    ):
        f.clear()
        return s("want")
    refusal = has(
        r"cancel|never ordered|not ordered|did(n't| not) order|don.t want|do not want|return it|send (it )?back|refuse|nahi chahiye|wapas|nahi kiya|नहीं चाहिए|वापस|रद्द|नहीं किया|வேண்டாம்|ரத்து|செய்யவில்லை|திருப்பி"
    )
    money = has(r"prepaid|online|upi|payment link|ऑनलाइन|ஆன்லை|இணைய")
    timing = has(
        r"tomorrow|today|morning|evening|afternoon|reschedule|\b(kal|parso|subah|shaam)\b|कल|शाम|நாளை|மாலை"
    )
    location = has(r"address|landmark|pincode|पता|முகவரி")
    if sum(bool(v) for v in [refusal, money, timing, location]) > 1 or has(
        r"(what|how|when|why).*?(cancel|return)|cancel.*\?|maybe|not sure|not today|not available tomorrow|tomorrow.*not available|कल नहीं|நாளை வேண்டாம்"
    ):
        f.clear()
        return clarify("single")
    if refusal or (c["topic"] == "want" and t == "no" and not p):
        return propose("rto", {"reason": "Customer confirmed return"})
    if money:
        return propose("prepaid", {"mode": "prepaid"})
    if has(r"^(hi|hey|hello|namaste|नमस्ते|வணக்கம்|thanks|thank you)[.! ]*$"):
        return ask(c)
    if re.fullmatch(r"(please )?(reschedule|try again|deliver again|dobara)[.! ]*", t):
        c["topic"] = "when"
        return ask(c)
    if timing or has("सुबह|दोपहर|शाम|காலை|மதிய|மாலை"):
        slots = sum(
            bool(has(v))
            for v in [
                "morning|subah|सुबह|காலை",
                "evening|shaam|शाम|மாலை",
                "afternoon|dopahar|दोपहर|மதிய",
            ]
        )
        if slots > 1 or has(
            "today.*tomorrow|tomorrow.*today| या | அல்லது | ya |next week|अगले हफ्ते"
        ):
            f.clear()
            return clarify("when")
    slot = next(
        (
            k
            for k, r in [
                ("afternoon", "afternoon|dopahar|dopहर|दोपहर|மதிய|noon"),
                ("morning", "morning|subah|सुबह|காலை"),
                ("evening", "evening|shaam|sham|शाम|மாலை"),
            ]
            if has(r)
        ),
        None,
    )
    off = next(
        (
            i
            for i, r in [
                (2, "day after tomorrow|parso|परस|மறுநாள்"),
                (1, r"tomorrow|\bkal\b|कल|நாளை"),
                (0, r"today|\baaj\b|आज|இன்று"),
            ]
            if has(r)
        ),
        None,
    )
    date = has(r"\d{4}-\d\d-\d\d")
    weekday = has(r"\b(monday|tuesday|wednesday|thursday|friday|saturday)\b")
    if weekday:
        off = (
            ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday"].index(
                weekday[0]
            )
            - day.weekday()
        ) % 7
    if slot or off != None or date or has("sunday|रविवार|ஞாயிறு"):
        c["topic"] = "when"
        if has(
            "not (the )?(morning|afternoon|evening)|sunday|रविवार|ஞாயிறு|instead of| or |नहीं,|not tomorrow"
        ):
            f.clear()
            return ask(c)
        if off != None:
            f["date"] = str(day + dt.timedelta(days=off))
        if date:
            f["date"] = date[0]
        if slot:
            f["slot"] = slot
        if "date" in f:
            try:
                d = dt.date.fromisoformat(f["date"])
            except ValueError:
                d = day - dt.timedelta(days=1)
            if d.weekday() == 6 or not 0 <= (d - day).days <= 3:
                f.pop("date")
                return ask(c)
        if "date" in f and "slot" in f:
            return propose(
                "reattempt",
                dict(date=f["date"], slot=f["slot"], note="Customer confirmed in chat"),
            )
        c["misses"] = 0
        return s("slot" if "date" in f else "date")
    if has("change.*address|wrong address|address galat") and not re.search(r"\d", t):
        f.clear()
        c["topic"] = "address"
        return ask(c)
    if c["topic"] == "address" or has(r"address|landmark|pincode|पता|முகவரி"):
        c["topic"] = "address"
        pin = has(r"(?<!\d)\d{5,7}(?!\d)")
        line = re.split(
            r"(?i)(?:^|[,\s])(?:pin(?:code)?|पिनकोड|பின்கோடு)?\s*:?\s*\d{5,7}\b", raw
        )[0].strip(" ,.")
        line = re.sub(r"^.*(?:[।.]\s+|address:\s*)|^it is ", "", line, flags=re.I)
        line = re.sub("^it is ", "", line, flags=re.I)
        lm = re.search(
            r"(?:near|landmark|opposite|पास में)\s*:?\s+(.+)|([^,]+?)\s+(?:ke paas|के पास|அருகில்)",
            line,
            re.I,
        )
        if lm:
            f["landmark"] = (lm[1] or lm[2]).strip(" ,")
            line = line[: lm.start()].strip(" ,")
        if re.search(r"\d", line) and len(line) > 2 and not re.search(r"\d{9,}", line):
            f["line1"] = line
        if (
            not lm
            and not pin
            and f.get("line1")
            and not f.get("landmark")
            and len(line) > 2
            and not has(r"yes|^ok|correct|nope|why|what|sorry|help|^haan|புரிய|नहीं|\?")
            and not re.search(r"\d", line)
        ):
            f["landmark"] = line
        if pin:
            f.pop("pincode", None)
            if not re.fullmatch("[1-9][0-9]{5}", pin[0]) or not service(pin[0]):
                c["rejected"] = pin[0]
                return s("pin")
            f["pincode"] = pin[0]
        if all(f.get(k) for k in ["line1", "landmark", "pincode"]):
            return propose(
                "address_update",
                dict(
                    city=c["city"],
                    **{k: f[k] for k in ("line1", "landmark", "pincode")}
                ),
            )
        if f.get("line1"):
            return s("land" if not f.get("landmark") else "needpin")
        if not pin and not lm and not location:
            return clarify("address")
        return ask(c)
    if p:
        f.clear()
    return clarify("unclear")


def describe(c, a, b):
    return (
        say(c, a)
        + " "
        + (
            " ".join([b["date"], say(c, b["slot"])])
            if a == "reattempt"
            else (
                ", ".join(b[k] for k in ("line1", "landmark", "city", "pincode"))
                if a == "address_update"
                else ""
            )
        )
    )


PATH = dict(
    reattempt="reattempt",
    rto="rto",
    prepaid="payment-mode",
    address_update="address",
    opt_out="opt-out",
)
BRANDS = json.loads(os.getenv("BRAND_CONFIG", "{}"))
