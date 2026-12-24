import { useQueryClient } from '@tanstack/react-query'
import { Link, Navigate, Route, Routes } from 'react-router'
import { useSession } from './lib/session'
import AuthPage from './pages/AuthPage'
import MatchPage from './pages/MatchPage'
import OldMatchPage from './pages/OldMatchPage'
import SeasonPage from './pages/SeasonPage'

export default function App() {
  return (
    <>
      <Header />
      <main className="mx-auto max-w-6xl p-4">
        <Routes>
          <Route path="/" element={<Navigate to="/match/demo" replace />} />
          <Route path="/match/demo" element={<MatchPage />} />
          <Route path="/match/demo/history/:loopNo" element={<OldMatchPage />} />
          <Route path="/season" element={<SeasonPage />} />
          {/* key: a fresh form, without the error of the other page */}
          <Route path="/login" element={<AuthPage key="login" mode="login" />} />
          <Route path="/signup" element={<AuthPage key="signup" mode="signup" />} />
          <Route path="*" element={<p>There is no such page.</p>} />
        </Routes>
      </main>
    </>
  )
}

function Header() {
  const user = useSession((session) => session.user)
  const logOut = useSession((session) => session.logOut)
  const queryClient = useQueryClient()

  return (
    <header className="border-b border-stone-300 bg-white">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-4 px-4 py-3">
        <Link to="/match/demo" className="mr-auto text-lg font-bold">
          Krikbuzz Live
        </Link>
        <Link to="/season" className="py-2 underline">
          Season
        </Link>
        {user ? (
          <>
            <span className="min-w-0 truncate">
              {user.name}
              {user.role === 'admin' && ' (admin)'}
            </span>
            <button
              className="min-h-11 cursor-pointer underline"
              onClick={() => {
                logOut()
                queryClient.clear() // the next person must not see this one's guesses
              }}
            >
              Log out
            </button>
          </>
        ) : (
          <>
            <Link to="/login" className="py-2 underline">
              Log in
            </Link>
            <Link to="/signup" className="py-2 underline">
              Sign up
            </Link>
          </>
        )}
      </div>
    </header>
  )
}
