import { AlertCircle, RotateCw } from 'lucide-react'
import type { UserMessage as UserMessageType } from '../../types'

interface UserMessageProps {
  message: UserMessageType
  onRetry: () => void
  canRetry: boolean
}

export function UserMessage({ message, onRetry, canRetry }: UserMessageProps) {
  return (
    <div className="flex flex-col items-end gap-1.5">
      <div className="max-w-[85%] rounded-2xl bg-gray-100 px-4 py-2.5 text-[15px] leading-6 whitespace-pre-wrap break-words text-gray-900 sm:max-w-[75%]">
        {message.content}
      </div>
      {message.status === 'failed' && (
        <div role="alert" className="flex max-w-[85%] items-start gap-1.5 text-right text-sm text-red-600">
          <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden />
          <span>
            {message.error}{' '}
            {canRetry && (
              <button
                type="button"
                onClick={onRetry}
                className="inline-flex items-center gap-1 font-medium text-red-700 underline-offset-2 hover:underline"
              >
                <RotateCw className="size-3.5" aria-hidden /> Retry
              </button>
            )}
          </span>
        </div>
      )}
    </div>
  )
}
