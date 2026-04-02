export interface Message {
  messageId?: string;
  role: 'user' | 'assistant';
  content: string;
  sources?: Source[];
  isStreaming?: boolean;
  createdAt?: string;
}

export interface Source {
  source: string;
  score: number;
}

export interface Conversation {
  conversationId: string;
  title: string;
  messageCount: number;
  lastMessage: string;
  createdAt: string;
  updatedAt: string;
}

export interface Task {
  taskId: string;
  title: string;
  description: string;
  status: 'pending' | 'in_progress' | 'completed' | 'failed';
  dueDate?: string;
  recurrence?: string;
  actions: TaskAction[];
  lastRunAt?: string;
  lastRunStatus?: string;
  lastRunMessage?: string;
  createdAt: string;
  updatedAt: string;
}

export interface TaskAction {
  type: 'email' | 'reminder' | 'webhook';
  config: Record<string, any>;
}

export interface Document {
  documentId?: string;
  s3Key: string;
  filename: string;
  contentType?: string;
  sizeBytes: number;
  status?: string;
  lastModified?: string;
  createdAt?: string;
  updatedAt?: string;
}

export interface UserPreferences {
  displayName: string;
  defaultModel: string;
  useKnowledgeBase: boolean;
  maxHistoryMessages: number;
  emailNotifications: boolean;
}

// WebSocket message types
export interface WSChunkMessage {
  type: 'chunk';
  conversationId: string;
  data: { text: string };
}

export interface WSEndMessage {
  type: 'end';
  conversationId: string;
  data: { messageId: string; sources: Source[] };
}

export interface WSErrorMessage {
  type: 'error';
  data: { code: string; message: string };
}

export interface WSConversationCreated {
  type: 'conversationCreated';
  conversationId: string;
}

export type WSMessage = WSChunkMessage | WSEndMessage | WSErrorMessage | WSConversationCreated;
