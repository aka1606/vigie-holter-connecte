export function Logo({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <defs>
        <radialGradient id="vg-h" cx="38%" cy="32%" r="75%">
          <stop offset="0" stopColor="#ff8a8f" />
          <stop offset=".55" stopColor="#e0262f" />
          <stop offset="1" stopColor="#7a0b12" />
        </radialGradient>
        <linearGradient id="vg-b" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#23262b" />
          <stop offset="1" stopColor="#111316" />
        </linearGradient>
      </defs>
      <rect width="32" height="32" rx="7" fill="url(#vg-b)" stroke="#2c3036" />
      <path d="M16 26c-5.2-3.4-10-7.3-10-12.1C6 10.9 8.3 8.7 11 8.7c2.1 0 3.8 1.1 5 2.9 1.2-1.8 2.9-2.9 5-2.9 2.7 0 5 2.2 5 5.2 0 4.8-4.8 8.7-10 12.1Z" fill="url(#vg-h)" />
      <ellipse cx="11.6" cy="12.4" rx="2.4" ry="1.4" fill="#fff" opacity=".35" transform="rotate(-25 11.6 12.4)" />
      <path d="M7.5 16.2h4l1.5-3 2.5 6 1.8-4.2 1 1.2h6.2" stroke="#fff" strokeWidth="1.5" fill="none" strokeLinecap="round" strokeLinejoin="round" opacity=".9" />
    </svg>
  )
}
