import axios from 'axios';
import type { Skill, SkillCreateRequest, SkillUpdateRequest, ListResponse } from '../types';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// 将后端字段映射到前端字段
function mapSkill(raw: any): Skill {
  return {
    id: raw.skill_id || raw.id,
    name: raw.name || '',
    description: raw.description || '',
    path: raw.path || '',
    tools: raw.allowed_tools || raw.tools || [],
    metadata: raw.metadata || {},
    created_at: raw.created_at || '',
    updated_at: raw.updated_at || '',
  };
}

// 技能管理 API
export const skillsApi = {
  // 创建技能
  create: async (data: SkillCreateRequest): Promise<Skill> => {
    // 将前端的 tools 字段映射到后端的 allowed_tools
    const body = {
      ...data,
      allowed_tools: data.tools || [],
    };
    const response = await api.post('/v1/skills', body);
    return mapSkill(response.data);
  },

  // 获取技能列表
  list: async (params?: { limit?: number; offset?: number }): Promise<ListResponse<Skill>> => {
    const response = await api.get('/v1/skills', { params });
    return { total: response.data.total, items: (response.data.skills || []).map(mapSkill) };
  },

  // 获取技能详情
  get: async (skillId: string): Promise<Skill> => {
    const response = await api.get(`/v1/skills/${skillId}`);
    return mapSkill(response.data);
  },

  // 更新技能
  update: async (skillId: string, data: SkillUpdateRequest): Promise<Skill> => {
    const body = {
      ...data,
      allowed_tools: data.tools,
    };
    const response = await api.put(`/v1/skills/${skillId}`, body);
    return mapSkill(response.data);
  },

  // 删除技能
  delete: async (skillId: string): Promise<void> => {
    await api.delete(`/v1/skills/${skillId}`);
  },

  // 上传技能离线包 (zip)
  upload: async (file: File): Promise<Skill> => {
    const formData = new FormData();
    formData.append('file', file);
    // 显式清除实例默认的 Content-Type: application/json，
    // 让浏览器为 FormData 自动生成带 boundary 的 multipart 头
    const response = await api.post('/v1/skills/upload', formData, {
      headers: { 'Content-Type': undefined },
    });
    return mapSkill(response.data);
  },
};
