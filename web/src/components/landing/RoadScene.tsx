/* A drawing made for this project: an ambulance on its way to a hospital. Decoration, not a live vehicle. */
export function RoadScene({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 640 150" preserveAspectRatio="xMidYMax slice" className={className} aria-hidden>
      {/* hills and buildings */}
      <path d="M0 96C80 60 150 104 240 84s150-40 230-12 120 6 170-6v50H0z" fill="var(--cyan)" opacity="0.22" />
      <g fill="var(--mint)" opacity="0.3">
        <rect x="42" y="72" width="26" height="40" rx="6" /><rect x="74" y="86" width="20" height="26" rx="5" /><rect x="392" y="80" width="30" height="32" rx="6" />
      </g>
      {/* hospital */}
      <g transform="translate(540 44)">
        <rect width="72" height="68" rx="10" fill="#f5f7f8" />
        <rect x="27" y="10" width="18" height="6" rx="2" fill="#c62f3b" /><rect x="33" y="4" width="6" height="18" rx="2" fill="#c62f3b" />
        <g fill="#82b9d1"><rect x="10" y="28" width="14" height="12" rx="3" /><rect x="29" y="28" width="14" height="12" rx="3" /><rect x="48" y="28" width="14" height="12" rx="3" /></g>
        <rect x="28" y="48" width="16" height="20" rx="4" fill="#173b57" />
      </g>
      {/* road */}
      <rect y="112" width="640" height="38" fill="#0b151e" opacity="0.55" />
      <line x1="0" y1="132" x2="640" y2="132" stroke="#a7dcd0" strokeWidth="3" className="lane" />
      {/* ambulance */}
      <g className="drive">
        <g transform="translate(150 84)">
          <rect x="0" y="6" width="68" height="34" rx="8" fill="#ffffff" />
          <path d="M68 16h15a8 8 0 0 1 6.7 3.7L97 31v9H68z" fill="#ffffff" />
          <path d="M72 20h10l6 9H72z" fill="#82b9d1" />
          <rect x="0" y="27" width="97" height="5" fill="#c62f3b" />
          <rect x="27" y="14" width="14" height="5" rx="1.5" fill="#c62f3b" /><rect x="31.5" y="9.5" width="5" height="14" rx="1.5" fill="#c62f3b" />
          <rect x="44" y="0" width="9" height="7" rx="2" fill="#ff5a68" className="beacon" />
          <rect x="54" y="0" width="9" height="7" rx="2" fill="#5aa9ff" className="beacon beacon-late" />
          <g fill="#0b151e" stroke="#dde6e9" strokeWidth="3"><circle cx="20" cy="41" r="8" /><circle cx="76" cy="41" r="8" /></g>
        </g>
      </g>
    </svg>
  );
}
