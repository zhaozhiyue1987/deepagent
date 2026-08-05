import React, { useEffect, useState } from 'react';
import { Table, Button, Space, Tag, Modal, Form, Input, Select, message, Popconfirm, Card } from 'antd';
import { PlusOutlined, DeleteOutlined, InboxOutlined, MessageOutlined } from '@ant-design/icons';
import { useNavigate, useSearchParams } from 'react-router-dom';
import type { ColumnsType } from 'antd/es/table';
import { sessionsApi } from '../../api/sessions';
import { appsApi } from '../../api/apps';
import type { Session, App } from '../../types';

const Sessions: React.FC = () => {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [apps, setApps] = useState<App[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [filterAppId, setFilterAppId] = useState<string | undefined>(undefined);
  const [form] = Form.useForm();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  useEffect(() => {
    const appIdParam = searchParams.get('app_id');
    if (appIdParam) {
      setFilterAppId(appIdParam);
    }
    loadApps();
  }, []);

  useEffect(() => {
    loadSessions();
  }, [filterAppId]);

  const loadSessions = async () => {
    try {
      setLoading(true);
      const params: any = { limit: 100 };
      if (filterAppId) {
        params.app_id = filterAppId;
      }
      const res = await sessionsApi.list(params);
      setSessions(res.items || []);
    } catch (error) {
      message.error('加载会话列表失败');
    } finally {
      setLoading(false);
    }
  };

  const loadApps = async () => {
    try {
      const res = await appsApi.list({ limit: 100 });
      setApps(res.items || []);
    } catch (error) {
      console.error('Failed to load apps:', error);
    }
  };

  const handleCreate = async () => {
    try {
      const values = await form.validateFields();
      await sessionsApi.create(values);
      message.success('创建成功');
      setModalVisible(false);
      form.resetFields();
      loadSessions();
    } catch (error) {
      message.error('创建失败');
    }
  };

  const handleDelete = async (sessionId: string) => {
    try {
      await sessionsApi.delete(sessionId);
      message.success('删除成功');
      loadSessions();
    } catch (error) {
      message.error('删除失败');
    }
  };

  const handleArchive = async (sessionId: string) => {
    try {
      await sessionsApi.archive(sessionId);
      message.success('已归档');
      loadSessions();
    } catch (error) {
      message.error('归档失败');
    }
  };

  const columns: ColumnsType<Session> = [
    {
      title: '会话ID',
      dataIndex: 'id',
      key: 'id',
      width: 180,
      ellipsis: true,
    },
    {
      title: '标题',
      dataIndex: 'title',
      key: 'title',
      width: 150,
      render: (title: string) => title || '未命名会话',
    },
    {
      title: '应用',
      dataIndex: 'app_id',
      key: 'app_id',
      width: 120,
      render: (appId: string) => {
        const app = apps.find(a => a.id === appId);
        return app ? app.name : appId;
      },
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 100,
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
      width: 180,
      render: (time: string) => new Date(time).toLocaleString('zh-CN'),
    },
    {
      title: '操作',
      key: 'action',
      width: 220,
      fixed: 'right' as const,
      render: (_: any, record: Session) => (
        <Space size="small">
          <Button type="link" size="small" icon={<MessageOutlined />} onClick={() => navigate(`/chat?session=${record.id}`)}>
            进入
          </Button>
          {record.status === 'active' && (
            <Popconfirm title="确定归档此会话吗？" onConfirm={() => handleArchive(record.id)}>
              <Button type="link" size="small" icon={<InboxOutlined />}>归档</Button>
            </Popconfirm>
          )}
          <Popconfirm title="确定删除此会话吗？" onConfirm={() => handleDelete(record.id)}>
            <Button type="link" size="small" danger icon={<DeleteOutlined />}>删除</Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Card
        title="会话管理"
        extra={
          <Space>
            <Select
              allowClear
              placeholder="按应用筛选"
              style={{ width: 200 }}
              value={filterAppId}
              onChange={(val) => {
                setFilterAppId(val);
                if (val) {
                  setSearchParams({ app_id: val });
                } else {
                  setSearchParams({});
                }
              }}
              options={apps.map(a => ({ label: a.name, value: a.id }))}
            />
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setModalVisible(true)}>
              创建会话
            </Button>
          </Space>
        }
      >
        <Table
          columns={columns}
          dataSource={sessions}
          rowKey="id"
          loading={loading}
          scroll={{ x: 1000 }}
          pagination={{ pageSize: 10, showTotal: (t) => `共 ${t} 条` }}
        />
      </Card>

      <Modal
        title="创建会话"
        open={modalVisible}
        onOk={handleCreate}
        onCancel={() => { setModalVisible(false); form.resetFields(); }}
      >
        <Form form={form} layout="vertical">
          <Form.Item name="app_id" label="关联应用" rules={[{ required: true }]}>
            <Select placeholder="选择应用">
              {apps.map(app => (
                <Select.Option key={app.id} value={app.id}>{app.name}</Select.Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item name="user_id" label="用户ID">
            <Input placeholder="输入用户ID（可选）" />
          </Form.Item>
          <Form.Item name="title" label="会话标题">
            <Input placeholder="输入会话标题" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default Sessions;
