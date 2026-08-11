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
          background: 'var(--ac-muted-bg)',
          padding: 10,
          borderRadius: 6,
          border: '1px solid var(--ac-border)',
          fontFamily: 'var(--ac-mono)',
        }}
      >
        {jsonStr}
      </pre>
    );
  };

  if (loading) {
    return (
      <div className="ac-loading">
        <Spin size="large" />
      </div>
    );
  }

  if (!server) {
    return (
      <div className="ac-card" style={{ padding: 48, textAlign: 'center' }}>
        <div style={{ color: 'var(--ac-fg-muted)', marginBottom: 16 }}>未找到该 MCP 服务</div>
        <Button onClick={() => navigate('/mcp')}>返回列表</Button>
      </div>
    );
  }

  return (
    <div className="ac-page">
      {/* Header */}
      <div className="ac-card" style={{ padding: '16px var(--ac-card-padding)', display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
        <Space>
          <Button type="text" icon={<ArrowLeftOutlined />} onClick={() => navigate('/mcp')} />
          <ApiOutlined style={{ fontSize: 18, color: 'var(--ac-fg)' }} />
          <span style={{ fontSize: 16, fontWeight: 600, color: 'var(--ac-fg)' }}>{server.name}</span>
          <Tag color={server.status === 'online' ? 'success' : 'error'} style={{ borderRadius: 4, fontSize: 12, margin: 0 }}>
            {server.status === 'online' ? '在线' : '离线'}
          </Tag>
        </Space>
        <Button icon={<ReloadOutlined />} onClick={handleRefreshTools}>
          刷新工具
        </Button>
      </div>

      {/* Basic info */}
      <div className="ac-card" style={{ overflow: 'hidden' }}>
        <div className="ac-card-head">
          <span className="ac-card-title">基本信息</span>
        </div>
        <div className="ac-card-body">
          <Descriptions bordered column={{ xs: 1, sm: 2 }} size="small">
            <Descriptions.Item label="服务ID">
              <Text copyable className="ac-mono" style={{ fontSize: 12 }}>
                {server.server_id}
              </Text>
            </Descriptions.Item>
            <Descriptions.Item label="状态">
              <Tag color={server.status === 'online' ? 'success' : 'error'} style={{ borderRadius: 4, fontSize: 12, margin: 0 }}>
                {server.status === 'online' ? '在线' : '离线'}
              </Tag>
            </Descriptions.Item>
            <Descriptions.Item label="URL" span={{ xs: 1, sm: 2 }}>
              <Text copyable className="ac-mono" style={{ fontSize: 12, wordBreak: 'break-all' }}>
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
      <div className="ac-card" style={{ overflow: 'hidden' }}>
        <div className="ac-card-head">
          <span className="ac-card-title">工具列表 ({server.tools?.length || 0})</span>
        </div>
        <div className="ac-card-body">
          {server.tools && server.tools.length > 0 ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {server.tools.map((tool, idx) => (
                <Card
                  key={tool.name}
                  size="small"
                  title={
                    <Space>
                      <Tag color="blue" style={{ borderRadius: 4, fontSize: 12, margin: 0 }}>{idx + 1}</Tag>
                      <Text strong style={{ color: 'var(--ac-fg)' }}>{tool.name}</Text>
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
            <div className="ac-empty">
              <div className="ac-empty-icon">
                <ApiOutlined />
              </div>
              <div className="ac-empty-title">暂无工具</div>
              <div className="ac-empty-desc">点击上方「刷新工具」按钮获取工具列表</div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default MCPDetail;
