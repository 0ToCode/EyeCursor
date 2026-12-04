# EyeCursor dashboard (frontend)

React 19, Vite, Tailwind CSS 4, Lucide icons and Recharts. It talks to the local EyeCursor agent over HTTP and one
WebSocket; it contains no eye-tracking code.

```bash
npm install
npm run dev        # http://127.0.0.1:5173  (paste the agent address and token under "Connect agent")
npm test           # unit tests of the API client, store and helpers
npm run build      # production build into dist/  (the agent serves it automatically)
```

Source layout: `src/pages` (one file per screen), `src/components/ui` (design-system primitives),
`src/components/features` (eye, gaze pad, calibration overlay, charts ...), `src/layouts`, `src/hooks`
(agent connection, toasts, confirmations, readiness logic), `src/services` (API client, store, storage, formatting).
Design tokens live in `src/index.css`.
