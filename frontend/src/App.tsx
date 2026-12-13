import { AppShell } from './components/AppShell'
import { TooltipProvider } from './components/ui/tooltip'
import { ChatProvider } from './state/ChatProvider'

export default function App() {
  return (
    <TooltipProvider delayDuration={300}>
      <ChatProvider>
        <AppShell />
      </ChatProvider>
    </TooltipProvider>
  )
}
