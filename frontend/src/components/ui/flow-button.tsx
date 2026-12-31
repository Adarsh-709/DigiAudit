'use client';

import { ArrowRight, Loader2 } from 'lucide-react';

export interface FlowButtonProps {
  text?: string;
  type?: 'button' | 'submit' | 'reset';
  onClick?: () => void;
  disabled?: boolean;
  loading?: boolean;
  className?: string;
}

export function FlowButton({
  text = 'Modern Button',
  type = 'button',
  onClick,
  disabled = false,
  loading = false,
  className = '',
}: FlowButtonProps) {
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled || loading}
      className={[
        'group relative inline-flex items-center justify-center gap-1 overflow-hidden rounded-[100px] border-[1.5px] border-[#333333]/40 bg-white/85 px-10 py-3.5 text-[17px] font-semibold text-[#111111] cursor-pointer transition-all duration-[600ms] ease-[cubic-bezier(0.23,1,0.32,1)] hover:rounded-[12px] hover:border-transparent hover:text-white active:scale-[0.95] disabled:cursor-not-allowed disabled:opacity-55',
        className,
      ].join(' ')}
    >
      {/* Left arrow (enters on hover) */}
      {!loading && (
        <ArrowRight
          aria-hidden="true"
          className="absolute left-[-25%] z-[9] h-4.5 w-4.5 fill-none stroke-[#111111] transition-all duration-[800ms] ease-[cubic-bezier(0.34,1.56,0.64,1)] group-hover:left-5 group-hover:stroke-white"
        />
      )}

      {/* Label */}
      <span
        className={
          loading
            ? 'relative z-[1] inline-flex items-center gap-2'
            : 'relative z-[1] -translate-x-2.5 transition-all duration-[800ms] ease-out group-hover:translate-x-2.5'
        }
      >
        {loading && (
          <Loader2 className="h-4.5 w-4.5 animate-spin" aria-hidden="true" />
        )}
        <span>{text}</span>
      </span>

      {/* Expanding fill circle */}
      <span
        aria-hidden="true"
        className="pointer-events-none absolute top-1/2 left-1/2 h-4 w-4 -translate-x-1/2 -translate-y-1/2 rounded-[50%] bg-[#111111] opacity-0 transition-all duration-[800ms] ease-[cubic-bezier(0.19,1,0.22,1)] group-hover:h-[360px] group-hover:w-[360px] group-hover:opacity-100"
      />

      {/* Right arrow (exits on hover) */}
      {!loading && (
        <ArrowRight
          aria-hidden="true"
          className="absolute right-5 z-[9] h-4.5 w-4.5 fill-none stroke-[#111111] transition-all duration-[800ms] ease-[cubic-bezier(0.34,1.56,0.64,1)] group-hover:right-[-25%] group-hover:stroke-white"
        />
      )}
    </button>
  );
}
