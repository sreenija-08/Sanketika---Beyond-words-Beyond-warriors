// Scenario Assist phrase library.
//
// HOW TO ADD A VERIFIED ISL VIDEO LATER
//   1. Put the web-encoded clip (H.264 .mp4) and a poster (.jpg) in /public/videos/isl/.
//   2. Add an entry to ISL_VIDEOS below with its source (one of ISL_VIDEO_SOURCES, or a new one
//      with title, authors, license and link) and the exact sentence the clip is labelled with.
//   3. Set `video: '<entry id>'` on the phrase. Nothing else needs to change.
//   Only use recordings whose licence allows redistribution, and never attach a clip whose label
//   does not match the phrase.
//
// TRANSLATIONS: the Telugu and Hindi lines were written for this library (there is no translation
// service in the project for full sentences) and should be reviewed by native speakers.
// Where Hindi grammar depends on the speaker's gender, a gender-neutral form is used.

export const ISL_VIDEO_SOURCES = {
  isl_csltr: {
    short: 'ISL-CSLTR corpus',
    title: 'ISL-CSLTR: Indian Sign Language Dataset for Continuous Sign Language Translation and Recognition',
    authors: 'Elakkiya R & Natarajan B (SASTRA Deemed University)',
    signers: 'Recorded with native signers of Navajeevan Residential School for the Deaf (Andhra Pradesh) and student volunteers of SASTRA University.',
    license: 'CC BY 4.0',
    licenseUrl: 'https://creativecommons.org/licenses/by/4.0/',
    url: 'https://doi.org/10.17632/kcmpdxky7p.1',
    year: 2021
  },
  islvt: {
    short: 'ISLVT dataset',
    title: 'Indian Sign Language Video and Text dataset for sentences (ISLVT)',
    authors: 'Prachi Waghmare & Ashwini Deshpande (Cummins College of Engineering for Women)',
    signers: 'Recorded with one professional ISL signer.',
    license: 'CC BY 4.0',
    licenseUrl: 'https://creativecommons.org/licenses/by/4.0/',
    url: 'https://doi.org/10.17632/98mzk82wbb.1',
    year: 2024
  }
};

export const VIDEO_CHANGES_NOTE =
  'Changes made for SANKETIKA: re-encoded to H.264 at up to 480p, audio removed. The signing itself is unedited.';

// Each entry: the sentence the dataset labels the recording with, and 1–2 recordings
// (different signers sign some phrases differently).
export const ISL_VIDEOS = {
  i_need_water: { source: 'isl_csltr', signedSentence: 'I need water', recordings: ['i_need_water', 'i_need_water_b'] },
  help_me: { source: 'isl_csltr', signedSentence: 'Help me', recordings: ['help_me'] },
  fever: { source: 'isl_csltr', signedSentence: 'I am suffering from fever', recordings: ['fever', 'fever_b'] },
  got_hurt: { source: 'isl_csltr', signedSentence: 'I got hurt', recordings: ['got_hurt', 'got_hurt_b'] },
  feeling_cold: { source: 'isl_csltr', signedSentence: 'I am feeling cold', recordings: ['feeling_cold', 'feeling_cold_b'] },
  tired: { source: 'isl_csltr', signedSentence: 'I am tired', recordings: ['tired', 'tired_b'] },
  hungry: { source: 'isl_csltr', signedSentence: 'I am hungry', recordings: ['hungry', 'hungry_b'] },
  bring_water: { source: 'isl_csltr', signedSentence: 'Bring water for me', recordings: ['bring_water', 'bring_water_b'] },
  pour_water: { source: 'isl_csltr', signedSentence: 'Pour some more water into the glass', recordings: ['pour_water', 'pour_water_b'] },
  train_leave: { source: 'isl_csltr', signedSentence: 'When will the train leave?', recordings: ['train_leave', 'train_leave_b'] },
  repeat_please: { source: 'isl_csltr', signedSentence: 'Can you repeat that please?', recordings: ['repeat_please'] },
  talk_slower: { source: 'isl_csltr', signedSentence: 'Could you please talk slower?', recordings: ['talk_slower', 'talk_slower_b'] },
  not_sure: { source: 'isl_csltr', signedSentence: 'I am not really sure', recordings: ['not_sure', 'not_sure_b'] },
  stopped_by_someone: { source: 'isl_csltr', signedSentence: 'I was stopped by someone', recordings: ['stopped_by_someone', 'stopped_by_someone_b'] },
  do_not_hurt_me: { source: 'isl_csltr', signedSentence: 'Do not hurt me', recordings: ['do_not_hurt_me', 'do_not_hurt_me_b'] },
  thank_you_so_much: { source: 'isl_csltr', signedSentence: 'Thank you so much', recordings: ['thank_you_so_much', 'thank_you_so_much_b'] },
  hi_how_are_you: { source: 'isl_csltr', signedSentence: 'Hi, how are you?', recordings: ['hi_how_are_you', 'hi_how_are_you_b'] },
  nice_to_meet_you: { source: 'isl_csltr', signedSentence: 'Nice to meet you', recordings: ['nice_to_meet_you', 'nice_to_meet_you_b'] },
  you_are_welcome: { source: 'isl_csltr', signedSentence: 'You are welcome', recordings: ['you_are_welcome'] },
  phone_number: { source: 'isl_csltr', signedSentence: 'What is your phone number?', recordings: ['phone_number', 'phone_number_b'] },
  how_can_i_help: { source: 'isl_csltr', signedSentence: 'How can I help you?', recordings: ['how_can_i_help'] },
  my_name_is: { source: 'isl_csltr', signedSentence: 'My name is … (the signer fingerspells a name)', recordings: ['my_name_is', 'my_name_is_b'] },
  medicine_take_this: { source: 'isl_csltr', signedSentence: 'You need a medicine, take this one', recordings: ['medicine_take_this', 'medicine_take_this_b'] },
  ticket_cost: { source: 'islvt', signedSentence: 'What is the cost of tickets?', gloss: 'TICKETS COST WHAT', recordings: ['ticket_cost'] },
  grandfather_sick: { source: 'islvt', signedSentence: 'Grandfather is sick', gloss: 'GRANDFATHER SICK', recordings: ['grandfather_sick'] },
  food_tasty: { source: 'islvt', signedSentence: 'Food is tasty', gloss: 'FOOD TASTE GOOD', recordings: ['food_tasty'] },
  bathroom: { source: 'islvt', signedSentence: 'I go to the bathroom', gloss: 'I BATHROOM GO', recordings: ['bathroom'] }
};

export const videoFileUrl = (recordingId) => `/videos/isl/${recordingId}.mp4`;
export const videoPosterUrl = (recordingId) => `/videos/isl/${recordingId}.jpg`;

// Places the user can pick. `icon` is a lucide-react icon name resolved in the component.
export const PLACES = [
  { id: 'all', label: 'All places', icon: 'LayoutGrid' },
  { id: 'everyday', label: 'Everyday basics', icon: 'MessageCircle' },
  { id: 'hospital', label: 'Hospital', icon: 'HeartPulse' },
  { id: 'pharmacy', label: 'Pharmacy', icon: 'Pill' },
  { id: 'mall', label: 'Shopping Mall', icon: 'ShoppingBag' },
  { id: 'restaurant', label: 'Restaurant', icon: 'UtensilsCrossed' },
  { id: 'bus', label: 'Bus Station', icon: 'Bus' },
  { id: 'railway', label: 'Railway Station', icon: 'TrainFront' },
  { id: 'airport', label: 'Airport', icon: 'Plane' },
  { id: 'school', label: 'School / College', icon: 'GraduationCap' },
  { id: 'police', label: 'Police Station', icon: 'Siren' },
  { id: 'hotel', label: 'Hotel', icon: 'BedDouble' },
  { id: 'bank', label: 'Bank', icon: 'Landmark' },
  { id: 'government', label: 'Government Office', icon: 'Building2' }
];

export const SITUATIONS = {
  everyday: 'Everyday Basics',
  hospital: 'Hospitals & Clinics',
  pharmacy: 'Pharmacy',
  shopping: 'Shopping & Retail',
  restaurant: 'Restaurants & Food',
  transport: 'Public Transport & Travel',
  station: 'Railway Station & Airport',
  education: 'Classroom & Education',
  emergency: 'Police Station & Emergency',
  hotel: 'Hotels & Accommodation',
  bank: 'Banking',
  government: 'Government Office'
};

const p = (id, situation, places, en, te, hi, video = null, urgent = false) => ({ id, situation, places, en, te, hi, video, urgent });

export const PHRASES = [
  // Everyday basics
  p('x01', 'everyday', ['everyday'], 'I cannot hear. Please write it down.', 'నేను వినలేను. దయచేసి రాసి చూపించండి.', 'मुझे सुनाई नहीं देता। कृपया लिखकर दिखाइए।'),
  p('x02', 'everyday', ['everyday'], 'Hi, how are you?', 'హాయ్, ఎలా ఉన్నారు?', 'नमस्ते, आप कैसे हैं?', 'hi_how_are_you'),
  p('x03', 'everyday', ['everyday'], 'Nice to meet you.', 'మిమ్మల్ని కలవడం సంతోషంగా ఉంది.', 'आपसे मिलकर खुशी हुई।', 'nice_to_meet_you'),
  p('x04', 'everyday', ['everyday', 'hospital', 'police', 'hotel', 'bank', 'government'], 'My name is …', 'నా పేరు …', 'मेरा नाम … है।', 'my_name_is'),
  p('x05', 'everyday', ['everyday'], 'Thank you so much.', 'చాలా ధన్యవాదాలు.', 'बहुत-बहुत धन्यवाद।', 'thank_you_so_much'),
  p('x06', 'everyday', ['everyday'], 'You are welcome.', 'పర్వాలేదు.', 'कोई बात नहीं।', 'you_are_welcome'),
  p('x07', 'everyday', ['everyday', 'school', 'bank', 'government', 'hospital'], 'Can you repeat that, please?', 'దయచేసి మళ్ళీ చెప్పగలరా?', 'क्या आप कृपया दोबारा बता सकते हैं?', 'repeat_please'),
  p('x08', 'everyday', ['everyday', 'school', 'bank', 'government'], 'Could you please talk slower?', 'దయచేసి కొంచెం నెమ్మదిగా మాట్లాడగలరా?', 'क्या आप कृपया धीरे बोल सकते हैं?', 'talk_slower'),
  p('x09', 'everyday', ['everyday'], 'What is your phone number?', 'మీ ఫోన్ నంబర్ ఏమిటి?', 'आपका फ़ोन नंबर क्या है?', 'phone_number'),
  p('x10', 'everyday', ['everyday', 'hotel', 'bank', 'government', 'mall'], 'How can I help you? (for staff)', 'నేను మీకు ఎలా సహాయం చేయగలను?', 'मैं आपकी क्या मदद करूँ?', 'how_can_i_help'),
  p('x11', 'everyday', ['everyday', 'restaurant', 'hospital'], 'I need to go to the bathroom.', 'నేను బాత్‌రూమ్‌కి వెళ్లాలి.', 'मुझे बाथरूम जाना है।', 'bathroom'),
  p('x12', 'everyday', ['everyday', 'bank', 'government', 'hospital'], 'Please write it down for me.', 'దయచేసి నాకు రాసి ఇవ్వండి.', 'कृपया मुझे लिखकर दीजिए।'),

  // A. Hospitals & Clinics
  p('h01', 'hospital', ['hospital'], 'I am not feeling well.', 'నాకు ఒంట్లో బాగాలేదు.', 'मेरी तबीयत ठीक नहीं है।'),
  p('h02', 'hospital', ['hospital', 'pharmacy'], 'I have a headache.', 'నాకు తలనొప్పిగా ఉంది.', 'मेरे सिर में दर्द है।'),
  p('h03', 'hospital', ['hospital'], 'I have severe stomach pain.', 'నాకు కడుపులో తీవ్రమైన నొప్పి ఉంది.', 'मेरे पेट में तेज़ दर्द है।', null, true),
  p('h04', 'hospital', ['hospital'], 'I have chest pain.', 'నాకు ఛాతీలో నొప్పిగా ఉంది.', 'मेरे सीने में दर्द है।', null, true),
  p('h05', 'hospital', ['hospital'], 'I am having difficulty breathing.', 'నాకు ఊపిరి తీసుకోవడం కష్టంగా ఉంది.', 'मुझे साँस लेने में तकलीफ़ हो रही है।', null, true),
  p('h06', 'hospital', ['hospital'], 'Please call a doctor.', 'దయచేసి డాక్టర్‌ను పిలవండి.', 'कृपया डॉक्टर को बुलाइए।', null, true),
  p('h07', 'hospital', ['hospital', 'pharmacy'], 'I need medicine.', 'నాకు మందులు కావాలి.', 'मुझे दवा चाहिए।'),
  p('h08', 'hospital', ['hospital'], 'Where is the emergency room?', 'అత్యవసర విభాగం ఎక్కడ ఉంది?', 'इमरजेंसी विभाग कहाँ है?', null, true),
  p('h09', 'hospital', ['hospital', 'railway', 'airport'], 'I need a wheelchair.', 'నాకు వీల్‌చైర్ కావాలి.', 'मुझे व्हीलचेयर चाहिए।'),
  p('h10', 'hospital', ['hospital', 'government'], 'I have an appointment.', 'నాకు అపాయింట్‌మెంట్ ఉంది.', 'मेरा अपॉइंटमेंट है।'),
  p('h11', 'hospital', ['hospital', 'police', 'everyday'], 'Please help me.', 'దయచేసి నాకు సహాయం చేయండి.', 'कृपया मेरी मदद कीजिए।', 'help_me', true),
  p('h12', 'hospital', ['hospital'], 'I need water.', 'నాకు నీళ్లు కావాలి.', 'मुझे पानी चाहिए।', 'i_need_water'),
  p('h13', 'hospital', ['hospital', 'pharmacy'], 'I am suffering from fever.', 'నాకు జ్వరంగా ఉంది.', 'मुझे बुखार है।', 'fever'),
  p('h14', 'hospital', ['hospital', 'police'], 'I got hurt.', 'నాకు దెబ్బ తగిలింది.', 'मुझे चोट लगी है।', 'got_hurt', true),
  p('h15', 'hospital', ['hospital', 'hotel'], 'I am feeling cold.', 'నాకు చలిగా ఉంది.', 'मुझे ठंड लग रही है।', 'feeling_cold'),
  p('h16', 'hospital', ['hospital'], 'I am very tired.', 'నేను చాలా అలసిపోయాను.', 'मुझे बहुत थकान हो रही है।', 'tired'),
  p('h17', 'hospital', ['hospital'], 'My grandfather is sick.', 'మా తాతయ్యకు ఒంట్లో బాగాలేదు.', 'मेरे दादाजी बीमार हैं।', 'grandfather_sick'),

  // Pharmacy
  p('ph01', 'pharmacy', ['pharmacy'], 'Do you have this medicine?', 'ఈ మందు మీ దగ్గర ఉందా?', 'क्या आपके पास यह दवा है?'),
  p('ph02', 'pharmacy', ['pharmacy'], 'Here is my prescription.', 'ఇదిగో నా ప్రిస్క్రిప్షన్.', 'यह मेरा प्रिस्क्रिप्शन है।'),
  p('ph03', 'pharmacy', ['pharmacy'], 'How should I take this medicine?', 'ఈ మందు ఎలా వేసుకోవాలి?', 'यह दवा कैसे लेनी है?'),
  p('ph04', 'pharmacy', ['pharmacy', 'hospital'], 'I am allergic to this medicine.', 'నాకు ఈ మందు వల్ల అలర్జీ వస్తుంది.', 'मुझे इस दवा से एलर्जी है।'),
  p('ph05', 'pharmacy', ['pharmacy'], 'You need a medicine, take this one. (pharmacist)', 'మీకు మందు కావాలి, ఇది వేసుకోండి.', 'आपको दवा चाहिए, यह लीजिए।', 'medicine_take_this'),

  // B. Shopping & Retail
  p('s01', 'shopping', ['mall'], 'How much does this cost?', 'దీని ధర ఎంత?', 'इसकी कीमत कितनी है?'),
  p('s02', 'shopping', ['mall'], 'What is the price?', 'ధర ఎంత?', 'दाम क्या है?'),
  p('s03', 'shopping', ['mall'], 'I want to buy this.', 'నేను ఇది కొనాలనుకుంటున్నాను.', 'मुझे यह खरीदना है।'),
  p('s04', 'shopping', ['mall'], 'Do you have another size?', 'వేరే సైజు ఉందా?', 'क्या दूसरा साइज़ है?'),
  p('s05', 'shopping', ['mall'], 'Where is the billing counter?', 'బిల్లింగ్ కౌంటర్ ఎక్కడ ఉంది?', 'बिलिंग काउंटर कहाँ है?'),
  p('s06', 'shopping', ['mall', 'restaurant', 'hotel'], 'Can I pay by card?', 'నేను కార్డుతో చెల్లించవచ్చా?', 'क्या कार्ड से भुगतान हो सकता है?'),
  p('s07', 'shopping', ['mall', 'restaurant', 'pharmacy'], 'Can I pay using UPI?', 'నేను UPI ద్వారా చెల్లించవచ్చా?', 'क्या UPI से भुगतान हो सकता है?'),
  p('s08', 'shopping', ['mall', 'pharmacy'], 'Please give me a receipt.', 'దయచేసి రసీదు ఇవ్వండి.', 'कृपया मुझे रसीद दीजिए।'),
  p('s09', 'shopping', ['mall'], 'I am just looking.', 'నేను ఊరికే చూస్తున్నాను.', 'बस देख रहे हैं।'),
  p('s10', 'shopping', ['mall'], 'Where can I find this product?', 'ఈ వస్తువు ఎక్కడ దొరుకుతుంది?', 'यह सामान कहाँ मिलेगा?'),

  // C. Restaurants & Food
  p('r01', 'restaurant', ['restaurant'], 'I would like to order food.', 'నేను భోజనం ఆర్డర్ చేయాలనుకుంటున్నాను.', 'मुझे खाना ऑर्डर करना है।'),
  p('r02', 'restaurant', ['restaurant'], 'Please show me the menu.', 'దయచేసి మెనూ చూపించండి.', 'कृपया मुझे मेन्यू दिखाइए।'),
  p('r03', 'restaurant', ['restaurant'], 'I want water.', 'నాకు నీళ్లు కావాలి.', 'मुझे पानी चाहिए।', 'i_need_water'),
  p('r04', 'restaurant', ['restaurant'], 'Is this vegetarian?', 'ఇది శాకాహారమా?', 'क्या यह शाकाहारी है?'),
  p('r05', 'restaurant', ['restaurant'], 'Is this spicy?', 'ఇది కారంగా ఉంటుందా?', 'क्या यह तीखा है?'),
  p('r06', 'restaurant', ['restaurant'], 'I am allergic to this food.', 'నాకు ఈ ఆహారం వల్ల అలర్జీ వస్తుంది.', 'मुझे इस खाने से एलर्जी है।'),
  p('r07', 'restaurant', ['restaurant'], 'Please bring the bill.', 'దయచేసి బిల్లు తీసుకురండి.', 'कृपया बिल लाइए।'),
  p('r08', 'restaurant', ['restaurant', 'mall', 'bus', 'railway', 'airport'], 'Where is the washroom?', 'వాష్‌రూమ్ ఎక్కడ ఉంది?', 'वॉशरूम कहाँ है?'),
  p('r09', 'restaurant', ['restaurant'], 'I need a table for two.', 'మాకు ఇద్దరికి టేబుల్ కావాలి.', 'हमें दो लोगों के लिए टेबल चाहिए।'),
  p('r10', 'restaurant', ['restaurant'], 'I am hungry.', 'నాకు ఆకలిగా ఉంది.', 'मुझे भूख लगी है।', 'hungry'),
  p('r11', 'restaurant', ['restaurant', 'hotel'], 'Please bring water for me.', 'దయచేసి నాకు నీళ్లు తీసుకురండి.', 'कृपया मेरे लिए पानी लाइए।', 'bring_water'),
  p('r12', 'restaurant', ['restaurant'], 'Please pour some more water into the glass.', 'దయచేసి గ్లాసులో ఇంకొంచెం నీళ్లు పోయండి.', 'कृपया गिलास में थोड़ा और पानी डालिए।', 'pour_water'),
  p('r13', 'restaurant', ['restaurant'], 'The food is tasty.', 'భోజనం రుచిగా ఉంది.', 'खाना स्वादिष्ट है।', 'food_tasty'),

  // D. Public Transport & Travel
  p('t01', 'transport', ['bus'], 'Where is the bus stop?', 'బస్ స్టాప్ ఎక్కడ ఉంది?', 'बस स्टॉप कहाँ है?'),
  p('t02', 'transport', ['bus'], 'Where is the railway station?', 'రైల్వే స్టేషన్ ఎక్కడ ఉంది?', 'रेलवे स्टेशन कहाँ है?'),
  p('t03', 'transport', ['bus', 'railway', 'airport'], 'Where can I get a ticket?', 'టికెట్ ఎక్కడ దొరుకుతుంది?', 'टिकट कहाँ मिलेगा?'),
  p('t04', 'transport', ['bus'], 'When will the bus arrive?', 'బస్సు ఎప్పుడు వస్తుంది?', 'बस कब आएगी?'),
  p('t05', 'transport', ['railway'], 'Which platform should I go to?', 'నేను ఏ ప్లాట్‌ఫారమ్‌కు వెళ్లాలి?', 'मुझे किस प्लेटफ़ॉर्म पर जाना है?'),
  p('t06', 'transport', ['bus', 'railway', 'airport'], 'I want to go to this address.', 'నేను ఈ చిరునామాకు వెళ్లాలి.', 'मुझे इस पते पर जाना है।'),
  p('t07', 'transport', ['bus', 'railway'], 'Please tell me when we reach my stop.', 'నా స్టాప్ వచ్చినప్పుడు దయచేసి చెప్పండి.', 'मेरा स्टॉप आने पर कृपया मुझे बताइए।'),
  p('t08', 'transport', ['bus'], 'I missed my bus.', 'నేను నా బస్సు మిస్ అయ్యాను.', 'मेरी बस छूट गई।'),
  p('t09', 'transport', ['bus', 'railway', 'airport'], 'Where is the taxi stand?', 'టాక్సీ స్టాండ్ ఎక్కడ ఉంది?', 'टैक्सी स्टैंड कहाँ है?'),
  p('t10', 'transport', ['railway', 'airport', 'hotel', 'bus'], 'I need help with my luggage.', 'నా లగేజీకి సహాయం కావాలి.', 'मुझे सामान उठाने में मदद चाहिए।'),
  p('t11', 'transport', ['railway'], 'When will the train leave?', 'రైలు ఎప్పుడు బయలుదేరుతుంది?', 'ट्रेन कब छूटेगी?', 'train_leave'),
  p('t12', 'transport', ['bus', 'railway', 'airport'], 'What is the cost of the tickets?', 'టికెట్ల ధర ఎంత?', 'टिकट की कीमत क्या है?', 'ticket_cost'),

  // G. Railway Station & Airport
  p('a01', 'station', ['railway', 'airport', 'mall', 'hotel', 'government', 'hospital'], 'Where is the entrance?', 'ప్రవేశ ద్వారం ఎక్కడ ఉంది?', 'प्रवेश द्वार कहाँ है?'),
  p('a02', 'station', ['airport'], 'Where is the departure gate?', 'డిపార్చర్ గేట్ ఎక్కడ ఉంది?', 'डिपार्चर गेट कहाँ है?'),
  p('a03', 'station', ['airport', 'railway'], 'Where is the baggage counter?', 'బ్యాగేజ్ కౌంటర్ ఎక్కడ ఉంది?', 'बैगेज काउंटर कहाँ है?'),
  p('a04', 'station', ['airport'], 'My flight is delayed.', 'నా ఫ్లైట్ ఆలస్యమైంది.', 'मेरी फ़्लाइट लेट है।'),
  p('a05', 'station', ['railway'], 'My train is delayed.', 'నా రైలు ఆలస్యమైంది.', 'मेरी ट्रेन लेट है।'),
  p('a06', 'station', ['railway', 'airport', 'bus', 'mall', 'hospital', 'government'], 'Where is the information desk?', 'సమాచార కేంద్రం ఎక్కడ ఉంది?', 'पूछताछ काउंटर कहाँ है?'),
  p('a07', 'station', ['railway', 'airport', 'bus'], 'I need assistance.', 'నాకు సహాయం కావాలి.', 'मुझे सहायता चाहिए।'),
  p('a08', 'station', ['airport', 'railway'], 'Where can I collect my luggage?', 'నా లగేజీ ఎక్కడ తీసుకోవాలి?', 'मेरा सामान कहाँ मिलेगा?'),

  // E. Classroom & Education
  p('e01', 'education', ['school'], 'I don’t understand.', 'నాకు అర్థం కాలేదు.', 'मुझे समझ नहीं आया।'),
  p('e02', 'education', ['school'], 'Please explain again.', 'దయచేసి మళ్ళీ వివరించండి.', 'कृपया फिर से समझाइए।'),
  p('e03', 'education', ['school', 'bank', 'government'], 'Can you write it down?', 'మీరు దాన్ని రాసి ఇవ్వగలరా?', 'क्या आप इसे लिखकर दे सकते हैं?'),
  p('e04', 'education', ['school'], 'I have a question.', 'నాకు ఒక ప్రశ్న ఉంది.', 'मेरा एक सवाल है।'),
  p('e05', 'education', ['school'], 'May I come inside?', 'నేను లోపలికి రావచ్చా?', 'क्या मैं अंदर आऊँ?'),
  p('e06', 'education', ['school'], 'Where is the classroom?', 'తరగతి గది ఎక్కడ ఉంది?', 'कक्षा कहाँ है?'),
  p('e07', 'education', ['school'], 'When does the class start?', 'క్లాస్ ఎప్పుడు మొదలవుతుంది?', 'क्लास कब शुरू होगी?'),
  p('e08', 'education', ['school'], 'I need help with this assignment.', 'ఈ అసైన్‌మెంట్‌లో నాకు సహాయం కావాలి.', 'मुझे इस असाइनमेंट में मदद चाहिए।'),
  p('e09', 'education', ['school'], 'Please give me some time.', 'దయచేసి నాకు కొంచెం సమయం ఇవ్వండి.', 'कृपया मुझे थोड़ा समय दीजिए।'),
  p('e10', 'education', ['school'], 'I am not really sure.', 'నాకు సరిగ్గా తెలియదు.', 'मुझे पक्का पता नहीं है।', 'not_sure'),

  // F. Police Station & Emergency
  p('p01', 'emergency', ['police', 'everyday'], 'I need help immediately.', 'నాకు వెంటనే సహాయం కావాలి.', 'मुझे तुरंत मदद चाहिए।', null, true),
  p('p02', 'emergency', ['police', 'bus', 'railway'], 'I am lost.', 'నేను దారి తప్పిపోయాను.', 'मैं रास्ता भटक गया / गई हूँ।', null, true),
  p('p03', 'emergency', ['police'], 'Someone is following me.', 'ఎవరో నన్ను వెంబడిస్తున్నారు.', 'कोई मेरा पीछा कर रहा है।', null, true),
  p('p04', 'emergency', ['police'], 'I lost my phone.', 'నా ఫోన్ పోయింది.', 'मेरा फ़ोन खो गया है।'),
  p('p05', 'emergency', ['police'], 'I want to report an incident.', 'నేను ఒక సంఘటన గురించి ఫిర్యాదు చేయాలి.', 'मुझे एक घटना की रिपोर्ट करनी है।'),
  p('p06', 'emergency', ['police', 'hospital'], 'Please contact my family.', 'దయచేసి నా కుటుంబానికి తెలియజేయండి.', 'कृपया मेरे परिवार से संपर्क कीजिए।'),
  p('p07', 'emergency', ['police', 'everyday'], 'Please call the police.', 'దయచేసి పోలీసులను పిలవండి.', 'कृपया पुलिस को बुलाइए।', null, true),
  p('p08', 'emergency', ['police'], 'I am in danger.', 'నేను ప్రమాదంలో ఉన్నాను.', 'मैं ख़तरे में हूँ।', null, true),
  p('p09', 'emergency', ['police'], 'This is my location.', 'నేను ఉన్న చోటు ఇదే.', 'यह मेरी लोकेशन है।'),
  p('p10', 'emergency', ['police', 'bus', 'railway'], 'Please help me find my way.', 'దయచేసి నాకు దారి చూపించండి.', 'कृपया मुझे रास्ता बताइए।'),
  p('p11', 'emergency', ['police'], 'I was stopped by someone.', 'నన్ను ఎవరో ఆపారు.', 'मुझे किसी ने रोका था।', 'stopped_by_someone'),
  p('p12', 'emergency', ['police'], 'Do not hurt me.', 'నన్ను బాధపెట్టొద్దు.', 'मुझे चोट मत पहुँचाइए।', 'do_not_hurt_me', true),

  // H. Hotels & Accommodation
  p('o01', 'hotel', ['hotel'], 'I have a room reservation.', 'నాకు రూమ్ బుకింగ్ ఉంది.', 'मेरी कमरे की बुकिंग है।'),
  p('o02', 'hotel', ['hotel'], 'I want to book a room.', 'నేను ఒక రూమ్ బుక్ చేయాలనుకుంటున్నాను.', 'मुझे एक कमरा बुक करना है।'),
  p('o03', 'hotel', ['hotel'], 'What is the checkout time?', 'చెక్-అవుట్ సమయం ఎంత?', 'चेक-आउट का समय क्या है?'),
  p('o04', 'hotel', ['hotel'], 'Where is my room?', 'నా రూమ్ ఎక్కడ ఉంది?', 'मेरा कमरा कहाँ है?'),
  p('o05', 'hotel', ['hotel'], 'Can I get an extra blanket?', 'నాకు ఇంకో దుప్పటి ఇవ్వగలరా?', 'क्या मुझे एक और कंबल मिल सकता है?'),
  p('o06', 'hotel', ['hotel'], 'Please provide drinking water.', 'దయచేసి తాగునీరు ఇవ్వండి.', 'कृपया पीने का पानी दीजिए।'),
  p('o07', 'hotel', ['hotel'], 'I need room service.', 'నాకు రూమ్ సర్వీస్ కావాలి.', 'मुझे रूम सर्विस चाहिए।'),

  // Banking
  p('b01', 'bank', ['bank'], 'I want to open an account.', 'నేను ఖాతా తెరవాలనుకుంటున్నాను.', 'मुझे खाता खुलवाना है।'),
  p('b02', 'bank', ['bank'], 'I want to withdraw money.', 'నేను డబ్బు డ్రా చేయాలి.', 'मुझे पैसे निकालने हैं।'),
  p('b03', 'bank', ['bank'], 'I want to deposit money.', 'నేను డబ్బు జమ చేయాలి.', 'मुझे पैसे जमा करने हैं।'),
  p('b04', 'bank', ['bank', 'mall', 'railway', 'airport'], 'Where is the ATM?', 'ATM ఎక్కడ ఉంది?', 'एटीएम कहाँ है?'),
  p('b05', 'bank', ['bank', 'mall'], 'My card is not working.', 'నా కార్డు పనిచేయడం లేదు.', 'मेरा कार्ड काम नहीं कर रहा है।'),
  p('b06', 'bank', ['bank', 'government'], 'Which form should I fill?', 'నేను ఏ ఫారం నింపాలి?', 'मुझे कौन-सा फ़ॉर्म भरना है?'),

  // Government Office
  p('g01', 'government', ['government'], 'Where should I submit this application?', 'ఈ దరఖాస్తు ఎక్కడ ఇవ్వాలి?', 'यह आवेदन कहाँ जमा करना है?'),
  p('g02', 'government', ['government'], 'Which documents do I need?', 'నాకు ఏ పత్రాలు కావాలి?', 'मुझे कौन-से दस्तावेज़ चाहिए?'),
  p('g03', 'government', ['government'], 'When will my work be done?', 'నా పని ఎప్పుడు అవుతుంది?', 'मेरा काम कब होगा?'),
  p('g04', 'government', ['government', 'bank', 'hospital'], 'Please give me a token number.', 'దయచేసి టోకెన్ నంబర్ ఇవ్వండి.', 'कृपया मुझे टोकन नंबर दीजिए।')
];
