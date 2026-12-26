import { useQueryClient } from '@tanstack/react-query'
import { Link, Navigate, NavLink, Route, Routes, useLocation } from 'react-router'
import { Mark } from './components'
import Bell from './features/Bell'
import FloatButton from './features/Floating'
import { useSession } from './lib/session'
import AuthPage from './pages/AuthPage'
import MatchPage from './pages/MatchPage'
import OldMatchPage from './pages/OldMatchPage'
import PlayerPage from './pages/PlayerPage'

export default function App() {
  return (
    <div className="relative min-h-dvh overflow-x-clip lg:min-h-[max(100dvh,40rem)]">
      <Header />
      <main>
        <Routes>
          <Route path="/" element={<Navigate to="/match/demo" replace />} />
          {/* One page behind all of these: the ground stays when you go from one to the next */}
          <Route element={<MatchPage />}>
            <Route path="/match/demo" />
            <Route path="/match/demo/scorecard" />
            <Route path="/match/demo/graphs" />
            <Route path="/match/demo/fans" />
            <Route path="/season" />
          </Route>
          <Route path="/match/demo/history/:loopNo" element={<OldMatchPage />} />
          <Route path="/player/:id" element={<PlayerPage />} />
          {/* key: a fresh form, without the error of the other page */}
          <Route path="/login" element={<AuthPage key="login" mode="login" />} />
          <Route path="/signup" element={<AuthPage key="signup" mode="signup" />} />
          <Route path="*" element={<Lost />} />
        </Routes>
      </main>
      <Dock />
    </div>
  )
}

const MENU = [
  { to: '/match/demo', name: 'Live' },
  { to: '/match/demo/scorecard', name: 'Scorecard' },
  { to: '/match/demo/graphs', name: 'Graphs' },
  { to: '/season', name: 'Season' },
]

/** The menu of a phone, where the thumb is. */
function Dock() {
  return (
    <nav
      aria-label="Menu"
      className="fixed inset-x-0 bottom-0 z-20 flex border-t border-line bg-night px-1 pb-[env(safe-area-inset-bottom)] lg:hidden"
    >
      {[...MENU, { to: '/match/demo/fans', name: 'Fans' }].map(({ to, name }) => (
        <NavLink
          key={to}
          to={to}
          end
          className="press relative grid h-15 min-w-0 flex-1 place-items-center text-[0.8125rem] font-medium text-soft before:absolute before:top-0 before:h-0.5 before:w-0 before:rounded-full before:bg-ink before:transition-[width] before:duration-300 aria-[current=page]:text-ink aria-[current=page]:before:w-8"
        >
          {name}
        </NavLink>
      ))}
    </nav>
  )
}

function Header() {
  const user = useSession((session) => session.user)
  const logOut = useSession((session) => session.logOut)
  const queryClient = useQueryClient()
  const { pathname } = useLocation()
  // Only where the balls come in: the match page and its menu
  const live = pathname === '/season' || (pathname.startsWith('/match/demo') && !pathname.includes('history'))
  const tab =
    'press grid min-h-11 place-items-center rounded-lg px-3 text-sm font-medium text-soft hover:text-ink aria-[current=page]:bg-white/14 aria-[current=page]:text-ink lg:min-h-9'
  const quiet = 'grid min-h-11 place-items-center px-2 text-sm text-soft transition-colors hover:text-ink'
  return (
    <header className="relative z-30 flex items-center gap-1 px-4 py-3 sm:gap-2 lg:h-19">
      <Link to="/match/demo" className="mr-2 flex min-h-11 items-center gap-2 sm:mr-4" aria-label="Krikbuzz, live match">
        <Mark />
        <span className="wordmark text-lg">Krikbuzz</span>
      </Link>
      <nav aria-label="Menu" className="absolute left-1/2 hidden -translate-x-1/2 gap-0.5 rounded-xl bg-fill p-1 lg:flex">
        {MENU.map(({ to, name }) => (
          <NavLink key={to} to={to} end className={tab}>
            {name}
          </NavLink>
        ))}
      </nav>
      <div className="ml-auto flex min-w-0 items-center gap-1">
        {live && <FloatButton />}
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
