import { useQueryClient } from '@tanstack/react-query'
import { Link, Navigate, NavLink, Route, Routes } from 'react-router'
import { Mark } from './components'
import Bell from './features/Bell'
import { useSession } from './lib/session'
import AuthPage from './pages/AuthPage'
import MatchPage from './pages/MatchPage'
import OldMatchPage from './pages/OldMatchPage'
import PlayerPage from './pages/PlayerPage'
import SeasonPage from './pages/SeasonPage'

export default function App() {
  return (
    <div className="relative min-h-dvh overflow-x-clip lg:min-h-[max(100dvh,40rem)]">
      <Header />
      <main>
        <Routes>
          <Route path="/" element={<Navigate to="/match/demo" replace />} />
          <Route path="/match/demo" element={<MatchPage />} />
          <Route path="/match/demo/history/:loopNo" element={<OldMatchPage />} />
          <Route path="/player/:id" element={<PlayerPage />} />
          <Route path="/season" element={<SeasonPage />} />
          {/* key: a fresh form, without the error of the other page */}
          <Route path="/login" element={<AuthPage key="login" mode="login" />} />
          <Route path="/signup" element={<AuthPage key="signup" mode="signup" />} />
          <Route path="*" element={<Lost />} />
        </Routes>
      </main>
    </div>
  )
}

function Header() {
  const user = useSession((session) => session.user)
  const logOut = useSession((session) => session.logOut)
  const queryClient = useQueryClient()
  const tab =
    'press grid min-h-11 place-items-center rounded-lg px-3 text-sm font-medium text-soft hover:text-ink aria-[current=page]:bg-white/14 aria-[current=page]:text-ink lg:min-h-9'
  const quiet = 'grid min-h-11 place-items-center px-2 text-sm text-soft transition-colors hover:text-ink'
  return (
    <header className="relative z-30 flex items-center gap-1 px-4 py-3 sm:gap-2 lg:h-19">
      <Link to="/match/demo" className="mr-2 flex min-h-11 items-center gap-2 sm:mr-4" aria-label="Krikbuzz, live match">
        <Mark />
        <span className="wordmark hidden text-lg min-[26rem]:block">Krikbuzz</span>
      </Link>
      <nav className="flex gap-0.5 rounded-xl bg-fill p-1">
        <NavLink to="/match/demo" end className={tab}>
          Live
        </NavLink>
        <NavLink to="/season" className={tab}>
          Season
        </NavLink>
      </nav>
      <div className="ml-auto flex min-w-0 items-center gap-1">
        {user ? (
          <>
            <Bell />
            <span className="min-w-0 truncate px-2 text-sm">{user.name}</span>
            <button
              className={quiet}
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
            <Link to="/login" className={quiet}>
              Log in
            </Link>
            <Link
              to="/signup"
              className="press grid min-h-11 place-items-center rounded-full bg-ink px-4 text-sm font-semibold whitespace-nowrap text-night hover:bg-white lg:min-h-9"
            >
              Sign up
            </Link>
          </>
        )}
      </div>
    </header>
  )
}

function Lost() {
  return (
    <div className="grid justify-items-center gap-3 px-4 pt-[18vh] text-center">
      <h1 className="text-2xl font-semibold">That one went out of the ground.</h1>
      <p className="text-soft">There is no such page.</p>
      <Link to="/match/demo" className="mt-2 font-semibold underline underline-offset-4">
        Back to the match
      </Link>
    </div>
  )
}
