import React, { useEffect, useRef, useState } from 'react';
import { X, ShieldCheck, Volume2, Square, RotateCcw, VideoOff, ExternalLink, Info } from 'lucide-react';
import {
  ISL_VIDEOS, ISL_VIDEO_SOURCES, SITUATIONS, VIDEO_CHANGES_NOTE, videoFileUrl, videoPosterUrl
} from '../data/scenarioPhrases';
import { speak as speakAloud, stopSpeaking } from '../services/speechPlayback';

const SPEEDS = [0.5, 0.75, 1];

const simplify = (text) => (text || '').toLowerCase().replace(/[^a-z ]/g, '').replace(/\s+/g, ' ').trim();

// Sign guide for one Scenario Assist phrase. Plays the phrase's verified ISL recording when one exists,
// otherwise says clearly that no verified video is available.
const VideoDemonstrationModal = ({ videoItem, onClose }) => {
  const videoRef = useRef(null);
  const closeRef = useRef(null);
  const [recordingIndex, setRecordingIndex] = useState(0);
  const [speed, setSpeed] = useState(1);
  const [loadFailed, setLoadFailed] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  const video = videoItem?.video ? ISL_VIDEOS[videoItem.video] : null;
  const source = video ? ISL_VIDEO_SOURCES[video.source] : null;
  const recordings = video?.recordings || [];
  const recordingId = recordings[Math.min(recordingIndex, recordings.length - 1)];

  // Reset when another phrase is opened.
  useEffect(() => {
    setRecordingIndex(0);
    setSpeed(1);
    setLoadFailed(false);
  }, [videoItem?.id]);

  useEffect(() => {
    if (videoRef.current) videoRef.current.playbackRate = speed;
  }, [speed, recordingId]);

  const isOpen = Boolean(videoItem);
  useEffect(() => {
    if (!isOpen) return undefined;
    closeRef.current?.focus();
    const onKey = (e) => { if (e.key === 'Escape') onCloseRef.current?.(); };
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('keydown', onKey);
      stopSpeaking();
      setSpeaking(false);
    };
  }, [isOpen]);

  if (!videoItem) return null;

  const phraseText = videoItem.en.replace(/\s*\((for staff|pharmacist)\)\s*$/i, '');
  const labelDiffers = video && simplify(video.signedSentence) !== simplify(phraseText);

  const replay = () => {
    const el = videoRef.current;
    if (!el) return;
    el.currentTime = 0;
    el.playbackRate = speed;
    el.play().catch(() => {});
  };

  const toggleSpeak = () => {
    if (speaking) {
      stopSpeaking();
      return;
    }
    setSpeaking(true);
    speakAloud(phraseText, {
      lang: 'en',
      onEnd: () => setSpeaking(false),
      onStopped: () => setSpeaking(false),
      onError: () => setSpeaking(false)
    });
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-slate-950/70 backdrop-blur-sm animate-fade-in"
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="sign-guide-title"
        className="bg-white rounded-3xl max-w-2xl w-full max-h-[92vh] overflow-y-auto border border-slate-200 shadow-2xl flex flex-col"
      >
        {/* Header */}
        <div className="p-4 bg-gradient-to-r from-[#240046] via-[#3C096C] to-[#5A189A] text-white flex items-center justify-between gap-3">
          <div className="flex items-center gap-2 min-w-0">
            <ShieldCheck className="w-4 h-4 text-[#E0AAFF] shrink-0" aria-hidden="true" />
            <h2 id="sign-guide-title" className="text-xs font-bold uppercase tracking-wider truncate">
              ISL Sign Guide · {SITUATIONS[videoItem.situation]}
            </h2>
          </div>
          <button
            ref={closeRef}
            type="button"
            onClick={onClose}
            aria-label="Close sign guide"
            className="p-1 rounded-lg text-[#E0AAFF] hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white"
          >
            <X className="w-5 h-5" aria-hidden="true" />
          </button>
        </div>

        {/* Phrase */}
        <div className="px-5 pt-4 space-y-1">
          <p className="text-base font-extrabold text-slate-900">{videoItem.en}</p>
          <p lang="te" className="text-sm text-slate-700">{videoItem.te}</p>
          <p lang="hi" className="text-sm text-slate-700">{videoItem.hi}</p>
        </div>

        {/* Video or honest fallback */}
        <div className="p-5 space-y-3">
          {video && !loadFailed ? (
            <>
              {recordings.length > 1 && (
                <div role="group" aria-label="Choose a recording" className="flex flex-wrap items-center gap-2 text-xs">
                  {recordings.map((rid, i) => (
                    <button
                      key={rid}
                      type="button"
                      onClick={() => setRecordingIndex(i)}
                      aria-pressed={recordingIndex === i}
                      className={`px-3 py-1 rounded-xl font-bold border transition ${
                        recordingIndex === i ? 'bg-sky-600 text-white border-sky-600' : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                      }`}
                    >
                      Signer {i + 1}
                    </button>
                  ))}
                  <span className="text-slate-500">Different signers may sign this sentence differently.</span>
                </div>
              )}

              <div className="rounded-2xl overflow-hidden bg-slate-950 aspect-video">
                <video
                  key={recordingId}
                  ref={videoRef}
                  src={videoFileUrl(recordingId)}
                  poster={videoPosterUrl(recordingId)}
                  controls
                  playsInline
                  autoPlay
                  muted
                  loop
                  preload="metadata"
                  onLoadedMetadata={(e) => { e.currentTarget.playbackRate = speed; }}
                  onError={() => setLoadFailed(true)}
                  className="w-full h-full object-contain"
                  aria-label={`ISL video: ${video.signedSentence}`}
                >
                  Your browser cannot play this video.
                </video>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={replay}
                  className="px-3 py-1.5 rounded-xl bg-sky-600 hover:bg-sky-700 text-white text-xs font-bold flex items-center gap-1.5"
                >
                  <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>Replay</span>
                </button>
                <div role="group" aria-label="Playback speed" className="flex items-center gap-1 text-xs">
                  <span className="text-slate-500 font-semibold mr-1">Speed</span>
                  {SPEEDS.map((s) => (
                    <button
                      key={s}
                      type="button"
                      onClick={() => setSpeed(s)}
                      aria-pressed={speed === s}
                      className={`px-2.5 py-1 rounded-lg font-bold border ${
                        speed === s ? 'bg-sky-50 text-sky-800 border-sky-300' : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                      }`}
                    >
                      {s}×
                    </button>
                  ))}
                </div>
              </div>

              <div className="p-3 rounded-2xl bg-slate-50 border border-slate-100 text-xs text-slate-600 space-y-1.5">
                <p>
                  <span className="font-bold text-slate-800">Signed sentence (dataset label):</span> “{video.signedSentence}”
                  {video.gloss && <> · ISL gloss: <span className="font-mono">{video.gloss}</span></>}
                </p>
                {labelDiffers && (
                  <p className="flex items-start gap-1.5 text-amber-800">
                    <Info className="w-3.5 h-3.5 shrink-0 mt-0.5" aria-hidden="true" />
                    <span>This is the closest verified recording: its wording differs slightly from the phrase above.</span>
                  </p>
                )}
                <p>
                  Source: <a href={source.url} target="_blank" rel="noopener noreferrer" className="underline font-semibold text-slate-800">
                    {source.title}<ExternalLink className="w-3 h-3 inline ml-0.5 -mt-0.5" aria-hidden="true" /><span className="sr-only">(opens in a new tab)</span>
                  </a>, {source.authors}, {source.year}. {source.signers}{' '}
                  Licence: <a href={source.licenseUrl} target="_blank" rel="noopener noreferrer" className="underline">{source.license}</a>. {VIDEO_CHANGES_NOTE}
                </p>
                <p className="text-slate-500">The video has no sound. ISL varies between signers and regions.</p>
              </div>
            </>
          ) : (
            <div className="rounded-2xl bg-slate-50 border border-slate-200 p-6 text-center space-y-2" role="status">
              <VideoOff className="w-8 h-8 text-slate-400 mx-auto" aria-hidden="true" />
              <p className="text-sm font-bold text-slate-800">
                {loadFailed ? 'The ISL video could not be loaded.' : 'Verified ISL video currently unavailable.'}
              </p>
              <p className="text-xs text-slate-500 max-w-md mx-auto">
                {loadFailed
                  ? 'Check your connection and open the sign guide again.'
                  : 'No openly licensed, verified ISL recording of this phrase is included yet, so no sign demonstration or step-by-step description is shown. You can show the written phrase above or use Speak Aloud.'}
              </p>
            </div>
          )}

          <div className="pt-1 flex flex-wrap items-center justify-between gap-2">
            <button
              type="button"
              onClick={toggleSpeak}
              className={`px-3 py-1.5 rounded-xl text-xs font-bold flex items-center gap-1.5 transition border ${
                speaking ? 'bg-rose-500 text-white border-rose-500 hover:bg-rose-600' : 'bg-sky-50 hover:bg-sky-100 text-sky-800 border-sky-200'
              }`}
            >
              {speaking ? <Square className="w-4 h-4" aria-hidden="true" /> : <Volume2 className="w-4 h-4" aria-hidden="true" />}
              <span>{speaking ? 'Stop Speaking' : 'Speak Aloud (English)'}</span>
            </button>
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-1.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-bold transition"
            >
              Close
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default VideoDemonstrationModal;
