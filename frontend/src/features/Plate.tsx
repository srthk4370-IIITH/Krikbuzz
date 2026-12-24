import { useState } from 'react'

/** One number plate of the tin scoreboard. A new digit flips over, top half first. */
function Plate({ digit }: { digit: string }) {
  const [shown, setShown] = useState({ now: digit, before: digit })
  if (shown.now !== digit) setShown({ now: digit, before: shown.now })
  const { now, before } = shown

  return (
    <span className="plate" aria-hidden>
      {/* Behind: the top of the new digit, and the bottom of the old one. In front, the two halves
          that move: the old top falls, then the new bottom lands. key starts them again */}
      <span className="top">{now}</span>
      <span className="bottom">{before}</span>
      {now !== before ? (
        <>
          <span key={`${before}${now}a`} className="top falling">
            {before}
          </span>
          <span key={`${before}${now}b`} className="bottom landing">
            {now}
          </span>
        </>
      ) : null}
    </span>
  )
}

export default function Plates({ value }: { value: number }) {
  const digits = [...String(value)]
  return (
    <span className="inline-flex gap-[0.05em]">
      <span className="sr-only">{value}</span>
      {digits.map((digit, place) => (
        // Counted from the right: when 99 becomes 100, the ones stay the ones
        <Plate key={digits.length - place} digit={digit} />
      ))}
    </span>
  )
}
