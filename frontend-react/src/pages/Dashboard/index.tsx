import React, { useEffect, useState } from 'react';
import { Table, Tag, Button, Spin } from 'antd';
import { useNavigate } from 'react-router-dom';
import {
  AppstoreOutlined,
  MessageOutlined,
  CheckCircleOutlined,
  ClockCircleOutlined,
  ArrowRightOutlined,
} from '@ant-design/icons';
import { appsApi } from '../../api/apps';
import { sessionsApi } from '../../api/sessions';
import { mcpApi } from '../../api/mcp';
import type { App, Session, MCPServer } from '../../types';

const statCards = [
  { key: 'appTotal', label: '应用总数', icon: <AppstoreOutlined /> },
  { key: 'activeAppCount', label: '活跃应用', icon: <CheckCircleOutlined /> },
  { key: 'sessionTotal', label: '会话总数', icon: <MessageOutlined /> },
  { key: 'activeSessionCount', label: '活跃会话', icon: <ClockCircleOutlined /> },
];

const Dashboard: React.FC = () => {
  const [apps, setApps] = useState<App[]>([]);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [mcpServers, setMcpServers] = useState<MCPServer[]>([]);
  const [loading, setLoading] = useState(true);
  const [appTotal, setAppTotal] = useState(0);
  const [sessionTotal, setSessionTotal] = useState(0);
  const [activeAppCount, setActiveAppCount] = useState(0);
  const [activeSessionCount, setActiveSessionCount] = useState(0);
  const navigate = useNavigate();

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      setLoading(true);
      const [appsRes, sessionsRes, mcpRes] = await Promise.all([
        appsApi.list({ limit: 100 }),
        sessionsApi.list({ limit: 100 }),
        mcpApi.listServers(),
      ]);
      setApps(appsRes.items || []);
      setSessions((sessionsRes.items || []).slice().sort((a, b) => (b.updated_at || '').localeCompare(a.updated_at || '')));
      setMcpServers(mcpRes || []);
      setAppTotal(appsRes.total || 0);
      setSessionTotal(sessionsRes.total || 0);
      setActiveAppCount((appsRes.items || []).filter(a => a.status === 'active').length);
      setActiveSessionCount((sessionsRes.items || []).filter(s => s.status === 'active').length);
    } catch (error) {
      console.error('Failed to load dashboard data:', error);
    } finally {
      setLoading(false);
    }
  };

  const stats: Record<string, number> = { appTotal, activeAppCount, sessionTotal, activeSessionCount };

  const appColumns = [
    { title: '应用名称', dataIndex: 'name', key: 'name', render: (name: string) => <span style={{ fontWeight: 500, color: 'var(--ac-fg)' }}>{name}</span> },
    {
      title: '状态', dataIndex: 'status', key: 'status', width: 90,
      render: (status: string) => (
        <Tag color={status === 'active' ? 'success' : 'default'} style={{ borderRadius: 4, fontSize: 12, margin: 0 }}>
          {status === 'active' ? '运行中' : '已停用'}
        </Tag>
      ),
    },
    { title: '模型', dataIndex: 'model', key: 'model', width: 90, render: (m: string) => <span style={{ color: 'var(--ac-fg-muted)' }}>{m}</span> },
    {
      title: '工具数', key: 'tools', width: 70,
      render: (_: any, record: App) => {
        const builtinCount = record.tools?.length || 0;
        const mcpToolCount = (record.mcp_servers || []).reduce((sum, sid) => {
          const server = mcpServers.find(s => s.id === sid);
          return sum + (server?.tools?.length || 0);
        }, 0);
        return <span className="ac-mono" style={{ color: 'var(--ac-fg)' }}>{builtinCount + mcpToolCount}</span>;
      },
    },
  ];

  const sessionColumns = [
    { title: '会话标题', dataIndex: 'title', key: 'title', render: (title: string) => <span style={{ fontWeight: 500, color: 'var(--ac-fg)' }}>{title || '未命名会话'}</span> },
    { title: '应用', dataIndex: 'app_id', key: 'app_id', render: (id: string) => <span style={{ color: 'var(--ac-fg-muted)' }}>{apps.find(a => a.id === id)?.name || id}</span> },
    {
      title: '状态', dataIndex: 'status', key: 'status', width: 80,
      render: (status: string) => (
        <Tag color={status === 'active' ? 'processing' : 'default'} style={{ borderRadius: 4, fontSize: 12, margin: 0 }}>
          {status === 'active' ? '活跃' : '已归档'}
        </Tag>
      ),
    },
    {
      title: '更新时间', dataIndex: 'updated_at', key: 'updated_at', width: 150,
      render: (time: string) => <span className="ac-mono" style={{ color: 'var(--ac-fg-muted)', fontSize: 12 }}>{time ? new Date(time).toLocaleString('zh-CN') : '-'}</span>,
    },
    {
      title: '操作', key: 'action', width: 80,
      render: (_: any, record: Session) => (
        <Button type="link" size="small" icon={<ArrowRightOutlined />} onClick={() => navigate(`/chat?session=${record.id}`)} style={{ padding: 0, height: 24 }}>
          进入
        </Button>
      ),
    },
  ];

  if (loading) {
    return (
      <div className="ac-loading">
        <Spin size="large" />
      </div>
    );
  }

  return (
    <div className="ac-page">
      {/* 统计卡 */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 'var(--ac-card-gap)' }}>
        {statCards.map((card) => (
          <div key={card.key} className="ac-stat ac-fade-in" style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
            <div className="ac-stat-icon">{card.icon}</div>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div className="ac-stat-label">{card.label}</div>
              <div className="ac-stat-value">{stats[card.key]}</div>
            </div>
          </div>
        ))}
      </div>

      {/* 表格区 */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 480px), 1fr))', gap: 'var(--ac-card-gap)' }}>
        {/* 最近应用 */}
        <div className="ac-card" style={{ overflow: 'hidden' }}>
          <div className="ac-card-head">
            <span className="ac-card-title">最近应用</span>
            <Button type="link" size="small" onClick={() => navigate('/apps')} style={{ padding: 0, height: 24 }}>
              查看全部
            </Button>
          </div>
          <Table
            columns={appColumns}
            dataSource={apps.slice(0, 5)}
            rowKey="id"
            pagination={false}
            size="small"
            style={{ padding: '0 4px' }}
          />
        </div>

        {/* 最近会话 */}
        <div className="ac-card" style={{ overflow: 'hidden' }}>
          <div className="ac-card-head">
            <span className="ac-card-title">最近会话</span>
            <Button type="link" size="small" onClick={() => navigate('/sessions')} style={{ padding: 0, height: 24 }}>
              查看全部
            </Button>
          </div>
          <Table
            columns={sessionColumns}
            dataSource={sessions.slice(0, 5)}
            rowKey="id"
            pagination={false}
            size="small"
            style={{ padding: '0 4px' }}
          />
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
