import { create } from 'zustand';
import type { Message, Conversation } from '@/types';

interface ChatState {
  messages: Message[];
  conversations: Conversation[];
  currentConversationId: string | null;
  isStreaming: boolean;
  isConnected: boolean;
  useKnowledgeBase: boolean;

  setMessages: (messages: Message[]) => void;
  addMessage: (message: Message) => void;
  appendToLastMessage: (text: string) => void;
  finalizeLastMessage: (messageId: string, sources?: any[]) => void;
  setConversations: (conversations: Conversation[]) => void;
  setCurrentConversationId: (id: string | null) => void;
  setIsStreaming: (streaming: boolean) => void;
  setIsConnected: (connected: boolean) => void;
  setUseKnowledgeBase: (use: boolean) => void;
  clearMessages: () => void;
}

export const useChatStore = create<ChatState>((set) => ({
  messages: [],
  conversations: [],
  currentConversationId: null,
  isStreaming: false,
  isConnected: false,
  useKnowledgeBase: true,

  setMessages: (messages) => set({ messages }),

  addMessage: (message) =>
    set((state) => ({ messages: [...state.messages, message] })),

  appendToLastMessage: (text) =>
    set((state) => {
      const messages = [...state.messages];
      const last = messages[messages.length - 1];
      if (last && last.role === 'assistant' && last.isStreaming) {
        messages[messages.length - 1] = { ...last, content: last.content + text };
      } else {
        messages.push({ role: 'assistant', content: text, isStreaming: true });
      }
      return { messages };
    }),

  finalizeLastMessage: (messageId, sources) =>
    set((state) => {
      const messages = [...state.messages];
      const last = messages[messages.length - 1];
      if (last && last.role === 'assistant') {
        messages[messages.length - 1] = {
          ...last,
          messageId,
          isStreaming: false,
          sources: sources || [],
        };
      }
      return { messages, isStreaming: false };
    }),

  setConversations: (conversations) => set({ conversations }),
  setCurrentConversationId: (id) => set({ currentConversationId: id }),
  setIsStreaming: (streaming) => set({ isStreaming: streaming }),
  setIsConnected: (connected) => set({ isConnected: connected }),
  setUseKnowledgeBase: (use) => set({ useKnowledgeBase: use }),
  clearMessages: () => set({ messages: [], currentConversationId: null }),
}));
