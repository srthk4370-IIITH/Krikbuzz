import { api, ApiError } from './api'
import { useSession } from './session'
import { sendToServer } from './socket'
import type { ChatMessage, ChatReply } from './types'

// Sending a chat message. It goes through the WebSocket, or with a POST when that is closed.
//
// A POST has an answer by itself. A socket doesn't, so every message gets a number (ref), and the
// server sends it back with the answer. Until then the message waits in this list.

type Waiting = { resolve: (message: ChatMessage) => void; reject: (error: ApiError) => void }

const waiting = new Map<number, Waiting>()
const PATIENCE = 8_000
let lastRef = 0

export async function sendChat(text: string): Promise<ChatMessage> {
  const { token } = useSession.getState()
  const ref = ++lastRef
  if (!sendToServer({ type: 'chat', ref, token, text })) {
    const answer = await api<{ message: ChatMessage }>('/api/matches/demo/chat', { text })
    return answer.message
  }
  return new Promise((resolve, reject) => {
    waiting.set(ref, { resolve, reject })
    setTimeout(() => giveUp(ref), PATIENCE)
  })
}

/** The server answered. MatchPage calls this. */
export function chatReply(reply: ChatReply) {
  if (reply.ref === null) return
  const sender = waiting.get(reply.ref)
  waiting.delete(reply.ref)
  if (reply.type === 'chat_sent') return sender?.resolve(reply.message)
  if (reply.code === 'NOT_LOGGED_IN') useSession.getState().logOut() // the token is too old
  sender?.reject(new ApiError(reply.status, reply.code, reply.message))
}

/** The connection is gone, so no answer will come any more. */
export function connectionLost() {
  for (const ref of [...waiting.keys()]) giveUp(ref)
}

// We don't send it again with a POST here: maybe the server got it, and only the answer was lost.
// Then everybody would see the message twice. So the fan looks, and decides
function giveUp(ref: number) {
  waiting
    .get(ref)
    ?.reject(
      new ApiError(0, 'NO_ANSWER', 'The connection was lost. Check if your message is there.'),
    )
  waiting.delete(ref)
}
