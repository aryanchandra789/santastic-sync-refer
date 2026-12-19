export type ContextualBackdropVariant =
  | 'dashboard'
  | 'create'
  | 'join'
  | 'event-pre-draw'
  | 'event-reveal'
  | 'event-wishlist'
  | 'event-post-draw';

/**
 * Whisper-subtle, context-aware winter backdrops for post-sign-in pages.
 * Deliberately much lighter and quieter than AuthWinterBackdrop so cards and
 * typography remain effortless to read while glassmorphic surfaces gently
 * refract the seasonal atmosphere beneath them.
 */
export function ContextualWinterBackdrop({
  variant,
}: {
  variant: ContextualBackdropVariant;
}) {
  return (
    <div
      key={variant}
      aria-hidden="true"
      className="backdrop-transition fixed inset-0 z-0 overflow-hidden pointer-events-none select-none bg-gradient-to-b from-[#f3f7fa] via-[#fafbfd] to-[#ffffff]"
    >
      {/* Ultra-soft radial winter mist glows so glassmorphic blur has gentle tonal depth */}
      <div
        className="absolute -top-24 -left-24 w-[480px] h-[480px] rounded-full opacity-40 blur-3xl"
        style={{
          background:
            'radial-gradient(circle, rgba(212, 227, 236, 0.55) 0%, rgba(250, 251, 253, 0) 72%)',
        }}
      />
      <div
        className="absolute top-1/3 -right-24 w-[460px] h-[460px] rounded-full opacity-35 blur-3xl"
        style={{
          background:
            'radial-gradient(circle, rgba(210, 226, 218, 0.52) 0%, rgba(250, 251, 253, 0) 72%)',
        }}
      />

      {/* Whisper-soft bottom snow horizon shared lightly across all signed-in pages */}
      <svg
        className="absolute bottom-0 inset-x-0 w-full h-32 sm:h-40 opacity-55"
        viewBox="0 0 1440 160"
        preserveAspectRatio="none"
        fill="none"
      >
        <path
          d="M0 90 C 260 56, 520 116, 820 96 C 1090 78, 1280 58, 1440 82 L 1440 160 L 0 160 Z"
          fill="#e9f0f5"
        />
        <path
          d="M0 118 C 320 94, 620 134, 960 118 C 1180 108, 1340 98, 1440 110 L 1440 160 L 0 160 Z"
          fill="#f4f8fb"
        />
      </svg>

      {/* Variant 1: Dashboard — Whisper-soft cross-city winter skyline & northern star arcs */}
      {variant === 'dashboard' && (
        <>
          <svg
            className="absolute top-12 inset-x-0 w-full h-[360px] opacity-30"
            viewBox="0 0 1440 360"
            preserveAspectRatio="xMidYMin slice"
            fill="none"
          >
            {/* Subtle dotted travel arcs evoking friends across distant cities */}
            <path
              d="M110 260 Q 440 60, 770 190 T 1330 140"
              stroke="#9eb4c2"
              strokeWidth="1.25"
              strokeDasharray="4 8"
            />
            <path
              d="M210 130 Q 610 280, 1080 105"
              stroke="#a8beb4"
              strokeWidth="1.1"
              strokeDasharray="3 9"
            />
            {/* Minimal frost starlight points */}
            <g stroke="#9eb4c2" strokeWidth="1.1" strokeLinecap="round">
              <path d="M180 96v10M175 101h10" />
              <path d="M770 185v10M765 190h10" />
              <path d="M1260 112v10M1255 117h10" />
              <path d="M1080 100v8M1076 104h8" />
            </g>
            <circle cx="340" cy="145" r="2.2" fill="#b7cad6" />
            <circle cx="940" cy="130" r="2.4" fill="#b7cad6" />
            <circle cx="1180" cy="195" r="2" fill="#b7cad6" />
          </svg>

          {/* Very faint distant winter rooftops & pine silhouettes in bottom corners */}
          <svg
            className="absolute bottom-0 left-0 w-[300px] sm:w-[400px] h-auto opacity-22"
            viewBox="0 0 400 180"
            preserveAspectRatio="xMinYMax meet"
            fill="none"
          >
            <path d="M22 160 L52 96 L82 160 Z" fill="#9eb5aa" />
            <path d="M62 160 L84 114 L106 160 Z" fill="#adc1b7" />
            <path d="M122 160 V126 L148 106 L174 126 V160 Z" fill="#b5c6d1" />
            <rect x="142" y="134" width="12" height="14" rx="1.5" fill="#fafbfd" />
            <path d="M178 160 V132 L198 118 L218 132 V160 Z" fill="#c2d1db" />
            <path d="M232 160 L252 124 L272 160 Z" fill="#a8bdb3" />
          </svg>

          <svg
            className="absolute bottom-0 right-0 w-[300px] sm:w-[400px] h-auto opacity-22"
            viewBox="0 0 400 180"
            preserveAspectRatio="xMaxYMax meet"
            fill="none"
          >
            <path d="M168 160 L190 120 L212 160 Z" fill="#a8bdb3" />
            <path d="M224 160 V128 L248 110 L272 128 V160 Z" fill="#b8c9d4" />
            <rect x="243" y="135" width="10" height="13" rx="1.5" fill="#fafbfd" />
            <path d="M286 160 L318 92 L350 160 Z" fill="#9ab2a6" />
            <path d="M332 160 L360 108 L388 160 Z" fill="#aec2b8" />
          </svg>
        </>
      )}

      {/* Variant 2: Create Event — Delicate winter holly & compass stationery motifs */}
      {variant === 'create' && (
        <>
          <svg
            className="absolute top-20 right-4 sm:right-10 w-[260px] sm:w-[340px] h-auto opacity-20"
            viewBox="0 0 320 320"
            fill="none"
          >
            {/* Fine compass & celestial winter ring */}
            <circle cx="190" cy="140" r="88" stroke="#9ab2a6" strokeWidth="1.2" strokeDasharray="4 6" />
            <circle cx="190" cy="140" r="56" stroke="#afc3d0" strokeWidth="1" />
            <path d="M190 42 V238 M92 140 H288" stroke="#afc3d0" strokeWidth="1" />
            <path d="M190 98 L201 129 L232 140 L201 151 L190 182 L179 151 L148 140 L179 129 Z" fill="#c7d8cf" />
          </svg>

          <svg
            className="absolute bottom-2 left-2 sm:left-8 w-[240px] sm:w-[320px] h-auto opacity-22"
            viewBox="0 0 300 240"
            fill="none"
          >
            {/* Delicate botanical holly branch outline */}
            <path
              d="M28 200 C 82 170, 148 140, 232 112"
              stroke="#9ab2a6"
              strokeWidth="1.8"
              strokeLinecap="round"
            />
            <path
              d="M95 164 C 82 132, 114 114, 142 138 C 122 156, 108 160, 95 164 Z"
              fill="#bdd0c6"
            />
            <path
              d="M142 146 C 154 112, 190 108, 206 136 C 180 148, 158 148, 142 146 Z"
              fill="#cadad2"
            />
            <path
              d="M124 156 C 148 182, 186 178, 194 152 C 166 146, 144 150, 124 156 Z"
              fill="#b5c9bf"
            />
            <circle cx="136" cy="148" r="5" fill="#cba6aa" />
            <circle cx="146" cy="153" r="4.5" fill="#cba6aa" />
            <circle cx="139" cy="158" r="4.2" fill="#d6b6ba" />
          </svg>
        </>
      )}

      {/* Variant 3: Join Event — Whisper-soft invitation envelope & satin ribbon swirl */}
      {variant === 'join' && (
        <>
          <svg
            className="absolute bottom-6 right-4 sm:right-12 w-[260px] sm:w-[350px] h-auto opacity-22"
            viewBox="0 0 340 240"
            fill="none"
          >
            {/* Subtle tilted winter invitation card with wax seal */}
            <g transform="rotate(-7 170 130)">
              <rect
                x="56"
                y="62"
                width="220"
                height="138"
                rx="14"
                fill="#e2ecf2"
                stroke="#aec2cf"
                strokeWidth="1.5"
              />
              <path
                d="M58 68 L166 142 L274 68"
                stroke="#a4bac8"
                strokeWidth="1.5"
                fill="none"
              />
              <circle cx="166" cy="140" r="14" fill="#d3b2b6" />
              <circle cx="166" cy="140" r="9" stroke="#fafbfd" strokeWidth="1.1" fill="none" />
            </g>
          </svg>

          <svg
            className="absolute bottom-0 left-0 w-[260px] sm:w-[340px] h-auto opacity-20"
            viewBox="0 0 320 220"
            preserveAspectRatio="xMinYMax meet"
            fill="none"
          >
            <path d="M24 210 L62 118 L100 210 Z" fill="#a7beb3" />
            <path d="M84 210 L114 140 L144 210 Z" fill="#b8cbc1" />
            <path
              d="M150 185 C 190 155, 235 162, 285 130"
              stroke="#b4c8d4"
              strokeWidth="1.3"
              strokeDasharray="4 7"
            />
          </svg>
        </>
      )}

      {/* Variant 4: Event Workspace BEFORE Draw — NO gifts; graceful whisper-subtle reindeer silhouettes */}
      {variant === 'event-pre-draw' && (
        <>
          {/* Right lower horizon: poised winter stag / reindeer silhouette with delicate antlers */}
          <svg
            className="absolute bottom-0 right-0 w-[280px] sm:w-[380px] lg:w-[440px] h-auto opacity-24"
            viewBox="0 0 420 340"
            preserveAspectRatio="xMaxYMax meet"
            fill="none"
          >
            {/* Soft distant pine hints behind the reindeer */}
            <path d="M320 296 L354 202 L388 296 Z" fill="#c3d4cb" />
            <path d="M362 296 L392 222 L422 296 Z" fill="#d0ded7" />

            {/* Graceful standing reindeer silhouette (facing left toward content) */}
            <g fill="#95ada1" stroke="#95ada1" strokeLinecap="round" strokeLinejoin="round">
              {/* Antlers */}
              <path
                d="M188 122 C 180 98, 168 82, 150 72 M172 95 C 168 80, 174 68, 180 62 M161 84 C 150 82, 142 86, 136 92"
                strokeWidth="3.2"
                fill="none"
              />
              <path
                d="M196 120 C 202 94, 212 76, 228 66 M206 90 C 216 84, 226 86, 234 92 M212 78 C 208 66, 212 56, 218 50"
                strokeWidth="3"
                fill="none"
              />
              {/* Head, ear & gentle snout */}
              <path
                d="M188 124 C 176 126, 162 134, 152 142 C 148 146, 150 152, 157 152 C 168 152, 178 148, 186 146 L 198 134 Z"
                stroke="none"
              />
              <ellipse cx="197" cy="126" rx="5.5" ry="3" transform="rotate(-24 197 126)" stroke="none" />
              {/* Elegant arched neck, chest, back & tail */}
              <path
                d="M184 142 C 190 162, 198 178, 210 192 C 234 196, 266 192, 294 188 C 312 186, 326 196, 330 212 C 335 208, 342 206, 346 208 C 342 216, 335 220, 328 222 C 322 232, 312 240, 298 242 C 266 244, 234 244, 212 238 C 198 234, 192 218, 192 198 C 186 178, 180 158, 184 142 Z"
                stroke="none"
              />
              {/* Slender legs resting on the snowbank */}
              <path d="M214 234 L204 298" strokeWidth="7" fill="none" />
              <path d="M230 236 L236 298" strokeWidth="6.5" fill="none" />
              <path d="M294 234 L286 298" strokeWidth="7" fill="none" />
              <path d="M312 230 L324 298" strokeWidth="6.5" fill="none" />
            </g>

            {/* Cushioning snow drift over hooves */}
            <path
              d="M90 302 C 170 288, 260 304, 340 292 C 380 286, 405 290, 420 294 L 420 340 L 90 340 Z"
              fill="#f4f8fb"
            />
          </svg>

          {/* Left lower horizon: smaller companion reindeer silhouette in the snow distance */}
          <svg
            className="absolute bottom-0 left-0 w-[230px] sm:w-[310px] h-auto opacity-18"
            viewBox="0 0 320 240"
            preserveAspectRatio="xMinYMax meet"
            fill="none"
          >
            <path d="M16 212 L46 138 L76 212 Z" fill="#c0d1c8" />
            <path d="M58 212 L82 158 L106 212 Z" fill="#cedcd5" />
            {/* Smaller grazing/calm reindeer facing right */}
            <g fill="#9eb4aa" stroke="#9eb4aa" strokeLinecap="round" strokeLinejoin="round">
              <path
                d="M210 132 C 216 118, 224 110, 234 106 M218 118 C 216 108, 220 102, 224 98"
                strokeWidth="2.4"
                fill="none"
              />
              <path
                d="M212 134 C 222 136, 230 141, 236 146 C 238 149, 236 153, 231 153 C 222 153, 215 150, 210 148 Z"
                stroke="none"
              />
              <path
                d="M210 146 C 204 162, 196 172, 186 178 C 166 180, 146 178, 128 176 C 118 176, 110 184, 108 194 C 114 204, 126 208, 142 208 C 164 208, 186 208, 200 202 C 208 196, 212 178, 210 146 Z"
                stroke="none"
              />
              <path d="M194 200 L200 232" strokeWidth="5" fill="none" />
              <path d="M180 202 L176 232" strokeWidth="4.6" fill="none" />
              <path d="M138 202 L142 232" strokeWidth="5" fill="none" />
              <path d="M124 200 L118 232" strokeWidth="4.6" fill="none" />
            </g>
            {/* Subtle drifting frost specks */}
            <circle cx="156" cy="78" r="2.2" fill="#bfd0dc" />
            <circle cx="242" cy="64" r="2.6" fill="#bfd0dc" />
            <circle cx="96" cy="96" r="2" fill="#bfd0dc" />
          </svg>
        </>
      )}

      {/* Variant 5: Santa Reveal View — Subtle, graceful Santa silhouette & starry winter trail */}
      {variant === 'event-reveal' && (
        <>
          {/* Faint sparkling sleigh-arc across upper sky */}
          <svg
            className="absolute top-10 inset-x-0 w-full h-[280px] opacity-28"
            viewBox="0 0 1440 280"
            preserveAspectRatio="xMidYMin slice"
            fill="none"
          >
            <path
              d="M80 210 C 380 80, 760 72, 1340 165"
              stroke="#b0c3cf"
              strokeWidth="1.4"
              strokeDasharray="3 8"
            />
            <g stroke="#a3b9c7" strokeWidth="1.2" strokeLinecap="round">
              <path d="M260 128v12M254 134h12M256 130l8 8M264 130l-8 8" />
              <path d="M1140 116v12M1134 122h12M1136 118l8 8M1144 118l-8 8" />
              <path d="M720 82v10M715 87h10" />
            </g>
            <circle cx="480" cy="108" r="2.5" fill="#bfd0dc" />
            <circle cx="940" cy="112" r="2.5" fill="#bfd0dc" />
          </svg>

          {/* Right side: Whisper-subtle classic Santa with gift sack silhouette */}
          <svg
            className="absolute bottom-0 right-0 w-[270px] sm:w-[360px] lg:w-[420px] h-auto opacity-24"
            viewBox="0 0 400 420"
            preserveAspectRatio="xMaxYMax meet"
            fill="none"
          >
            {/* Soft winter pine behind Santa */}
            <path d="M300 375 L344 248 L388 375 Z" fill="#c7d7cf" />
            <path d="M342 375 L376 280 L410 375 Z" fill="#d3e0d9" />

            {/* Subtle classic Santa silhouette standing warmly on the snowdrift with sack over shoulder */}
            <g>
              {/* Gift sack draped gently behind right shoulder */}
              <path
                d="M236 160 C 266 146, 304 164, 314 198 C 322 226, 308 260, 278 268 C 254 274, 236 254, 232 224 Z"
                fill="#c2b1b4"
              />
              {/* Santa's fur-trimmed coat body */}
              <path
                d="M174 176 C 148 206, 134 256, 132 308 L 262 308 C 260 258, 246 208, 224 176 Z"
                fill="#b89498"
              />
              {/* Coat bottom snow-white fur trim */}
              <rect x="128" y="300" width="138" height="16" rx="8" fill="#e6eff5" />
              {/* Center coat trim & subtle belt */}
              <rect x="190" y="188" width="14" height="114" rx="7" fill="#e6eff5" opacity="0.7" />
              <rect x="142" y="250" width="110" height="12" rx="6" fill="#8f9fa8" opacity="0.55" />
              <rect x="187" y="247" width="20" height="18" rx="4" stroke="#e6eff5" strokeWidth="2.5" fill="none" />
              {/* Boots */}
              <path d="M160 316 V354 H140 C134 354 132 364 142 366 H178 V316 Z" fill="#8fa299" />
              <path d="M214 316 V366 H248 C258 364 256 354 250 354 H232 V316 Z" fill="#8fa299" />
              {/* Santa's friendly wave arm */}
              <path
                d="M168 194 C 142 204, 122 192, 110 174"
                stroke="#b89498"
                strokeWidth="22"
                strokeLinecap="round"
                fill="none"
              />
              <circle cx="106" cy="170" r="11" fill="#e6eff5" />
              {/* Head, hat & fluffy beard */}
              <circle cx="198" cy="144" r="24" fill="#d8ccd0" />
              {/* Santa's drooping hat & pompom */}
              <path
                d="M172 132 C 178 100, 214 92, 238 112 C 248 120, 254 130, 256 142 L 234 144 C 222 132, 194 128, 172 132 Z"
                fill="#b89498"
              />
              <rect x="169" y="128" width="60" height="12" rx="6" fill="#eef4f8" />
              <circle cx="258" cy="144" r="8" fill="#eef4f8" />
              {/* Soft flowing beard */}
              <path
                d="M172 152 C 168 180, 182 204, 198 206 C 214 204, 228 180, 224 152 C 214 160, 182 160, 172 152 Z"
                fill="#eef4f8"
              />
            </g>

            {/* Plush snowbank cushioning base */}
            <path
              d="M70 364 C 160 350, 260 366, 340 354 C 372 348, 390 352, 400 356 L 400 420 L 70 420 Z"
              fill="#f4f8fb"
            />
          </svg>

          {/* Left side: Quiet snow-dusted pine bough silhouette */}
          <svg
            className="absolute bottom-0 left-0 w-[200px] sm:w-[270px] h-auto opacity-18"
            viewBox="0 0 260 220"
            preserveAspectRatio="xMinYMax meet"
            fill="none"
          >
            <path d="M-10 200 L38 82 L86 200 Z" fill="#a2b8ad" />
            <path d="M56 200 L92 118 L128 200 Z" fill="#b7c9c0" />
            <circle cx="152" cy="142" r="2.5" fill="#bfd0dc" />
            <circle cx="186" cy="116" r="2" fill="#bfd0dc" />
          </svg>
        </>
      )}

      {/* Variant 6: Wishlist — Subtle winter candle lantern & handwritten wish scroll */}
      {variant === 'event-wishlist' && (
        <>
          <svg
            className="absolute bottom-4 right-4 sm:right-12 w-[240px] sm:w-[310px] h-auto opacity-22"
            viewBox="0 0 280 280"
            fill="none"
          >
            {/* Delicate lantern silhouette with warm frosted halo */}
            <circle cx="164" cy="154" r="68" fill="#e6edf2" opacity="0.55" />
            <path d="M164 66 V84" stroke="#9ab0a6" strokeWidth="2.5" strokeLinecap="round" />
            <path d="M138 96 C 148 82, 180 82, 190 96 Z" fill="#a2b7ad" />
            <rect
              x="132"
              y="96"
              width="64"
              height="96"
              rx="10"
              fill="#eef4f7"
              stroke="#a2b7ad"
              strokeWidth="2.2"
            />
            <path d="M150 96 V192 M178 96 V192" stroke="#c3d3cc" strokeWidth="1.4" />
            {/* Soft candle flame */}
            <rect x="157" y="152" width="14" height="36" rx="3" fill="#d3dfe6" />
            <path d="M164 128 C 172 138, 171 148, 164 150 C 157 148, 156 138, 164 128 Z" fill="#d8c39b" />
            <rect x="124" y="192" width="80" height="12" rx="6" fill="#a2b7ad" />
          </svg>

          <svg
            className="absolute top-24 left-4 sm:left-10 w-[220px] sm:w-[270px] h-auto opacity-18"
            viewBox="0 0 260 220"
            fill="none"
          >
            {/* Subtle parchment ribbon & starlight */}
            <rect x="34" y="42" width="128" height="148" rx="12" stroke="#aec2cf" strokeWidth="1.5" fill="#eaf1f6" />
            <path d="M56 80 H138 M56 106 H128 M56 132 H134 M56 158 H110" stroke="#b6c8d4" strokeWidth="1.8" strokeLinecap="round" />
            <path d="M188 54v12M182 60h12" stroke="#a6bbc8" strokeWidth="1.3" strokeLinecap="round" />
          </svg>
        </>
      )}

      {/* Variant 7: Post-draw Roster / Organizer — Serene pine horizon & starlight arc */}
      {variant === 'event-post-draw' && (
        <>
          <svg
            className="absolute top-16 inset-x-0 w-full h-[260px] opacity-24"
            viewBox="0 0 1440 260"
            preserveAspectRatio="xMidYMin slice"
            fill="none"
          >
            <path
              d="M140 190 Q 720 40, 1300 170"
              stroke="#aec1ce"
              strokeWidth="1.2"
              strokeDasharray="4 9"
            />
            <g stroke="#a3b9c7" strokeWidth="1.1" strokeLinecap="round">
              <path d="M360 112v10M355 117h10" />
              <path d="M1060 98v10M1055 103h10" />
            </g>
          </svg>
          <svg
            className="absolute bottom-0 right-0 w-[260px] sm:w-[340px] h-auto opacity-20"
            viewBox="0 0 340 200"
            preserveAspectRatio="xMaxYMax meet"
            fill="none"
          >
            <path d="M170 185 L206 102 L242 185 Z" fill="#aec2b8" />
            <path d="M224 185 L268 78 L312 185 Z" fill="#9cb3a8" />
            <path d="M286 185 L314 120 L342 185 Z" fill="#b7c9c0" />
          </svg>
          <svg
            className="absolute bottom-0 left-0 w-[240px] sm:w-[300px] h-auto opacity-18"
            viewBox="0 0 300 180"
            preserveAspectRatio="xMinYMax meet"
            fill="none"
          >
            <path d="M18 168 L54 90 L90 168 Z" fill="#a8bdb3" />
            <path d="M74 168 L104 114 L134 168 Z" fill="#bacbc2" />
          </svg>
        </>
      )}
    </div>
  );
}
