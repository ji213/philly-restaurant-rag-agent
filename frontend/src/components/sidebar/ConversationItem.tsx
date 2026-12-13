import { Ellipsis, Pencil, Trash2 } from 'lucide-react'
import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { cn } from '../../lib/cn'
import { useChat } from '../../state/useChat'
import type { Conversation } from '../../types'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogTitle,
} from '../ui/alert-dialog'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '../ui/dropdown-menu'

interface ConversationItemProps {
  conversation: Conversation
  active: boolean
  onSelect: () => void
}

export function ConversationItem({ conversation, active, onSelect }: ConversationItemProps) {
  const { rename, remove } = useChat()
  const [editing, setEditing] = useState(false)
  const [confirmingDelete, setConfirmingDelete] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)
  // set when "Rename" is picked, so the closing menu doesn't pull focus away from the text box
  const keepFocus = useRef(false)

  useEffect(() => {
    if (editing) inputRef.current?.select()
  }, [editing])

  function finishEditing(save: boolean) {
    if (save && inputRef.current) rename(conversation.id, inputRef.current.value)
    setEditing(false)
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === 'Enter') finishEditing(true)
    if (event.key === 'Escape') finishEditing(false)
  }

  if (editing) {
    return (
      <input
        ref={inputRef}
        defaultValue={conversation.title}
        aria-label="Conversation name"
        maxLength={80}
        onKeyDown={onKeyDown}
        onBlur={() => finishEditing(true)}
        className="w-full rounded-lg border border-accent bg-white px-2.5 py-1.5 text-sm text-gray-900 outline-none"
      />
    )
  }

  return (
    <div
      className={cn(
        'group flex items-center rounded-lg text-sm',
        active ? 'bg-accent-soft text-accent-ink' : 'text-gray-700 hover:bg-gray-200/60',
      )}
    >
      <button
        type="button"
        onClick={onSelect}
        onDoubleClick={() => setEditing(true)}
        aria-current={active ? 'page' : undefined}
        className="flex min-w-0 flex-1 items-center gap-2 rounded-lg px-2.5 py-1.5 text-left"
      >
        <span className="truncate">{conversation.title}</span>
        {conversation.pending && (
          <span className="size-1.5 shrink-0 animate-pulse rounded-full bg-accent" aria-label="Waiting for a reply" />
        )}
      </button>

      {/* modal={false}: opening the delete dialog from this menu otherwise leaves the page unclickable (a known Radix quirk) */}
      <DropdownMenu modal={false}>
        <DropdownMenuTrigger
          aria-label={`Options for ${conversation.title}`}
          className={cn(
            'mr-1 rounded-md p-1 opacity-0 group-hover:opacity-100 focus-visible:opacity-100 data-[state=open]:opacity-100 max-lg:opacity-100',
            active ? 'text-accent-ink hover:bg-indigo-100' : 'text-gray-500 hover:bg-gray-300/60',
          )}
        >
          <Ellipsis className="size-4" />
        </DropdownMenuTrigger>
        <DropdownMenuContent
          align="start"
          onCloseAutoFocus={(event) => {
            if (keepFocus.current) event.preventDefault()
            keepFocus.current = false
          }}
        >
          <DropdownMenuItem
            onSelect={() => {
              keepFocus.current = true
              setEditing(true)
            }}
          >
            <Pencil /> Rename
          </DropdownMenuItem>
          <DropdownMenuItem variant="danger" onSelect={() => setConfirmingDelete(true)}>
            <Trash2 /> Delete
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>

      {/* "No" gets focus first, so pressing Enter by accident never deletes */}
      <AlertDialog open={confirmingDelete} onOpenChange={setConfirmingDelete}>
        <AlertDialogContent>
          <AlertDialogTitle className="text-base font-semibold text-gray-900">Are you sure?</AlertDialogTitle>
          <AlertDialogDescription className="sr-only">Delete “{conversation.title}”</AlertDialogDescription>
          <div className="mt-4 flex justify-end gap-2">
            <AlertDialogCancel>No</AlertDialogCancel>
            <AlertDialogAction onClick={() => remove(conversation.id)}>Yes</AlertDialogAction>
          </div>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  )
}
