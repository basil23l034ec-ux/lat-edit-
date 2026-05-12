const voiceMessages = {
    en: {
        welcomeStore: "Welcome to the supermarket.",
        pairingStarted: "Pairing started.",
        mobileReady: "System connected. Ready to follow you.",
    },
    hi: {
        welcomeStore: "सुपर मार्केट में आपका स्वागत है।",
        pairingStarted: "पेयरिंग शुरू हो गई है।",
        mobileReady: "सिस्टम जुड़ गया है। आपके पीछे चलने के लिए तैयार है।",
    },
    ta: {
        welcomeStore: "சூப்பர் மார்க்கெட்டிற்கு வரவேற்கிறோம்.",
        pairingStarted: "இணைப்பு தொடங்கியது.",
        mobileReady: "அமைப்பு இணைக்கப்பட்டது. உங்களை பின்தொடர தயாராக உள்ளது.",
    },
    te: {
        welcomeStore: "సూపర్ మార్కెట్‌కు స్వాగతం.",
        pairingStarted: "పేరింగ్ ప్రారంభమైంది.",
        mobileReady: "సిస్టమ్ కనెక్ట్ అయింది. మిమ్మల్ని అనుసరించడానికి సిద్ధంగా ఉంది.",
    },
    kn: {
        welcomeStore: "ಸೂಪರ್ ಮಾರ್ಕೆಟ್‌ಗೆ ಸ್ವಾಗತ.",
        pairingStarted: "ಜೋಡಣೆ ಪ್ರಾರಂಭವಾಗಿದೆ.",
        mobileReady: "ವ್ಯವಸ್ಥೆ ಸಂಪರ್ಕಗೊಂಡಿದೆ. ನಿಮ್ಮನ್ನು ಅನುಸರಿಸಲು ಸಿದ್ಧವಾಗಿದೆ.",
    },
    ml: {
        welcomeStore: "സൂപ്പർ മാർക്കറ്റിലേക്ക് സ്വാഗതം.",
        pairingStarted: "പെയറിംഗ് ആരംഭിച്ചു.",
        mobileReady: "സിസ്റ്റം ബന്ധിപ്പിച്ചു. നിങ്ങളെ പിന്തുടരാൻ തയ്യാറാണ്.",
    },
};

const voiceLangMap = {
    en: "en-US",
    hi: "hi-IN",
    ta: "ta-IN",
    te: "te-IN",
    kn: "kn-IN",
    ml: "ml-IN",
};

function getSelectedLanguageCode() {
    return localStorage.getItem("selectedLanguage") || "en";
}

function getVoiceMessage(key, langCode = getSelectedLanguageCode()) {
    return (voiceMessages[langCode] && voiceMessages[langCode][key]) || voiceMessages.en[key] || key;
}

function speakUiMessage(key, overrideLang) {
    if (!("speechSynthesis" in window)) return;
    const langCode = overrideLang || getSelectedLanguageCode();
    const utterance = new SpeechSynthesisUtterance(getVoiceMessage(key, langCode));
    utterance.lang = voiceLangMap[langCode] || "en-US";
    utterance.rate = 0.95;
    utterance.pitch = 1.0;
    utterance.volume = 1.0;
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
}

window.getSelectedLanguageCode = getSelectedLanguageCode;
window.getVoiceMessage = getVoiceMessage;
window.speakUiMessage = speakUiMessage;
