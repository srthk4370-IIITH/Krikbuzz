import { useMutation, useQuery } from '@tanstack/react-query'
import { type FormEvent, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { Button, Empty, FIELD, Problem, Waiting } from '../components'
import { api } from '../lib/api'
import { sendChat } from '../lib/chat'
import { useSession } from '../lib/session'
import type { ChatMessage } from '../lib/types'
import { useMatch } from '../store/match'

export default function ChatPanel() {
  const user = useSession((session) => session.user)
  return (
    <div className="flex min-h-72 flex-col lg:h-full lg:min-h-0">
      <Messages name={user?.name} />
      {user ? (
        <SendForm />
      ) : (
        <p className="pt-3 text-soft">
          <Link to="/login" className="font-semibold text-ink underline underline-offset-4">
            Log in
          </Link>{' '}
          to join in.
        </p>
      )}
    </div>
  )
}

function Messages({ name }: { name?: string }) {
  const chat = useMatch((match) => match.chat) // oldest first
  const list = useRef<HTMLUListElement>(null)
  const atBottom = useRef(true)

  // The last 50. Asked again after every reconnect (MatchPage), because the socket only sends
  // the balls we missed, not the chat
  const { error, isPending, refetch } = useQuery({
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
    return (
      <div className="flex-1">
        {isPending || error ? (
          <Waiting error={error} retry={refetch} />
        ) : (
          <Empty>Nobody has said anything yet. Go first.</Empty>
        )}
      </div>
    )
  }
  return (
    <ul
      ref={list}
      tabIndex={0}
      aria-label="Messages"
      onScroll={({ currentTarget: { scrollHeight, scrollTop, clientHeight } }) => {
        atBottom.current = scrollHeight - scrollTop - clientHeight < 40
      }}
      className="-mx-1 max-h-[50dvh] min-h-0 flex-1 overflow-y-auto px-1 lg:max-h-none"
    >
      {chat.map((message, place) => (
        <li key={message.id} className="animate-arrive pb-2.5 wrap-anywhere">
          {/* The name only once, if somebody writes several in a row */}
          {chat[place - 1]?.user !== message.user && (
            <span className={`block text-xs font-medium ${message.user === name ? 'text-ink' : 'text-faint'}`}>
              {message.user}
            </span>
          )}
          <span className="text-soft">{message.text}</span>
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
    <form onSubmit={submit} className="pt-3">
      <div className="flex gap-2">
        <input
          aria-label="Your message"
          placeholder="Say something"
          value={text}
          onChange={(event) => setText(event.target.value)}
          maxLength={300}
          autoComplete="off"
          className={FIELD}
        />
        <Button disabled={!text.trim() || send.isPending}>Send</Button>
      </div>
      <Problem error={send.error} />
    </form>
  )
}
