import shutil
import subprocess
import threading
import time

_lock = threading.Lock()
_last_spoken = {}
_active_language = "en"

VOICE_SETTINGS = {
    "en": {"voice": "en+f3", "speed": "165", "amplitude": "200"},
    "hi": {"voice": "hi", "speed": "160", "amplitude": "200"},
    "ta": {"voice": "ta", "speed": "160", "amplitude": "200"},
    "te": {"voice": "te", "speed": "160", "amplitude": "200"},
    "kn": {"voice": "kn", "speed": "160", "amplitude": "200"},
    "ml": {"voice": "ml", "speed": "160", "amplitude": "200"},
}

PHRASES = {
    "en": {
        "pairing_started": "Pairing started.",
        "ready_to_follow": "Trolley ready to follow you.",
        "camera_on": "Camera is on. Trolley ready to follow you.",
        "camera_off": "Camera is off.",
        "system_stopped": "System stopped.",
        "shopping_thanks": "Payment successful. Thank you for shopping with us.",
        "manual_lock_ok": "Target locked. Trolley ready to follow you.",
        "manual_lock_wait": "Target sampled. Please stand in front of the camera.",
        "person_lock": "Person identified. Trolley ready to follow you.",
        "no_person_detected": "No person detected. Please stand in front of the camera.",
        "lock_cleared": "Target lock cleared.",
        "follow_started": "Follow mode started. Please move slowly.",
        "follow_stopped": "Follow mode stopped.",
        "target_lost": "System out of focus. Please come in front of the camera.",
        "move_left_hint": "Please move a little to the left.",
        "move_right_hint": "Please move a little to the right.",
        "follow_forward": "Following target.",
        "follow_hold": "Target is close. Holding position.",
        "move_aside": "Object detected. Please move aside.",
    },
    "hi": {
        "pairing_started": "पेयरिंग शुरू हो गई है।",
        "ready_to_follow": "ट्रॉली आपके पीछे चलने के लिए तैयार है।",
        "camera_on": "कैमरा चालू है। ट्रॉली आपके पीछे चलने के लिए तैयार है।",
        "camera_off": "कैमरा बंद है।",
        "system_stopped": "सिस्टम बंद कर दिया गया है।",
        "shopping_thanks": "भुगतान सफल हुआ। हमारे साथ खरीदारी करने के लिए धन्यवाद।",
        "manual_lock_ok": "लक्ष्य लॉक हो गया। ट्रॉली आपके पीछे चलने के लिए तैयार है।",
        "manual_lock_wait": "लक्ष्य चुना गया। कृपया कैमरे के सामने खड़े हों।",
        "person_lock": "व्यक्ति की पहचान हो गई। ट्रॉली आपके पीछे चलने के लिए तैयार है।",
        "no_person_detected": "कोई व्यक्ति नहीं मिला। कृपया कैमरे के सामने खड़े हों।",
        "lock_cleared": "लक्ष्य लॉक हटा दिया गया।",
        "follow_started": "फॉलो मोड शुरू हो गया है। कृपया धीरे चलें।",
        "follow_stopped": "फॉलो मोड बंद हो गया है।",
        "target_lost": "सिस्टम का फोकस हट गया है। कृपया कैमरे के सामने आएं।",
        "move_left_hint": "कृपया थोड़ा बाईं ओर आएं।",
        "move_right_hint": "कृपया थोड़ा दाईं ओर आएं।",
        "follow_forward": "लक्ष्य का पीछा किया जा रहा है।",
        "follow_hold": "लक्ष्य पास है। ट्रॉली रुकी हुई है।",
        "move_aside": "कोई वस्तु सामने है। कृपया एक तरफ हो जाएं।",
    },
    "ta": {
        "pairing_started": "இணைப்பு தொடங்கியது.",
        "ready_to_follow": "ட்ராலி உங்களை பின்தொடர தயாராக உள்ளது.",
        "camera_on": "கேமரா இயங்குகிறது. ட்ராலி உங்களை பின்தொடர தயாராக உள்ளது.",
        "camera_off": "கேமரா அணைக்கப்பட்டது.",
        "system_stopped": "அமைப்பு நிறுத்தப்பட்டது.",
        "shopping_thanks": "கட்டணம் வெற்றி. எங்களுடன் வாங்கியதற்கு நன்றி.",
        "manual_lock_ok": "இலக்கு பூட்டப்பட்டது. ட்ராலி உங்களை பின்தொடர தயாராக உள்ளது.",
        "manual_lock_wait": "இலக்கு தேர்ந்தெடுக்கப்பட்டது. தயவுசெய்து கேமரா முன் நிற்கவும்.",
        "person_lock": "நபர் கண்டறியப்பட்டார். ட்ராலி உங்களை பின்தொடர தயாராக உள்ளது.",
        "no_person_detected": "நபர் எவரும் காணப்படவில்லை. தயவுசெய்து கேமரா முன் நிற்கவும்.",
        "lock_cleared": "இலக்கு பூட்டு நீக்கப்பட்டது.",
        "follow_started": "பின்தொடரும் நிலை தொடங்கியது. தயவுசெய்து மெதுவாக நகரவும்.",
        "follow_stopped": "பின்தொடரும் நிலை நிறுத்தப்பட்டது.",
        "target_lost": "அமைப்பு கவனம் இழந்துவிட்டது. தயவுசெய்து கேமரா முன் வாருங்கள்.",
        "move_left_hint": "தயவுசெய்து சிறிது இடப்பக்கமாக நகரவும்.",
        "move_right_hint": "தயவுசெய்து சிறிது வலப்பக்கமாக நகரவும்.",
        "follow_forward": "இலக்கை பின்தொடருகிறது.",
        "follow_hold": "இலக்கு அருகில் உள்ளது. நிலை தக்கவைக்கப்படுகிறது.",
        "move_aside": "முன்னால் பொருள் உள்ளது. தயவுசெய்து ஓரமாக நிற்கவும்.",
    },
}


def _get_phrase(lang, key):
    return PHRASES.get(lang, PHRASES["en"]).get(key, PHRASES["en"].get(key, key))


def set_language(lang):
    global _active_language
    _active_language = lang if lang in VOICE_SETTINGS else "en"


def _speak_worker(text, lang):
    speaker = shutil.which("espeak")
    if not speaker:
        print(f"[VOICE:{lang}] {text}")
        return

    settings = VOICE_SETTINGS.get(lang, VOICE_SETTINGS["en"])
    try:
        subprocess.Popen(
            [speaker, "-v", settings["voice"], "-s", settings["speed"], "-a", settings["amplitude"], text],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception as exc:
        print(f"[VOICE ERROR] {exc}: {text}")


def speak(text, lang=None):
    active = lang if lang in VOICE_SETTINGS else _active_language
    thread = threading.Thread(target=_speak_worker, args=(text, active), daemon=True)
    thread.start()


def speak_phrase(key, lang=None):
    active = lang if lang in VOICE_SETTINGS else _active_language
    speak(_get_phrase(active, key), active)


def speak_once(key, text=None, cooldown=4.0, lang=None):
    active = lang if lang in VOICE_SETTINGS else _active_language
    now = time.monotonic()
    dedupe_key = f"{active}:{key}"
    with _lock:
        last = _last_spoken.get(dedupe_key, 0.0)
        if now - last < cooldown:
            return False
        _last_spoken[dedupe_key] = now
    speak(text or _get_phrase(active, key), active)
    return True
