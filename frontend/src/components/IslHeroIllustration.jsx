import React from 'react';
import { Sparkles, Hand, Globe } from 'lucide-react';

/**
 * Custom ISL Visual Hero Artwork:
 * Depicts two-handed ISL "Namaste / Greetings" gesture overlaid with
 * 21-landmark MediaPipe skeletal joints and trilingual visual captions.
 */
const IslHeroIllustration = ({ compact = false }) => {
  return (
    <div
      className={`relative w-full ${compact ? 'max-w-md mx-auto py-4' : 'max-w-xl mx-auto py-6'}`}
      aria-label="Illustration of two-handed Indian Sign Language Namaste gesture with 21 AI landmark joints and visual caption wave"
      role="img"
    >
      {/* Restrained Lavender & Violet Ambient Halo */}
      <div
        className="absolute -inset-4 rounded-full bg-gradient-to-tr from-[#3C096C]/35 via-[#9D4EDD]/20 to-[#E0AAFF]/15 blur-3xl animate-glow-slow pointer-events-none"
        aria-hidden="true"
      />

      {/* Main Frosted Glass Illustration Stage */}
      <div className="relative glass-panel rounded-[2rem] p-5 sm:p-7 overflow-hidden">
        {/* Subtle Dot Grid Texture */}
        <div
          className="absolute inset-0 opacity-15 pointer-events-none"
          style={{
            backgroundImage: 'radial-gradient(rgba(216, 180, 226, 0.45) 1px, transparent 1px)',
            backgroundSize: '20px 20px'
          }}
          aria-hidden="true"
        />

        {/* Top Status Chip inside Illustration */}
        <div className="relative flex items-center justify-between gap-2 mb-4">
          <div className="inline-flex items-center space-x-2 px-3 py-1.5 rounded-full bg-white/10 border border-[#E0AAFF]/25 text-xs font-semibold text-[#D8B4E2]">
            <Hand className="w-3.5 h-3.5 text-[#C77DFF]" aria-hidden="true" />
            <span>ISL Two-Hand Landmark Mesh</span>
          </div>
          <div className="inline-flex items-center space-x-1.5 px-2.5 py-1 rounded-full bg-[#3C096C]/70 border border-[#C77DFF]/30 text-[11px] font-bold text-white">
            <Sparkles className="w-3 h-3 text-[#E0AAFF]" aria-hidden="true" />
            <span>L + R · 42 Joints</span>
          </div>
        </div>

        {/* SVG Artwork: Symmetric ISL Namaste Gesture + AI Landmark Nodes + Communication Waves */}
        <div className="relative flex items-center justify-center my-2">
          <svg
            viewBox="0 0 420 290"
            className={`w-full ${compact ? 'h-52' : 'h-64 sm:h-72'} drop-shadow-[0_10px_24px_rgba(36,0,70,0.45)] animate-float-slow`}
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
            aria-hidden="true"
          >
            <defs>
              <linearGradient id="handFillLeft" x1="120" y1="60" x2="210" y2="245" gradientUnits="userSpaceOnUse">
                <stop offset="0%" stopColor="#E0AAFF" stopOpacity="0.9" />
                <stop offset="55%" stopColor="#C77DFF" stopOpacity="0.68" />
                <stop offset="100%" stopColor="#9D4EDD" stopOpacity="0.54" />
              </linearGradient>
              <linearGradient id="handFillRight" x1="300" y1="60" x2="210" y2="245" gradientUnits="userSpaceOnUse">
                <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.92" />
                <stop offset="55%" stopColor="#E0AAFF" stopOpacity="0.74" />
                <stop offset="100%" stopColor="#9D4EDD" stopOpacity="0.58" />
              </linearGradient>
              <linearGradient id="waveRing" x1="50" y1="145" x2="370" y2="145" gradientUnits="userSpaceOnUse">
                <stop offset="0%" stopColor="#9D4EDD" stopOpacity="0.1" />
                <stop offset="50%" stopColor="#E0AAFF" stopOpacity="0.55" />
                <stop offset="100%" stopColor="#9D4EDD" stopOpacity="0.1" />
              </linearGradient>
              <filter id="nodeGlow" x="-40%" y="-40%" width="180%" height="180%">
                <feGaussianBlur stdDeviation="2.5" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
            </defs>

            {/* Concentric Visual Communication Aura Arcs */}
            <circle cx="210" cy="148" r="118" stroke="url(#waveRing)" strokeWidth="1.5" strokeDasharray="5 6" />
            <circle cx="210" cy="148" r="92" stroke="#C77DFF" strokeOpacity="0.32" strokeWidth="1.2" />
            <path
              d="M42 152 C68 118, 90 185, 114 148"
              stroke="#C77DFF"
              strokeOpacity="0.65"
              strokeWidth="2.5"
              strokeLinecap="round"
            />
            <path
              d="M306 148 C330 112, 352 182, 378 144"
              stroke="#E0AAFF"
              strokeOpacity="0.65"
              strokeWidth="2.5"
              strokeLinecap="round"
            />

            {/* Left Hand (ISL Namaste Joined Palm Silhouette) */}
            <path
              d="M207 232
                 L184 232
                 C173 232 164 222 161 208
                 L145 148
                 C142 138 149 128 158 131
                 L166 136
                 L158 92
                 C156 83 165 78 171 85
                 L178 122
                 L176 66
                 C176 57 186 55 190 64
                 L192 118
                 L196 58
                 C197 50 207 50 207 60
                 Z"
              fill="url(#handFillLeft)"
              stroke="#FFFFFF"
              strokeOpacity="0.7"
              strokeWidth="1.6"
              strokeLinejoin="round"
            />

            {/* Right Hand (ISL Namaste Joined Palm Silhouette) */}
            <path
              d="M213 232
                 L236 232
                 C247 232 256 222 259 208
                 L275 148
                 C278 138 271 128 262 131
                 L254 136
                 L262 92
                 C264 83 255 78 249 85
                 L242 122
                 L244 66
                 C244 57 234 55 230 64
                 L228 118
                 L224 58
                 C223 50 213 50 213 60
                 Z"
              fill="url(#handFillRight)"
              stroke="#FFFFFF"
              strokeOpacity="0.85"
              strokeWidth="1.6"
              strokeLinejoin="round"
            />

            {/* Center Glowing Joint Axis */}
            <line x1="210" y1="54" x2="210" y2="236" stroke="#FFFFFF" strokeOpacity="0.45" strokeWidth="1.2" strokeDasharray="3 4" />

            {/* MediaPipe Kinematic Skeleton Lines - Left Hand */}
            <g stroke="#240046" strokeOpacity="0.65" strokeWidth="1.6" strokeLinecap="round">
              <line x1="195" y1="224" x2="176" y2="178" />
              <line x1="176" y1="178" x2="155" y2="140" />
              <line x1="195" y1="224" x2="180" y2="145" />
              <line x1="180" y1="145" x2="165" y2="91" />
              <line x1="195" y1="224" x2="191" y2="136" />
              <line x1="191" y1="136" x2="182" y2="66" />
              <line x1="195" y1="224" x2="202" y2="134" />
              <line x1="202" y1="134" x2="201" y2="60" />
            </g>

            {/* MediaPipe Kinematic Skeleton Lines - Right Hand */}
            <g stroke="#240046" strokeOpacity="0.65" strokeWidth="1.6" strokeLinecap="round">
              <line x1="225" y1="224" x2="244" y2="178" />
              <line x1="244" y1="178" x2="265" y2="140" />
              <line x1="225" y1="224" x2="240" y2="145" />
              <line x1="240" y1="145" x2="255" y2="91" />
              <line x1="225" y1="224" x2="229" y2="136" />
              <line x1="229" y1="136" x2="238" y2="66" />
              <line x1="225" y1="224" x2="218" y2="134" />
              <line x1="218" y1="134" x2="219" y2="60" />
            </g>

            {/* Glowing Landmark Nodes */}
            <g filter="url(#nodeGlow)" fill="#FFFFFF">
              {/* Left fingertips & knuckles */}
              <circle cx="195" cy="224" r="3.6" fill="#E0AAFF" />
              <circle cx="155" cy="140" r="3.2" />
              <circle cx="165" cy="91" r="3.2" />
              <circle cx="182" cy="66" r="3.2" />
              <circle cx="201" cy="60" r="3.2" />
              <circle cx="180" cy="145" r="2.6" fill="#C77DFF" />
              <circle cx="191" cy="136" r="2.6" fill="#C77DFF" />
              <circle cx="202" cy="134" r="2.6" fill="#C77DFF" />

              {/* Right fingertips & knuckles */}
              <circle cx="225" cy="224" r="3.6" fill="#E0AAFF" />
              <circle cx="265" cy="140" r="3.2" />
              <circle cx="255" cy="91" r="3.2" />
              <circle cx="238" cy="66" r="3.2" />
              <circle cx="219" cy="60" r="3.2" />
              <circle cx="240" cy="145" r="2.6" fill="#C77DFF" />
              <circle cx="229" cy="136" r="2.6" fill="#C77DFF" />
              <circle cx="218" cy="134" r="2.6" fill="#C77DFF" />
            </g>

            {/* Wrist Base Accent */}
            <rect x="172" y="236" width="76" height="8" rx="4" fill="#E0AAFF" fillOpacity="0.45" />
          </svg>
        </div>

        {/* Bottom Visual Caption & Sound-Wave Translation Bar */}
        <div className="relative glass-panel-soft rounded-2xl p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="space-y-1">
            <div className="flex items-center space-x-2">
              <span className="inline-block w-2 h-2 rounded-full bg-[#E0AAFF]" />
              <span className="text-[11px] font-bold uppercase tracking-wider text-[#E0AAFF]">
                ISL Sign Recognized · Namaste
              </span>
            </div>
            <p className="text-sm font-bold text-white flex items-center flex-wrap gap-x-2">
              <span>Namaste</span>
              <span className="text-[#C77DFF]">·</span>
              <span className="text-[#E0AAFF] font-semibold">నమస్కారం</span>
              <span className="text-[#C77DFF]">·</span>
              <span className="text-[#E0AAFF] font-semibold">नमस्ते</span>
            </p>
          </div>

          {/* Animated Visual Sound-Wave Bars */}
          <div className="flex items-center space-x-2 self-end sm:self-center">
            <Globe className="w-3.5 h-3.5 text-[#E0AAFF]" aria-hidden="true" />
            <div className="flex items-center space-x-1 h-8" aria-hidden="true">
              <span className="w-1 rounded-full bg-[#E0AAFF] wave-bar" style={{ height: '12px' }} />
              <span className="w-1 rounded-full bg-[#C77DFF] wave-bar" style={{ height: '22px' }} />
              <span className="w-1 rounded-full bg-white wave-bar" style={{ height: '30px' }} />
              <span className="w-1 rounded-full bg-[#C77DFF] wave-bar" style={{ height: '20px' }} />
              <span className="w-1 rounded-full bg-[#9D4EDD] wave-bar" style={{ height: '14px' }} />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default IslHeroIllustration;
