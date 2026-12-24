import { Link, useParams } from 'react-router'
import { Panel } from '../components'
import ScorecardPanel from '../features/ScorecardPanel'

export default function OldMatchPage() {
  const { loopNo } = useParams()
  return (
    <div className="mx-auto max-w-3xl animate-arrive px-4 pt-4 pb-16">
      <Link to="/season" className="inline-grid min-h-11 place-items-center text-sm text-soft hover:text-ink">
        ← All results
      </Link>
      <h1 className="mt-2 mb-5 text-3xl font-semibold tracking-tight">Match {loopNo}</h1>
      <Panel className="p-5">
        <ScorecardPanel loop={loopNo} />
      </Panel>
    </div>
  )
}
