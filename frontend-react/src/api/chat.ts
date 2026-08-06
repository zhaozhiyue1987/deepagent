import axios from 'axios';
import type { ChatRequest, ChatResponse } from '../types';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

export interface StreamChunk {
  content?: string;
  reasoningContent?: string;
  isReasoning?: boolean;
}

// 聊天 API
export const chatApi = {
  // 发送聊天消息（非流式）
  send: async (data: ChatRequest): Promise<ChatResponse> => {
    const response = await api.post('/v1/chat/completions', data);
    return response.data;
  },

  // 发送流式聊天消息
  sendStream: async (
    data: ChatRequest,
    onChunk: (chunk: StreamChunk) => void,
    options?: { headers?: Record<string, string> },
  ): Promise<string> => {
    const response = await fetch(`${API_BASE_URL}/v1/chat/completions`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...options?.headers,
      },
      body: JSON.stringify({ ...data, stream: true }),
    });

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const reader = response.body?.getReader();
    if (!reader) {
      throw new Error('Failed to get response reader');
    }

    const decoder = new TextDecoder();
    let fullContent = '';
    let fullReasoning = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      const chunk = decoder.decode(value, { stream: true });
      const lines = chunk.split('\n');

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue;

        const payload = line.slice(6);
        if (payload === '[DONE]') continue;

        try {
          const parsed = JSON.parse(payload);
          const delta = parsed.choices?.[0]?.delta;
          if (!delta) continue;

          if (delta.content) {
            fullContent += delta.content;
            onChunk({ content: delta.content, reasoningContent: '', isReasoning: false });
          }
          if (delta.reasoning_content) {
            fullReasoning += delta.reasoning_content;
            onChunk({ content: '', reasoningContent: delta.reasoning_content, isReasoning: true });
          }
        } catch (e) {
          // Ignore parse errors
        }
      }
    }

    return JSON.stringify({ content: fullContent, reasoning_content: fullReasoning });
  },
};
