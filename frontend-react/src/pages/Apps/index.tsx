import React, { useEffect, useState } from 'react';
import { Table, Button, Space, Tag, Modal, Form, Input, Select, Switch, AutoComplete, message, Popconfirm } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, CheckCircleOutlined, StopOutlined, LockOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { appsApi } from '../../api/apps';
import { skillsApi } from '../../api/skills';
import { mcpApi } from '../../api/mcp';
import { configApi } from '../../api/config';
import type { App, Skill, MCPServer } from '../../types';

const Apps: React.FC = () => {
  const [apps, setApps] = useState<App[]>([]);
  const [skills, setSkills] = useState<Skill[]>([]);
  const [mcpServers, setMcpServers] = useState<MCPServer[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editingApp, setEditingApp] = useState<App | null>(null);
  const [modelOptions, setModelOptions] = useState<{ value: string; label: string }[]>([]);
  const [form] = Form.useForm();
  const navigate = useNavigate();

  useEffect(() => {
    loadApps();
    loadSkills();
    loadMcpServers();
    loadModelConfig();
  }, []);

  const loadModelConfig = async () => {
    try {
      const cfg = await configApi.getModelConfig();
      if (cfg.default_model) {
        setModelOptions([{ value: cfg.default_model, label: cfg.default_model }]);
      }
    } catch (error) {
      console.error('Failed to load model config:', error);
    }
  };

  const loadApps = async () => {
    try {
      setLoading(true);
      const res = await appsApi.list({ limit: 100 });
      setApps(res.items || []);
    } catch (error) {
      message.error('加载应用列表失败');
    } finally {
      setLoading(false);
    }
  };

  const loadSkills = async () => {
    try {
      const res = await skillsApi.list({ limit: 100 });
      setSkills(res.items || []);
    } catch (error) {
      console.error('Failed to load skills:', error);
    }
  };

  const loadMcpServers = async () => {
    try {
      const data = await mcpApi.listServers();
      setMcpServers(data || []);
    } catch (error) {
      console.error('Failed to load MCP servers:', error);
    }
  };

  const handleCreate = () => {
    setEditingApp(null);
    form.resetFields();
    setModalVisible(true);
  };

  const handleEdit = (app: App) => {
    setEditingApp(app);
    form.setFieldsValue({
      name: app.name,
      description: app.description,
      system_prompt: app.system_prompt,
      model: app.model,
      tools: app.tools,
      skills: app.skills,
      mcp_servers: app.mcp_servers,
      memory_enabled: app.memory_enabled,
      max_turns: app.max_turns,
      temperature: app.temperature,
      timeout: app.timeout,
    });
    setModalVisible(true);
  };

  const handleDelete = async (appId: string, appName: string) => {
    try {
      await appsApi.delete(appId);
      message.success('删除成功');
      loadApps();
    } catch (error: any) {
      const detail = error?.response?.data?.detail || '';
      if (detail.includes('会话')) {
        Modal.confirm({
          title: '无法删除应用',
          content: (
            <div>
              <p>{detail}</p>
              <p>应用「{appName}」下仍存在关联会话，请先前往会话管理删除该应用下的所有会话。</p>
            </div>
          ),
          okText: '前往会话管理',
          cancelText: '取消',
          onOk: () => navigate(`/sessions?app_id=${appId}`),
        });
      } else {
        message.error(detail || '删除失败');
      }
    }
  };

  const handleToggleStatus = async (app: App) => {
    try {
      if (app.status === 'active') {
        await appsApi.deactivate(app.id);
        message.success('已停用');
      } else {
        await appsApi.activate(app.id);
        message.success('已激活');
      }
      loadApps();
    } catch (error) {
      message.error('操作失败');
    }
  };

  const handleSubmit = async () => {
    try {
      const values = await form.validateFields();
      if (editingApp) {
        await appsApi.update(editingApp.id, values);
        message.success('更新成功');
      } else {
        await appsApi.create(values);
        message.success('创建成功');
      }
      setModalVisible(false);
      loadApps();
    } catch (error) {
      message.error('操作失败');
    }
  };

  const columns = [
    {
      title: '应用名称',
      dataIndex: 'name',
      key: 'name',
      width: 150,
      render: (name: string) => <span style={{ fontWeight: 500, color: 'var(--ac-fg)' }}>{name}</span>,
    },
    {
      title: '描述',
      dataIndex: 'description',
      key: 'description',
      ellipsis: true,
      width: 200,
      render: (desc: string) => <span style={{ color: 'var(--ac-fg-muted)' }}>{desc || '-'}</span>,
    },
    {
      title: '模型',
      dataIndex: 'model',
      key: 'model',
      width: 100,
      render: (m: string) => <span className="ac-mono" style={{ color: 'var(--ac-fg-muted)' }}>{m}</span>,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 90,
      render: (status: string) => (
        <Tag color={status === 'active' ? 'success' : 'default'} style={{ borderRadius: 4, fontSize: 12, margin: 0 }}>
          {status === 'active' ? '运行中' : '已停用'}
        </Tag>
      ),
    },
    {
      title: '工具数',
      dataIndex: 'tools',
      key: 'tools',
      width: 80,
      render: (_: string[], record: App) => {
        const directTools = record.tools?.length || 0;
        const mcpToolCount =
          record.mcp_servers?.reduce((count, serverId) => {
            const server = mcpServers.find((s) => s.server_id === serverId);
            return count + (server?.tools?.length || 0);
          }, 0) || 0;
        return <span className="ac-mono">{directTools + mcpToolCount}</span>;
      },
    },
    {
      title: '技能数',
      dataIndex: 'skills',
      key: 'skills',
      width: 80,
      render: (skills: string[]) => <span className="ac-mono">{skills?.length || 0}</span>,
    },
    {
      title: '操作',
      key: 'action',
      width: 260,
      fixed: 'right' as const,
      render: (_: any, record: App) => (
        <Space size="small">
          <Button type="link" size="small" icon={<EditOutlined />} onClick={() => handleEdit(record)} style={{ padding: '0 4px', height: 24 }}>
            编辑
          </Button>
          <Button
            type="link"
            size="small"
            icon={record.status === 'active' ? <StopOutlined /> : <CheckCircleOutlined />}
            onClick={() => handleToggleStatus(record)}
            style={{ padding: '0 4px', height: 24 }}
          >
            {record.status === 'active' ? '停用' : '激活'}
          </Button>
          {record.status === 'inactive' ? (
            <Popconfirm
              title="确定删除此应用吗？"
              onConfirm={() => handleDelete(record.id, record.name)}
              okText="删除"
              cancelText="取消"
              okButtonProps={{ danger: true }}
            >
              <Button type="link" size="small" danger icon={<DeleteOutlined />} style={{ padding: '0 4px', height: 24 }}>
                删除
              </Button>
            </Popconfirm>
          ) : (
            <Button type="link" size="small" danger icon={<LockOutlined />} disabled title="请先停用应用再删除" style={{ padding: '0 4px', height: 24 }}>
              删除
            </Button>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div className="ac-page">
      <div className="ac-card" style={{ overflow: 'hidden' }}>
        <div className="ac-card-head">
          <span className="ac-card-title">应用管理</span>
          <Button type="primary" icon={<PlusOutlined />} onClick={handleCreate}>
            创建应用
          </Button>
        </div>
        <Table
          columns={columns}
          dataSource={apps}
          rowKey="id"
          loading={loading}
          scroll={{ x: 1000 }}
          pagination={{ pageSize: 10, showTotal: (t) => `共 ${t} 条` }}
          style={{ padding: '0 4px' }}
        />
      </div>

      <Modal
        title={editingApp ? '编辑应用' : '创建应用'}
        open={modalVisible}
        onOk={handleSubmit}
        onCancel={() => setModalVisible(false)}
        width={720}
      >
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="应用名称" rules={[{ required: true }]}>
            <Input placeholder="输入应用名称" />
          </Form.Item>
          <Form.Item name="description" label="应用描述">
            <Input.TextArea placeholder="描述应用的功能" rows={2} />
          </Form.Item>
          <Form.Item name="system_prompt" label="系统提示词">
            <Input.TextArea placeholder="系统提示词" rows={3} />
          </Form.Item>
          <Form.Item name="model" label="模型" rules={[{ required: true }]}>
            <AutoComplete
              options={modelOptions}
              placeholder="选择或输入模型名称"
              filterOption={(inputValue, option) =>
                (option?.value ?? '').toUpperCase().includes(inputValue.toUpperCase())
              }
            />
          </Form.Item>
          <Form.Item
            name="mcp_servers"
            label="关联 MCP 服务"
            tooltip="仅显示已缓存工具的 MCP 服务。若工具数为 0，请先到 MCP 服务页面点击「刷新」获取工具。"
          >
            <Select mode="multiple" placeholder="选择已配置的 MCP 服务">
              {mcpServers.map(server => (
                <Select.Option key={server.server_id} value={server.server_id}>
                  {server.name}（{server.tools?.length || 0} 工具）
                </Select.Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item name="skills" label="关联技能">
            <Select mode="multiple" placeholder="选择技能">
              {skills.map(skill => (
                <Select.Option key={skill.id} value={skill.id}>
                  {skill.name}
                </Select.Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item name="memory_enabled" label="启用记忆" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item name="max_turns" label="最大轮次" initialValue={50}>
            <Input type="number" />
          </Form.Item>
          <Form.Item name="temperature" label="温度" initialValue={0.7}>
            <Input type="number" step="0.1" min="0" max="2" />
          </Form.Item>
          <Form.Item name="timeout" label="超时时间（秒）" initialValue={120}>
            <Input type="number" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default Apps;
