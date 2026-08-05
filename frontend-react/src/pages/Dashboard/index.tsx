import React, { useEffect, useState } from 'react';
import { Card, Row, Col, Statistic, Table, Tag } from 'antd';
import { 
  AppstoreOutlined, 
  MessageOutlined, 
  CheckCircleOutlined,
  ClockCircleOutlined
} from '@ant-design/icons';
import { appsApi } from '../../api/apps';
import { sessionsApi } from '../../api/sessions';
import type { App, Session } from '../../types';

const Dashboard: React.FC = () => {
  const [apps, setApps] = useState<App[]>([]);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [loading, setLoading] = useState(true);
  const [appTotal, setAppTotal] = useState(0);
  const [sessionTotal, setSessionTotal] = useState(0);
  const [activeAppCount, setActiveAppCount] = useState(0);
  const [activeSessionCount, setActiveSessionCount] = useState(0);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      setLoading(true);
      const [appsRes, sessionsRes] = await Promise.all([
        appsApi.list({ limit: 100 }),
        sessionsApi.list({ limit: 100 }),
      ]);
      setApps(appsRes.items || []);
      setSessions(sessionsRes.items || []);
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

  const appColumns = [
    {
      title: '应用名称',
      dataIndex: 'name',
      key: 'name',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: (status: string) => (
        <Tag color={status === 'active' ? 'success' : 'default'}>
          {status === 'active' ? '运行中' : '已停用'}
        </Tag>
      ),
    },
    {
      title: '模型',
      dataIndex: 'model',
      key: 'model',
    },
    {
      title: '工具数',
      dataIndex: 'tools',
      key: 'tools',
      render: (tools: string[]) => tools?.length || 0,
    },
  ];

  const sessionColumns = [
    {
      title: '会话标题',
      dataIndex: 'title',
      key: 'title',
      render: (title: string) => title || '未命名会话',
    },
    {
      title: '应用',
      dataIndex: 'app_id',
      key: 'app_id',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: (status: string) => (
        <Tag color={status === 'active' ? 'processing' : 'default'}>
          {status === 'active' ? '活跃' : '已归档'}
        </Tag>
      ),
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (time: string) => new Date(time).toLocaleString('zh-CN'),
    },
  ];

  return (
    <div>
      <Row gutter={[16, 16]}>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="应用总数"
              value={appTotal}
              prefix={<AppstoreOutlined />}
              valueStyle={{ color: '#1890ff' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="活跃应用"
              value={activeAppCount}
              prefix={<CheckCircleOutlined />}
              valueStyle={{ color: '#52c41a' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="会话总数"
              value={sessionTotal}
              prefix={<MessageOutlined />}
              valueStyle={{ color: '#722ed1' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="活跃会话"
              value={activeSessionCount}
              prefix={<ClockCircleOutlined />}
              valueStyle={{ color: '#faad14' }}
            />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 24 }}>
        <Col xs={24} lg={12}>
          <Card title="最近应用" bordered={false}>
            <Table
              columns={appColumns}
              dataSource={apps}
              rowKey="id"
              loading={loading}
              pagination={false}
              size="small"
            />
          </Card>
        </Col>
        <Col xs={24} lg={12}>
          <Card title="最近会话" bordered={false}>
            <Table
              columns={sessionColumns}
              dataSource={sessions}
              rowKey="id"
              loading={loading}
              pagination={false}
              size="small"
            />
          </Card>
        </Col>
      </Row>
    </div>
  );
};

export default Dashboard;
