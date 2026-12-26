import { Component, type ReactNode } from 'react'

/** Without this, one error while drawing makes the whole page empty: React takes everything away.
    It has to be a class, because React has no hook for it. An error in a click or a request doesn't
    come here, and doesn't need to: the page stays. */
export default class Crash extends Component<{ children: ReactNode }, { crashed: boolean }> {
  state = { crashed: false }

  static getDerivedStateFromError() {
    return { crashed: true }
  }

  render() {
    if (!this.state.crashed) return this.props.children
    return (
      <div role="alert" className="grid justify-items-center gap-3 px-4 pt-[30vh] text-center">
        <h1 className="text-2xl font-semibold">Bad light stopped play.</h1>
        <p className="text-soft">Something broke on this page. The match goes on without it.</p>
        <button
          onClick={() => location.reload()}
          className="press mt-2 min-h-11 rounded-full bg-ink px-5 font-semibold text-night hover:bg-white"
        >
          Reload
        </button>
      </div>
    )
  }
}
