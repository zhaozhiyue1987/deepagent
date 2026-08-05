// 应用相关类型
export interface App {
  id: string;
  name: string;
  description: string;
  system_prompt: string;
  model: string;
  tools: string[];
  subagents: string[];
  skills: string[];
  mcp_servers: string[];
  memory_enabled: boolean;
  max_turns: number;
  temperature: number;
  timeout: number;
  status: 'active' | 'inactive';
  metadata: Record<string, any>;
  created_at: string;
  updated_at: string;
}

export interface AppCreateRequest {
  name: string;
  description?: string;
  system_prompt?: string;
  model?: string;
  tools?: string[];
  subagents?: string[];
  skills?: string[];
  mcp_servers?: string[];
  memory_enabled?: boolean;
  max_turns?: number;
  temperature?: number;
  timeout?: number;
  metadata?: Record<string, any>;
}

export interface AppUpdateRequest {
  name?: string;
  description?: string;
  system_prompt?: string;
  model?: string;
  tools?: string[];
  subagents?: string[];
  skills?: string[];
  mcp_servers?: string[];
  memory_enabled?: boolean;
  max_turns?: number;
  temperature?: number;
  timeout?: number;
  status?: 'active' | 'inactive';
  metadata?: Record<string, any>;
}

// 会话相关类型
export interface Session {
  id: string;
  app_id: string;
  user_id: string;
  title: string;
  status: 'active' | 'archived';
  metadata: Record<string, any>;
  created_at: string;
  updated_at: string;
}

export interface SessionCreateRequest {
  app_id: string;
  user_id?: string;
  title?: string;
  metadata?: Record<string, any>;
}

export interface Message {
  id: string;
  session_id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  metadata: Record<string, any>;
  created_at: string;
}

export interface MessageCreateRequest {
  role: 'user' | 'assistant' | 'system';
  content: string;
  metadata?: Record<string, any>;
}

// 技能相关类型
export interface Skill {
  id: string;
  name: string;
  description: string;
  path: string;
  tools: string[];
  metadata: Record<string, any>;
  created_at: string;
  updated_at: string;
}

export interface SkillCreateRequest {
  name: string;
  description?: string;
  path: string;
  tools?: string[];
  metadata?: Record<string, any>;
}

export interface SkillUpdateRequest {
  name?: string;
  description?: string;
  path?: string;
  tools?: string[];
  metadata?: Record<string, any>;
}

// MCP 相关类型
export interface MCPServer {
  server_id: string;
  name: string;
  description?: string;
  type: 'http' | 'streamableHttp' | 'sse';
  base_url: string;
  command?: string;
  args?: string[];
  env?: Record<string, string>;
  headers?: Record<string, string>;
  timeout?: number;
  night_mode?: boolean;
  advanced?: Record<string, any>;
  is_active?: boolean;
  metadata?: Record<string, any>;
  created_at?: string;
  updated_at?: string;
  // UI compatibility fields
  id?: string;
  url?: string;
  status?: 'online' | 'offline';
  protocol?: string;
  transport?: string;
  tools?: MCPTool[];
}

export interface MCPServerCreateRequest {
  name: string;
  description?: string;
  type?: 'http' | 'streamableHttp' | 'sse';
  base_url?: string;
  command?: string;
  args?: string[];
  env?: Record<string, string>;
  headers?: Record<string, string>;
  timeout?: number;
  night_mode?: boolean;
  advanced?: Record<string, any>;
  is_active?: boolean;
  metadata?: Record<string, any>;
}

export interface MCPServerUpdateRequest {
  name?: string;
  description?: string;
  type?: 'http' | 'streamableHttp' | 'sse';
  base_url?: string;
  command?: string;
  args?: string[];
  env?: Record<string, string>;
  headers?: Record<string, string>;
  timeout?: number;
  night_mode?: boolean;
  advanced?: Record<string, any>;
  is_active?: boolean;
  metadata?: Record<string, any>;
}

export interface MCPTool {
  name: string;
  description: string;
  inputSchema: {
    type: string;
    properties: Record<string, any>;
    required?: string[];
  };
}

export interface MCPToolCallRequest {
  tool_name: string;
  arguments: Record<string, any>;
}

// 聊天相关类型
export interface ChatRequest {
  model: string;
  messages: Array<{
    role: 'user' | 'assistant' | 'system';
    content: string;
  }>;
  stream?: boolean;
  tools?: any[];
  session_id?: string;
  app_id?: string;
}

export interface ChatResponse {
  id: string;
  session_id?: string;
  object: string;
  created: number;
  model: string;
  choices: Array<{
    index: number;
    message: {
      role: string;
      content: string;
    };
    finish_reason: string;
  }>;
  usage: {
    prompt_tokens: number;
    completion_tokens: number;
    total_tokens: number;
  };
}

// API 响应类型
export interface ApiResponse<T> {
  data: T;
  message?: string;
}

export interface ListResponse<T> {
  total: number;
  items: T[];
}
