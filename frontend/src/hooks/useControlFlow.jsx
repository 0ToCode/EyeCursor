import { useCallback } from 'react'
import { useActions, useSlice } from './useAgent'
import { useConfirm } from './useConfirm'

const CLICK_TEXT = {
  off: null,
  dwell: 'Dwell clicking is ON: the program will make real left clicks wherever your gaze rests.',
  blink: 'Long-blink clicking is ON: closing both eyes for about half a second makes a real left click.',
}

/** Enabling cursor control always goes through an explicit confirmation. */
export function useEnableControl() {
  const confirm = useConfirm()
  const actions = useActions()
  const control = useSlice('control')
  const hotkeys = useSlice('agent')?.hotkeys

  return useCallback(async () => {
    const clickText = CLICK_TEXT[control?.click_mode || 'off']
    const ok = await confirm({
      title: 'Let your eyes move the mouse?',
      confirmLabel: 'Enable cursor control',
      body: (
        <>
          <p>Your real mouse cursor will follow your gaze until you stop it.</p>
          {clickText && <p className="font-medium text-amber">{clickText}</p>}
          <p>
            To stop at any time: press <b>F8</b> or <b>Esc</b>
            {hotkeys?.global_active ? ' (works in any window)' : ' while this tab is focused'}, move the physical mouse into a
            screen corner, or use the red Emergency stop button.
          </p>
        </>
      ),
    })
    if (!ok) return { ok: false }
    return actions.enableControl()
  }, [confirm, actions, control?.click_mode, hotkeys?.global_active])
}
