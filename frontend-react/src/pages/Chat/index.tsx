import React, { useState, useRef, useEffect } from 'react';
import { Input, Button, Select, Space, message, List, Typography, Tag } from 'antd';
import { SendOutlined, RobotOutlined, UserOutlined } from '@ant-design/icons';
import { useSearchParams } from 'react-router-dom';
import { chatApi } from '../../api/chat';
import { appsApi } from '../../api/apps';
import { sessionsApi } from '../../api/sessions';
import type { App, Message } from '../../types';

const { TextArea } = Input;
const { Text } = Typography;

interface ChatMessage {
  role: 'user' | 'assistant' | 'system';
  content: string;
}

const Chat: React.FC = () => {
  const [searchParams] = useSearchParams();
  const sessionIdFromUrl = searchParams.get('session');

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputValue, setInputValue] = useState('');
  const [selectedApp, setSelectedApp] = useState<string>('');
  const [apps, setApps] = useState<App[]>([]);
  const [loading, setLoading] = useState(false);
  const [currentSessionId, setCurrentSessionId] = useState<string>(sessionIdFromUrl || '');
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    loadApps();
    if (sessionIdFromUrl) {
      loadSessionHistory(sessionIdFromUrl);
    }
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

  const loadSessionHistory = async (sid: string) => {
    try {
      const session = await sessionsApi.get(sid);
      setSelectedApp(session.app_id);
      setCurrentSessionId(sid);
      const msgs = await sessionsApi.getMessages(sid);
      const chatMsgs: ChatMessage[] = msgs.map((m: Message) => ({
        role: m.role as 'user' | 'assistant' | 'system',
        content: m.content,
      }));
      setMessages(chatMsgs);
    } catch (error) {
      console.error('Failed to load session history:', error);
    }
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

    try {
      const app = apps.find(a => a.id === selectedApp);
      const response = await chatApi.send({
        model: app?.model || 'max01',
        messages: newMessages,
        app_id: selectedApp,
        session_id: currentSessionId || undefined,
        stream: false,
      });

      const assistantMessage: ChatMessage = {
        role: 'assistant',
        content: response.choices[0]?.message?.content || '抱歉，我暂时无法回答。',
      };

      setMessages([...newMessages, assistantMessage]);

      // Save messages to session
      if (response.session_id) {
        setCurrentSessionId(response.session_id);
      }
    } catch (error) {
      message.error('发送失败，请重试');
      console.error('Chat error:', error);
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

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      <div style={{ marginBottom: 16 }}>
        <Space>
          <Text strong>选择应用：</Text>
          <Select
            style={{ width: 300 }}
            placeholder="选择应用"
            value={selectedApp}
            onChange={setSelectedApp}
          >
            {apps.map(app => (
              <Select.Option key={app.id} value={app.id}>
                {app.name}
              </Select.Option>
            ))}
          </Select>
          {currentSessionId && (
            <Tag color="blue">会话: {currentSessionId.slice(0, 8)}</Tag>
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
                    maxWidth: '70%',
                    padding: '12px 16px',
                    borderRadius: 8,
                    backgroundColor: item.role === 'user' ? '#1890ff' : '#f0f0f0',
                    color: item.role === 'user' ? '#fff' : '#000',
                    marginTop: 4,
                    wordBreak: 'break-word',
                  }}>
                    {item.content}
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
