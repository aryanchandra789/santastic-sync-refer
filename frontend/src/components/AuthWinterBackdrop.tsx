/**
 * Subtle classic English winter backdrop exclusively for the Sign In / Sign Up page.
 * Features accumulated snowdrifts along the bottom, half-visible snow-dusted
 * Christmas trees peeking in from the left and right edges, and wrapped gifts
 * resting in the snow beneath each tree. Pure SVG/CSS, zero external image assets,
 * reduced-motion respectful, and aria-hidden for accessibility.
 */
export function AuthWinterBackdrop() {
  return (
    <div
      aria-hidden="true"
      className="fixed inset-0 z-0 overflow-hidden pointer-events-none select-none bg-gradient-to-b from-[#eff5fa] via-[#f8fbfd] to-[#ffffff]"
    >
      {/* Subtle drifting winter snow motes in the upper sky */}
      <svg
        className="absolute inset-0 w-full h-full opacity-75"
        viewBox="0 0 1440 900"
        preserveAspectRatio="xMidYMid slice"
        fill="none"
      >
        <g className="snow-flake-drift">
          <circle cx="135" cy="115" r="3" fill="#cddde9" />
          <circle cx="290" cy="185" r="2.2" fill="#d7e4ee" />
          <circle cx="430" cy="92" r="2.6" fill="#cddde9" />
          <circle cx="640" cy="140" r="2" fill="#dce7f0" />
          <circle cx="845" cy="96" r="2.8" fill="#cddde9" />
          <circle cx="1050" cy="168" r="2.4" fill="#d7e4ee" />
          <circle cx="1235" cy="108" r="3.2" fill="#cddde9" />
          <circle cx="1340" cy="215" r="2.2" fill="#d7e4ee" />
          <circle cx="215" cy="310" r="2.5" fill="#d4e2ec" />
          <circle cx="1265" cy="335" r="2.6" fill="#d4e2ec" />
        </g>
        <g className="snow-flake-drift-slow">
          {/* Delicate 6-point winter frost stars */}
          <g stroke="#c6d8e6" strokeWidth="1.2" strokeLinecap="round" opacity="0.8">
            <path d="M195 148v12M189 154h12M191 150l8 8M199 150l-8 8" />
            <path d="M1195 158v12M1189 164h12M1191 160l8 8M1199 160l-8 8" />
            <path d="M350 248v10M345 253h10M347 250l6 6M353 250l-6 6" />
            <path d="M1090 258v10M1085 263h10M1087 260l6 6M1093 260l-6 6" />
            <path d="M720 72v10M715 77h10M717 74l6 6M723 74l-6 6" />
          </g>
          <circle cx="95" cy="235" r="3.5" fill="#dde8f1" />
          <circle cx="380" cy="165" r="2" fill="#cfdEEa" />
          <circle cx="960" cy="128" r="2.2" fill="#d7e4ee" />
          <circle cx="1140" cy="220" r="3" fill="#dde8f1" />
          <circle cx="1370" cy="145" r="2.5" fill="#cddde9" />
        </g>
      </svg>

      {/* Distant soft winter snow hills along bottom horizon */}
      <svg
        className="absolute bottom-0 inset-x-0 w-full h-40 sm:h-52 md:h-60"
        viewBox="0 0 1440 240"
        preserveAspectRatio="none"
        fill="none"
      >
        {/* Back frosty snow hill */}
        <path
          d="M0 105 C 210 55, 420 135, 720 128 C 1010 120, 1230 58, 1440 96 L 1440 240 L 0 240 Z"
          fill="#e6eff5"
        />
        {/* Mid soft snowdrift */}
        <path
          d="M0 132 C 260 104, 470 162, 740 156 C 1020 150, 1220 98, 1440 128 L 1440 240 L 0 240 Z"
          fill="#f1f6fa"
        />
      </svg>

      {/* LEFT SIDE: Half-visible snow-dusted Christmas tree + gifts lying in the snow */}
      <svg
        className="absolute bottom-0 left-0 w-[230px] sm:w-[320px] md:w-[390px] lg:w-[460px] h-auto max-h-[82vh] opacity-90 sm:opacity-100"
        viewBox="0 0 440 580"
        preserveAspectRatio="xMinYMax meet"
        fill="none"
      >
        <defs>
          <linearGradient id="leftPineDark" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#264b38" />
            <stop offset="100%" stopColor="#35634b" />
          </linearGradient>
          <linearGradient id="leftPineMid" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#315c46" />
            <stop offset="100%" stopColor="#46755d" />
          </linearGradient>
          <linearGradient id="leftSnowCap" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#ffffff" />
            <stop offset="100%" stopColor="#e8f0f6" />
          </linearGradient>
        </defs>

        {/* Subtle shadow cast on snow beneath tree & gifts */}
        <ellipse cx="128" cy="516" rx="188" ry="26" fill="#cddce7" opacity="0.52" />

        {/* Tree trunk tucked at left edge */}
        <rect x="-12" y="420" width="44" height="96" rx="6" fill="#5e493d" />
        <rect x="18" y="420" width="14" height="96" rx="4" fill="#4b3a30" opacity="0.55" />

        {/* Tier 1 (Bottom wide evergreen bough — half cropped off left) */}
        <path
          d="M-30 290 C 60 325, 165 380, 260 442 C 218 456, 178 448, 146 462 C 110 474, 72 462, 34 472 C 4 480, -18 474, -30 468 Z"
          fill="url(#leftPineDark)"
        />
        {/* Snow settled along bottom bough */}
        <path
          d="M52 332 C 122 365, 198 408, 260 442 C 234 446, 206 435, 178 424 C 145 411, 120 388, 86 368 Z"
          fill="url(#leftSnowCap)"
          opacity="0.92"
        />

        {/* Tier 2 */}
        <path
          d="M-30 205 C 55 245, 148 302, 224 366 C 182 378, 144 370, 112 384 C 76 394, 42 382, 8 392 C -12 396, -24 392, -30 388 Z"
          fill="url(#leftPineMid)"
        />
        <path
          d="M36 244 C 102 280, 170 326, 224 366 C 198 369, 172 356, 146 344 C 116 329, 86 296, 56 274 Z"
          fill="url(#leftSnowCap)"
          opacity="0.94"
        />

        {/* Tier 3 */}
        <path
          d="M-30 128 C 46 168, 124 224, 184 286 C 148 296, 114 288, 84 302 C 52 312, 20 300, -10 308 L -30 304 Z"
          fill="url(#leftPineDark)"
        />
        <path
          d="M26 164 C 82 198, 138 246, 184 286 C 160 288, 138 276, 114 262 C 88 246, 62 216, 40 192 Z"
          fill="url(#leftSnowCap)"
          opacity="0.94"
        />

        {/* Tier 4 (Upper crown) */}
        <path
          d="M-30 56 C 32 96, 94 148, 142 206 C 110 216, 80 208, 54 220 C 26 230, -2 220, -30 226 Z"
          fill="url(#leftPineMid)"
        />
        <path
          d="M14 90 C 58 124, 106 168, 142 206 C 122 208, 102 196, 82 182 C 62 166, 42 138, 24 114 Z"
          fill="url(#leftSnowCap)"
          opacity="0.95"
        />

        {/* Top peak */}
        <path
          d="M-24 2 C 18 40, 62 84, 96 130 C 70 138, 44 132, 20 142 C 0 148, -14 144, -24 140 Z"
          fill="url(#leftPineDark)"
        />
        <path
          d="M-4 24 C 30 56, 68 96, 96 130 C 80 132, 64 122, 48 108 C 32 92, 16 64, 4 44 Z"
          fill="url(#leftSnowCap)"
          opacity="0.96"
        />

        {/* Restrained classic English ornaments (muted cranberry, antique gold, ivory) */}
        <circle cx="48" cy="182" r="5.5" fill="#c7a96b" />
        <circle cx="46.5" cy="180.5" r="1.5" fill="#f7f1e1" opacity="0.85" />
        <circle cx="88" cy="264" r="6" fill="#a44245" />
        <circle cx="86" cy="262" r="1.6" fill="#f4d7d8" opacity="0.75" />
        <circle cx="34" cy="282" r="5" fill="#e9e1cf" />
        <circle cx="136" cy="348" r="6.5" fill="#c7a96b" />
        <circle cx="134" cy="346" r="1.8" fill="#faf5e8" opacity="0.8" />
        <circle cx="64" cy="356" r="5.5" fill="#a44245" />
        <circle cx="182" cy="422" r="6" fill="#a44245" />
        <circle cx="102" cy="434" r="5.5" fill="#e9e1cf" />
        <circle cx="34" cy="414" r="6" fill="#c7a96b" />
        {/* Delicate garland thread hint */}
        <path
          d="M-12 222 C 30 236, 78 232, 122 214"
          stroke="#d6be8a"
          strokeWidth="1.4"
          strokeDasharray="3 5"
          opacity="0.75"
        />
        <path
          d="M-12 316 C 48 334, 114 328, 174 302"
          stroke="#d6be8a"
          strokeWidth="1.4"
          strokeDasharray="3 5"
          opacity="0.7"
        />

        {/* GIFTS LYING ON THE SNOW UNDER THE LEFT TREE */}
        {/* Gift 1 (Back tall pine box) */}
        <g>
          <rect x="122" y="428" width="54" height="78" rx="5" fill="#3a644f" />
          <rect x="122" y="428" width="54" height="14" rx="4" fill="#46755d" />
          {/* Champagne ribbon */}
          <rect x="145" y="428" width="9" height="78" fill="#e3d5b8" />
          <rect x="122" y="460" width="54" height="8" fill="#e3d5b8" />
          {/* Classic bow */}
          <path
            d="M149 428 C 141 416, 129 419, 134 427 C 138 430, 146 429, 149 428 Z"
            fill="#d4c19b"
          />
          <path
            d="M150 428 C 158 416, 170 419, 165 427 C 161 430, 153 429, 150 428 Z"
            fill="#e3d5b8"
          />
        </g>

        {/* Gift 2 (Front-left classic muted cranberry parcel) */}
        <g>
          <ellipse cx="94" cy="512" rx="44" ry="8" fill="#b8ccd9" opacity="0.45" />
          <rect x="52" y="454" width="76" height="58" rx="6" fill="#a24144" />
          <rect x="49" y="448" width="82" height="15" rx="4" fill="#b24e51" />
          {/* Subtle shading */}
          <rect x="52" y="463" width="76" height="3.5" fill="#7c2b2e" opacity="0.28" />
          {/* Ivory satin ribbon */}
          <rect x="85" y="448" width="10" height="64" fill="#f3ece0" />
          <rect x="52" y="481" width="76" height="8" fill="#f3ece0" />
          {/* Double-loop bow */}
          <path
            d="M90 448 C 78 433, 64 438, 70 447 C 75 450, 84 449, 90 448 Z"
            fill="#ebe1cf"
          />
          <path
            d="M90 448 C 102 433, 116 438, 110 447 C 105 450, 96 449, 90 448 Z"
            fill="#f7f2e8"
          />
          <circle cx="90" cy="448" r="3.8" fill="#ded1bc" />
        </g>

        {/* Gift 3 (Wide linen/parchment gift resting out on the snow) */}
        <g>
          <ellipse cx="212" cy="516" rx="50" ry="8.5" fill="#b8ccd9" opacity="0.48" />
          <rect x="166" y="472" width="88" height="44" rx="6" fill="#ebe4d7" stroke="#d9cfc0" strokeWidth="1" />
          <rect x="163" y="467" width="94" height="13" rx="4" fill="#f5f0e6" stroke="#ded5c7" strokeWidth="1" />
          {/* Muted burgundy ribbon */}
          <rect x="205" y="467" width="9" height="49" fill="#8d4951" />
          <rect x="166" y="492" width="88" height="7" fill="#8d4951" />
          {/* Neat bow */}
          <path
            d="M209 467 C 199 455, 188 459, 193 466 C 197 469, 205 468, 209 467 Z"
            fill="#7b3c44"
          />
          <path
            d="M210 467 C 220 455, 231 459, 226 466 C 222 469, 214 468, 210 467 Z"
            fill="#9b545c"
          />
          <circle cx="209.5" cy="467" r="3.4" fill="#7b3c44" />
        </g>

        {/* Foreground accumulated snow mound gently cushioning the base of the gifts */}
        <path
          d="M0 506 C 54 498, 108 512, 168 507 C 228 502, 294 516, 365 524 C 402 528, 424 534, 440 538 L 440 580 L 0 580 Z"
          fill="#ffffff"
        />
        <path
          d="M0 506 C 54 498, 108 512, 168 507 C 228 502, 294 516, 365 524"
          stroke="#e2ecf3"
          strokeWidth="2"
          fill="none"
        />
      </svg>

      {/* RIGHT SIDE: Half-visible snow-dusted Christmas tree + gifts lying in the snow */}
      <svg
        className="absolute bottom-0 right-0 w-[230px] sm:w-[320px] md:w-[390px] lg:w-[460px] h-auto max-h-[82vh] opacity-90 sm:opacity-100"
        viewBox="0 0 440 580"
        preserveAspectRatio="xMaxYMax meet"
        fill="none"
      >
        <defs>
          <linearGradient id="rightPineDark" x1="1" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#274c39" />
            <stop offset="100%" stopColor="#37654d" />
          </linearGradient>
          <linearGradient id="rightPineMid" x1="1" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#335e48" />
            <stop offset="100%" stopColor="#48775f" />
          </linearGradient>
          <linearGradient id="rightSnowCap" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#ffffff" />
            <stop offset="100%" stopColor="#e8f0f6" />
          </linearGradient>
        </defs>

        {/* Soft snow shadow under right tree & presents */}
        <ellipse cx="316" cy="516" rx="188" ry="26" fill="#cddce7" opacity="0.52" />

        {/* Trunk near right edge */}
        <rect x="406" y="424" width="44" height="94" rx="6" fill="#5e493d" />
        <rect x="406" y="424" width="14" height="94" rx="4" fill="#4b3a30" opacity="0.55" />

        {/* Tier 1 (Bottom bough peeking in from right) */}
        <path
          d="M470 302 C 380 338, 274 388, 184 446 C 224 460, 266 452, 300 465 C 336 476, 376 465, 412 475 C 438 482, 456 476, 470 472 Z"
          fill="url(#rightPineDark)"
        />
        <path
          d="M392 342 C 322 374, 246 414, 184 446 C 210 450, 238 438, 266 426 C 298 412, 326 390, 358 370 Z"
          fill="url(#rightSnowCap)"
          opacity="0.92"
        />

        {/* Tier 2 */}
        <path
          d="M470 218 C 388 258, 294 312, 222 374 C 264 386, 302 376, 336 390 C 370 400, 404 388, 438 398 C 454 402, 464 398, 470 394 Z"
          fill="url(#rightPineMid)"
        />
        <path
          d="M406 256 C 340 292, 274 334, 222 374 C 248 377, 274 364, 300 350 C 330 334, 358 304, 386 282 Z"
          fill="url(#rightSnowCap)"
          opacity="0.94"
        />

        {/* Tier 3 */}
        <path
          d="M470 142 C 396 182, 320 236, 262 296 C 298 306, 330 298, 360 310 C 390 320, 422 310, 450 316 L 470 312 Z"
          fill="url(#rightPineDark)"
        />
        <path
          d="M416 178 C 362 212, 308 256, 262 296 C 286 298, 308 286, 332 272 C 356 256, 382 226, 402 204 Z"
          fill="url(#rightSnowCap)"
          opacity="0.94"
        />

        {/* Tier 4 */}
        <path
          d="M470 72 C 410 112, 350 162, 304 218 C 336 226, 366 218, 392 230 C 418 240, 444 230, 470 234 Z"
          fill="url(#rightPineMid)"
        />
        <path
          d="M428 106 C 384 138, 338 180, 304 218 C 324 220, 344 208, 364 194 C 384 178, 402 152, 418 128 Z"
          fill="url(#rightSnowCap)"
          opacity="0.95"
        />

        {/* Top peak */}
        <path
          d="M464 18 C 424 54, 382 96, 350 142 C 374 150, 398 144, 422 154 C 442 160, 456 156, 464 152 Z"
          fill="url(#rightPineDark)"
        />
        <path
          d="M446 38 C 414 70, 378 108, 350 142 C 366 144, 382 134, 398 120 C 414 104, 428 78, 440 58 Z"
          fill="url(#rightSnowCap)"
          opacity="0.96"
        />

        {/* Subtle holiday ornaments */}
        <circle cx="388" cy="196" r="5.5" fill="#a44245" />
        <circle cx="386.5" cy="194.5" r="1.5" fill="#f4d7d8" opacity="0.78" />
        <circle cx="352" cy="276" r="6" fill="#c7a96b" />
        <circle cx="350" cy="274" r="1.6" fill="#faf5e8" opacity="0.82" />
        <circle cx="404" cy="296" r="5" fill="#e9e1cf" />
        <circle cx="304" cy="356" r="6.5" fill="#a44245" />
        <circle cx="376" cy="368" r="5.5" fill="#c7a96b" />
        <circle cx="262" cy="426" r="6" fill="#c7a96b" />
        <circle cx="344" cy="436" r="5.5" fill="#e9e1cf" />
        <circle cx="408" cy="422" r="6" fill="#a44245" />
        <path
          d="M452 238 C 408 252, 360 248, 316 230"
          stroke="#d6be8a"
          strokeWidth="1.4"
          strokeDasharray="3 5"
          opacity="0.75"
        />
        <path
          d="M452 332 C 392 348, 326 342, 266 316"
          stroke="#d6be8a"
          strokeWidth="1.4"
          strokeDasharray="3 5"
          opacity="0.7"
        />

        {/* GIFTS LYING ON THE SNOW UNDER THE RIGHT TREE */}
        {/* Gift 1 (Handsome slate-pine parcel on right) */}
        <g>
          <ellipse cx="338" cy="512" rx="48" ry="8.5" fill="#b8ccd9" opacity="0.46" />
          <rect x="292" y="446" width="84" height="66" rx="6" fill="#46695d" />
          <rect x="288" y="440" width="92" height="15" rx="4" fill="#537a6d" />
          <rect x="292" y="455" width="84" height="3.5" fill="#2c463d" opacity="0.28" />
          {/* Soft ivory ribbon */}
          <rect x="329" y="440" width="10" height="72" fill="#f4efe6" />
          <rect x="292" y="476" width="84" height="8" fill="#f4efe6" />
          {/* Classic bow */}
          <path
            d="M334 440 C 322 425, 308 430, 314 439 C 319 442, 328 441, 334 440 Z"
            fill="#e9e0d0"
          />
          <path
            d="M334 440 C 346 425, 360 430, 354 439 C 349 442, 340 441, 334 440 Z"
            fill="#f7f3ec"
          />
          <circle cx="334" cy="440" r="3.8" fill="#dcd1be" />
        </g>

        {/* Gift 2 (Cozy cream-linen square parcel) */}
        <g>
          <ellipse cx="256" cy="515" rx="38" ry="7.5" fill="#b8ccd9" opacity="0.48" />
          <rect x="220" y="464" width="68" height="52" rx="6" fill="#eee7da" stroke="#dad0c1" strokeWidth="1" />
          <rect x="217" y="458" width="74" height="14" rx="4" fill="#f6f1e8" stroke="#dfd6c8" strokeWidth="1" />
          {/* Cranberry satin ribbon */}
          <rect x="250" y="458" width="9" height="58" fill="#a24144" />
          <rect x="220" y="488" width="68" height="7.5" fill="#a24144" />
          <path
            d="M254 458 C 244 445, 232 449, 237 457 C 241 460, 249 459, 254 458 Z"
            fill="#8d3538"
          />
          <path
            d="M255 458 C 265 445, 277 449, 272 457 C 268 460, 260 459, 255 458 Z"
            fill="#b04d50"
          />
          <circle cx="254.5" cy="458" r="3.5" fill="#8d3538" />
        </g>

        {/* Gift 3 (Small winter-rose parcel tucked forward) */}
        <g>
          <ellipse cx="192" cy="518" rx="28" ry="6.5" fill="#b8ccd9" opacity="0.46" />
          <rect x="166" y="482" width="50" height="36" rx="5" fill="#9c4a52" />
          <rect x="163" y="477" width="56" height="11" rx="3.5" fill="#ac5860" />
          {/* Warm gold ribbon */}
          <rect x="187.5" y="477" width="7" height="41" fill="#e6d6b5" />
          <rect x="166" y="499" width="50" height="6" fill="#e6d6b5" />
          <path
            d="M191 477 C 183 467, 174 470, 178 476 C 181 478, 187 478, 191 477 Z"
            fill="#d7c49e"
          />
          <path
            d="M191 477 C 199 467, 208 470, 204 476 C 201 478, 195 478, 191 477 Z"
            fill="#efe3c8"
          />
        </g>

        {/* Foreground accumulated snow cushion overlapping bottom of right gifts */}
        <path
          d="M440 506 C 386 498, 330 512, 270 507 C 210 502, 146 516, 75 524 C 38 528, 16 534, 0 538 L 0 580 L 440 580 Z"
          fill="#ffffff"
        />
        <path
          d="M440 506 C 386 498, 330 512, 270 507 C 210 502, 146 516, 75 524"
          stroke="#e2ecf3"
          strokeWidth="2"
          fill="none"
        />
      </svg>

      {/* Continuous soft foreground accumulated snowdrift bridging the entire bottom edge */}
      <svg
        className="absolute bottom-0 inset-x-0 w-full h-20 sm:h-24 md:h-28"
        viewBox="0 0 1440 120"
        preserveAspectRatio="none"
        fill="none"
      >
        <path
          d="M0 44 C 240 22, 470 76, 720 72 C 970 68, 1200 24, 1440 46 L 1440 120 L 0 120 Z"
          fill="#ffffff"
        />
        <path
          d="M0 44 C 240 22, 470 76, 720 72 C 970 68, 1200 24, 1440 46"
          stroke="#e1ebf2"
          strokeWidth="2"
          fill="none"
        />
      </svg>
    </div>
  );
}
