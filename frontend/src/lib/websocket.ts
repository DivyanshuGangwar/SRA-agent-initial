import type { WSMessage } from '@/types';

type MessageHandler = (data: WSMessage) => void;

export class WebSocketManager {
  private ws: WebSocket | null = null;
  private url: string;
  private handlers: Map<string, MessageHandler[]> = new Map();
  private reconnectAttempts = 0;
  private maxReconnect = 5;
  private token: string = '';

  constructor(baseUrl: string) {
    this.url = baseUrl;
  }

  async connect(token: string): Promise<void> {
    this.token = token;
    return new Promise((resolve, reject) => {
      this.ws = new WebSocket(`${this.url}?token=${token}`);

      this.ws.onopen = () => {
        this.reconnectAttempts = 0;
        resolve();
      };

      this.ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data) as WSMessage;
          this.handleMessage(data);
        } catch (err) {
          console.error('Failed to parse WebSocket message:', err);
        }
      };

      this.ws.onclose = (event) => {
        if (!event.wasClean) {
          this.handleReconnect();
        }
      };

      this.ws.onerror = (err) => {
        console.error('WebSocket error:', err);
        reject(err);
      };
    });
  }

  sendMessage(
    conversationId: string | null,
    message: string,
    useKnowledgeBase: boolean = false
  ) {
    if (this.ws?.readyState !== WebSocket.OPEN) {
      console.error('WebSocket is not connected');
      return;
    }
    this.ws.send(
      JSON.stringify({
        action: 'sendMessage',
        data: { conversationId, message, useKnowledgeBase },
      })
    );
  }

  on(type: string, handler: MessageHandler) {
    if (!this.handlers.has(type)) {
      this.handlers.set(type, []);
    }
    this.handlers.get(type)!.push(handler);
  }

  off(type: string, handler: MessageHandler) {
    const handlers = this.handlers.get(type);
    if (handlers) {
      this.handlers.set(
        type,
        handlers.filter((h) => h !== handler)
      );
    }
  }

  private handleMessage(data: WSMessage) {
    const handlers = this.handlers.get(data.type) || [];
    handlers.forEach((h) => h(data));

    // Also fire a generic 'message' event
    const allHandlers = this.handlers.get('*') || [];
    allHandlers.forEach((h) => h(data));
  }

  private handleReconnect() {
    if (this.reconnectAttempts >= this.maxReconnect) {
      console.error('Max reconnection attempts reached');
      return;
    }

    this.reconnectAttempts++;
    const delay = Math.min(1000 * Math.pow(2, this.reconnectAttempts), 30000);

    console.log(
      `Reconnecting in ${delay}ms (attempt ${this.reconnectAttempts}/${this.maxReconnect})`
    );

    setTimeout(() => {
      if (this.token) {
        this.connect(this.token).catch(console.error);
      }
    }, delay);
  }

  disconnect() {
    if (this.ws) {
      this.ws.close(1000, 'Client disconnect');
      this.ws = null;
    }
  }

  get isConnected(): boolean {
    return this.ws?.readyState === WebSocket.OPEN;
  }
}
