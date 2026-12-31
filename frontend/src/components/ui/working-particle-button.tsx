import React, { useEffect, useRef } from 'react';

interface WorkingParticleButtonProps {
  label?: string;
  subtitle?: string;
  className?: string;
}

export const WorkingParticleButton: React.FC<WorkingParticleButtonProps> = ({
  label = 'Working....',
  subtitle,
  className = '',
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const size = 28;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = size * dpr;
    canvas.height = size * dpr;
    ctx.scale(dpr, dpr);

    const cx = size / 2;
    const cy = size / 2;
    const maxR = size / 2 - 2;

    const particles = Array.from({ length: 38 }, () => ({
      angle: Math.random() * Math.PI * 2,
      radius: 1.5 + Math.random() * (maxR - 1.5),
      angularSpeed:
        (0.008 + Math.random() * 0.018) * (Math.random() > 0.2 ? 1 : -1),
      radialPhase: Math.random() * Math.PI * 2,
      radialAmp: 0.4 + Math.random() * 1.4,
      dotSize: 0.55 + Math.random() * 0.95,
      baseAlpha: 0.25 + Math.random() * 0.7,
      twinkleSpeed: 0.02 + Math.random() * 0.04,
      twinklePhase: Math.random() * Math.PI * 2,
    }));

    let rafId = 0;

    const render = () => {
      if (!document.hidden) {
        ctx.clearRect(0, 0, size, size);

        for (const p of particles) {
          p.angle += p.angularSpeed;
          p.radialPhase += 0.025;
          p.twinklePhase += p.twinkleSpeed;

          const r = Math.max(
            1,
            Math.min(maxR, p.radius + Math.sin(p.radialPhase) * p.radialAmp)
          );
          const x = cx + Math.cos(p.angle) * r;
          const y = cy + Math.sin(p.angle) * r;
          const alpha = Math.max(
            0.12,
            Math.min(1, p.baseAlpha * (0.6 + 0.4 * Math.sin(p.twinklePhase)))
          );

          ctx.beginPath();
          ctx.arc(x, y, p.dotSize, 0, Math.PI * 2);
          ctx.fillStyle = `rgba(255, 255, 255, ${alpha.toFixed(2)})`;
          ctx.fill();
        }
      }
      rafId = requestAnimationFrame(render);
    };

    rafId = requestAnimationFrame(render);
    return () => cancelAnimationFrame(rafId);
  }, []);

  return (
    <button
      type="button"
      disabled
      aria-busy="true"
      title={subtitle || 'Discovery sweep is currently running'}
      className={[
        'inline-flex items-center justify-center gap-3 rounded-full bg-[#141416] border border-white/10 px-5 py-2.5 text-sm font-medium text-zinc-300 shadow-[inset_0_1px_0_rgba(255,255,255,0.06),0_4px_20px_rgba(0,0,0,0.45)] cursor-not-allowed select-none transition-all',
        className,
      ].join(' ')}
    >
      <canvas
        ref={canvasRef}
        className="w-7 h-7 shrink-0 pointer-events-none"
        style={{ width: 28, height: 28 }}
        aria-hidden="true"
      />
      <span className="tracking-wide text-zinc-300">{label}</span>
    </button>
  );
};
