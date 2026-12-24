import { Link, useParams } from 'react-router'
import ScorecardPanel from '../features/ScorecardPanel'

export default function OldMatchPage() {
  const { loopNo } = useParams()
  return (
    <>
      <Link to="/season" className="underline">
        All results
      </Link>
      <h1 className="my-4 text-xl font-bold">Match {loopNo}</h1>
      <ScorecardPanel loop={loopNo} />
    </>
  )
}
