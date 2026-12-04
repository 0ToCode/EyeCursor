import { useNavigate } from 'react-router-dom'
import { useActions, useConnection, useSlice } from './useAgent'
import { useEnableControl } from './useControlFlow'
import { useUi } from './useUi'

/**
 * The path from "nothing running" to "eyes control the cursor", derived only from real agent status.
 * Each step is done | active | todo | error.  The first step that is not done is the one to act on.
 */
export function useReadiness() {
  const { phase, online } = useConnection()
  const agent = useSlice('agent')
  const camera = useSlice('camera')
  const detection = useSlice('detection')
  const calibration = useSlice('calibration')
  const control = useSlice('control')
  const actions = useActions()
  const enableControl = useEnableControl()
  const { openConnect } = useUi()
  const navigate = useNavigate()

  const steps = []
  const agentOk = online && agent
  steps.push({
    key: 'agent', title: 'Local agent',
    state: agentOk ? 'done' : phase === 'connecting' ? 'active' : 'error',
    detail: agentOk ? `Connected, version ${agent.version}` :
      phase === 'no-token' ? 'Not paired yet' : phase === 'unauthorized' ? 'Wrong token' :
      phase === 'connecting' ? 'Connecting…' : 'Not reachable',
  })

  const camOn = !!camera?.running
  steps.push({
    key: 'camera', title: 'Camera',
    state: !agentOk ? 'todo' : camOn ? 'done' : camera?.error ? 'error' : 'todo',
    detail: !agentOk ? 'Waiting for the agent' : camOn ? `Streaming at ${camera.fps.toFixed(0)} frames/s` : camera?.error || 'Off',
  })

  const tracking = !!detection?.tracking
  steps.push({
    key: 'eyes', title: 'Face and eyes',
    state: !camOn ? 'todo' : tracking ? 'done' : 'active',
    detail: !camOn ? 'Waiting for the camera' : tracking ? `Face found, ${detection.eyes} ${detection.eyes === 1 ? 'eye' : 'eyes'} tracked` :
      detection?.face ? 'Face found, looking for your eyes' : 'Looking for your face',
  })

  const calibrated = !!calibration?.calibrated
  const calibrating = calibration?.run?.state === 'running'
  steps.push({
    key: 'calibration', title: 'Calibration',
    state: calibrated ? 'done' : !camOn ? 'todo' : 'active',
    detail: calibrating ? 'Calibration in progress' : !agentOk ? 'Waiting for the agent' : calibration?.info || 'Not calibrated',
  })

  const on = !!control?.enabled
  steps.push({
    key: 'control', title: 'Cursor control',
    state: on ? 'done' : control?.available ? 'active' : 'todo',
    detail: on ? 'On: your eyes move the cursor' : control?.view_only ? 'Disabled (agent runs in view-only mode)' :
      control?.available ? 'Ready. Enable it when you want to' : 'Needs camera and calibration',
  })

  // what to do next
  let next = null
  let headline
  let sub
  if (!agentOk) {
    headline = phase === 'connecting' ? 'Connecting to your agent' : 'Connect the local agent to begin'
    sub = 'The agent runs on your computer and owns the webcam and the mouse. This dashboard only talks to it.'
    next = { label: 'Connect agent', onClick: openConnect, variant: 'primary' }
  } else if (!camOn) {
    headline = 'Your camera is off'
    sub = 'Start the camera so EyeCursor can find your face and eyes.'
    next = { label: 'Start camera', onClick: () => actions.startCamera(), variant: 'primary' }
  } else if (!tracking) {
    headline = 'Looking for your eyes'
    sub = 'Face the camera in even light, about 50 to 70 cm away, with both eyes visible.'
  } else if (!calibrated) {
    headline = 'Calibrate to enable cursor control'
    sub = 'Nine dots, about 20 seconds. Move your eyes, not your head.'
    next = { label: 'Start calibration', onClick: () => navigate('/calibration'), variant: 'primary' }
  } else if (!on) {
    headline = control?.view_only ? 'Ready, in view-only mode' : 'Ready for cursor control'
    sub = control?.view_only ? 'This agent was started with --view-only, so the mouse stays untouched.' : 'Nothing moves until you say so.'
    if (control?.available) next = { label: 'Enable cursor control', onClick: enableControl, variant: 'success' }
  } else {
    headline = 'Cursor control is on'
    sub = 'Press F8 or Esc to stop at any time.'
    next = { label: 'Stop cursor control', onClick: () => actions.disableControl(), variant: 'danger' }
  }

  return { steps, headline, sub, next, agentOk: !!agentOk, camOn, tracking, calibrated, controlOn: on }
}
