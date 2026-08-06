import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: { 'Content-Type': 'application/json' },
});

export interface OTelConfig {
  otlp_grpc_endpoint: string;
  otlp_http_endpoint: string;
  service_name: string;
  sampling_rate: number;
  export_protocol: 'grpc' | 'http';
  enabled: boolean;
}

export interface ModelConfig {
  base_url: string;
  api_key: string;
  default_model: string;
}

export const configApi = {
  getOtelConfig: async (): Promise<OTelConfig> => {
    const res = await api.get('/v1/config/otel');
    return res.data;
  },

  updateOtelConfig: async (data: Partial<OTelConfig>): Promise<OTelConfig> => {
    const res = await api.put('/v1/config/otel', data);
    return res.data;
  },

  getModelConfig: async (): Promise<ModelConfig> => {
    const res = await api.get('/v1/config/model');
    return res.data;
  },

  updateModelConfig: async (data: Partial<ModelConfig>): Promise<ModelConfig> => {
    const res = await api.put('/v1/config/model', data);
    return res.data;
  },
};
