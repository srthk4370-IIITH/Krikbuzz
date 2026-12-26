import { create } from 'zustand'
import type { Commentary } from './types'

// English or Hinglish commentary. Every ball comes with both, so a switch works at once, also for
// the balls from before. The server hears about it (socket.ts): the AI writes Hinglish only while
// somebody reads it, and until then those lines are ready-made. The choice stays in this browser.

export type Language = 'english' | 'hinglish'
const KEY = 'krikbuzz-language'

function saved(): Language {
  try {
    return localStorage.getItem(KEY) === 'hinglish' ? 'hinglish' : 'english'
  } catch {
    return 'english'
  }
}

export const useLanguage = create<{ language: Language; switchLanguage: () => void }>((set, get) => ({
  language: saved(),
  switchLanguage: () => {
    const language = get().language === 'english' ? 'hinglish' : 'english'
    set({ language })
    try {
      localStorage.setItem(KEY, language)
    } catch {
      // No storage: then it is English again after a reload
    }
  },
}))

export function wordsOf(line: Commentary, language: Language): string {
  return (language === 'hinglish' && line.hinglish) || line.text
}

/** Did the AI write the line this fan reads? */
export function sourceOf(line: Commentary, language: Language): Commentary['source'] {
  return language === 'hinglish' ? (line.hinglishSource ?? 'template') : line.source
}

/** For screen readers: Hindi in Latin letters. */
export const LANG = { english: 'en', hinglish: 'hi-Latn' } as const
