import { useRef } from 'react'
import { useSlice } from '../hooks/useAgent'

/** Latest value of a status slice in a ref, for event handlers that must not be re-registered on every update. */
export function useAgentSliceRef(key) {
  const value = useSlice(key)
  const ref = useRef(value)
  ref.current = value
  return ref
}
