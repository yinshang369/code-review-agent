import { afterEach, expect, test, vi } from 'vitest'

const nodeEnvironment = (globalThis as unknown as { process: { env: Record<string, string | undefined> } }).process.env

afterEach(() => {
  delete nodeEnvironment.VITE_API_TARGET
  vi.resetModules()
})

test('development proxy honors a non-default backend target', async () => {
  nodeEnvironment.VITE_API_TARGET = 'http://127.0.0.1:9100'
  const config = (await import('../vite.config')).default as { server: { proxy: Record<string, string> } }

  expect(config.server.proxy['/reviews']).toBe('http://127.0.0.1:9100')
  expect(config.server.proxy['/health']).toBe('http://127.0.0.1:9100')
})
