import { afterEach, describe, expect, it, vi } from 'vitest'
import { AgentClient, ApiError, normalizeAgentUrl, urlWarnings, wsUrl } from './api'
import { parsePairingHash } from './storage'
import { createAgentStore } from './store'

afterEach(() => vi.unstubAllGlobals())

describe('agent url handling', () => {
  it('normalises input', () => {
    expect(normalizeAgentUrl('127.0.0.1:8765/')).toBe('http://127.0.0.1:8765')
    expect(normalizeAgentUrl(' https://x.example/path ')).toBe('https://x.example')
    expect(() => normalizeAgentUrl('')).toThrow(ApiError)
    expect(() => normalizeAgentUrl('ftp://a')).toThrow(ApiError)
  })
  it('builds the websocket url', () => {
    expect(wsUrl('http://127.0.0.1:8765')).toBe('ws://127.0.0.1:8765/ws')
    expect(wsUrl('https://a.b')).toBe('wss://a.b/ws')
  })
  it('warns about remote agents', () => {
    expect(urlWarnings('http://127.0.0.1:8765')).toEqual([])
    expect(urlWarnings('http://192.168.1.5:8765', 'https:').length).toBe(2)
  })
  it('parses pairing links', () => {
    expect(parsePairingHash('#token=abc&agent=http://127.0.0.1:9')).toEqual({ token: 'abc', url: 'http://127.0.0.1:9' })
    expect(parsePairingHash('#token=abc')).toEqual({ token: 'abc', url: null })
    expect(parsePairingHash('#nothing')).toBeNull()
    expect(parsePairingHash('')).toBeNull()
  })
})

describe('AgentClient', () => {
  it('sends the bearer token and parses the agent error format', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: false,
      status: 409,
      json: async () => ({ error: { code: 'camera_unavailable', message: 'Could not open camera 0.' } }),
    })
    vi.stubGlobal('fetch', fetchMock)
    const c = new AgentClient({ url: 'http://127.0.0.1:8765', token: 'secret' })
    await expect(c.startCamera()).rejects.toMatchObject({ code: 'camera_unavailable', status: 409, message: 'Could not open camera 0.' })
    const [, init] = fetchMock.mock.calls[0]
    expect(init.headers.Authorization).toBe('Bearer secret')
    expect(init.method).toBe('POST')
  })
  it('does not send the token to the public health endpoint', async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => ({ app: 'eyecursor-agent' }) })
    vi.stubGlobal('fetch', fetchMock)
    await new AgentClient({ url: 'http://x', token: 'secret' }).health()
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBeUndefined()
  })
  it('maps network failures to an unreachable error', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    await expect(new AgentClient({ url: 'http://x', token: 't' }).status()).rejects.toMatchObject({ code: 'unreachable' })
  })
  it('only sends confirm:true when enabling control', async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => ({}) })
    vi.stubGlobal('fetch', fetchMock)
    await new AgentClient({ url: 'http://x', token: 't' }).enableControl()
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ confirm: true })
  })
})

describe('agent store', () => {
  it('keeps slice identity while content is unchanged', () => {
    const s = createAgentStore()
    s.setPhase('online')
    s.applyStatus({ camera: { running: true, fps: 30 }, settings: { mirror: true } })
    const cam1 = s.getSlice('camera')
    const set1 = s.getSlice('settings')
    s.applyStatus({ camera: { running: true, fps: 29 }, settings: { mirror: true } })
    expect(s.getSlice('camera')).not.toBe(cam1)
    expect(s.getSlice('settings')).toBe(set1)
  })
  it('clears live data when the agent goes away', () => {
    const s = createAgentStore()
    s.setPhase('online')
    s.applyStatus({ camera: { running: true } })
    s.appendLogs([{ id: 1, message: 'hi' }])
    s.setPhase('unreachable')
    expect(s.getSlice('camera')).toBeNull()
    expect(s.getLogs()).toEqual([])
  })
  it('deduplicates log entries by id', () => {
    const s = createAgentStore()
    s.setPhase('online')
    s.appendLogs([{ id: 1, message: 'a' }, { id: 2, message: 'b' }])
    s.appendLogs([{ id: 2, message: 'b' }, { id: 3, message: 'c' }])
    expect(s.getLogs().map((l) => l.id)).toEqual([1, 2, 3])
  })
  it('notifies subscribers only on change', () => {
    const s = createAgentStore()
    s.setPhase('online')
    let n = 0
    s.subscribe(() => n++)
    s.applyStatus({ a: { x: 1 } })
    s.applyStatus({ a: { x: 1 } })
    expect(n).toBe(1)
  })
})
