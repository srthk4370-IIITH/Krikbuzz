import { useLanguage } from './language'
import { listens, useSound } from './sound'
import type { Message } from './types'
import { isVisible, watchFan } from './watching'

// The live connection, with the rules of PRD 11.6:
//
//   - it reconnects by itself: after 1, 2, 4, 8, then every 15 seconds. Each time is multiplied
//     by a random 0.5 to 1.5, or thousands of phones would come back in the same second
//   - it tells the server the last ball we have (since=812), and the server sends the ones after it
//   - 10 seconds of silence means the connection is dead, even if the browser says it is open.
//     A paused match still sends a heartbeat every 4 seconds
//   - it tells the server when nobody looks at the page (watching.ts), so the AI can rest, and
//     whether this fan reads Hinglish or has the sound on, because both cost money

let current: WebSocket | null = null // the socket that is in use

/** Send something to the server. False if there is no open connection: then nothing was sent. */
export function sendToServer(message: object): boolean {
  if (current?.readyState !== WebSocket.OPEN) return false
  current.send(JSON.stringify(message))
  return true
}

const readsHinglish = () => useLanguage.getState().language === 'hinglish'

const SILENCE = 10_000
const LONGEST_WAIT = 15_000

type Options = {
  lastSeq: () => number | null // the newest ball we have, or null on the first visit
  onMessage: (message: Message) => void
  onConnection: (connected: boolean) => void
}

/** Connects, and stays connected until you call the function it returns. */
export function connect({ lastSeq, onMessage, onConnection }: Options): () => void {
  let socket: WebSocket | null = null
  let failures = 0
  let retryTimer: ReturnType<typeof setTimeout> | undefined
  let silenceTimer: ReturnType<typeof setTimeout> | undefined
  let watching = isVisible()

  function open() {
    clearTimeout(retryTimer)
    const since = lastSeq()
    const protocol = location.protocol === 'https:' ? 'wss' : 'ws'
    const query = since === null ? '' : `&since=${since}`
    socket = new WebSocket(`${protocol}://${location.host}/ws?matchId=demo${query}`)
    current = socket
    // For the server, a new connection is a fan who watches, reads English and has
    // the sound off. Tell it if that's wrong
    socket.onopen = () => {
      if (!watching || readsHinglish() || listens()) reportWatching()
    }
    socket.onmessage = receive
    socket.onclose = lost
    listenForSilence()
  }

  function receive(event: MessageEvent<string>) {
    listenForSilence()
    failures = 0
    onConnection(true)
    try {
      const message: Message = JSON.parse(event.data)
      onMessage(message)
      // The server is further than we are, although it has nothing left to send: we missed a ball
      if (message.type === 'heartbeat' && message.latestSeq > (lastSeq() ?? 0)) reconnectNow()
    } catch (error) {
      console.error('A message failed', error) // one bad message must not end the connection
    }
  }

  function reportWatching() {
    sendToServer({
      type: 'watching',
      on: watching,
      hinglish: readsHinglish() || undefined, // undefined isn't sent
      sound: listens() || undefined,
    })
  }

  function listenForSilence() {
    clearTimeout(silenceTimer)
    silenceTimer = setTimeout(lost, SILENCE)
  }

  function lost() {
    drop()
    onConnection(false)
    const wait = Math.min(1000 * 2 ** failures, LONGEST_WAIT) * (0.5 + Math.random())
    failures += 1
    retryTimer = setTimeout(open, wait)
  }

  /** Forget the socket. Without its handlers, a late event of the old one can't confuse us. */
  function drop() {
    clearTimeout(retryTimer)
    clearTimeout(silenceTimer)
    if (!socket) return
    socket.onopen = null
    socket.onmessage = null
    socket.onclose = null
    socket.close()
    if (current === socket) current = null
    socket = null
  }

  function reconnectNow() {
    drop()
    open()
  }

  // The phone is back online, or the fan looks at the tab again: don't wait for the timer
  function wakeUp() {
    if (document.visibilityState === 'visible' && !socket) reconnectNow()
  }

  window.addEventListener('online', wakeUp)
  document.addEventListener('visibilitychange', wakeUp)
  const stopWatching = watchFan((now) => {
    watching = now
    reportWatching()
  })
  const stopLanguage = useLanguage.subscribe(reportWatching)
  const stopSound = useSound.subscribe(reportWatching)
  open()

  return () => {
    stopWatching()
    stopLanguage()
    stopSound()
    window.removeEventListener('online', wakeUp)
    document.removeEventListener('visibilitychange', wakeUp)
    drop()
  }
}
