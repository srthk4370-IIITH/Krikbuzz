// A small program that runs at Cloudflare, in front of our server. PRD 20.
//
//   krikbuzz.<name>.workers.dev/            the website: Cloudflare sends the files, not us
//   krikbuzz.<name>.workers.dev/api/...     comes here, and we pass it on to our server
//   krikbuzz.<name>.workers.dev/ws          the same. The WebSocket stays open through us
//
// So the browser only knows one address, and our server can move without a new link.
// Which paths come here is in wrangler.jsonc: run_worker_first.

export interface Env {
  BACKEND_URL: string // our server, such as https://name.duckdns.org
  EDGE_KEY: string // a secret that Caddy checks. Set with: npx wrangler secret put EDGE_KEY
  FLOOD: RateLimit
}

// What everybody may call: the contest's endpoints (PRD 28.3). The rest is only for our own website
const OPEN = [
  /^GET \/api\/health$/,
  /^POST \/api\/auth\/(signup|login)$/,
  /^GET \/api\/matches$/,
  /^GET \/api\/matches\/[^/]+\/(balls|leaderboard)$/,
  /^POST \/api\/matches\/[^/]+\/(predictions|chat|ask|simulate)$/,
  /^GET \/ws$/,
]

function isOpen(method: string, path: string): boolean {
  // Two methods that only ask about another one. HEAD: does this link work? OPTIONS: a browser
  // asks if a page of another website may call us, before it does. Some API testers are websites
  const real = { HEAD: ['GET'], OPTIONS: ['GET', 'POST'] }[method] ?? [method]
  return real.some((one) => OPEN.some((open) => open.test(`${one} ${path}`)))
}

/** Does this come from a page of our own website? The browser writes this header, and a page can't
    change it. A script can write what it wants: this is a fence, not a lock. What needs a lock
    needs a login. Referer is for browsers that are too old for the header. */
function fromOurWebsite(request: Request, url: URL): boolean {
  const site = request.headers.get('sec-fetch-site')
  if (site) return site === 'same-origin'
  return (request.headers.get('referer') ?? '').startsWith(`${url.origin}/`)
}

// The same shape as every error of our backend, so the website can show it
function error(status: number, code: string, message: string, headers = {}): Response {
  return Response.json({ error: { code, message } }, { status, headers })
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url)
    if (url.pathname.startsWith('/internal')) {
      return error(404, 'NOT_FOUND', 'Not Found') // only for our own simulator
    }

    // Against floods only. Many people can share one address, above all on mobile networks, so
    // the limit is high. What one fan may do is counted in the backend: chat, Ask.
    // cf-connecting-ip comes from Cloudflare, the browser can't fake it
    const address = request.headers.get('cf-connecting-ip') ?? 'unknown'
    const { success } = await env.FLOOD.limit({ key: address })
    if (!success) {
      return error(429, 'TOO_FAST', 'Too many requests. Try again in a minute.', {
        'Retry-After': '60',
      })
    }

    if (!isOpen(request.method, url.pathname) && !fromOurWebsite(request, url)) {
      return error(404, 'NOT_FOUND', 'Not Found')
    }

    // The same request, only to another address: method, body and headers stay, also the
    // "Upgrade: websocket" that opens a WebSocket
    const onward = new Request(env.BACKEND_URL + url.pathname + url.search, request)
    onward.headers.set('X-Edge-Key', env.EDGE_KEY) // set, not append: replaces a faked one
    try {
      const reply = await fetch(onward, { redirect: 'manual' })
      // From 520 on, it's Cloudflare's own error page: our server didn't answer
      if (reply.status < 520) return reply
    } catch {
      // Not reachable at all: the same answer
    }
    return error(503, 'MATCH_PAUSED', 'Our server is away. Please try again soon.')
  },
}
