import type { ReactNode } from 'react'

// Small parts that several screens use

/** Loading and error look the same everywhere. Give it what useQuery returns. */
export function Waiting({ error, retry }: { error: Error | null; retry: () => void }) {
  if (!error) return <p>Loading…</p>
  return (
    <p role="alert" className="text-red-700">
      {error.message}{' '}
      <button className="cursor-pointer underline" onClick={retry}>
        Try again
      </button>
    </p>
  )
}

/** A table that scrolls by itself on a narrow phone. The first column is text, the rest numbers. */
export function Table({ head, rows }: { head: string[]; rows: { key: number | string; cells: ReactNode[] }[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full tabular-nums">
        <thead className="text-sm">
          <tr>
            {head.map((name, column) => (
              <th key={name} scope="col" className={column ? 'pl-3 text-right' : 'text-left'}>
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map(({ key, cells }) => (
            <tr key={key} className="border-t border-stone-200">
              {cells.map((cell, column) => (
                <td key={head[column]} className={`py-1 ${column ? 'pl-3 text-right' : ''}`}>
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
