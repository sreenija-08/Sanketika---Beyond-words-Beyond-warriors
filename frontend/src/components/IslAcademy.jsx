import React, { useState, useEffect } from 'react';
import { BookOpen, CheckCircle, HelpCircle, Award, ArrowRight, ArrowLeft, RefreshCw } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { generateQuiz, submitQuizResult, getMyQuizResults, getMyPracticeAttempts, getMyProgressSummary } from '../services/api';
import { ISL_VIDEOS, ISL_VIDEO_SOURCES, videoFileUrl, videoPosterUrl } from '../data/scenarioPhrases';

// Every card points to a real ISL recording that is already in SANKETIKA and names its source.
// No handshape instructions are written here: none have been checked against the ISLRTC dictionary, and the
// descriptions these cards used to show (DOCTOR, HELP, WATER, THANK YOU) matched American Sign Language (ASL)
// signs, so they were removed (2026-12-18).
const ISLRTC_DICTIONARY_URL = 'https://divyangjan.depwd.gov.in/islrtc/';
const INCLUDE_SOURCE = {
  short: 'INCLUDE dataset (AI4Bharat)',
  license: 'CC BY 4.0',
  url: 'https://zenodo.org/records/4010759'
};

const FLASHCARDS = [
  { sign: 'HELLO', category: 'Greetings', includeWord: 'Hello', video: 'hi_how_are_you',
    note: 'The video signs the whole greeting "Hi, how are you?".' },
  { sign: 'THANK YOU', category: 'Greetings', includeWord: 'Thank you', video: 'thank_you_so_much',
    note: 'The video signs "Thank you so much".' },
  { sign: 'HELP', category: 'Emergency', video: 'help_me',
    note: 'The video signs the sentence "Help me". In an emergency in India, call 112.' },
  { sign: 'WATER', category: 'Daily Living', video: 'i_need_water',
    note: 'WATER is signed inside the sentence "I need water".' },
  { sign: 'HOSPITAL', category: 'Healthcare', includeWord: 'Hospital' },
  { sign: 'MEDICINE', category: 'Healthcare', includeWord: 'Medicine' },
  { sign: 'DOCTOR', category: 'Healthcare', unverified: true,
    note: 'SANKETIKA has no checked ISL recording or description of DOCTOR yet. The description this card used to show matched the American Sign Language (ASL) sign, so it was removed. Look the word up in the ISLRTC dictionary.' }
];

const IslAcademy = () => {
  const [currentCardIdx, setCurrentCardIdx] = useState(0);
  const [recordingIdx, setRecordingIdx] = useState(0);
  const [quizTopic, setQuizTopic] = useState('healthcare');
  const [quizData, setQuizData] = useState(null);
  const [userAnswers, setUserAnswers] = useState({});
  const [quizScore, setQuizScore] = useState(null);
  const [loadingQuiz, setLoadingQuiz] = useState(false);
  const [recentScores, setRecentScores] = useState([]);
  const [practice, setPractice] = useState([]);
  const [saveState, setSaveState] = useState(null); // null | 'saved' | 'not_saved'
  const [summary, setSummary] = useState(null);

  // Load quiz from backend
  const loadQuiz = async (topic) => {
    setLoadingQuiz(true);
    setQuizScore(null);
    setSaveState(null);
    setUserAnswers({});
    try {
      const data = await generateQuiz(topic, 3);
      if (data && data.questions) {
        setQuizData(data);
      }
    } catch (e) {
      console.error(e);
    } finally {
      setLoadingQuiz(false);
    }
  };

  useEffect(() => {
    loadQuiz(quizTopic);
  }, [quizTopic]);

  useEffect(() => {
    getMyQuizResults(5).then(setRecentScores);
    getMyPracticeAttempts(50).then(setPractice);
    getMyProgressSummary().then(setSummary);
  }, []);

  const handleSelectOption = (qId, optionIdx) => {
    setUserAnswers(prev => ({ ...prev, [qId]: optionIdx }));
  };

  const handleScoreQuiz = () => {
    if (!quizData) return;
    let score = 0;
    quizData.questions.forEach(q => {
      if (userAnswers[q.id] === q.correct_option_index) {
        score++;
      }
    });
    setQuizScore(score);
    setSaveState(null);
    submitQuizResult(score, quizData.questions.length).then(saved => {
      setSaveState(saved ? 'saved' : 'not_saved');
      if (saved) { getMyQuizResults(5).then(setRecentScores); getMyProgressSummary().then(setSummary); }
    });
  };

  useEffect(() => { setRecordingIdx(0); }, [currentCardIdx]);

  const card = FLASHCARDS[currentCardIdx];
  const video = card.video ? ISL_VIDEOS[card.video] : null;
  const videoSource = video ? ISL_VIDEO_SOURCES[video.source] : null;
  const recordingId = video ? video.recordings[Math.min(recordingIdx, video.recordings.length - 1)] : null;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-8">
      
      {/* Academy Header */}
      <div className="bg-gradient-to-r from-[#240046] via-[#3C096C] to-[#5A189A] text-white rounded-3xl p-6 shadow-md flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <span className="text-[#E0AAFF] text-xs font-bold uppercase tracking-wider block mb-1">
            ISL Curriculum
          </span>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
            Indian Sign Language Academy
          </h1>
          <p className="text-xs sm:text-sm text-slate-300 mt-1">
            Flashcards with real ISL recordings (source named on every card) and quizzes built from sourced facts.
          </p>
        </div>
        <div className="flex items-center space-x-2">
          <span className="px-3 py-1.5 rounded-full bg-[#E0AAFF]/15 border border-[#E0AAFF]/30 text-[#E0AAFF] text-xs font-bold">
            {summary
              ? `${summary.quizzes_taken} quiz${summary.quizzes_taken === 1 ? '' : 'zes'} saved · ${summary.distinct_signs_practised} sign${summary.distinct_signs_practised === 1 ? '' : 's'} practised`
              : 'Sign in to track your progress'}
          </span>
        </div>
      </div>

      {/* SECTION 1: Interactive Sign Flashcards */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        
        <div id="flashcards" className="scroll-mt-24 lg:col-span-6 bg-white rounded-3xl p-6 border border-slate-200 shadow-xs flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-4">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-400">
                Lesson Flashcard {currentCardIdx + 1} of {FLASHCARDS.length}
              </span>
              <span className="text-xs font-bold px-2.5 py-0.5 rounded-full bg-royal-50 text-royal-700 border border-royal-200">
                {card.category}
              </span>
            </div>

            <h2 className="text-3xl font-black text-slate-900 mb-2">
              "{card.sign}"
            </h2>

            {card.unverified ? (
              <div className="p-4 rounded-2xl bg-amber-50 border border-amber-300 mb-4 space-y-2" data-unverified="true">
                <span className="text-xs font-bold text-amber-900 block">UNVERIFIED: no checked ISL sign in SANKETIKA yet</span>
                <p className="text-sm text-amber-900 leading-relaxed">{card.note}</p>
                <a href={ISLRTC_DICTIONARY_URL} target="_blank" rel="noopener noreferrer" className="text-xs font-bold text-royal-700 underline">
                  Open the ISLRTC dictionary
                </a>
              </div>
            ) : (
              <div className="p-4 rounded-2xl bg-slate-50 border border-slate-100 mb-4 space-y-3" data-sourced="true">
                <span className="text-xs font-bold text-slate-700 block">Watch a real ISL recording:</span>
                {video && videoSource && (
                  <div className="space-y-1.5">
                    <video
                      key={recordingId}
                      src={videoFileUrl(recordingId)}
                      poster={videoPosterUrl(recordingId)}
                      controls
                      muted
                      playsInline
                      preload="none"
                      className="w-full max-h-56 rounded-xl bg-black"
                    />
                    {video.recordings.length > 1 && (
                      <div className="flex gap-1.5">
                        {video.recordings.map((r, i) => (
                          <button
                            key={r}
                            onClick={() => setRecordingIdx(i)}
                            className={`px-2 py-0.5 rounded-lg text-[11px] font-bold border ${i === recordingIdx ? 'border-teal-500 bg-teal-50 text-teal-900' : 'border-slate-200 bg-white text-slate-600'}`}
                          >
                            Recording {i + 1}
                          </button>
                        ))}
                      </div>
                    )}
                    <p className="text-[11px] text-slate-500 leading-relaxed">
                      Signed sentence: "{video.signedSentence}". Source:{' '}
                      <a href={videoSource.url} target="_blank" rel="noopener noreferrer" className="underline">{videoSource.short}</a>
                      {' '}({videoSource.license}). {videoSource.signers}
                    </p>
                  </div>
                )}
                {card.includeWord && (
                  <p className="text-sm text-slate-600 leading-relaxed">
                    <a
                      href={`/sign-practice.html#${encodeURIComponent(card.includeWord)}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="font-bold text-royal-700 underline"
                    >
                      See the hand movement for "{card.includeWord}" on the Word Sign Practice page
                    </a>
                    <span className="block text-[11px] text-slate-500 pt-0.5">
                      Source:{' '}
                      <a href={INCLUDE_SOURCE.url} target="_blank" rel="noopener noreferrer" className="underline">{INCLUDE_SOURCE.short}</a>
                      {' '}({INCLUDE_SOURCE.license}). Hand movement only (MediaPipe landmarks); face and body are not shown.
                    </span>
                  </p>
                )}
              </div>
            )}

            <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs">
              💡 <strong>Note:</strong>{' '}
              {card.unverified
                ? 'Do not learn a sign for this word from SANKETIKA until a checked source is added.'
                : `${card.note ? card.note + ' ' : ''}These recordings show how these signers signed it. Regional versions differ, and they are not an official ISLRTC standard.`}
            </div>
          </div>

          <div className="pt-6 border-t border-slate-100 flex items-center justify-between">
            <button
              onClick={() => setCurrentCardIdx(prev => (prev - 1 + FLASHCARDS.length) % FLASHCARDS.length)}
              className="p-2.5 rounded-xl border border-slate-200 text-slate-700 hover:bg-slate-50 transition"
            >
              <ArrowLeft className="w-4 h-4" />
            </button>
            <span className="text-xs font-bold text-slate-500">
              {currentCardIdx + 1} / {FLASHCARDS.length}
            </span>
            <button
              onClick={() => setCurrentCardIdx(prev => (prev + 1) % FLASHCARDS.length)}
              className="p-2.5 rounded-xl border border-slate-200 text-slate-700 hover:bg-slate-50 transition"
            >
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* SECTION 2: Dynamic RAG Quiz Assessment */}
        <div id="quiz" className="scroll-mt-24 lg:col-span-6 bg-white rounded-3xl p-6 border border-slate-200 shadow-xs space-y-5">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-extrabold text-lg text-slate-900">ISL Knowledge Quiz</h3>
              <p className="text-xs text-slate-500">Built from sourced facts; each explanation names its source</p>
            </div>
            
            {/* Topic selector */}
            <select
              value={quizTopic}
              onChange={(e) => setQuizTopic(e.target.value)}
              className="text-xs font-bold border border-slate-200 rounded-xl px-2.5 py-1.5 bg-slate-50 text-slate-700"
            >
              <option value="healthcare">Healthcare</option>
              <option value="emergency">Emergency & Safety</option>
              <option value="grammar">Grammar</option>
              <option value="alphabets">Alphabet & Fingerspelling</option>
              <option value="greetings">Greetings & Courtesies</option>
            </select>
          </div>

          {loadingQuiz ? (
            <div className="py-12 text-center text-xs text-slate-400 flex items-center justify-center space-x-2">
              <RefreshCw className="w-4 h-4 animate-spin text-teal-600" />
              <span>Generating curriculum questions...</span>
            </div>
          ) : quizData ? (
            <div className="space-y-4">
              {quizData.questions.map((q, idx) => (
                <div key={q.id} className="p-3.5 rounded-2xl bg-slate-50 border border-slate-100 space-y-2">
                  <span className="text-xs font-bold text-slate-800 block">
                    Q{idx + 1}: {q.question}
                  </span>
                  
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5 pt-1">
                    {q.options.map((opt, oIdx) => {
                      const isSelected = userAnswers[q.id] === oIdx;
                      const isCorrect = q.correct_option_index === oIdx;
                      let btnClass = "border-slate-200 bg-white text-slate-700 hover:bg-slate-100";
                      
                      if (quizScore !== null) {
                        if (isCorrect) btnClass = "border-emerald-500 bg-emerald-50 text-emerald-900 font-bold";
                        else if (isSelected && !isCorrect) btnClass = "border-rose-500 bg-rose-50 text-rose-900";
                      } else if (isSelected) {
                        btnClass = "border-teal-500 bg-teal-50 text-teal-900 font-bold";
                      }

                      return (
                        <button
                          key={oIdx}
                          onClick={() => handleSelectOption(q.id, oIdx)}
                          className={`p-2 rounded-xl text-left text-xs border transition ${btnClass}`}
                        >
                          {opt}
                        </button>
                      );
                    })}
                  </div>

                  {quizScore !== null && (
                    <p className="text-[11px] text-slate-600 italic pt-1">
                      💡 {q.explanation}
                    </p>
                  )}
                </div>
              ))}

              <div className="pt-2 flex items-center justify-between">
                <button
                  onClick={handleScoreQuiz}
                  className="px-4 py-2 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold transition shadow-xs"
                >
                  Submit & Check Score
                </button>

                {quizScore !== null && (
                  <div className="flex items-center space-x-1.5 text-xs font-bold text-teal-800 bg-teal-50 px-3 py-1.5 rounded-xl border border-teal-200">
                    <Award className="w-4 h-4 text-teal-600" />
                    <span>Your Score: {quizScore} / {quizData.questions.length}</span>
                  </div>
                )}
              </div>

              {quizScore !== null && saveState && (
                <p className="text-[11px] text-slate-500" data-testid="quiz-save-state">
                  {saveState === 'saved' ? 'Score saved to your progress.' : 'Score not saved (sign in and keep the backend running to save progress).'}
                </p>
              )}

              {practice.length > 0 && (
                <div className="pt-1 border-t border-slate-100" data-testid="practice-summary">
                  <span className="text-[11px] font-bold text-slate-600 block pt-2">Live practice</span>
                  <p className="text-[11px] text-slate-500 pt-1">
                    {practice.length} recognised sign{practice.length === 1 ? '' : 's'} saved
                    {' · '}best confidence {Math.round(Math.max(...practice.map(a => a.confidence_score)) * 100)}%
                    {' · '}last: {practice[0].sign_name}
                  </p>
                </div>
              )}

              {recentScores.length > 0 && (
                <div className="pt-1 border-t border-slate-100" data-testid="recent-quiz-scores">
                  <span className="text-[11px] font-bold text-slate-600 block pt-2">Recent scores</span>
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {recentScores.map(r => (
                      <span key={r.id} className="text-[11px] font-bold text-teal-800 bg-teal-50 px-2 py-1 rounded-lg border border-teal-100">
                        {r.quiz_score} / {r.total_questions}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <p className="text-xs text-slate-400">Select a topic to load quiz.</p>
          )}

        </div>

      </div>

    </div>
  );
};

export default IslAcademy;
