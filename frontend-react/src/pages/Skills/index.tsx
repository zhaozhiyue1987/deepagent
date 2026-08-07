import React, { useEffect, useState } from 'react';
import { Card, Table, Button, Space, Tag, Modal, Form, Input, Select, message, Popconfirm, Descriptions, Upload } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, EyeOutlined, UploadOutlined } from '@ant-design/icons';
import { skillsApi } from '../../api/skills';
import type { Skill, SkillCreateRequest } from '../../types';

const { TextArea } = Input;

const Skills: React.FC = () => {
  const [skills, setSkills] = useState<Skill[]>([]);
  const [loading, setLoading] = useState(false);
  const [uploadLoading, setUploadLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [detailVisible, setDetailVisible] = useState(false);
  const [editingSkill, setEditingSkill] = useState<Skill | null>(null);
  const [selectedSkill, setSelectedSkill] = useState<Skill | null>(null);
  const [uploadFileList, setUploadFileList] = useState<any[]>([]);
  const [form] = Form.useForm();

  useEffect(() => {
    loadSkills();
  }, []);

  const loadSkills = async () => {
    try {
      setLoading(true);
      const res = await skillsApi.list({ limit: 100 });
      setSkills(res.items || []);
    } catch (error) {
      message.error('加载技能列表失败');
    } finally {
      setLoading(false);
    }
  };

  const handleCreate = () => {
    setEditingSkill(null);
    form.resetFields();
    setModalVisible(true);
  };

  const handleEdit = (skill: Skill) => {
    setEditingSkill(skill);
    form.setFieldsValue({
      name: skill.name,
      description: skill.description,
      path: skill.path,
      tools: skill.tools,
      metadata: JSON.stringify(skill.metadata, null, 2),
    });
    setModalVisible(true);
  };

  const handleViewDetail = (skill: Skill) => {
    setSelectedSkill(skill);
    setDetailVisible(true);
  };

  const handleDelete = async (skillId: string) => {
    try {
      await skillsApi.delete(skillId);
      message.success('删除成功');
      loadSkills();
    } catch (error) {
      message.error('删除失败');
    }
  };

  const handleSubmit = async () => {
    try {
      const values = await form.validateFields();
      const metadata = values.metadata ? JSON.parse(values.metadata) : {};
      
      const skillData: SkillCreateRequest = {
        name: values.name,
        description: values.description,
        path: values.path,
        tools: values.tools || [],
        metadata,
      };

      if (editingSkill) {
        await skillsApi.update(editingSkill.id, skillData);
        message.success('更新成功');
      } else {
        await skillsApi.create(skillData);
        message.success('创建成功');
      }
      setModalVisible(false);
      loadSkills();
    } catch (error: any) {
      if (error.errorFields) {
        message.error('表单验证失败');
      } else {
        message.error('操作失败');
      }
    }
  };

  const handleUpload = async (options: any) => {
    const { file, onSuccess, onError } = options;
    try {
      setUploadLoading(true);
      await skillsApi.upload(file);
      message.success('技能包上传成功');
      setUploadFileList([]);
      loadSkills();
      onSuccess?.('ok');
    } catch (error: any) {
      message.error(error.message || '上传失败');
      onError?.(error);
    } finally {
      setUploadLoading(false);
    }
  };

  const columns = [
    {
      title: '技能名称',
      dataIndex: 'name',
      key: 'name',
    },
    {
      title: '描述',
      dataIndex: 'description',
      key: 'description',
      ellipsis: true,
    },
    {
      title: '路径',
      dataIndex: 'path',
      key: 'path',
      ellipsis: true,
    },
    {
      title: '工具数',
      dataIndex: 'tools',
      key: 'tools',
      render: (tools: string[]) => tools?.length || 0,
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (time: string) => new Date(time).toLocaleString('zh-CN'),
    },
    {
      title: '操作',
      key: 'action',
      render: (_: any, record: Skill) => (
        <Space size="small">
          <Button 
            type="link" 
            icon={<EyeOutlined />} 
            onClick={() => handleViewDetail(record)}
            style={{ borderRadius: 6, fontSize: 13 }}
          >
            查看
          </Button>
          <Button 
            type="link" 
            icon={<EditOutlined />} 
            onClick={() => handleEdit(record)}
            style={{ borderRadius: 6, fontSize: 13 }}
          >
            编辑
          </Button>
          <Popconfirm 
            title="确定删除此技能吗？" 
            onConfirm={() => handleDelete(record.id)}
            okText="删除"
            cancelText="取消"
            okButtonProps={{ danger: true }}
          >
            <Button 
              type="link" 
              danger 
              icon={<DeleteOutlined />}
              style={{ borderRadius: 6, fontSize: 13 }}
            >
              删除
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div className="md-card" style={{ overflow: 'hidden' }}>
        <div style={{ padding: '16px 24px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderBottom: '1px solid var(--md-border-light)', flexWrap: 'wrap', gap: 12 }}>
          <span style={{ fontSize: 16, fontWeight: 500, color: 'var(--md-text-primary)' }}>技能管理</span>
          <Space>
            <Upload
              customRequest={handleUpload}
              fileList={uploadFileList}
              onChange={({ fileList }) => setUploadFileList(fileList)}
              accept=".zip"
              showUploadList={false}
            >
              <Button 
                icon={<UploadOutlined />} 
                loading={uploadLoading} 
                className="md-button-outlined"
                style={{ borderRadius: 8 }}
              >
                上传离线包
              </Button>
            </Upload>
            <Button 
              type="primary" 
              icon={<PlusOutlined />} 
              onClick={handleCreate} 
              className="md-button-tonal"
              style={{ borderRadius: 8, height: 36, padding: '0 20px' }}
            >
              创建技能
            </Button>
          </Space>
        </div>
        <Table
          columns={columns}
          dataSource={skills}
          rowKey="id"
          loading={loading}
          pagination={{ pageSize: 10, showTotal: (t) => `共 ${t} 条` }}
          style={{ padding: '0 8px' }}
        />
      </div>

      <Modal
        title={editingSkill ? '编辑技能' : '创建技能'}
        open={modalVisible}
        onOk={handleSubmit}
        onCancel={() => setModalVisible(false)}
        width={600}
      >
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="技能名称" rules={[{ required: true, message: '请输入技能名称' }]}>
            <Input placeholder="输入技能名称" />
          </Form.Item>
          <Form.Item name="description" label="描述" rules={[{ required: true, message: '请输入描述' }]}>
            <TextArea placeholder="描述技能的功能" rows={3} />
          </Form.Item>
          <Form.Item name="path" label="文件路径" rules={[{ required: true, message: '请输入文件路径' }]}>
            <Input placeholder="例如: skills/customer-service/SKILL.md" />
          </Form.Item>
          <Form.Item name="tools" label="关联工具">
            <Select mode="tags" placeholder="输入工具名称，按回车添加" />
          </Form.Item>
          <Form.Item name="metadata" label="元数据 (JSON)">
            <TextArea 
              placeholder='{"version": "1.0.0", "author": "team"}' 
              rows={4} 
            />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="技能详情"
        open={detailVisible}
        onCancel={() => setDetailVisible(false)}
        footer={null}
        width={700}
      >
        {selectedSkill && (
          <div>
            <Descriptions bordered column={2} style={{ marginBottom: 24 }}>
              <Descriptions.Item label="技能ID">{selectedSkill.id}</Descriptions.Item>
              <Descriptions.Item label="名称">{selectedSkill.name}</Descriptions.Item>
              <Descriptions.Item label="路径" span={2}>{selectedSkill.path}</Descriptions.Item>
              <Descriptions.Item label="创建时间">
                {new Date(selectedSkill.created_at).toLocaleString('zh-CN')}
              </Descriptions.Item>
              <Descriptions.Item label="更新时间">
                {new Date(selectedSkill.updated_at).toLocaleString('zh-CN')}
              </Descriptions.Item>
              <Descriptions.Item label="描述" span={2}>{selectedSkill.description}</Descriptions.Item>
            </Descriptions>

            <Card title="关联工具" size="small" style={{ marginBottom: 16 }}>
              {selectedSkill.tools && selectedSkill.tools.length > 0 ? (
                <Space wrap>
                  {selectedSkill.tools.map((tool, index) => (
                    <Tag key={index} color="blue">{tool}</Tag>
                  ))}
                </Space>
              ) : (
                <div style={{ color: '#999' }}>暂无关联工具</div>
              )}
            </Card>

            <Card title="元数据" size="small">
              <pre style={{ 
                backgroundColor: '#f5f5f5', 
                padding: 12, 
                borderRadius: 4,
                overflow: 'auto',
                fontSize: 12,
              }}>
                {JSON.stringify(selectedSkill.metadata, null, 2)}
              </pre>
            </Card>
          </div>
        )}
      </Modal>
    </div>
  );
};

export default Skills;
