// Shapes shared across the app.
// The API types mirror the Pydantic models in backend/models/schemas.py: change both together.

// ---------- API: POST /api/chat ----------

export type ChatIntent = 'search' | 'clarify' | 'off_topic'

export interface RestaurantCard {
  business_id: string
  restaurant_name: string
  full_address: string
  postal_code: string
  stars_business: number
  categories: string[]
  features: string[]
  reviews: string[]
  score: number
  matched_review_count: number
}

export interface ChatRequest {
  message: string
  session_id?: string
  top_k?: number
}

export interface ChatResponse {
  session_id: string
  intent: ChatIntent
  reply: string
  restaurants: RestaurantCard[]
  search_query: string | null
  postal_codes: string[]
}

// ---------- API: POST /api/title ----------

export interface TitleResponse {
  title: string
}

// ---------- Conversation state (frontend only) ----------

export interface UserMessage {
  id: string
  role: 'user'
  content: string
  status: 'sending' | 'sent' | 'failed'
  error?: string
}

export interface AssistantMessage {
  id: string
  role: 'assistant'
  content: string
  intent: ChatIntent
  restaurants: RestaurantCard[]
  searchQuery: string | null
  postalCodes: string[]
}

// A "discriminated union": `role` tells TypeScript which of the two shapes a message is
export type Message = UserMessage | AssistantMessage

// Where the sidebar title came from; an AI title never replaces one the user typed
export type TitleSource = 'first_message' | 'ai' | 'user'

export interface Conversation {
  id: string // also the backend session_id
  title: string
  titleSource: TitleSource
  messages: Message[]
  pending: boolean // a request is in flight for this conversation
  createdAt: number
  updatedAt: number
}

export interface ChatState {
  conversations: Record<string, Conversation>
  order: string[] // sidebar order, most recently used first; drafts are not listed
  activeId: string // may point to an empty draft that is not in `order` yet
}
