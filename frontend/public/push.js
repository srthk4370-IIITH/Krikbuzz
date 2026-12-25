// Wicket alerts. The browser runs this in the background, even when our website is closed.
// It is a part of the service worker: vite.config.ts, importScripts.
//
// The worker (backend/app/push/service.py) sends:
//   { "title": "WICKET! Arjun Rawat 45 (30)", "body": "c Bose b Menon. Bandra 104/4 after ..." }

self.addEventListener('push', (event) => {
  const message = event.data.json()
  // waitUntil: the browser may stop us at any moment, but not before this promise is done
  event.waitUntil(show(message))
})

function show(message) {
  return self.registration.showNotification(message.title, {
    body: message.body,
    tag: 'wicket', // a new one takes the place of the old one: never a pile of 10
    renotify: true, // and it still makes a sound
    icon: '/icon-192.png',
  })
}

// A tap: go to the match that is open already, or open it
self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  event.waitUntil(open())
})

async function open() {
  const pages = await self.clients.matchAll({ type: 'window', includeUncontrolled: true })
  const match = pages.find((page) => page.url.includes('/match/demo'))
  return match ? match.focus() : self.clients.openWindow('/match/demo')
}
