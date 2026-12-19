import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, Hand, MessageSquareText, Sparkles } from 'lucide-react';
import IslHeroIllustration from './IslHeroIllustration';

/**
 * Reusable Split-Screen Left Column for Login & Registration Pages.
 */
const AuthVisualPanel = ({ heading, subtitle }) => {
  return (
    <div className="flex flex-col justify-between space-y-6">
      <div className="space-y-4">
        <Link
          to="/"
          className="inline-flex items-center space-x-2 text-xs font-semibold text-[#D8B4E2] hover:text-white transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF] rounded-lg px-2 py-1 -ml-2"
        >
          <ArrowLeft className="w-4 h-4" aria-hidden="true" />
          <span>Back to Welcome Page</span>
        </Link>

        {/* Brand Mark */}
        <div className="flex items-center space-x-3">
          <div className="w-11 h-11 rounded-2xl bg-gradient-to-tr from-[#3C096C] via-[#9D4EDD] to-[#E0AAFF] flex items-center justify-center text-white font-black text-xl shadow-[0_6px_18px_rgba(36,0,70,0.45)] border border-[#E0AAFF]/25">
            सं
          </div>
          <div>
            <span className="font-extrabold text-xl tracking-tight text-white block leading-none">
              SANKETIKA
            </span>
            <span className="text-xs font-medium text-[#D8B4E2]">
              Beyond Words. Beyond Barriers.
            </span>
          </div>
        </div>

        <h1 className="text-3xl sm:text-4xl font-extrabold text-white tracking-tight leading-tight">
          {heading}
        </h1>
        <p className="text-sm sm:text-base text-[#D8B4E2] max-w-md leading-relaxed">
          {subtitle}
        </p>
      </div>

      {/* Compact ISL Visual Stage (Hidden on very small viewports if compact form needed, shown md+) */}
      <div className="hidden lg:block">
        <IslHeroIllustration compact />
      </div>

      {/* Subtle Accessibility Highlights */}
      <div className="hidden sm:grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2">
        <div className="glass-panel-soft rounded-2xl p-3 flex items-start space-x-2.5">
          <Hand className="w-4 h-4 text-[#E0AAFF] shrink-0 mt-0.5" aria-hidden="true" />
          <div className="text-xs text-white/90 leading-snug">
            <strong className="block text-white font-semibold">Two-Hand ISL</strong>
            Left & right 21-joint recognition
          </div>
        </div>
        <div className="glass-panel-soft rounded-2xl p-3 flex items-start space-x-2.5">
          <MessageSquareText className="w-4 h-4 text-[#C77DFF] shrink-0 mt-0.5" aria-hidden="true" />
          <div className="text-xs text-white/90 leading-snug">
            <strong className="block text-white font-semibold">Two-Way Bridge</strong>
            Visual captions, STT & speech output
          </div>
        </div>
        <div className="glass-panel-soft rounded-2xl p-3 flex items-start space-x-2.5">
          <Sparkles className="w-4 h-4 text-[#E0AAFF] shrink-0 mt-0.5" aria-hidden="true" />
          <div className="text-xs text-white/90 leading-snug">
            <strong className="block text-white font-semibold">Curriculum Guided</strong>
            Curriculum lessons & Mitra AI
          </div>
        </div>
      </div>
    </div>
  );
};

export default AuthVisualPanel;
