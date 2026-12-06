import axios from 'axios'

export const api = axios.create({ baseURL: '/', headers: { 'Content-Type': 'application/json' } })

let accessToken: string | null = null
let expirationTimer: number | undefined
let onExpired: (() => void) | undefined

export function setAccessToken(token: string, expiresIn = 900, expired?: () => void) {
  accessToken = token
  onExpired = expired
  if (expirationTimer) window.clearTimeout(expirationTimer)
  expirationTimer = window.setTimeout(() => {
    clearAccessToken()
    onExpired?.()
  }, Math.max(0, expiresIn * 1000))
}

export function clearAccessToken() {
  accessToken = null
  onExpired = undefined
  if (expirationTimer) window.clearTimeout(expirationTimer)
  expirationTimer = undefined
}

export function hasAccessToken() {
  return accessToken !== null
}

api.interceptors.request.use((config) => {
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401 && accessToken) onExpired?.()
    return Promise.reject(error)
  },
)

export function readableError(error: unknown): string {
  if (axios.isAxiosError(error)) {
    return error.response?.data?.error?.message ?? 'The service could not be reached. Please try again.'
  }
  return 'Something went wrong. Please try again.'
}
