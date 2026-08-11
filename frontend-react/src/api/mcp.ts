import axios from 'axios';
import type {
  MCPServer,
  MCPServerCreateRequest,
  MCPServerUpdateRequest,
  MCPToolCallRequest,
} from '../types';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

const jsonApi = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// 适配后端返回的字段为前端 MCPServer 类型
function normalizeServer(data: any): MCPServer {
  const transportMap: Record<string, string> = {
    http: 'Streamable HTTP',
    streamablehttp: 'Streamable HTTP',
    sse: 'SSE',
  };
  return {
    ...data,
    id: data.server_id,
    url: data.base_url,
    status: data.is_active === false ? 'offline' : 'online',
    protocol: '2024-11-05',
    transport: transportMap[(data.type || '').toLowerCase()] || data.type || 'Streamable HTTP',
    tools: data.tools || [],
  };
}

// MCP 服务管理 API
export const mcpApi = {
  // 创建 MCP 服务
  createServer: async (data: MCPServerCreateRequest): Promise<MCPServer> => {
    const response = await jsonApi.post('/api/v1/mcp-servers', data);
    return normalizeServer(response.data);
  },

  // 获取 MCP 服务列表
  listServers: async (): Promise<MCPServer[]> => {
    const response = await jsonApi.get('/api/v1/mcp-servers');
    return (response.data?.servers || []).map(normalizeServer);
  },

  // 获取 MCP 服务详情
  getServer: async (serverId: string): Promise<MCPServer> => {
    const response = await jsonApi.get(`/api/v1/mcp-servers/${serverId}`);
    return normalizeServer(response.data);
  },

  // 更新 MCP 服务
  updateServer: async (
    serverId: string,
    data: MCPServerUpdateRequest,
  ): Promise<MCPServer> => {
    const response = await jsonApi.put(`/api/v1/mcp-servers/${serverId}`, data);
    return normalizeServer(response.data);
  },

  // 删除 MCP 服务
  deleteServer: async (serverId: string): Promise<void> => {
    await jsonApi.delete(`/api/v1/mcp-servers/${serverId}`);
  },

  // 刷新 MCP 服务工具列表
  refreshTools: async (serverId: string): Promise<any[]> => {
    const response = await jsonApi.post(`/api/v1/mcp-servers/${serverId}/tools`, null, { timeout: 120000 });
    return response.data?.tools || [];
  },

  // 通过后端 /mcp JSON-RPC 端点调用工具
  callTool: async (serverId: string, data: MCPToolCallRequest): Promise<any> => {
    const response = await jsonApi.post('/api/mcp', {
      jsonrpc: '2.0',
      method: 'tools/call',
      params: {
        name: data.tool_name,
        arguments: data.arguments,
        server_id: serverId,
      },
      id: 2,
    });
    return response.data?.result || {};
  },
};
