import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { api } from '../lib/api'
import type { Person, PlayerPage } from '../lib/types'

/** A name you can tap: it leads to the player's page. */
export default function PlayerName({ id, name, short }: Person & { short?: boolean }) {
  return (
    <Link to={`/player/${id}`} className="decoration-white/40 underline-offset-4 hover:underline">
      {short ? name.split(' ').at(-1) : name}
    </Link>
  )
}

export function usePlayer(id: number | undefined) {
  return useQuery({
    queryKey: ['player', id],
    queryFn: () => api<PlayerPage>(`/api/players/${id}`),
    enabled: id !== undefined,
    staleTime: 60_000,
  })
}
