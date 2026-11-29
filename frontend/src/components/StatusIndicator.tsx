import { useEffect, useState } from 'react'
import {
  fetchBackendStatus,
  fetchDatabaseStatus,
  type BackendStatus,
  type DatabaseStatus,
} from '../api/health'

function StatusIndicator() {
  const [backend, setBackend] = useState<BackendStatus | 'checking…'>(
    'checking…',
  )
  const [database, setDatabase] = useState<DatabaseStatus | 'checking…'>(
    'checking…',
  )

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller

    void fetchBackendStatus(signal).then((status) => {
      if (!signal.aborted) setBackend(status)
    })
    void fetchDatabaseStatus(signal).then((status) => {
      if (!signal.aborted) setDatabase(status)
    })

    return () => controller.abort()
  }, [])

  return (
    <div aria-label="Service status" role="group">
      <p>Backend: {backend}</p>
      <p>Database: {database}</p>
    </div>
  )
}

export default StatusIndicator
