import { useMutation, useQuery } from '@tanstack/react-query'
import { type FormEvent, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { api } from '../lib/api'
import { sendChat } from '../lib/chat'
import { useSession } from '../lib/session'
import type { ChatMessage } from '../lib/types'
import { useMatch } from '../store/match'

export default function ChatPanel() {
  const user = useSession((session) => session.user)
  return (
    <section className="rounded bg-white p-4">
      <h2 className="mb-2 font-bold">Fan chat</h2>
      <Messages />
      {user ? (
        <SendForm />
      ) : (
        <p className="mt-3">
          <Link to="/login" className="underline">
            Log in
          </Link>{' '}
          to write something.
        </p>
      )}
    </section>
  )
}

function Messages() {
  const chat = useMatch((match) => match.chat) // oldest first
  const list = useRef<HTMLUListElement>(null)
  const atBottom = useRef(true)

  // The last 50. Asked again after every reconnect (MatchPage), because the socket only sends
  // the balls we missed, not the chat
  const { error, isPending } = useQuery({
    queryKey: ['chat'],
    queryFn: async () => {
      const { messages } = await api<{ messages: ChatMessage[] }>('/api/matches/demo/chat')
      useMatch.getState().addChat(messages)
      return messages.length
    },
  })

  // Follow new messages, but leave a fan alone who has scrolled up to read
  useEffect(() => {
    if (atBottom.current) list.current?.scrollTo({ top: list.current.scrollHeight })
  }, [chat])

  if (chat.length === 0) {
    if (isPending) return <p>Loading…</p>
    if (error) return <p className="text-red-700">{error.message}</p>
    return <p>No messages yet. Write the first one.</p>
  }
  return (
    <ul
      ref={list}
      tabIndex={0}
      aria-label="Messages"
      onScroll={({ currentTarget: { scrollHeight, scrollTop, clientHeight } }) => {
        atBottom.current = scrollHeight - scrollTop - clientHeight < 40
      }}
      className="max-h-72 overflow-y-auto"
    >
      {chat.map((message) => (
        <li key={message.id} className="py-1 wrap-anywhere">
          <strong>{message.user}</strong> {message.text}
        </li>
      ))}
    </ul>
  )
}

function SendForm() {
  const [text, setText] = useState('')
  const send = useMutation({
    mutationFn: () => sendChat(text),
    onSuccess: (message) => {
      // It also comes like everyone's messages, but not if Redis is down. The store keeps it once
      useMatch.getState().addChat([message])
      setText('')
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    if (text.trim() && !send.isPending) send.mutate()
  }

  return (
    <form onSubmit={submit} className="mt-3">
      <div className="flex gap-2">
        <input
          aria-label="Your message"
          value={text}
          onChange={(event) => setText(event.target.value)}
          maxLength={300}
          autoComplete="off"
          className="min-h-11 min-w-0 flex-1 rounded border border-stone-400 px-3"
        />
        <button className="min-h-11 cursor-pointer rounded bg-green-900 px-4 text-white">
          Send
        </button>
      </div>
      {send.error && (
        <p role="alert" className="mt-2 text-red-700">
          {send.error.message}
        </p>
      )}
    </form>
  )
}
