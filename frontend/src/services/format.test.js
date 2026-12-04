import { describe, expect, it } from 'vitest'
import { clamp, fmtDuration, fmtPercent, greeting } from './format'

describe('format', () => {
  it('formats durations', () => {
    expect(fmtDuration(0)).toBe('0s')
    expect(fmtDuration(42)).toBe('42s')
    expect(fmtDuration(125)).toBe('2m 05s')
    expect(fmtDuration(3725)).toBe('1h 02m')
    expect(fmtDuration(null)).toBe('–')
  })
  it('formats percentages', () => {
    expect(fmtPercent(0.834)).toBe('83%')
    expect(fmtPercent(0.834, 1)).toBe('83.4%')
    expect(fmtPercent(undefined)).toBe('–')
  })
  it('greets by time of day', () => {
    expect(greeting(new Date(2026, 0, 1, 9))).toBe('Good morning')
    expect(greeting(new Date(2026, 0, 1, 15))).toBe('Good afternoon')
    expect(greeting(new Date(2026, 0, 1, 21))).toBe('Good evening')
  })
  it('clamps', () => {
    expect(clamp(5, 0, 1)).toBe(1)
    expect(clamp(-5, 0, 1)).toBe(0)
  })
})
