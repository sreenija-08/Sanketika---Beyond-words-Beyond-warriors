import React from 'react';
import { Check, X } from 'lucide-react';
import { QuestionMedia } from './MediaViewers';

const MODULE_LABEL = { alphabet: 'Alphabet', numbers: 'Numbers', vocabulary: 'Vocabulary', phrases: 'Phrases', grammar: 'Grammar' };

/**
 * One multiple-choice question. reveal=false: no right/wrong colouring (quiz before submission).
 * reveal=true: the correct option is green, a wrong choice red (practice after answering, or quiz review).
 */
export default function QuestionCard({ question, number, total, selected, onSelect, reveal = false, correctIndex = null, disabled = false }) {
  return (
    <div className="space-y-4" data-question={number}>
      <div className="flex items-center justify-between text-xs text-slate-400">
        <span className="font-bold text-slate-300">Question {number} of {total}</span>
        <span className="px-2 py-0.5 rounded-full bg-white/5 border border-white/10">{MODULE_LABEL[question.module] || question.module}</span>
      </div>
      <h2 className="text-lg font-bold text-white">{question.prompt}</h2>
      <QuestionMedia media={question.media} />
      <div className="grid gap-2 sm:grid-cols-2" role="radiogroup" aria-label="Answer options">
        {question.options.map((opt, i) => {
          const isSel = selected === i;
          const isRight = reveal && i === correctIndex;
          const isWrong = reveal && isSel && i !== correctIndex;
          const cls = isRight ? 'border-lime-400 bg-lime-400/15 text-lime-200'
            : isWrong ? 'border-rose-400 bg-rose-500/15 text-rose-200'
            : isSel ? 'border-lime-300 bg-white/10 text-white' : 'border-white/15 bg-white/5 text-slate-200 hover:bg-white/10';
          return (
            <button key={i} type="button" role="radio" aria-checked={isSel} disabled={disabled} onClick={() => onSelect && onSelect(i)}
                    className={`text-left px-4 py-3 rounded-xl border text-sm font-semibold transition flex items-center justify-between gap-2 disabled:cursor-default ${cls}`}
                    data-option={i}>
              <span><span className="text-slate-500 mr-2">{String.fromCharCode(65 + i)}.</span>{opt}</span>
              {isRight && <Check className="w-4 h-4 shrink-0" aria-label="Correct answer" />}
              {isWrong && <X className="w-4 h-4 shrink-0" aria-label="Your answer, incorrect" />}
            </button>
          );
        })}
      </div>
    </div>
  );
}
