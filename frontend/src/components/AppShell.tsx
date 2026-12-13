import { useState } from 'react'
import { DESKTOP_QUERY, useMediaQuery } from '../hooks/useMediaQuery'
import { useChat } from '../state/useChat'
import { ChatView } from './chat/ChatView'
import { Sidebar } from './sidebar/Sidebar'
import { Sheet, SheetContent, SheetDescription, SheetTitle } from './ui/sheet'

// Two columns on desktop (docked sidebar + chat); on phones the sidebar is a slide-in drawer
export function AppShell() {
  const { conversations } = useChat()
  const isDesktop = useMediaQuery(DESKTOP_QUERY)

  // null until the user clicks collapse/expand. Until then the sidebar opens by itself once
  // there is a conversation to show; after that, the user's choice always wins.
  const [sidebarChoice, setSidebarChoice] = useState<boolean | null>(null)
  const dockedOpen = sidebarChoice ?? conversations.length > 0

  const [drawerOpen, setDrawerOpen] = useState(false)

  return (
    <div className="flex h-full">
      {dockedOpen && (
        <aside className="hidden w-64 shrink-0 border-r border-gray-200 bg-gray-50/70 lg:flex lg:flex-col">
          <Sidebar onCollapse={() => setSidebarChoice(false)} />
        </aside>
      )}

      {/* only ever open on small screens, even if the window is widened while it's open */}
      <Sheet open={drawerOpen && !isDesktop} onOpenChange={setDrawerOpen}>
        <SheetContent>
          <SheetTitle className="sr-only">Conversations</SheetTitle>
          <SheetDescription className="sr-only">Switch between your conversations or start a new one</SheetDescription>
          <Sidebar onNavigate={() => setDrawerOpen(false)} />
        </SheetContent>
      </Sheet>

      <main className="flex min-w-0 flex-1 flex-col">
        <ChatView
          sidebarVisible={isDesktop && dockedOpen}
          onOpenSidebar={() => (isDesktop ? setSidebarChoice(true) : setDrawerOpen(true))}
        />
      </main>
    </div>
  )
}
