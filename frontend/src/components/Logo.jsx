import { useId } from 'react';

export default function Logo({ size = 40, className = '', showWordmark = false, inverse = false }) {
  const gradId = useId();

  return (
    <span className={`logo-wrap ${inverse ? 'logo-inverse' : ''} ${className}`.trim()}>
      <svg width={size} height={size} viewBox="0 0 48 48" fill="none" aria-hidden="true">
        <defs>
          <linearGradient id={gradId} x1="7" y1="5" x2="41" y2="43" gradientUnits="userSpaceOnUse">
            <stop stopColor="#2563eb" />
            <stop offset=".58" stopColor="#1d4ed8" />
            <stop offset="1" stopColor="#0f766e" />
          </linearGradient>
        </defs>
        <rect x="2" y="2" width="44" height="44" rx="13" fill={`url(#${gradId})`} />
        <path d="M15 33v-3.1c0-3.8 2.7-6.9 6.3-7.6l2.7-.5V13" stroke="white" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M33 33v-3.1c0-3.8-2.7-6.9-6.3-7.6l-2.7-.5" stroke="white" strokeOpacity=".62" strokeWidth="3" strokeLinecap="round" />
        <path d="m19.5 17.5 4.5-4.7 4.5 4.7" stroke="white" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="15" cy="34" r="2.4" fill="#5eead4" />
        <circle cx="33" cy="34" r="2.4" fill="white" fillOpacity=".72" />
        <rect x="2.75" y="2.75" width="42.5" height="42.5" rx="12.25" stroke="white" strokeOpacity=".15" strokeWidth="1.5" />
      </svg>
      {showWordmark && (
        <span className="logo-wordmark">
          <strong>Tawjeeh</strong>
          <small>CRM</small>
        </span>
      )}
    </span>
  );
}
