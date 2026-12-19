/**
 * Locked Decision D-023:
 * "Assignment reveal includes an animation with a laughing Santa icon at the top;
 *  respect reduced-motion preferences."
 * "Do not make the animation block access to the assignment."
 */

export function LaughingSantaReveal({ recipientName }: { recipientName: string }) {
  return (
    <div className="flex flex-col items-center text-center py-4">
      <div
        className="santa-laugh-motion relative inline-flex items-center justify-center w-24 h-24 rounded-full bg-[#f4f7fa] border border-[#d5dfe4] shadow-sm mb-4"
        aria-hidden="true"
      >
        <svg viewBox="0 0 96 96" className="w-20 h-20" fill="none">
          {/* Subtle English Cranberry Hat */}
          <path
            d="M22 40C24 20 44 12 64 19C72 22 77 28 79 35L68 38C56 32 36 33 22 40Z"
            fill="#A4393C"
          />
          <circle cx="80" cy="34" r="6.5" fill="#FFFFFF" stroke="#E1E8EE" strokeWidth="1" />
          {/* Snowy Hat Brim */}
          <rect
            x="19"
            y="35"
            width="56"
            height="10"
            rx="5"
            fill="#FFFFFF"
            stroke="#E1E8EE"
            strokeWidth="1"
          />
          {/* Jolly Face */}
          <circle cx="47" cy="53" r="18" fill="#F5D7BC" />
          {/* Rosy Laughing Cheeks */}
          <circle cx="34" cy="55" r="3.5" fill="#A4393C" fillOpacity="0.34" />
          <circle cx="60" cy="55" r="3.5" fill="#A4393C" fillOpacity="0.34" />
          {/* Happy Closed Laughing Eyes (^ ^) */}
          <path
            d="M36 49C38 46.5 41 46.5 43 49"
            stroke="#18221D"
            strokeWidth="2.4"
            strokeLinecap="round"
          />
          <path
            d="M51 49C53 46.5 56 46.5 58 49"
            stroke="#18221D"
            strokeWidth="2.4"
            strokeLinecap="round"
          />
          {/* Fluffy White Beard */}
          <path
            d="M26 55C24 68 34 82 47 83C60 82 70 68 68 55C63 59 55 61 47 61C39 61 31 59 26 55Z"
            fill="#FFFFFF"
            stroke="#E1E8EE"
            strokeWidth="1"
          />
          {/* Mustache & Laughing Smile */}
          <path
            d="M35 58C40 55 44 56 47 58C50 56 54 55 59 58"
            stroke="#E5ECF1"
            strokeWidth="3.5"
            strokeLinecap="round"
          />
          <path d="M40 61C42 67 52 67 54 61Z" fill="#A4393C" />
          {/* Cheerful Nose */}
          <circle cx="47" cy="54" r="3.1" fill="#DD9A84" />
        </svg>
        <span className="absolute -top-1 -right-2 px-2.5 py-0.5 rounded-full bg-[#2e5a44] text-white text-[10px] font-semibold tracking-wider shadow-xs">
          HO! HO!
        </span>
      </div>

      <p className="text-sm font-medium uppercase tracking-[0.14em] text-[#4c5b54]">
        Your Confidential Gift Assignment
      </p>
      <h3 className="font-heading text-5xl sm:text-6xl text-[#18221d] mt-2">
        {recipientName}
      </h3>
    </div>
  );
}
