import React, { createContext, useContext, useState } from 'react';

// Trilingual Dictionary for Signs & Common Vocabulary (English, Telugu, Hindi)
export const TRILINGUAL_DICTIONARY = {
  // Signs
  "Hello": {
    en: "Hello",
    te: "నమస్కారం (Namaskaram)",
    hi: "नमस्ते (Namaste)",
    speechEn: "Hello, greetings.",
    speechTe: "నమస్కారం, శుభోదయం.",
    speechHi: "नमस्ते, आप कैसे हैं?"
  },
  "Namaste": {
    en: "Namaste",
    te: "నమస్కారం (Namaskaram)",
    hi: "नमस्ते (Namaste)",
    speechEn: "Namaste, warm greetings.",
    speechTe: "నమస్కారం, శుభోదయం.",
    speechHi: "नमस्ते, सादर अभिवादन।"
  },
  "Book": {
    en: "Book",
    te: "పుస్తకం (Pustakam)",
    hi: "किताब (Kitaab)",
    speechEn: "Book or reading material.",
    speechTe: "పుస్తకం.",
    speechHi: "किताब।"
  },
  "Thank You": {
    en: "Thank You",
    te: "ధన్యవాదాలు (Dhanyavadalu)",
    hi: "धन्यवाद (Dhanyavaad)",
    speechEn: "Thank you very much.",
    speechTe: "మీకు చాలా ధన్యవాదాలు.",
    speechHi: "आपका बहुत-बहुत धन्यवाद।"
  },
  "Help": {
    en: "Help",
    te: "సహాయం (Sahayam)",
    hi: "मदद (Madad)",
    speechEn: "I need immediate help or assistance.",
    speechTe: "నాకు వెంటనే సహాయం కావాలి.",
    speechHi: "मुझे तुरंत सहायता चाहिए।"
  },
  "Doctor": {
    en: "Doctor",
    te: "వైద్యుడు (Vaidyudu)",
    hi: "चिकित्सक / डॉक्टर (Doctor)",
    speechEn: "I need to see a doctor immediately.",
    speechTe: "నేను వెంటనే డాక్టర్ ని కలవాలి.",
    speechHi: "मुझे तुरंत डॉक्टर से मिलना है।"
  },
  "Water": {
    en: "Water",
    te: "నీరు (Neeru)",
    hi: "पानी (Paani)",
    speechEn: "Could I please have drinking water?",
    speechTe: "దయచేసి మంచి నీళ్లు ఇవ్వగలరా?",
    speechHi: "कृपया मुझे पीने का पानी दीजिए।"
  },
  "Yes": {
    en: "Yes",
    te: "అవును (Avunu)",
    hi: "हाँ (Haan)",
    speechEn: "Yes, I agree.",
    speechTe: "అవును, నేను అంగీకరిస్తున్నాను.",
    speechHi: "हाँ, मैं सहमत हूँ।"
  },
  "No": {
    en: "No",
    te: "కాదు / వద్దు (Kaadu)",
    hi: "नहीं (Nahi)",
    speechEn: "No, I disagree.",
    speechTe: "కాదు, నేను అంగీకరించను.",
    speechHi: "नहीं, ऐसा नहीं है।"
  },
  "Price": {
    en: "Price / Cost",
    te: "వెల / ధర (Dhara)",
    hi: "कीमत / मूल्य (Keemat)",
    speechEn: "How much does this item cost?",
    speechTe: "దీని ఖరీదు లేదా ధర ఎంత?",
    speechHi: "इस वस्तु की कीमत कितनी है?"
  },
  "Police": {
    en: "Police",
    te: "పోలీస్ (Police)",
    hi: "पुलिस (Police)",
    speechEn: "Please call the police immediately.",
    speechTe: "దయచేసి వెంటనే పోలీసులకు ఫోన్ చేయండి.",
    speechHi: "कृपया तुरंत पुलिस को सूचित करें।"
  },
  "Hospital": {
    en: "Hospital",
    te: "ఆసుపత్రి (Aasupatri)",
    hi: "अस्पताल (Aspataal)",
    speechEn: "Where is the nearest hospital?",
    speechTe: "దగ్గర్లోని ఆసుపత్రి ఎక్కడ ఉంది?",
    speechHi: "निकटतम अस्पताल कहाँ है?"
  }
  // Word-level signs from the INCLUDE-trained recognition model (Colours and Seasons). Telugu/Hindi glosses are plain dictionary words.
  ,"Black": {
    en: "Black",
    te: "నలుపు (Nalupu)",
    hi: "काला (Kaala)",
    speechEn: "Black.",
    speechTe: "నలుపు.",
    speechHi: "काला।"
  }
  ,"Blue": {
    en: "Blue",
    te: "నీలం (Neelam)",
    hi: "नीला (Neela)",
    speechEn: "Blue.",
    speechTe: "నీలం.",
    speechHi: "नीला।"
  }
  ,"Brown": {
    en: "Brown",
    te: "గోధుమ రంగు (Godhuma)",
    hi: "भूरा (Bhoora)",
    speechEn: "Brown.",
    speechTe: "గోధుమ రంగు.",
    speechHi: "भूरा।"
  }
  ,"Green": {
    en: "Green",
    te: "ఆకుపచ్చ (Aakupacha)",
    hi: "हरा (Hara)",
    speechEn: "Green.",
    speechTe: "ఆకుపచ్చ.",
    speechHi: "हरा।"
  }
  ,"Grey": {
    en: "Grey",
    te: "బూడిద రంగు (Boodida)",
    hi: "स्लेटी (Sleti)",
    speechEn: "Grey.",
    speechTe: "బూడిద రంగు.",
    speechHi: "स्लेटी।"
  }
  ,"Orange": {
    en: "Orange",
    te: "నారింజ (Naarinja)",
    hi: "नारंगी (Naarangi)",
    speechEn: "Orange.",
    speechTe: "నారింజ.",
    speechHi: "नारंगी।"
  }
  ,"Pink": {
    en: "Pink",
    te: "గులాబీ (Gulaabi)",
    hi: "गुलाबी (Gulaabi)",
    speechEn: "Pink.",
    speechTe: "గులాబీ.",
    speechHi: "गुलाबी।"
  }
  ,"Red": {
    en: "Red",
    te: "ఎరుపు (Erupu)",
    hi: "लाल (Laal)",
    speechEn: "Red.",
    speechTe: "ఎరుపు.",
    speechHi: "लाल।"
  }
  ,"White": {
    en: "White",
    te: "తెలుపు (Telupu)",
    hi: "सफेद (Safed)",
    speechEn: "White.",
    speechTe: "తెలుపు.",
    speechHi: "सफेद।"
  }
  ,"Yellow": {
    en: "Yellow",
    te: "పసుపు (Pasupu)",
    hi: "पीला (Peela)",
    speechEn: "Yellow.",
    speechTe: "పసుపు.",
    speechHi: "पीला।"
  }
  ,"Colour": {
    en: "Colour",
    te: "రంగు (Rangu)",
    hi: "रंग (Rang)",
    speechEn: "Colour.",
    speechTe: "రంగు.",
    speechHi: "रंग।"
  }
  ,"Season": {
    en: "Season",
    te: "రుతువు (Ruthuvu)",
    hi: "मौसम (Mausam)",
    speechEn: "Season.",
    speechTe: "రుతువు.",
    speechHi: "मौसम।"
  }
  ,"Spring": {
    en: "Spring",
    te: "వసంతం (Vasantham)",
    hi: "वसंत (Vasant)",
    speechEn: "Spring.",
    speechTe: "వసంతం.",
    speechHi: "वसंत।"
  }
  ,"Summer": {
    en: "Summer",
    te: "వేసవి (Vesavi)",
    hi: "गर्मी (Garmi)",
    speechEn: "Summer.",
    speechTe: "వేసవి.",
    speechHi: "गर्मी।"
  }
  ,"Winter": {
    en: "Winter",
    te: "శీతాకాలం (Sheethakalam)",
    hi: "सर्दी (Sardi)",
    speechEn: "Winter.",
    speechTe: "శీతాకాలం.",
    speechHi: "सर्दी।"
  }
  ,"Fall": {
    en: "Fall",
    te: "శరదృతువు (Sharadruthuvu)",
    hi: "पतझड़ (Patjhad)",
    speechEn: "Fall.",
    speechTe: "శరదృతువు.",
    speechHi: "पतझड़।"
  }
};

const UI_TRANSLATIONS = {
  en: {
    brandSubtitle: "Beyond Words. Beyond Barriers.",
    liveHub: "Live Communication Hub",
    scenarios: "Scenario Assist",
    academy: "ISL Academy",
    aiAssistant: "Mitra AI Assistant",
    analytics: "Learning Analytics",
    cameraStatus: "ISL Camera Feed",
    micStatus: "Hearing Voice Input",
    speakAloud: "Speak Audio",
    contrastMode: "High Contrast",
    lowConfidence: "Low confidence. Please retry."
  },
  te: {
    brandSubtitle: "మాటలకు అతీతం. హద్దులు లేని సంభాషణ.",
    liveHub: "ప్రత్యక్ష సంభాషణ కేంద్రం",
    scenarios: "సందర్భోచిత సహాయం",
    academy: "సంకేతిక అకాడమీ",
    aiAssistant: "మిత్ర AI సహాయకుడు",
    analytics: "అభ్యాస గణాంకాలు",
    cameraStatus: "సంకేత భాష కెమెరా",
    micStatus: "వాయిస్ ఇన్పుట్ రికార్డింగ్",
    speakAloud: "వినండి",
    contrastMode: "హై కాంట్రాస్ట్",
    lowConfidence: "గుర్తింపు తక్కువగా ఉంది. దయచేసి మళ్లీ ప్రయత్నించండి."
  },
  hi: {
    brandSubtitle: "शब्दों से परे। सीमाओं से पार।",
    liveHub: "लाइव संचार हब",
    scenarios: "दैनिक परिदृश्य",
    academy: "सांकेतिक अकादमी",
    aiAssistant: "मित्रा AI सहायक",
    analytics: "प्रगति और विश्लेषण",
    cameraStatus: "सांकेतिक कैमरा फ़ीड",
    micStatus: "आवाज़ इनपुट रिकॉर्डिंग",
    speakAloud: "आवाज़ सुनें",
    contrastMode: "हाई कंट्रास्ट",
    lowConfidence: "पहचान सटीकता कम है। कृपया पुनः प्रयास करें।"
  }
};

const LanguageContext = createContext();

export const LanguageProvider = ({ children }) => {
  const [currentLang, setCurrentLang] = useState('en'); // 'en' | 'te' | 'hi'

  const t = (key) => {
    return UI_TRANSLATIONS[currentLang]?.[key] || UI_TRANSLATIONS['en']?.[key] || key;
  };

  const translateSign = (signName) => {
    const entry = TRILINGUAL_DICTIONARY[signName];
    if (!entry) return { text: signName, speech: signName };
    return {
      text: entry[currentLang] || entry.en,
      speech: entry[`speech${currentLang.charAt(0).toUpperCase() + currentLang.slice(1)}`] || entry.speechEn
    };
  };

  return (
    <LanguageContext.Provider value={{ currentLang, setCurrentLang, t, translateSign, TRILINGUAL_DICTIONARY }}>
      {children}
    </LanguageContext.Provider>
  );
};

export const useLanguage = () => useContext(LanguageContext);
export default LanguageContext;
