import React, { useEffect, useState } from 'react';
import {
  Card,
  Table,
  Button,
  Space,
  Tag,
  Modal,
  Form,
  Input,
  message,
  Descriptions,
  Collapse,
  Select,
  Switch,
  Popconfirm,
  Tooltip,
  Typography,
} from 'antd';
import {
  ReloadOutlined,
  ApiOutlined,
  PlusOutlined,
  EditOutlined,
  DeleteOutlined,
} from '@ant-design/icons';
import { mcpApi } from '../../api/mcp';
import type { MCPServer, MCPServerCreateRequest } from '../../types';

const { TextArea } = Input;
const { Option } = Select;
const { Text, Paragraph } = Typography;

const MCP: React.FC = () => {
  const [servers, setServers] = useState<MCPServer[]>([]);
  const [loading, setLoading] = useState(false);
  const [detailVisible, setDetailVisible] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editingServer, setEditingServer] = useState<MCPServer | null>(null);
  const [selectedServer, setSelectedServer] = useState<MCPServer | null>(null);
  const [form] = Form.useForm();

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
    setSelectedServer(server);
    setDetailVisible(true);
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

  // Parse header/env text that may be either JSON or key=value lines
  const parseKeyValueText = (text: string): Record<string, string> => {
    const trimmed = text.trim();
    if (!trimmed) return {};
    // Try JSON first
    if (trimmed.startsWith('{')) {
      return JSON.parse(trimmed);
    }
    // Fall back to key=value per line (common in other MCP clients)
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
      if (editingServer) {
        await mcpApi.updateServer(editingServer.server_id!, payload);
        message.success('更新成功');
      } else {
        await mcpApi.createServer(payload);
        message.success('创建成功');
      }
      setModalVisible(false);
      loadServers();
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
      if (selectedServer?.server_id === server.server_id) {
        setSelectedServer({ ...server, tools });
      }
    } catch (error: any) {
      message.error(error.message || '工具刷新失败');
    }
  };

  // Render JSON schema in a scrollable, word-wrapping container
  const renderSchema = (schema: any) => {
    if (!schema || Object.keys(schema).length === 0) {
      return <Text type="secondary">无参数</Text>;
    }
    const jsonStr = JSON.stringify(schema, null, 2);
    return (
      <pre
        style={{
          fontSize: 12,
          margin: 0,
          maxHeight: 200,
          overflow: 'auto',
          whiteSpace: 'pre-wrap',
          wordBreak: 'break-all',
          background: '#fafafa',
          padding: 8,
          borderRadius: 4,
          border: '1px solid #f0f0f0',
        }}
      >
        {jsonStr}
      </pre>
    );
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
          <span>{name}</span>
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
          <Text style={{ fontSize: 12 }} type="secondary">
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
    },
    {
      title: '传输方式',
      dataIndex: 'transport',
      key: 'transport',
      width: 140,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 80,
      render: (status: string) => (
        <Tag color={status === 'online' ? 'success' : 'error'}>
          {status === 'online' ? '在线' : '离线'}
        </Tag>
      ),
    },
    {
      title: '工具数',
      key: 'tools',
      width: 70,
      align: 'center' as const,
      render: (_: any, record: MCPServer) => record.tools?.length || 0,
    },
    {
      title: '操作',
      key: 'action',
      width: 220,
      fixed: 'right' as const,
      render: (_: any, record: MCPServer) => (
        <Space size="small" wrap>
          <Button type="link" size="small" onClick={() => handleViewDetail(record)}>
            详情
          </Button>
          <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>
            编辑
          </Button>
          <Button type="link" size="small" onClick={() => handleRefreshTools(record)}>
            刷新
          </Button>
          <Popconfirm title="确认删除？" onConfirm={() => handleDelete(record)}>
            <Button type="link" size="small" danger icon={<DeleteOutlined />}>
              删除
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Card
        title="MCP 服务管理"
        extra={
          <Space>
            <Button icon={<ReloadOutlined />} onClick={handleRefresh} loading={loading}>
              刷新
            </Button>
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>
              新建 MCP 服务
            </Button>
          </Space>
        }
      >
        <Table
          columns={columns}
          dataSource={servers}
          rowKey="server_id"
          loading={loading}
          scroll={{ x: 1020 }}
          pagination={{ pageSize: 10, showTotal: (t) => `共 ${t} 条` }}
          size="middle"
        />
      </Card>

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
              <Option value="http">HTTP (Streamable HTTP)</Option>
              <Option value="streamableHttp">可流式传输的 HTTP (streamableHttp)</Option>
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

      <Modal
        title={
          <Space>
            <ApiOutlined />
            <span>{selectedServer?.name}</span>
          </Space>
        }
        open={detailVisible}
        onCancel={() => setDetailVisible(false)}
        footer={null}
        width={{ xs: '95%', sm: '90%', md: 880, lg: 960 }}
        destroyOnClose
      >
        {selectedServer && (
          <div>
            <Descriptions
              bordered
              column={{ xs: 1, sm: 2 }}
              size="small"
              style={{ marginBottom: 16 }}
            >
              <Descriptions.Item label="服务ID">
                <Text copyable style={{ fontSize: 12 }}>
                  {selectedServer.server_id}
                </Text>
              </Descriptions.Item>
              <Descriptions.Item label="状态">
                <Tag color={selectedServer.status === 'online' ? 'success' : 'error'}>
                  {selectedServer.status === 'online' ? '在线' : '离线'}
                </Tag>
              </Descriptions.Item>
              <Descriptions.Item label="URL" span={{ xs: 1, sm: 2 }}>
                <Text copyable style={{ fontSize: 12, wordBreak: 'break-all' }}>
                  {selectedServer.url}
                </Text>
              </Descriptions.Item>
              <Descriptions.Item label="协议">{selectedServer.protocol}</Descriptions.Item>
              <Descriptions.Item label="传输方式">{selectedServer.transport}</Descriptions.Item>
              {selectedServer.description && (
                <Descriptions.Item label="描述" span={{ xs: 1, sm: 2 }}>
                  {selectedServer.description}
                </Descriptions.Item>
              )}
            </Descriptions>

            <Collapse
              defaultActiveKey={['tools']}
              items={[
                {
                  key: 'tools',
                  label: `工具列表 (${selectedServer.tools?.length || 0})`,
                  children:
                    selectedServer.tools && selectedServer.tools.length > 0 ? (
                      <div style={{ overflowX: 'auto' }}>
                        {selectedServer.tools.map((tool, idx) => (
                          <Card
                            key={tool.name}
                            size="small"
                            style={{ marginBottom: 8 }}
                            title={
                              <Space>
                                <Tag color="blue">{idx + 1}</Tag>
                                <Text strong>{tool.name}</Text>
                              </Space>
                            }
                          >
                            <div style={{ marginBottom: 8 }}>
                              <Text type="secondary">描述：</Text>
                              <Paragraph style={{ margin: '4px 0 0', wordBreak: 'break-word' }}>
                                {tool.description || '无描述'}
                              </Paragraph>
                            </div>
                            <div>
                              <Text type="secondary">参数：</Text>
                              <div style={{ marginTop: 4 }}>{renderSchema(tool.inputSchema)}</div>
                            </div>
                          </Card>
                        ))}
                      </div>
                    ) : (
                      <div style={{ textAlign: 'center', padding: 24, color: '#999' }}>
                        暂无工具，请点击「刷新」按钮获取
                      </div>
                    ),
                },
              ]}
            />
          </div>
        )}
      </Modal>
    </div>
  );
};

export default MCP;
