import { api, ApiError } from './api'

// The bell: wicket alerts on this phone, also when the website is closed. The whole way of an alert
// is explained in backend/app/push/routes.py. What shows it is public/push.js

// The alerts are for one T20, and the server stops them when it ends. We remember which one
const KEY = 'krikbuzz-alerts'

export type Alerts = { key: string; loopNo: number } // loopNo: 0 if they are off

/** Null if this browser can't, or our server has no keys. An iPhone can, once it's installed. */
export async function alerts(): Promise<Alerts | null> {
  if (!('serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window)) {
    return null
  }
  const worker = await navigator.serviceWorker.getRegistration()
  if (!worker) return null // "npm run dev" has none
  const { key } = await api<{ key: string | null }>('/api/push/key')
  if (!key) return null
  const subscription = await worker.pushManager.getSubscription()
  return { key, loopNo: subscription ? Number(localStorage.getItem(KEY)) : 0 }
}

export async function turnOn(key: string) {
  // This opens the browser's question. It has to come from a tap, or browsers ignore it
  if ((await Notification.requestPermission()) !== 'granted') {
    throw new ApiError(0, 'BLOCKED', "Notifications are blocked. Allow them in your browser's settings.")
  }
  const { pushManager } = await navigator.serviceWorker.ready
  await (await pushManager.getSubscription())?.unsubscribe() // maybe made with an older key
  const subscription = await pushManager.subscribe({
    userVisibleOnly: true, // we promise: every message shows a notification
    applicationServerKey: key,
  })
  try {
    const { loopNo } = await api<{ loopNo: number }>('/api/push/subscriptions', subscription.toJSON())
    localStorage.setItem(KEY, String(loopNo))
  } catch (error) {
    await subscription.unsubscribe() // or the bell would say "on", and no alert would come
    throw error
  }
}

export async function turnOff() {
  const { pushManager } = await navigator.serviceWorker.ready
  const subscription = await pushManager.getSubscription()
  if (!subscription) return
  // First the browser: after that no alert can come, even if our server doesn't answer. It deletes
  // the address by itself when the next alert fails
  await subscription.unsubscribe()
  await api('/api/push/subscriptions', { endpoint: subscription.endpoint }, undefined, 'DELETE')
}
