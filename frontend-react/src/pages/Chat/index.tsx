import React, { useState, useRef, useEffect } from 'react';
import { Input, Button, Select, Space, message, List, Typography, Tag } from 'antd';
import { SendOutlined, RobotOutlined, UserOutlined, LoadingOutlined, PlusOutlined } from '@ant-design/icons';
import { useSearchParams } from 'react-router-dom';
import { chatApi, type StreamChunk } from '../../api/chat';
import { appsApi } from '../../api/apps';
import { sessionsApi } from '../../api/sessions';
import type { App, Message, Session } from '../../types';

const { TextArea } = Input;
const { Text } = Typography;

interface ChatMessage {
  role: 'user' | 'assistant' | 'system';
  content: string;
  reasoningContent?: string;
}

const Chat: React.FC = () => {
  const [searchParams] = useSearchParams();
  const sessionIdFromUrl = searchParams.get('session');

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputValue, setInputValue] = useState('');
  const [selectedApp, setSelectedApp] = useState<string>('');
  const [apps, setApps] = useState<App[]>([]);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [loading, setLoading] = useState(false);
  const [currentSessionId, setCurrentSessionId] = useState<string>(sessionIdFromUrl || '');
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const appFromUrl = searchParams.get('app');

  useEffect(() => {
    loadApps();
    if (sessionIdFromUrl) {
      // URL 指定了 session，直接加载该会话历史
      loadSessionHistory(sessionIdFromUrl);
    } else {
      // 未指定 session，默认加载最新一个会话及其历史记录
      loadLatestSession();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionIdFromUrl]);

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const loadApps = async () => {
    try {
      const res = await appsApi.list();
      setApps(res.items || []);
    } catch (error) {
      console.error('Failed to load apps:', error);
    }
  };

  // 加载会话列表（按 updated_at 降序）
  const loadSessions = async (appId?: string) => {
    try {
      const res = await sessionsApi.list({
        app_id: appId || undefined,
        status: 'active',
        limit: 50,
      });
      const list = res.items || [];
      // 前端兜底排序：按 updated_at 降序
      list.sort((a, b) => (b.updated_at || '').localeCompare(a.updated_at || ''));
      setSessions(list);
      return list;
    } catch (error) {
      console.error('Failed to load sessions:', error);
      setSessions([]);
      return [];
    }
  };

  // 加载最新一个会话（后端按 updated_at 降序返回，取第一个）
  const loadLatestSession = async () => {
    try {
      const list = await loadSessions(appFromUrl || undefined);
      if (list.length > 0) {
        const latest = list[0];
        await loadSessionHistory(latest.id);
      } else {
        // 没有历史会话，默认选中第一个应用（或 URL 指定的应用）
        const appsRes = await appsApi.list();
        setApps(appsRes.items || []);
        if (appFromUrl) {
          setSelectedApp(appFromUrl);
        } else if (appsRes.items?.length > 0) {
          setSelectedApp(appsRes.items[0].id);
        }
      }
    } catch (error) {
      console.error('Failed to load latest session:', error);
    }
  };

  const loadSessionHistory = async (sid: string) => {
    try {
      const session = await sessionsApi.get(sid);
      setSelectedApp(session.app_id);
      setCurrentSessionId(sid);
      // 加载该应用下的会话列表（用于切换会话下拉框）
      await loadSessions(session.app_id);
      const msgs = await sessionsApi.getMessages(sid);
      const chatMsgs: ChatMessage[] = msgs.map((m: Message) => ({
        role: m.role as 'user' | 'assistant' | 'system',
        content: m.content,
      }));
      setMessages(chatMsgs);
    } catch (error) {
      console.error('Failed to load session history:', error);
      setMessages([]);
    }
  };

  // 切换应用：重新加载该应用的会话列表，并默认选中最新会话
  const handleAppChange = async (appId: string) => {
    setSelectedApp(appId);
    setMessages([]);
    setCurrentSessionId('');
    const list = await loadSessions(appId);
    if (list.length > 0) {
      await loadSessionHistory(list[0].id);
    }
  };

  // 切换会话：加载对应会话历史
  const handleSessionChange = async (sid: string) => {
    if (!sid) {
      // 选择"新建会话"：清空当前消息和会话ID
      setMessages([]);
      setCurrentSessionId('');
      return;
    }
    await loadSessionHistory(sid);
  };

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  const handleSend = async () => {
    if (!inputValue.trim()) {
      message.warning('请输入消息内容');
      return;
    }

    if (!selectedApp) {
      message.warning('请选择应用');
      return;
    }

    const userMessage: ChatMessage = {
      role: 'user',
      content: inputValue,
    };

    const newMessages = [...messages, userMessage];
    setMessages(newMessages);
    setInputValue('');
    setLoading(true);

    // Add a placeholder assistant message for streaming
    setMessages([...newMessages, { role: 'assistant', content: '', reasoningContent: '' }]);

    try {
      const app = apps.find(a => a.id === selectedApp);
      const requestMessages = newMessages.map(m => ({ role: m.role, content: m.content }));

      await chatApi.sendStream(
        {
          model: app?.model || 'max01',
          messages: requestMessages,
          app_id: selectedApp,
          session_id: currentSessionId || undefined,
          stream: true,
        },
        (chunk: StreamChunk) => {
          setMessages((prev) => {
            const updated = [...prev];
            const last = updated[updated.length - 1];
            if (last && last.role === 'assistant') {
              if (chunk.isReasoning && chunk.reasoningContent) {
                updated[updated.length - 1] = {
                  ...last,
                  reasoningContent: (last.reasoningContent || '') + chunk.reasoningContent,
                };
              } else if (chunk.content) {
                updated[updated.length - 1] = {
                  ...last,
                  content: last.content + chunk.content,
                };
              }
            }
            return updated;
          });
        },
      );
    } catch (error) {
      message.error('发送失败，请重试');
      console.error('Chat error:', error);
      // Remove the placeholder assistant message on error
      setMessages((prev) => prev.filter((m, idx) => idx !== prev.length - 1 || m.content));
    } finally {
      setLoading(false);
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const renderAssistantContent = (msg: ChatMessage) => {
    const hasReasoning = !!msg.reasoningContent;
    const hasContent = !!msg.content;

    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {hasReasoning && (
          <div style={{
            padding: '8px 12px',
            borderRadius: 6,
            backgroundColor: '#f6ffed',
            border: '1px solid #b7eb8f',
            color: '#389e0d',
            fontSize: 13,
          }}>
            <Text strong style={{ color: '#389e0d', fontSize: 12 }}>思考过程</Text>
            <div style={{ whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>
              {msg.reasoningContent}
            </div>
          </div>
        )}
        {hasContent && (
          <div style={{ whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>
            {msg.content}
          </div>
        )}
        {!hasReasoning && !hasContent && loading && (
          <Text type="secondary"><LoadingOutlined /> 正在思考...</Text>
        )}
      </div>
    );
  };

  // 格式化会话选项标签：会话ID前8位 + 更新时间
  const formatSessionLabel = (s: Session) => {
    const sid = s.id.slice(0, 8);
    const updated = s.updated_at ? new Date(s.updated_at).toLocaleString('zh-CN', {
      month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
    }) : '';
    return `${sid} · ${updated}`;
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      <div style={{ marginBottom: 16 }}>
        <Space wrap>
          <Text strong>选择应用：</Text>
          <Select
            style={{ width: 200 }}
            placeholder="选择应用"
            value={selectedApp || undefined}
            onChange={handleAppChange}
          >
            {apps.map(app => (
              <Select.Option key={app.id} value={app.id}>
                {app.name}
              </Select.Option>
            ))}
          </Select>
          <Text strong>选择会话：</Text>
          <Select
            style={{ width: 280 }}
            placeholder="切换会话"
            value={currentSessionId || undefined}
            onChange={handleSessionChange}
            notFoundContent="暂无会话"
          >
            <Select.Option value="">
              <Space>
                <PlusOutlined />
                <Text type="secondary">新建会话</Text>
              </Space>
            </Select.Option>
            {sessions.map(s => (
              <Select.Option key={s.id} value={s.id}>
                {formatSessionLabel(s)}
              </Select.Option>
            ))}
          </Select>
          {currentSessionId && (
            <Tag color="blue">当前: {currentSessionId.slice(0, 12)}</Tag>
          )}
        </Space>
      </div>

      <div 
        style={{ 
          flex: 1, 
          overflow: 'auto', 
          padding: 24,
          border: '1px solid #f0f0f0',
          borderRadius: 8,
          marginBottom: 16,
        }}
      >
        {messages.length === 0 ? (
          <div style={{ textAlign: 'center', color: '#999', padding: 40 }}>
            暂无消息，开始对话吧
          </div>
        ) : (
          <List
            dataSource={messages}
            renderItem={(item) => (
              <List.Item style={{ border: 'none', padding: '8px 0' }}>
                <div style={{ 
                  display: 'flex', 
                  flexDirection: 'column',
                  width: '100%',
                  alignItems: item.role === 'user' ? 'flex-end' : 'flex-start'
                }}>
                  <Tag 
                    color={item.role === 'user' ? 'blue' : 'green'}
                    icon={item.role === 'user' ? <UserOutlined /> : <RobotOutlined />}
                  >
                    {item.role === 'user' ? '你' : 'AI'}
                  </Tag>
                  <div style={{
                    maxWidth: '80%',
                    padding: '12px 16px',
                    borderRadius: 8,
                    backgroundColor: item.role === 'user' ? '#1890ff' : '#f0f0f0',
                    color: item.role === 'user' ? '#fff' : '#000',
                    marginTop: 4,
                    wordBreak: 'break-word',
                  }}>
                    {item.role === 'user' ? item.content : renderAssistantContent(item)}
                  </div>
                </div>
              </List.Item>
            )}
          />
        )}
        <div ref={messagesEndRef} />
      </div>

      <div style={{ 
        borderTop: '1px solid #f0f0f0', 
        paddingTop: 16,
      }}>
        <Space.Compact style={{ width: '100%' }}>
          <TextArea
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder="输入消息，按 Enter 发送，Shift+Enter 换行"
            autoSize={{ minRows: 2, maxRows: 4 }}
            disabled={loading}
          />
          <Button
            type="primary"
            icon={<SendOutlined />}
            onClick={handleSend}
            loading={loading}
            style={{ height: 'auto' }}
          >
            发送
          </Button>
        </Space.Compact>
      </div>
    </div>
  );
};

export default Chat;
