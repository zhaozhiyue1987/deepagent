import axios from 'axios';
import type { Session, SessionCreateRequest, Message, MessageCreateRequest, ListResponse } from '../types';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// 将后端字段映射到前端字段
function mapSession(raw: any): Session {
  return {
    id: raw.session_id || raw.id,
    app_id: raw.app_id || '',
    user_id: raw.user_id || '',
    title: raw.title || '',
    status: raw.status === 'archived' ? 'archived' : 'active',
    metadata: raw.metadata || {},
    created_at: raw.created_at || '',
    updated_at: raw.updated_at || '',
  };
}

function mapMessage(raw: any): Message {
  return {
    id: raw.message_id || raw.id || '',
    session_id: raw.session_id || '',
    role: raw.role || 'user',
    content: raw.content || '',
    metadata: raw.metadata || {},
    created_at: raw.timestamp || raw.created_at || '',
  };
}

// 会话管理 API
export const sessionsApi = {
  // 创建会话
  create: async (data: SessionCreateRequest): Promise<Session> => {
    const response = await api.post('/v1/sessions', data);
    return mapSession(response.data);
  },

  // 获取会话列表
  list: async (params?: { user_id?: string; app_id?: string; status?: string; limit?: number; offset?: number }): Promise<ListResponse<Session>> => {
    const response = await api.get('/v1/sessions', { params });
    return { total: response.data.total, items: (response.data.sessions || []).map(mapSession) };
  },

  // 获取会话详情
  get: async (sessionId: string): Promise<Session> => {
    const response = await api.get(`/v1/sessions/${sessionId}`);
    return mapSession(response.data);
  },

  // 删除会话
  delete: async (sessionId: string): Promise<void> => {
    await api.delete(`/v1/sessions/${sessionId}`);
  },

  // 归档会话
  archive: async (sessionId: string): Promise<Session> => {
    const response = await api.post(`/v1/sessions/${sessionId}/archive`);
    return mapSession(response.data);
  },

  // 获取会话消息
  getMessages: async (sessionId: string): Promise<Message[]> => {
    const response = await api.get(`/v1/sessions/${sessionId}/messages`);
    return (response.data.messages || []).map(mapMessage);
  },

  // 添加消息
  addMessage: async (sessionId: string, data: MessageCreateRequest): Promise<Message> => {
    const response = await api.post(`/v1/sessions/${sessionId}/messages`, data);
    return mapMessage(response.data);
  },
};
