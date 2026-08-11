import React, { useEffect, useState } from 'react';
import {
  Table,
  Button,
  Space,
  Tag,
  Modal,
  Form,
  Input,
  message,
  Select,
  Switch,
  Popconfirm,
  Tooltip,
  Typography,
} from 'antd';
import {
  ReloadOutlined,
  PlusOutlined,
  EditOutlined,
  DeleteOutlined,
} from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { mcpApi } from '../../api/mcp';
import type { MCPServer, MCPServerCreateRequest } from '../../types';

const { TextArea } = Input;
const { Option } = Select;
const { Text } = Typography;

const MCP: React.FC = () => {
  const [servers, setServers] = useState<MCPServer[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editingServer, setEditingServer] = useState<MCPServer | null>(null);
  const [form] = Form.useForm();
  const navigate = useNavigate();

  useEffect(() => {
    loadServers();
  }, []);

  const loadServers = async () => {
    try {
      setLoading(true);
      const data = await mcpApi.listServers();
      setServers(data);
    } catch (error) {
      message.error('加载 MCP 服务列表失败');
    } finally {
      setLoading(false);
    }
  };

  const handleRefresh = async () => {
    try {
      setLoading(true);
      await loadServers();
      message.success('刷新成功');
    } catch (error) {
      message.error('刷新失败');
    } finally {
      setLoading(false);
    }
  };

  const handleViewDetail = (server: MCPServer) => {
    navigate(`/mcp/${server.server_id}`);
  };

  const openCreate = () => {
    setEditingServer(null);
    form.resetFields();
    form.setFieldsValue({ type: 'http', is_active: true, timeout: 60 });
    setModalVisible(true);
  };

  const openEdit = (server: MCPServer) => {
    setEditingServer(server);
    form.setFieldsValue({
      name: server.name,
      description: server.description,
      type: server.type,
      base_url: server.base_url,
      command: server.command,
      args: server.args?.join('\n') || '',
      env: server.env ? JSON.stringify(server.env, null, 2) : '',
      headers: server.headers ? JSON.stringify(server.headers, null, 2) : '',
      timeout: server.timeout,
      night_mode: server.night_mode,
      is_active: server.is_active,
      advanced: server.advanced ? JSON.stringify(server.advanced, null, 2) : '',
    });
    setModalVisible(true);
  };

  const parseKeyValueText = (text: string): Record<string, string> => {
    const trimmed = text.trim();
    if (!trimmed) return {};
    if (trimmed.startsWith('{')) {
      return JSON.parse(trimmed);
    }
    const result: Record<string, string> = {};
    trimmed.split('\n').forEach((line) => {
      const separatorIndex = line.indexOf('=');
      if (separatorIndex > 0) {
        const key = line.slice(0, separatorIndex).trim();
        const value = line.slice(separatorIndex + 1).trim();
        if (key) result[key] = value;
      }
    });
    return result;
  };

  const handleSave = async (values: any) => {
    try {
      const payload: MCPServerCreateRequest = {
        ...values,
        args: values.args ? values.args.split('\n').filter(Boolean) : [],
        env: values.env ? parseKeyValueText(values.env) : {},
        headers: values.headers ? parseKeyValueText(values.headers) : {},
        advanced: values.advanced ? JSON.parse(values.advanced) : {},
      };
      let savedServer: MCPServer | null = null;
      if (editingServer) {
        savedServer = await mcpApi.updateServer(editingServer.server_id!, payload);
        message.success('更新成功');
      } else {
        savedServer = await mcpApi.createServer(payload);
        message.success('创建成功');
      }
      setModalVisible(false);
      loadServers();
      // 新建后自动刷新工具一次
      if (!editingServer && savedServer?.server_id) {
        try {
          const tools = await mcpApi.refreshTools(savedServer.server_id);
          message.success(`已自动获取 ${tools.length} 个工具`);
          setServers((prev) =>
            prev.map((s) =>
              s.server_id === savedServer!.server_id ? { ...s, tools } : s,
            ),
          );
        } catch (error: any) {
          message.warning(`工具自动获取失败：${error.message || '请手动刷新'}`);
        }
      }
    } catch (error: any) {
      message.error(error.message || '保存失败');
    }
  };

  const handleDelete = async (server: MCPServer) => {
    try {
      await mcpApi.deleteServer(server.server_id!);
      message.success('删除成功');
      loadServers();
    } catch (error: any) {
      message.error(error.message || '删除失败');
    }
  };

  const handleRefreshTools = async (server: MCPServer) => {
    try {
      const tools = await mcpApi.refreshTools(server.server_id!);
      message.success(`工具刷新成功，共 ${tools.length} 个工具`);
      setServers((prev) =>
        prev.map((s) => (s.server_id === server.server_id ? { ...s, tools } : s)),
      );
    } catch (error: any) {
      message.error(error.message || '工具刷新失败');
    }
  };

  const columns = [
    {
      title: '服务名称',
      dataIndex: 'name',
      key: 'name',
      width: 140,
      ellipsis: { showTitle: false },
      render: (name: string) => (
        <Tooltip placement="topLeft" title={name}>
          <span style={{ fontWeight: 500, color: 'var(--ac-fg)' }}>{name}</span>
        </Tooltip>
      ),
    },
    {
      title: 'URL',
      dataIndex: 'url',
      key: 'url',
      width: 260,
      ellipsis: { showTitle: false },
      render: (url: string) => (
        <Tooltip placement="topLeft" title={url}>
          <Text className="ac-mono" style={{ fontSize: 12, color: 'var(--ac-fg-muted)' }}>
            {url}
          </Text>
        </Tooltip>
      ),
    },
    {
      title: '协议',
      dataIndex: 'protocol',
      key: 'protocol',
      width: 110,
      render: (p: string) => <span className="ac-mono" style={{ fontSize: 12, color: 'var(--ac-fg-muted)' }}>{p}</span>,
    },
    {
      title: '传输方式',
      dataIndex: 'transport',
      key: 'transport',
      width: 140,
      render: (t: string) => <span style={{ color: 'var(--ac-fg-muted)' }}>{t}</span>,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 80,
      render: (status: string) => (
        <Tag color={status === 'online' ? 'success' : 'error'} style={{ borderRadius: 4, fontSize: 12, margin: 0 }}>
          {status === 'online' ? '在线' : '离线'}
        </Tag>
      ),
    },
    {
      title: '工具数',
      key: 'tools',
      width: 70,
      align: 'center' as const,
      render: (_: any, record: MCPServer) => <span className="ac-mono">{record.tools?.length || 0}</span>,
    },
    {
      title: '操作',
      key: 'action',
      width: 220,
      fixed: 'right' as const,
      render: (_: any, record: MCPServer) => (
        <Space size="small" wrap>
          <Button type="link" size="small" onClick={() => handleViewDetail(record)} style={{ padding: '0 4px', height: 24 }}>
            详情
          </Button>
          <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEdit(record)} style={{ padding: '0 4px', height: 24 }}>
            编辑
          </Button>
          <Button type="link" size="small" onClick={() => handleRefreshTools(record)} style={{ padding: '0 4px', height: 24 }}>
            刷新
          </Button>
          <Popconfirm title="确认删除？" onConfirm={() => handleDelete(record)}>
            <Button type="link" size="small" danger icon={<DeleteOutlined />} style={{ padding: '0 4px', height: 24 }}>
              删除
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div className="ac-page">
      <div className="ac-card" style={{ overflow: 'hidden' }}>
        <div className="ac-card-head">
          <span className="ac-card-title">MCP 服务管理</span>
          <Space>
            <Button icon={<ReloadOutlined />} onClick={handleRefresh} loading={loading}>
              刷新
            </Button>
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>
              新建 MCP 服务
            </Button>
          </Space>
        </div>
        <Table
          columns={columns}
          dataSource={servers}
          rowKey="server_id"
          loading={loading}
          scroll={{ x: 1020 }}
          pagination={{ pageSize: 10, showTotal: (t) => `共 ${t} 条` }}
          size="middle"
          style={{ padding: '0 4px' }}
        />
      </div>

      <Modal
        title={editingServer ? '编辑 MCP 服务' : '新建 MCP 服务'}
        open={modalVisible}
        onCancel={() => setModalVisible(false)}
        onOk={() => form.submit()}
        width={680}
        destroyOnClose
      >
        <Form form={form} layout="vertical" onFinish={handleSave}>
          <Form.Item name="name" label="服务名称" rules={[{ required: true, message: '请输入服务名称' }]}>
            <Input placeholder="例如：火车票查询服务" />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <TextArea rows={2} placeholder="描述该 MCP 服务的用途" />
          </Form.Item>
          <Form.Item name="type" label="传输类型" rules={[{ required: true }]}>
            <Select placeholder="选择传输协议">
              <Option value="http">Streamable HTTP</Option>
              <Option value="sse">SSE</Option>
            </Select>
          </Form.Item>
          <Form.Item
            name="base_url"
            label="Base URL"
            rules={[{ required: true, message: '请输入 Base URL' }]}
          >
            <Input placeholder="例如：http://localhost:8080/mcp-servers/12306http" />
          </Form.Item>
          <Form.Item name="command" label="启动命令 (stdio 类型可选)">
            <Input placeholder="仅 stdio 类型使用" />
          </Form.Item>
          <Form.Item name="args" label="启动参数 (每行一个)">
            <TextArea rows={3} placeholder="例如：--port&#10;8080" />
          </Form.Item>
          <Form.Item name="env" label="环境变量 (JSON 或 Key=Value)">
            <TextArea rows={3} placeholder='{"KEY": "value"} 或 KEY=value' />
          </Form.Item>
          <Form.Item name="headers" label="请求头 (JSON 或 Key=Value)">
            <TextArea rows={3} placeholder='{"Authorization": "Bearer xxx"} 或 Authorization=Bearer xxx' />
          </Form.Item>
          <Form.Item name="timeout" label="超时时间 (秒)">
            <Input type="number" />
          </Form.Item>
          <Form.Item name="night_mode" label="夜间模式" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item name="is_active" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item name="advanced" label="高级配置 (JSON)">
            <TextArea rows={3} placeholder='{}' />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default MCP;
