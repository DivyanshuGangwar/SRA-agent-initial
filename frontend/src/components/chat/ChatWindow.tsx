'use client';

import { useEffect, useRef } from 'react';
import { useChat } from '@/hooks/useChat';
import MessageBubble from './MessageBubble';
import ChatInput from './ChatInput';

export default function ChatWindow() {
  const { messages, sendMessage, isStreaming, isConnected, tokenPresent, lastError } =
    useChat();
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom on new messages
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  return (
    <div className="flex h-full flex-col">
      {/* Connection status */}
      {!isConnected && (
        <div className="bg-yellow-50 px-4 py-2 text-center text-sm text-yellow-700">
          Connecting to server...
        </div>
      )}
      {tokenPresent === false && (
        <div className="bg-red-50 px-4 py-2 text-center text-sm text-red-700">
          Not authenticated. Please log in again.
        </div>
      )}
      {lastError && (
        <div className="bg-red-50 px-4 py-2 text-center text-sm text-red-700">
          {lastError}
        </div>
      )}

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-4 py-6">
        {messages.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center text-center">
            <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-primary-100">
              <svg className="h-8 w-8 text-primary-600" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
              </svg>
            </div>
            <h2 className="text-xl font-semibold text-gray-900">How can I help you?</h2>
            <p className="mt-2 max-w-md text-sm text-gray-500">
              Ask me anything, search your documents, manage tasks, or draft emails.
              Toggle &quot;Search documents&quot; to use your knowledge base.
            </p>
          </div>
        ) : (
          <div className="mx-auto max-w-3xl space-y-4">
            {messages.map((message, index) => (
              <MessageBubble key={index} message={message} />
            ))}
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* Input */}
      <div className="mx-auto w-full max-w-3xl">
        <ChatInput onSend={sendMessage} disabled={isStreaming || !isConnected} />
      </div>
    </div>
  );
}
