import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import type { Preview } from '../lib/types'
import { useMatch } from '../store/match'
import PlayerName from './PlayerName'
import { toldAbout } from './SummaryCard'

/** What the AI wrote before this match. Null if nobody was watching when it began. */
export function usePreview(): Preview | null {
  const loopNo = useMatch((match) => match.loopNo)
  const { data } = useQuery({ ...toldAbout(loopNo ?? 0), enabled: loopNo !== null })
  return data?.preview ?? null
}

/** One line at the top of the list, for a fan who came after the start. A tap opens it. */
export default function PreviewLine() {
  const preview = usePreview()
  const [open, setOpen] = useState(false)
  if (!preview) return null
  return (
    <div className="ai-line mb-1 rounded-xl bg-fill">
      <button
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        className="press flex min-h-11 w-full items-center gap-3 rounded-xl px-3.5 text-left text-sm font-medium hover:bg-fill-strong"
      >
        <svg viewBox="0 0 10 12" className={`size-2.5 fill-current transition-transform ${open ? 'rotate-90' : ''}`} aria-hidden>
          <path d="M0 0l10 6-10 6z" />
        </svg>
        Before this match
      </button>
      {open && (
        <div className="grid animate-arrive gap-3 px-3.5 pt-1 pb-3.5 text-sm text-soft">
          <p className="text-pretty">{preview.text}</p>
          {preview.players.map((player) => (
            <p key={player.id} className="text-pretty">
              <b className="font-semibold text-ink"><PlayerName {...player} /></b>
              <span className="text-xs text-faint"> {player.team}</span>
              <br />
              {player.why}
            </p>
          ))}
          <p className="text-xs text-faint">Professor Googly, AI commentator</p>
        </div>
      )}
    </div>
  )
}
