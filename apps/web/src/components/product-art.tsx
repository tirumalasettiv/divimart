import type { ReactNode } from "react";

// Drawn in the design file (docs/design/D-Mix.dc.html). Product photos replace them with P1-CAT-03.
const DRAWINGS = {
  rice: (
    <>
      <ellipse cx="48" cy="86" rx="30" ry="5" fill="#000" opacity="0.08" />
      <path d="M26 34 C22 52 20 70 24 82 C34 88 62 88 72 82 C76 70 74 52 70 34 Z" fill="#E8CF9C" />
      <path d="M26 34 C22 52 20 70 24 82 C30 85 36 86 42 86 C34 70 33 50 36 34 Z" fill="#D9BB80" />
      <path d="M30 34 L36 18 L60 18 L66 34 Z" fill="#F1DDB3" />
      <path d="M36 18 C42 14 54 14 60 18 L58 22 C52 19 44 19 38 22 Z" fill="#C9A86A" />
      <rect x="33" y="27" width="30" height="6" rx="3" fill="#B98F4A" />
      <rect x="30" y="50" width="36" height="18" rx="3" fill="#FFF8E8" />
      <path d="M36 59 h24" stroke="#C9A86A" strokeWidth="3" strokeLinecap="round" />
      <ellipse cx="18" cy="84" rx="2.4" ry="1.2" fill="#FFF6DF" />
      <ellipse cx="80" cy="85" rx="2.4" ry="1.2" fill="#FFF6DF" transform="rotate(25 80 85)" />
      <ellipse cx="74" cy="88" rx="2.4" ry="1.2" fill="#FFF6DF" />
    </>
  ),
  pulses: (
    <>
      <ellipse cx="48" cy="84" rx="32" ry="5" fill="#000" opacity="0.08" />
      <ellipse cx="48" cy="46" rx="34" ry="10" fill="#F2B632" />
      <circle cx="34" cy="42" r="3" fill="#E39E12" />
      <circle cx="44" cy="39" r="3" fill="#FFD25E" />
      <circle cx="54" cy="42" r="3" fill="#E39E12" />
      <circle cx="62" cy="39" r="3" fill="#FFD25E" />
      <circle cx="40" cy="47" r="3" fill="#FFD25E" />
      <circle cx="50" cy="48" r="3" fill="#E8A41C" />
      <circle cx="60" cy="47" r="3" fill="#FFD25E" />
      <circle cx="70" cy="44" r="3" fill="#E39E12" />
      <circle cx="27" cy="45" r="3" fill="#FFD25E" />
      <path
        d="M14 46 C16 68 30 80 48 80 C66 80 80 68 82 46 C78 54 64 58 48 58 C32 58 18 54 14 46 Z"
        fill="#9C5B2E"
      />
      <path d="M14 46 C16 68 30 80 48 80 C40 76 30 66 28 55 C20 53 16 50 14 46 Z" fill="#83491F" />
      <path
        d="M30 66 C38 70 58 70 66 66"
        stroke="#B9763F"
        strokeWidth="2.5"
        fill="none"
        strokeLinecap="round"
      />
    </>
  ),
  tomato: (
    <>
      <ellipse cx="48" cy="86" rx="28" ry="5" fill="#000" opacity="0.08" />
      <circle cx="62" cy="58" r="20" fill="#D93A26" />
      <path d="M62 40 l4 6 7-1 -5 5 3 6 -6-3 -5 4 1-7 -6-3 7-1z" fill="#3E8E2F" />
      <circle cx="40" cy="54" r="27" fill="#E8432C" />
      <path
        d="M22 46 C26 36 34 32 42 32"
        stroke="#FF8A72"
        strokeWidth="5"
        fill="none"
        strokeLinecap="round"
      />
      <path d="M40 27 l5 8 9-2 -6 7 4 8 -8-4 -6 6 1-9 -8-4 9-2z" fill="#4C9E35" />
      <path d="M40 28 v-7" stroke="#3E8E2F" strokeWidth="3.5" strokeLinecap="round" />
    </>
  ),
  onion: (
    <>
      <ellipse cx="48" cy="86" rx="28" ry="5" fill="#000" opacity="0.08" />
      <path
        d="M48 14 C46 24 42 28 34 34 C20 44 20 70 34 78 C42 83 54 83 62 78 C76 70 76 44 62 34 C54 28 50 24 48 14 Z"
        fill="#A8456B"
      />
      <path
        d="M48 18 C47 28 44 32 38 38 C30 48 31 68 40 76 C34 66 34 48 44 38 C47 34 48 28 48 18 Z"
        fill="#C9678C"
      />
      <path d="M48 30 C56 40 58 62 52 78" stroke="#8A3355" strokeWidth="2" fill="none" />
      <path d="M48 30 C40 40 38 62 44 78" stroke="#8A3355" strokeWidth="2" fill="none" />
      <path
        d="M40 82 l-4 6 M48 83 v6 M56 82 l4 6"
        stroke="#C8B08A"
        strokeWidth="2"
        strokeLinecap="round"
      />
      <path
        d="M48 16 C47 10 50 6 54 4"
        stroke="#7C9B3A"
        strokeWidth="3"
        fill="none"
        strokeLinecap="round"
      />
    </>
  ),
  brinjal: (
    <>
      <ellipse cx="48" cy="86" rx="28" ry="5" fill="#000" opacity="0.08" />
      <path
        d="M58 30 C76 38 80 62 66 76 C54 88 30 84 24 70 C20 60 30 54 38 48 C46 42 46 32 58 30 Z"
        fill="#5B2A6E"
      />
      <path
        d="M28 70 C30 62 38 58 44 54"
        stroke="#8C5AA0"
        strokeWidth="5"
        fill="none"
        strokeLinecap="round"
      />
      <path d="M50 32 C56 22 66 20 74 26 C70 30 70 36 64 38 C60 34 54 34 50 32 Z" fill="#4C9E35" />
      <path
        d="M68 24 C70 16 74 12 80 10"
        stroke="#3E8E2F"
        strokeWidth="4"
        fill="none"
        strokeLinecap="round"
      />
    </>
  ),
  chilli: (
    <>
      <ellipse cx="48" cy="86" rx="30" ry="5" fill="#000" opacity="0.08" />
      <path
        d="M24 28 C30 30 32 36 34 46 C38 64 52 76 74 80 C58 84 36 78 28 60 C24 50 22 40 24 28 Z"
        fill="#2F8F3A"
      />
      <path
        d="M44 22 C50 24 52 30 54 40 C58 58 70 68 84 72 C70 78 54 70 48 54 C44 44 42 34 44 22 Z"
        fill="#3FA548"
      />
      <path
        d="M50 30 C52 42 56 54 64 62"
        stroke="#7DD07F"
        strokeWidth="2.5"
        fill="none"
        strokeLinecap="round"
      />
      <path
        d="M24 28 C22 22 22 18 26 14 M44 22 C42 16 44 12 48 10"
        stroke="#5C7A2A"
        strokeWidth="3.5"
        fill="none"
        strokeLinecap="round"
      />
    </>
  ),
  okra: (
    <>
      <ellipse cx="48" cy="86" rx="30" ry="5" fill="#000" opacity="0.08" />
      <path
        d="M20 30 C26 26 32 28 36 34 C48 52 62 66 80 78 C62 78 44 68 32 54 C24 46 18 38 20 30 Z"
        fill="#5FA83A"
      />
      <path d="M24 34 C34 48 50 64 74 76" stroke="#3F7F22" strokeWidth="2" fill="none" />
      <path
        d="M38 22 C44 20 50 24 52 30 C58 50 66 62 78 70 C64 70 52 60 46 46 C42 38 36 30 38 22 Z"
        fill="#79BE4C"
      />
      <path d="M42 26 C48 42 58 58 72 68" stroke="#4C8E2C" strokeWidth="2" fill="none" />
      <path
        d="M20 30 C16 26 16 20 20 18 M38 22 C36 18 38 14 42 12"
        stroke="#4E6A22"
        strokeWidth="3.5"
        fill="none"
        strokeLinecap="round"
      />
    </>
  ),
} satisfies Record<string, ReactNode>;

type Drawing = keyof typeof DRAWINGS;

const BY_PRODUCT: Record<string, Drawing> = {
  tomato: "tomato",
  onion: "onion",
  brinjal: "brinjal",
  "green-chilli": "chilli",
  "ladies-finger": "okra",
};
const BY_CATEGORY: Record<string, Drawing> = { rice: "rice", pulses: "pulses" };

/** Decorative: the product's name is always beside it. Draws nothing for a product it does not know. */
export function ProductArt({ product, category }: { product: string; category: string }) {
  const drawing = BY_PRODUCT[product] ?? BY_CATEGORY[category];
  if (!drawing) return null;
  return (
    <svg viewBox="0 0 96 96" width="100%" height="100%" aria-hidden="true">
      {DRAWINGS[drawing]}
    </svg>
  );
}
