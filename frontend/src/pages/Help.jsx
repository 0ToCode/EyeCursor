import { ChevronDown } from 'lucide-react'
import Kbd from '../components/ui/Kbd'
import CodeBlock from '../components/ui/CodeBlock'
import Panel from '../components/ui/Panel'
import { LogoMark } from '../components/features/Logo'
import { useSlice } from '../hooks/useAgent'

const SECTIONS = [
  ['how', 'How it works'], ['install', 'Installation'], ['calibrate', 'Calibrate'], ['control', 'Enable cursor control'],
  ['stop', 'Emergency stop'], ['trouble', 'Troubleshooting'], ['about', 'About'],
]

const PIPELINE = ['Webcam frame', 'Face detection', 'Eye detection', 'Pupil position', 'Calibration map', 'Smoothing', 'Cursor']

const TROUBLE = [
  ['The dashboard says the agent is disconnected',
    'Start it with python main.py --agent and keep that terminal open. On a hosted dashboard the agent must be started with --allow-origin followed by the dashboard address. Chrome may ask permission to reach devices on your network; allow it. Safari blocks a hosted https page from reaching a local http agent, so use Chrome, Edge or Firefox, or open the dashboard the agent serves itself.'],
  ['The agent rejects my token',
    'Copy the token from the agent terminal again. It is stored per computer in ~/.eyecursor/agent_token. Start the agent with --new-token to create a fresh one, then pair again. After ten wrong tries the agent blocks you for a minute.'],
  ['The camera does not start',
    'Close other apps that use the webcam. Grant camera access to the agent: Windows Settings > Privacy > Camera, macOS System Settings > Privacy and Security > Camera for Terminal or Python, Linux membership of the video group. With several cameras, scan and choose one in Settings.'],
  ['No face or eyes are detected',
    'Sit 50 to 70 cm away with the camera at eye level and even light on your face. Avoid a bright window behind you. Strong glasses reflections reduce accuracy. Both eyes must be visible.'],
  ['Calibration fails with "Eye movement range too small"',
    'Move your eyes, not your head, to look at each dot. Sit a little closer to the camera and try again.'],
  ['The cursor shakes',
    'Lower Smoothing (for example 0.10) and raise Cursor steadiness (for example 30 px). Webcam tracking is far less precise than an infrared eye tracker; it suits large targets.'],
  ['The cursor is off target after I moved',
    'Keep your head still after calibration. If you moved or changed your seat, calibrate again. Changing the mirror setting also needs a new calibration.'],
  ['Enable cursor control is greyed out',
    'It needs a running camera, tracked eyes and a valid calibration, and the agent must not be in view-only mode. The Cursor control page shows which condition is missing.'],
  ['"Cannot control the mouse" appears',
    'The operating system refused mouse control. macOS: allow Accessibility for Terminal or Python. Linux: use an X11 session (Wayland is not supported by PyAutoGUI). Remote desktop sessions often have no real display.'],
]

function Section({ id, title, children }) {
  return (
    <section id={id} className="scroll-mt-24">
      <h2 className="text-xl font-semibold">{title}</h2>
      <div className="mt-3 space-y-3 text-[15px] leading-relaxed text-muted">{children}</div>
    </section>
  )
}

export default function Help() {
  const agent = useSlice('agent')
  return (
    <div className="grid gap-8 lg:grid-cols-[13rem_minmax(0,1fr)]">
      <nav aria-label="On this page" className="hidden lg:block">
        <ul className="sticky top-24 space-y-1 text-sm">
          {SECTIONS.map(([id, label]) => <li key={id}><a href={`#${id}`} className="block rounded-lg px-3 py-1.5 text-muted hover:bg-raised hover:text-fg">{label}</a></li>)}
        </ul>
      </nav>

      <Panel className="space-y-10 p-6 sm:p-8">
        <Section id="how" title="How EyeCursor works">
          <p>A normal webcam sees your face. EyeCursor finds your eyes, locates each pupil, and learns during calibration how pupil position relates to screen position. Then it moves your real mouse cursor to where you look.</p>
          <ol className="flex flex-wrap gap-2 py-1" aria-label="Processing pipeline">
            {PIPELINE.map((p, i) => (
              <li key={p} className="flex items-center gap-2">
                <span className="rounded-lg border border-line-strong bg-raised px-3 py-1.5 text-sm text-fg">{p}</span>
                {i < PIPELINE.length - 1 && <span aria-hidden="true" className="text-faint">/</span>}
              </li>
            ))}
          </ol>
          <p>All of this runs in a small Python program, the <b className="text-fg">agent</b>, on your computer: OpenCV for vision and PyAutoGUI for the mouse. The dashboard is only a remote control and display. Your camera images never leave your computer.</p>
        </Section>

        <Section id="install" title="Installation">
          <p>You need Python 3.9 or newer, a webcam, and Node.js 20 or newer for the dashboard.</p>
          <CodeBlock label="1. Install and start the agent">{`python -m venv .venv
# Windows: .venv\\Scripts\\activate     macOS or Linux: source .venv/bin/activate
pip install -r backend/requirements.txt
python main.py --agent`}</CodeBlock>
          <CodeBlock label="2. Build the dashboard once (the agent then serves it)">{`cd frontend
npm install
npm run build`}</CodeBlock>
          <p>The agent prints a dashboard link that contains your pairing token. Open it. For development use <code className="rounded bg-raised px-1.5 py-0.5 font-mono text-[13px] text-fg">npm run dev</code> and paste the token under Connect agent. Optional: <code className="rounded bg-raised px-1.5 py-0.5 font-mono text-[13px] text-fg">pip install -r backend/requirements-hotkeys.txt</code> adds F8 and Esc as global stop keys.</p>
        </Section>

        <Section id="calibrate" title="How to calibrate">
          <ol className="list-decimal space-y-1.5 pl-5">
            <li>Start the camera and check that the Face and Eyes steps on the dashboard are green.</li>
            <li>Open Calibration and press Start calibration. The screen goes full screen.</li>
            <li>Press Begin. Look at the centre of each of the nine dots until it moves, about 2 seconds each.</li>
            <li>Keep your head still and move only your eyes. A fit error under about 8% of the screen is good.</li>
          </ol>
          <p>Calibrate again whenever you change seat, move the camera, or change the mirror setting.</p>
        </Section>

        <Section id="control" title="How to enable cursor control">
          <p>Open Cursor control, check that every requirement has a tick, press Enable cursor control and confirm. Your cursor now follows your gaze. It never turns on by itself, and it turns off when you close the dashboard. Clicking is separate and off by default; choose dwell or long-blink clicking in Settings.</p>
        </Section>

        <Section id="stop" title="Emergency stop">
          <ul className="list-disc space-y-1.5 pl-5">
            <li><Kbd>F8</Kbd> or <Kbd>Esc</Kbd> switch cursor control off. They work in any window when the optional global keys are installed, otherwise only while the dashboard tab is focused.</li>
            <li>The red Emergency stop button in the top bar.</li>
            <li>Move the physical mouse into any screen corner (PyAutoGUI fail-safe).</li>
            <li>Move the physical mouse by hand repeatedly: control pauses by itself.</li>
            <li>Close the dashboard or stop the agent with Ctrl+C in its terminal.</li>
          </ul>
        </Section>

        <Section id="trouble" title="Troubleshooting">
          <div className="divide-y divide-line rounded-xl border border-line">
            {TROUBLE.map(([q, a]) => (
              <details key={q} className="group">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-4 px-4 py-3 text-[15px] font-medium text-fg hover:bg-raised/50">
                  {q}<ChevronDown className="size-4 shrink-0 text-faint transition-transform group-open:rotate-180" aria-hidden="true" />
                </summary>
                <p className="px-4 pb-4 text-sm leading-relaxed">{a}</p>
              </details>
            ))}
          </div>
        </Section>

        <Section id="about" title="About EyeCursor">
          <div className="flex items-start gap-4 rounded-xl bg-sunken p-4">
            <LogoMark className="size-12 shrink-0" />
            <div className="text-sm">
              <p className="font-semibold text-fg">EyeCursor: eyeball-controlled cursor movement system</p>
              <p className="mt-1">B.Tech CSE-IoT project, GNIOT, Greater Noida. Python, OpenCV, NumPy and PyAutoGUI engine; React, Vite and Tailwind CSS dashboard; FastAPI local agent.</p>
              <p className="mt-2 text-faint">Dashboard 2.0.0{agent ? `. Agent ${agent.version} on ${agent.platform}, Python ${agent.python}.` : '. Agent not connected.'}</p>
            </div>
          </div>
          <p>Webcam eye tracking is far less precise than a dedicated infrared tracker. It is good for moving the pointer to large targets, not for pixel-precise work.</p>
        </Section>
      </Panel>
    </div>
  )
}
