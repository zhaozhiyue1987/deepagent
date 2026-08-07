import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Button, Space, Tag, Descriptions, Card, Typography, Spin, message } from 'antd';
import { ArrowLeftOutlined, ApiOutlined, ReloadOutlined } from '@ant-design/icons';
import { mcpApi } from '../../api/mcp';
import type { MCPServer } from '../../types';

const { Text, Paragraph } = Typography;

const MCPDetail: React.FC = () => {
  const { serverId } = useParams<{ serverId: string }>();
  const navigate = useNavigate();
  const [server, setServer] = useState<MCPServer | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!serverId) return;
    loadServer();
  }, [serverId]);

  const loadServer = async () => {
    try {
      setLoading(true);
      const data = await mcpApi.getServer(serverId!);
      setServer(data);
    } catch (error: any) {
      message.error(error.message || '加载 MCP 服务详情失败');
    } finally {
      setLoading(false);
    }
  };

  const handleRefreshTools = async () => {
    try {
      const tools = await mcpApi.refreshTools(server!.server_id!);
      message.success(`工具刷新成功，共 ${tools.length} 个工具`);
      setServer({ ...server!, tools });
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

  if (loading) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: 300 }}>
        <Spin size="large" />
      </div>
    );
  }

  if (!server) {
    return (
      <div className="md-card" style={{ padding: 48, textAlign: 'center' }}>
        <div style={{ color: 'var(--md-text-secondary)', marginBottom: 16 }}>未找到该 MCP 服务</div>
        <Button onClick={() => navigate('/mcp')}>返回列表</Button>
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--md-card-gap)' }}>
      {/* Header */}
      <div className="md-card" style={{ padding: '20px 28px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
        <Space>
          <Button
            type="text"
            icon={<ArrowLeftOutlined />}
            onClick={() => navigate('/mcp')}
          />
          <ApiOutlined style={{ fontSize: 20, color: 'var(--md-text-primary)' }} />
          <span style={{ fontSize: 18, fontWeight: 500, color: 'var(--md-text-primary)' }}>{server.name}</span>
          <Tag color={server.status === 'online' ? 'success' : 'error'}>
            {server.status === 'online' ? '在线' : '离线'}
          </Tag>
        </Space>
        <Button icon={<ReloadOutlined />} onClick={handleRefreshTools} className="md-button-outlined" style={{ borderRadius: 8 }}>
          刷新工具
        </Button>
      </div>

      {/* Basic info */}
      <div className="md-card" style={{ overflow: 'hidden' }}>
        <div style={{ padding: '20px 28px 16px', borderBottom: '1px solid var(--md-border-light)' }}>
          <span style={{ fontSize: 16, fontWeight: 500, color: 'var(--md-text-primary)' }}>基本信息</span>
        </div>
        <div style={{ padding: '20px 28px' }}>
          <Descriptions bordered column={{ xs: 1, sm: 2 }} size="small">
            <Descriptions.Item label="服务ID">
              <Text copyable style={{ fontSize: 12 }}>
                {server.server_id}
              </Text>
            </Descriptions.Item>
            <Descriptions.Item label="状态">
              <Tag color={server.status === 'online' ? 'success' : 'error'}>
                {server.status === 'online' ? '在线' : '离线'}
              </Tag>
            </Descriptions.Item>
            <Descriptions.Item label="URL" span={{ xs: 1, sm: 2 }}>
              <Text copyable style={{ fontSize: 12, wordBreak: 'break-all' }}>
                {server.url}
              </Text>
            </Descriptions.Item>
            <Descriptions.Item label="协议">{server.protocol}</Descriptions.Item>
            <Descriptions.Item label="传输方式">{server.transport}</Descriptions.Item>
            {server.description && (
              <Descriptions.Item label="描述" span={{ xs: 1, sm: 2 }}>
                {server.description}
              </Descriptions.Item>
            )}
          </Descriptions>
        </div>
      </div>

      {/* Tools */}
      <div className="md-card" style={{ overflow: 'hidden' }}>
        <div style={{ padding: '20px 28px 16px', borderBottom: '1px solid var(--md-border-light)' }}>
          <span style={{ fontSize: 16, fontWeight: 500, color: 'var(--md-text-primary)' }}>
            工具列表 ({server.tools?.length || 0})
          </span>
        </div>
        <div style={{ padding: '20px 28px' }}>
          {server.tools && server.tools.length > 0 ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {server.tools.map((tool, idx) => (
                <Card
                  key={tool.name}
                  size="small"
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
            <div style={{ textAlign: 'center', padding: 24, color: 'var(--md-text-secondary)' }}>
              暂无工具，请点击「刷新工具」按钮获取
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default MCPDetail;
