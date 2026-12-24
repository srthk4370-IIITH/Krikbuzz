// Voice input for "Ask the match". The browser does the work, and not every browser can: then
// hear.possible is false, and we don't show the button. PRD 19.13

type Recognition = {
  lang: string
  onresult: ((event: { results: { transcript: string }[][] }) => void) | null
  onend: (() => void) | null
  start: () => void
}
type Speech = { SpeechRecognition?: new () => Recognition; webkitSpeechRecognition?: new () => Recognition }

const { SpeechRecognition, webkitSpeechRecognition } = window as Speech
const Recogniser = SpeechRecognition ?? webkitSpeechRecognition

/** One sentence from the microphone. "" if nothing was heard, or it isn't allowed. */
export function hear(): Promise<string> {
  return new Promise((resolve) => {
    const recogniser = new Recogniser!()
    let text = ''
    recogniser.lang = 'en-IN'
    recogniser.onresult = (event) => (text = event.results[0][0].transcript)
    recogniser.onend = () => resolve(text) // comes after an error too
    recogniser.start()
  })
}
hear.possible = Boolean(Recogniser)
