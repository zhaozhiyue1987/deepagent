import React, { useEffect, useState } from 'react';
import { Table, Tag, Button } from 'antd';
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
  { key: 'appTotal', label: '应用总数', icon: <AppstoreOutlined />, color: '#1a73e8', bg: '#e8f0fe' },
  { key: 'activeAppCount', label: '活跃应用', icon: <CheckCircleOutlined />, color: '#188038', bg: '#e6f4ea' },
  { key: 'sessionTotal', label: '会话总数', icon: <MessageOutlined />, color: '#9334e6', bg: '#f3e8fd' },
  { key: 'activeSessionCount', label: '活跃会话', icon: <ClockCircleOutlined />, color: '#f9ab00', bg: '#fef7e0' },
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
    { title: '应用名称', dataIndex: 'name', key: 'name', render: (name: string) => <span style={{ fontWeight: 500 }}>{name}</span> },
    {
      title: '状态', dataIndex: 'status', key: 'status',
      render: (status: string) => (
        <Tag color={status === 'active' ? 'success' : 'default'} style={{ borderRadius: 4, fontSize: 12 }}>
          {status === 'active' ? '运行中' : '已停用'}
        </Tag>
      ),
    },
    { title: '模型', dataIndex: 'model', key: 'model', render: (m: string) => <span style={{ color: 'var(--md-text-secondary)' }}>{m}</span> },
    {
      title: '工具数', key: 'tools',
      render: (_: any, record: App) => {
        const builtinCount = record.tools?.length || 0;
        const mcpToolCount = (record.mcp_servers || []).reduce((sum, sid) => {
          const server = mcpServers.find(s => s.id === sid);
          return sum + (server?.tools?.length || 0);
        }, 0);
        return <span className="md-tabular">{builtinCount + mcpToolCount}</span>;
      },
    },
  ];

  const sessionColumns = [
    { title: '会话标题', dataIndex: 'title', key: 'title', render: (title: string) => <span style={{ fontWeight: 500 }}>{title || '未命名会话'}</span> },
    { title: '应用', dataIndex: 'app_id', key: 'app_id', render: (id: string) => <span style={{ color: 'var(--md-text-secondary)' }}>{apps.find(a => a.id === id)?.name || id}</span> },
    {
      title: '状态', dataIndex: 'status', key: 'status',
      render: (status: string) => (
        <Tag color={status === 'active' ? 'processing' : 'default'} style={{ borderRadius: 4, fontSize: 12 }}>
          {status === 'active' ? '活跃' : '已归档'}
        </Tag>
      ),
    },
    {
      title: '创建时间', dataIndex: 'created_at', key: 'created_at',
      render: (time: string) => <span className="md-tabular" style={{ color: 'var(--md-text-secondary)', fontSize: 13 }}>{new Date(time).toLocaleString('zh-CN')}</span>,
    },
    {
      title: '操作', key: 'action', width: 100,
      render: (_: any, record: Session) => (
        <Button
          type="link"
          size="small"
          icon={<ArrowRightOutlined />}
          onClick={() => navigate(`/chat?session=${record.id}`)}
        >
          进入
        </Button>
      ),
    },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--md-card-gap)' }}>
      {/* Stat cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 'var(--md-card-gap)' }}>
        {statCards.map((card, idx) => (
          <div
            key={card.key}
            className="md-card md-card-interactive md-fade-in"
            style={{
              padding: '24px 28px',
              display: 'flex',
              alignItems: 'center',
              gap: 20,
              animationDelay: `${idx * 50}ms`,
              animationFillMode: 'backwards',
            }}
          >
            <div
              style={{
                width: 56,
                height: 56,
                borderRadius: 14,
                background: card.bg,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontSize: 26,
                color: card.color,
                flexShrink: 0,
                transition: 'transform var(--md-duration-medium) var(--md-easing-standard)',
              }}
            >
              {card.icon}
            </div>
            <div style={{ flex: 1 }}>
              <div style={{ fontSize: 14, color: 'var(--md-text-secondary)', fontWeight: 500, marginBottom: 8 }}>
                {card.label}
              </div>
              <div style={{ fontSize: 36, fontWeight: 600, color: 'var(--md-text-primary)', lineHeight: 1.2, fontVariantNumeric: 'tabular-nums' }}>
                {stats[card.key]}
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Tables */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 480px), 1fr))', gap: 'var(--md-card-gap)' }}>
        <div className="md-card" style={{ overflow: 'hidden' }}>
          <div style={{ padding: '20px 28px 16px', borderBottom: '1px solid var(--md-border-light)' }}>
            <span style={{ fontSize: 16, fontWeight: 500, color: 'var(--md-text-primary)' }}>最近应用</span>
          </div>
          <Table
            columns={appColumns}
            dataSource={apps.slice(0, 5)}
            rowKey="id"
            loading={loading}
            pagination={false}
            size="small"
            style={{ padding: '16px 20px' }}
          />
        </div>
        <div className="md-card" style={{ overflow: 'hidden' }}>
          <div style={{ padding: '20px 28px 16px', borderBottom: '1px solid var(--md-border-light)' }}>
            <span style={{ fontSize: 16, fontWeight: 500, color: 'var(--md-text-primary)' }}>最近会话</span>
          </div>
          <Table
            columns={sessionColumns}
            dataSource={sessions.slice(0, 5)}
            rowKey="id"
            loading={loading}
            pagination={false}
            size="small"
            style={{ padding: '16px 20px' }}
          />
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
