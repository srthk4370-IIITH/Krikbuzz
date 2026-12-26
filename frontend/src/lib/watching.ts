// Is somebody really looking at this page? The AI costs money, so the server only asks it while
// at least one fan is. A hidden tab doesn't count, and neither does a page that nobody has touched
// for 10 minutes. One touch, key or mouse move, and the fan counts again.

const IDLE = 10 * 60_000
const SIGNS = ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchstart']

// The floating score shows the commentary as well, so whoever has it open sees it, whatever tab is
// in front: features/Floating.tsx
let floating = false
export function setFloating(open: boolean) {
  floating = open
  document.dispatchEvent(new Event('visibilitychange')) // everybody who asked has to look again
}

export const isVisible = () => floating || document.visibilityState === 'visible'

/** Calls onChange each time the answer changes, until you call the function it returns. */
export function watchFan(onChange: (watching: boolean) => void): () => void {
  let watching = isVisible()
  let lastSign = Date.now()
  let timer = setTimeout(check, IDLE)

  function set(now: boolean) {
    if (now === watching) return
    watching = now
    onChange(now)
  }

  // A mouse move comes 60 times a second. So we only note the time, and the one timer looks at it
  function check() {
    const left = lastSign + IDLE - Date.now()
    if (left <= 0) return set(false)
    timer = setTimeout(check, left)
  }

  function sign() {
    lastSign = Date.now()
    if (watching || !isVisible()) return
    clearTimeout(timer)
    timer = setTimeout(check, IDLE)
    set(true)
  }

  function visibility() {
    if (isVisible()) sign()
    else set(false)
  }

  for (const name of SIGNS) window.addEventListener(name, sign, { passive: true })
  document.addEventListener('visibilitychange', visibility)
  return () => {
    clearTimeout(timer)
    for (const name of SIGNS) window.removeEventListener(name, sign)
    document.removeEventListener('visibilitychange', visibility)
  }
}
