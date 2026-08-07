import React, { useState, useRef, useEffect } from 'react';
import { Input, Button, Select, Space, message, Typography, Tag } from 'antd';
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
  const inputRef = useRef<any>(null);

  const appFromUrl = searchParams.get('app');

  useEffect(() => {
    loadApps();
    if (sessionIdFromUrl) {
      loadSessionHistory(sessionIdFromUrl);
    } else {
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

  const loadSessions = async (appId?: string) => {
    try {
      const res = await sessionsApi.list({ app_id: appId || undefined, status: 'active', limit: 50 });
      const list = res.items || [];
      list.sort((a, b) => (b.updated_at || '').localeCompare(a.updated_at || ''));
      setSessions(list);
      return list;
    } catch (error) {
      console.error('Failed to load sessions:', error);
      setSessions([]);
      return [];
    }
  };

  const loadLatestSession = async () => {
    try {
      const list = await loadSessions(appFromUrl || undefined);
      if (list.length > 0) {
        const latest = list[0];
        await loadSessionHistory(latest.id);
      } else {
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

  const handleAppChange = async (appId: string) => {
    setSelectedApp(appId);
    setMessages([]);
    setCurrentSessionId('');
    const list = await loadSessions(appId);
    if (list.length > 0) {
      await loadSessionHistory(list[0].id);
    }
  };

  const handleSessionChange = async (sid: string) => {
    if (!sid) {
      setMessages([]);
      setCurrentSessionId('');
      setTimeout(() => inputRef.current?.focus(), 100);
      return;
    }
    await loadSessionHistory(sid);
  };

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  const handleSend = async () => {
    if (!inputValue.trim()) { message.warning('请输入消息内容'); return; }
    if (!selectedApp) { message.warning('请选择应用'); return; }

    const userMessage: ChatMessage = { role: 'user', content: inputValue };
    const newMessages = [...messages, userMessage];
    setMessages(newMessages);
    setInputValue('');
    setLoading(true);
    setMessages([...newMessages, { role: 'assistant', content: '', reasoningContent: '' }]);

    try {
      const app = apps.find(a => a.id === selectedApp);
      const requestMessages = newMessages.map(m => ({ role: m.role, content: m.content }));
      await chatApi.sendStream(
        { model: app?.model || 'max01', messages: requestMessages, app_id: selectedApp, session_id: currentSessionId || undefined, stream: true },
        (chunk: StreamChunk) => {
          setMessages((prev) => {
            const updated = [...prev];
            const last = updated[updated.length - 1];
            if (last && last.role === 'assistant') {
              if (chunk.isReasoning && chunk.reasoningContent) {
                updated[updated.length - 1] = { ...last, reasoningContent: (last.reasoningContent || '') + chunk.reasoningContent };
              } else if (chunk.content) {
                updated[updated.length - 1] = { ...last, content: last.content + chunk.content };
              }
            }
            return updated;
          });
        },
      );
    } catch (error) {
      message.error('发送失败，请重试');
      setMessages((prev) => prev.filter((m, idx) => idx !== prev.length - 1 || m.content));
    } finally {
      setLoading(false);
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSend(); }
  };

  const renderAssistantContent = (msg: ChatMessage) => {
    const hasReasoning = !!msg.reasoningContent;
    const hasContent = !!msg.content;
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {hasReasoning && (
          <div style={{
            padding: '10px 14px',
            borderRadius: 8,
            background: 'var(--md-green-light)',
            border: '1px solid rgba(24, 128, 56, 0.12)',
            fontSize: 13,
            lineHeight: 1.6,
          }}>
            <Text strong style={{ color: 'var(--md-green)', fontSize: 12, display: 'block', marginBottom: 4 }}>思考过程</Text>
            <div style={{ whiteSpace: 'pre-wrap', wordBreak: 'break-word', color: '#137333' }}>
              {msg.reasoningContent}
            </div>
          </div>
        )}
        {hasContent && (
          <div style={{ whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>{msg.content}</div>
        )}
        {!hasReasoning && !hasContent && loading && (
          <Text type="secondary"><LoadingOutlined /> 正在思考...</Text>
        )}
      </div>
    );
  };

  const formatSessionLabel = (s: Session) => {
    const sid = s.id.slice(0, 8);
    const updated = s.updated_at ? new Date(s.updated_at).toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }) : '';
    return `${sid} · ${updated}`;
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: 'calc(100vh - 64px - var(--md-page-padding) * 2)' }}>
      {/* Toolbar */}
      <div className="md-card" style={{ padding: '16px 24px', marginBottom: 'var(--md-card-gap)', display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
        <Text strong style={{ fontSize: 13, color: 'var(--md-text-secondary)' }}>应用</Text>
        <Select style={{ width: 180 }} placeholder="选择应用" value={selectedApp || undefined} onChange={handleAppChange}>
          {apps.map(app => <Select.Option key={app.id} value={app.id}>{app.name}</Select.Option>)}
        </Select>
        <div style={{ width: 1, height: 20, background: 'var(--md-border-light)', margin: '0 4px' }} />
        <Text strong style={{ fontSize: 13, color: 'var(--md-text-secondary)' }}>会话</Text>
        <Select style={{ width: 260 }} placeholder="切换会话" value={currentSessionId || undefined} onChange={handleSessionChange} notFoundContent="暂无会话">
          <Select.Option value="">
            <Space><PlusOutlined /><Text type="secondary">新建会话</Text></Space>
          </Select.Option>
          {sessions.map(s => <Select.Option key={s.id} value={s.id}>{formatSessionLabel(s)}</Select.Option>)}
        </Select>
        {currentSessionId && (
          <Tag color="blue" style={{ borderRadius: 4, fontSize: 12 }}>当前: {currentSessionId.slice(0, 12)}</Tag>
        )}
      </div>

      {/* Messages */}
      <div
        className="md-card"
        style={{ flex: 1, overflow: 'auto', padding: 24, marginBottom: 16 }}
      >
        {messages.length === 0 ? (
          <div style={{ textAlign: 'center', color: 'var(--md-text-disabled)', padding: '60px 0' }}>
            <RobotOutlined style={{ fontSize: 48, marginBottom: 16, opacity: 0.3 }} />
            <div style={{ fontSize: 15, fontWeight: 500 }}>暂无消息，开始对话吧</div>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            {messages.map((item, idx) => (
              <div
                key={idx}
                className="md-fade-in"
                style={{
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: item.role === 'user' ? 'flex-end' : 'flex-start',
                  maxWidth: '100%',
                  animationDelay: `${idx * 50}ms`,
                  animationFillMode: 'backwards',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 6 }}>
                  {item.role === 'assistant' && (
                    <div style={{ width: 28, height: 28, borderRadius: 8, background: 'var(--md-green-light)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                      <RobotOutlined style={{ fontSize: 16, color: 'var(--md-green)' }} />
                    </div>
                  )}
                  <Tag style={{ borderRadius: 6, fontSize: 12, margin: 0, fontWeight: 500 }} color={item.role === 'user' ? 'blue' : 'green'}>
                    {item.role === 'user' ? '你' : 'AI'}
                  </Tag>
                  {item.role === 'user' && (
                    <div style={{ width: 28, height: 28, borderRadius: 8, background: 'var(--md-blue-light)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                      <UserOutlined style={{ fontSize: 16, color: 'var(--md-blue)' }} />
                    </div>
                  )}
                </div>
                <div style={{
                  maxWidth: '80%',
                  padding: '14px 18px',
                  borderRadius: 16,
                  borderTopLeftRadius: item.role === 'user' ? 16 : 4,
                  borderTopRightRadius: item.role === 'user' ? 4 : 16,
                  background: item.role === 'user' ? 'var(--md-blue)' : 'var(--md-bg-gray)',
                  color: item.role === 'user' ? '#fff' : 'var(--md-text-primary)',
                  fontSize: 14,
                  lineHeight: 1.625,
                  wordBreak: 'break-word',
                  transition: 'all var(--md-duration-medium) var(--md-easing-standard)',
                }}>
                  {item.role === 'user' ? item.content : renderAssistantContent(item)}
                </div>
              </div>
            ))}
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <div className="md-card" style={{ padding: '20px 24px' }}>
        <div style={{ display: 'flex', gap: 16, alignItems: 'flex-end' }}>
          <TextArea
            ref={inputRef}
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder="输入消息，按 Enter 发送，Shift+Enter 换行"
            autoSize={{ minRows: 3, maxRows: 6 }}
            disabled={loading}
            style={{ flex: 1, borderRadius: 8, fontSize: 15, padding: '12px 16px' }}
          />
          <Button
            type="primary"
            icon={<SendOutlined />}
            onClick={handleSend}
            loading={loading}
            style={{ height: 48, minWidth: 96, borderRadius: 8, fontSize: 15 }}
          >
            发送
          </Button>
        </div>
      </div>
    </div>
  );
};

export default Chat;
