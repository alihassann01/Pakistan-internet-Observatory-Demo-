import type { StatusValue } from '../types'
import { STATUS_LABEL } from '../utils/status'

export function StatusBadge({ status }: { status: StatusValue }) {
  return (
    <span className="status-badge" data-status={status}>
      {STATUS_LABEL[status]}
    </span>
  )
}
