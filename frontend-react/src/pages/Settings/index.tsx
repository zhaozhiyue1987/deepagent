import React, { useEffect, useState } from 'react';
import {
  Form,
  Input,
  Button,
  Switch,
  Radio,
  Slider,
  Space,
  message,
  Divider,
  Typography,
} from 'antd';
import { ApiOutlined, SafetyCertificateOutlined } from '@ant-design/icons';
import { configApi, type OTelConfig, type ModelConfig } from '../../api/config';

const { Text } = Typography;

const Settings: React.FC = () => {
  const [otelForm] = Form.useForm<OTelConfig>();
  const [modelForm] = Form.useForm<ModelConfig>();
  const [otelSaving, setOtelSaving] = useState(false);
  const [modelSaving, setModelSaving] = useState(false);

  useEffect(() => {
    loadOtelConfig();
    loadModelConfig();
  }, []);

  const loadOtelConfig = async () => {
    try {
      const cfg = await configApi.getOtelConfig();
      otelForm.setFieldsValue(cfg);
    } catch (error) {
      message.error('加载链路追踪配置失败');
      console.error(error);
    }
  };

  const loadModelConfig = async () => {
    try {
      const cfg = await configApi.getModelConfig();
      modelForm.setFieldsValue(cfg);
    } catch (error) {
      message.error('加载模型配置失败');
      console.error(error);
    }
  };

  const handleOtelSave = async (values: OTelConfig) => {
    try {
      setOtelSaving(true);
      await configApi.updateOtelConfig(values);
      message.success('链路追踪配置已保存并生效');
    } catch (error: any) {
      const detail = error?.response?.data?.detail || '保存失败';
      message.error(detail);
    } finally {
      setOtelSaving(false);
    }
  };

  const handleModelSave = async (values: ModelConfig) => {
    try {
      setModelSaving(true);
      await configApi.updateModelConfig(values);
      message.success('模型配置已保存');
      // 重新加载，因为后端会自动补充 /v1 后缀
      const cfg = await configApi.getModelConfig();
      modelForm.setFieldsValue(cfg);
    } catch (error: any) {
      const detail = error?.response?.data?.detail || '保存失败';
      message.error(detail);
    } finally {
      setModelSaving(false);
    }
  };

  const protocol = Form.useWatch('export_protocol', otelForm);
  const otelEnabled = Form.useWatch('enabled', otelForm);

  return (
    <div style={{ maxWidth: 720, margin: '0 auto' }}>
      <div style={{ marginBottom: 24 }}>
        <div style={{ fontSize: 20, fontWeight: 500, color: 'var(--md-text-primary)', letterSpacing: '-0.025em' }}>系统设置</div>
        <div style={{ fontSize: 13, color: 'var(--md-text-secondary)', marginTop: 4 }}>配置链路追踪与模型接入参数</div>
      </div>

      {/* OTel 配置 */}
      <div className="md-card" style={{ marginBottom: 24, overflow: 'hidden' }}>
        <div style={{ padding: '16px 24px 12px', borderBottom: '1px solid var(--md-border-light)' }}>
          <Space>
            <SafetyCertificateOutlined style={{ color: 'var(--md-blue)' }} />
            <span style={{ fontSize: 16, fontWeight: 500, color: 'var(--md-text-primary)' }}>链路追踪 (OpenTelemetry)</span>
          </Space>
        </div>
        <div style={{ padding: 24 }}>
        <Form
          form={otelForm}
          layout="vertical"
          onFinish={handleOtelSave}
          initialValues={{
            export_protocol: 'grpc',
            enabled: true,
            sampling_rate: 1.0,
          }}
        >
          <Form.Item name="enabled" label="启用追踪" valuePropName="checked">
            <Switch checkedChildren="开启" unCheckedChildren="关闭" />
          </Form.Item>

          <Form.Item name="export_protocol" label="导出协议">
            <Radio.Group>
              <Radio.Button value="grpc">gRPC</Radio.Button>
              <Radio.Button value="http">HTTP</Radio.Button>
            </Radio.Group>
          </Form.Item>

          <Form.Item
            name="otlp_grpc_endpoint"
            label="OTLP gRPC 端点"
            tooltip="例如：127.0.0.1:4317 或远端网关地址"
          >
            <Input
              placeholder="127.0.0.1:4317"
              disabled={protocol !== 'grpc'}
            />
          </Form.Item>

          <Form.Item
            name="otlp_http_endpoint"
            label="OTLP HTTP 端点"
            tooltip="例如：http://127.0.0.1:4318/v1/traces 或远端网关地址"
          >
            <Input
              placeholder="http://127.0.0.1:4318/v1/traces"
              disabled={protocol !== 'http'}
            />
          </Form.Item>

          <Form.Item name="service_name" label="服务名称">
            <Input placeholder="deepagent" />
          </Form.Item>

          <Form.Item
            name="sampling_rate"
            label="采样率"
            tooltip="0.0 = 不采样，1.0 = 全量采样"
          >
            <Slider
              min={0}
              max={1}
              step={0.1}
              marks={{ 0: '0', 0.5: '50%', 1: '100%' }}
              tooltip={{ formatter: (v) => `${((v || 0) * 100).toFixed(0)}%` }}
            />
          </Form.Item>

          <Form.Item>
            <Space>
              <Button
                type="primary"
                htmlType="submit"
                loading={otelSaving}
                disabled={!otelEnabled}
              >
                保存并生效
              </Button>
              <Button onClick={loadOtelConfig}>重置</Button>
            </Space>
          </Form.Item>

          <Divider style={{ margin: '12px 0' }} />
          <Text type="secondary" style={{ fontSize: 12 }}>
            保存后 Tracer 将热更新，无需重启服务。Token/Cost 由网关统一统计，DeepAgent 不重复记录。
          </Text>
        </Form>
        </div>
      </div>

      {/* 模型配置 */}
      <div className="md-card" style={{ overflow: 'hidden' }}>
        <div style={{ padding: '16px 24px 12px', borderBottom: '1px solid var(--md-border-light)' }}>
          <Space>
            <ApiOutlined style={{ color: 'var(--md-blue)' }} />
            <span style={{ fontSize: 16, fontWeight: 500, color: 'var(--md-text-primary)' }}>模型接入</span>
          </Space>
        </div>
        <div style={{ padding: 24 }}>
        <Form
          form={modelForm}
          layout="vertical"
          onFinish={handleModelSave}
        >
          <Form.Item
            name="base_url"
            label="模型网关 Base URL"
            tooltip="自动补充 /v1 后缀，确保 OpenAI 兼容路径正确"
          >
            <Input placeholder="http://127.0.0.1:8080/max01/v1" />
          </Form.Item>

          <Form.Item
            name="api_key"
            label="API Key"
          >
            <Input.Password placeholder="模型 API Key" />
          </Form.Item>

          <Form.Item
            name="default_model"
            label="默认模型"
          >
            <Input placeholder="max01" />
          </Form.Item>

          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit" loading={modelSaving}>
                保存
              </Button>
              <Button onClick={loadModelConfig}>重置</Button>
            </Space>
          </Form.Item>
        </Form>
        </div>
      </div>
    </div>
  );
};

export default Settings;
