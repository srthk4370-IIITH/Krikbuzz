import { lazy, Suspense, useState } from 'react'
import { Link, useParams } from 'react-router'
import { Panel, Tabs, Waiting } from '../components'
import ScorecardPanel from '../features/ScorecardPanel'

const GraphsPanel = lazy(() => import('../features/GraphsPanel'))
const NAMES = ['Scorecard', 'Graphs'] as const

export default function OldMatchPage() {
  const { loopNo } = useParams()
  const [open, setOpen] = useState<(typeof NAMES)[number]>('Scorecard')
  return (
    <div className="mx-auto max-w-3xl animate-arrive px-4 pt-4 pb-28">
      <Link to="/season" className="inline-grid min-h-11 place-items-center text-sm text-soft hover:text-ink">
        ← All results
      </Link>
      <h1 className="mt-2 mb-5 text-3xl font-semibold tracking-tight">Match {loopNo}</h1>
      <Panel className="p-5">
        <Tabs label="This match" names={NAMES} open={open} onOpen={setOpen} />
        <div key={open} role="tabpanel" aria-label={open} className="mt-5 animate-arrive">
          {open === 'Scorecard' ? (
            <ScorecardPanel loop={loopNo} />
          ) : (
            <Suspense fallback={<Waiting error={null} retry={() => {}} lines={6} />}>
              <GraphsPanel loop={loopNo} />
            </Suspense>
          )}
        </div>
      </Panel>
    </div>
  )
}
