import axios from 'axios';
import type { App, AppCreateRequest, AppUpdateRequest, ListResponse } from '../types';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// 将后端字段映射到前端字段
function mapApp(raw: any): App {
  return {
    id: raw.app_id || raw.id,
    name: raw.name,
    description: raw.description || '',
    system_prompt: raw.system_prompt || '',
    model: raw.model || 'max01',
    tools: raw.tools || [],
    subagents: raw.subagents || [],
    skills: raw.skills || [],
    mcp_servers: raw.mcp_servers || [],
    memory_enabled: raw.memory_enabled ?? false,
    max_turns: raw.max_turns ?? 50,
    temperature: raw.temperature ?? 0.7,
    timeout: raw.timeout ?? 120,
    status: raw.status === 'active' ? 'active' : 'inactive',
    metadata: raw.metadata || {},
    created_at: raw.created_at || '',
    updated_at: raw.updated_at || '',
  };
}

// 应用管理 API
export const appsApi = {
  // 创建应用
  create: async (data: AppCreateRequest): Promise<App> => {
    const response = await api.post('/v1/apps', data);
    return mapApp(response.data);
  },

  // 获取应用列表
  list: async (params?: { status?: string; limit?: number; offset?: number }): Promise<ListResponse<App>> => {
    const response = await api.get('/v1/apps', { params });
    return { total: response.data.total, items: (response.data.apps || []).map(mapApp) };
  },

  // 获取应用详情
  get: async (appId: string): Promise<App> => {
    const response = await api.get(`/v1/apps/${appId}`);
    return mapApp(response.data);
  },

  // 更新应用
  update: async (appId: string, data: AppUpdateRequest): Promise<App> => {
    const response = await api.put(`/v1/apps/${appId}`, data);
    return mapApp(response.data);
  },

  // 删除应用
  delete: async (appId: string): Promise<void> => {
    await api.delete(`/v1/apps/${appId}`);
  },

  // 激活应用
  activate: async (appId: string): Promise<App> => {
    const response = await api.post(`/v1/apps/${appId}/activate`);
    return mapApp(response.data);
  },

  // 停用应用
  deactivate: async (appId: string): Promise<App> => {
    const response = await api.post(`/v1/apps/${appId}/deactivate`);
    return mapApp(response.data);
  },
};
