'use client';

import { useEffect, useRef, useCallback, useState } from 'react';
import { WebSocketManager } from '@/lib/websocket';
import { getIdToken } from '@/lib/auth';
import { useChatStore } from '@/store/chatStore';
import { WS_URL } from '@/lib/constants';
import { userApi } from '@/lib/api';
import type { WSMessage } from '@/types';

export function useChat() {
  const wsRef = useRef<WebSocketManager | null>(null);
  const [tokenPresent, setTokenPresent] = useState<boolean | null>(null);
  const [lastError, setLastError] = useState<string | null>(null);
  const {
    messages,
    currentConversationId,
    isStreaming,
    isConnected,
    useKnowledgeBase,
    addMessage,
    appendToLastMessage,
    finalizeLastMessage,
    setCurrentConversationId,
    setIsStreaming,
    setIsConnected,
    setUseKnowledgeBase,
  } = useChatStore();

  useEffect(() => {
    const ws = new WebSocketManager(WS_URL);
    wsRef.current = ws;

    ws.on('conversationCreated', (data: WSMessage) => {
      if (data.type === 'conversationCreated') {
        setCurrentConversationId(data.conversationId);
      }
    });

    ws.on('chunk', (data: WSMessage) => {
      if (data.type === 'chunk') {
        appendToLastMessage(data.data.text);
      }
    });

    ws.on('end', (data: WSMessage) => {
      if (data.type === 'end') {
        finalizeLastMessage(data.data.messageId, data.data.sources);
      }
    });

    ws.on('error', (data: WSMessage) => {
      if (data.type === 'error') {
        console.error('WebSocket error:', data.data.message);
        setIsStreaming(false);
        setLastError(data.data.message);
        addMessage({
          role: 'assistant',
          content: `Error: ${data.data.message}`,
        });
      }
    });

    // Connect
    getIdToken().then((token) => {
      if (token) {
        setTokenPresent(true);
        console.debug('Connecting WS to', WS_URL);
        ws.connect(token)
          .then(() => setIsConnected(true))
          .catch((err) => {
            console.error('WS connect failed:', err);
            setLastError('WebSocket connection failed');
          });
      } else {
        setTokenPresent(false);
        setLastError('No auth token found. Please log in again.');
      }
    });

    userApi
      .getPreferences()
      .then((prefs) => {
        if (typeof prefs.useKnowledgeBase === 'boolean') {
          setUseKnowledgeBase(prefs.useKnowledgeBase);
        }
      })
      .catch((err) => {
        console.warn('Failed to load preferences:', err);
      });

    return () => {
      ws.disconnect();
      setIsConnected(false);
    };
  }, []);

  const sendMessage = useCallback(
    (text: string) => {
      if (!text.trim() || isStreaming) return;

      addMessage({ role: 'user', content: text });
      setIsStreaming(true);
      wsRef.current?.sendMessage(currentConversationId, text, useKnowledgeBase);
    },
    [currentConversationId, isStreaming, useKnowledgeBase, addMessage, setIsStreaming]
  );

  return {
    messages,
    sendMessage,
    isStreaming,
    isConnected,
    conversationId: currentConversationId,
    tokenPresent,
    lastError,
  };
}
