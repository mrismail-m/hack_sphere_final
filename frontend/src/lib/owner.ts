export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export async function ownerApi<T>(endpoint: string, payload?: unknown): Promise<T> {
  const response = await fetch(endpoint, payload === undefined ? undefined : {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new ApiError(response.status, typeof data.detail === 'string' ? data.detail : 'Request failed.')
  }
  return data
}
