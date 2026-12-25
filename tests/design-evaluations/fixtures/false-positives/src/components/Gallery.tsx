import { useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import { X, ChevronLeft } from "lucide-react";

// Prose in comments is not evidence: a fancy little hover effect, handled by lenis,
// a gsap free approach. See https://example.com/docs#astryx for background.
/* <img src="commented.png"> and transition: all; outline: none; */

type Item<T extends string = string> = { id: T; src: string; label: string };

const pick = <T,>(list: T[], n: number): T | undefined => (n < list.length && n > -1 ? list[n] : undefined);

export function Gallery({ items }: { items: Array<Item> }) {
  const [open, setOpen] = useState<number | null>(null);
  const reduce = useReducedMotion();
  const pattern = /<img[^>]*>/g;
  const note = "Use <div onClick={x}> sparingly; we do not ship lorem-free three.js scenes";
  return (
    <section aria-labelledby="gallery-title">
      <h2 id="gallery-title">Selected work</h2>
      <p>Built without gsap or three: {pattern.source.length > 3 ? "plain CSS" : note}</p>
      {/* <button onClick={() => setOpen(1)}></button> */}
      <ul>
        {items.map((item, i) => (
          <li key={item.id}>
            <button type="button" onClick={() => setOpen(i)} aria-label={`Open ${item.label}`}>
              <img onLoad={() => i > 0 && setOpen(null)} alt={item.label} src={item.src} width={320} height={200} />
            </button>
          </li>
        ))}
      </ul>
      <svg viewBox="0 0 10 10" role="img" aria-label="Mark"><image href="mark.png" width="10" height="10" /></svg>
      {open !== null && pick(items, open) && (
        <motion.div initial={{ opacity: 0, y: reduce ? 0 : 12 }} animate={{ opacity: 1, y: 0 }} role="dialog" aria-label="Preview">
          <button type="button" onClick={() => setOpen(open - 1)}><ChevronLeft aria-hidden="true" /> Previous</button>
          <button type="button" aria-label="Close preview" onClick={() => setOpen(null)}><X aria-hidden="true" /></button>
        </motion.div>
      )}
      <div onClick={(event) => event.stopPropagation()}>Caption</div>
    </section>
  );
}
