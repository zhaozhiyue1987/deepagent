import React, { useState } from 'react';
import { Layout as AntLayout, Menu, Tooltip } from 'antd';
import {
  DashboardOutlined,
  AppstoreOutlined,
  MessageOutlined,
  ApiOutlined,
  ThunderboltOutlined,
  RobotOutlined,
  SettingOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
} from '@ant-design/icons';
import { useNavigate, useLocation } from 'react-router-dom';

const { Sider, Header, Content } = AntLayout;

interface LayoutProps {
  children: React.ReactNode;
}

const Layout: React.FC<LayoutProps> = ({ children }) => {
  const [collapsed, setCollapsed] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();

  const menuItems = [
    { key: '/', icon: <DashboardOutlined />, label: '工作台' },
    { key: '/apps', icon: <AppstoreOutlined />, label: '应用管理' },
    { key: '/sessions', icon: <MessageOutlined />, label: '会话管理' },
    { key: '/chat', icon: <RobotOutlined />, label: '智能对话' },
    { key: '/mcp', icon: <ApiOutlined />, label: 'MCP 服务' },
    { key: '/skills', icon: <ThunderboltOutlined />, label: '技能管理' },
    { key: '/settings', icon: <SettingOutlined />, label: '系统设置' },
  ];

  const currentLabel = menuItems.find(i => i.key === location.pathname)?.label || 'Agent Console';

  return (
    <AntLayout style={{ minHeight: '100vh' }}>
      {/* Sidebar */}
      <Sider
        collapsible
        collapsed={collapsed}
        onCollapse={setCollapsed}
        trigger={null}
        width={248}
        collapsedWidth={64}
        theme="light"
        style={{
          background: 'var(--ac-surface)',
          borderRight: '1px solid var(--ac-border)',
          position: 'fixed',
          left: 0,
          top: 0,
          bottom: 0,
          zIndex: 100,
          overflow: 'hidden',
          transition: 'width 200ms cubic-bezier(0.4, 0, 0.2, 1)',
        }}
      >
        {/* Logo area */}
        <div
          style={{
            height: 56,
            display: 'flex',
            alignItems: 'center',
            padding: collapsed ? '0 16px' : '0 18px',
            borderBottom: '1px solid var(--ac-border)',
            gap: 10,
            cursor: 'pointer',
            transition: 'padding 200ms cubic-bezier(0.4, 0, 0.2, 1)',
          }}
          onClick={() => navigate('/')}
        >
          <div
            style={{
              width: 30,
              height: 30,
              borderRadius: 8,
              background: 'linear-gradient(135deg, #2BBE92, #15765A)',
              display: 'grid',
              placeItems: 'center',
              flexShrink: 0,
              boxShadow: '0 4px 12px rgba(21, 118, 90, 0.22)',
            }}
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="2.4" strokeLinecap="round">
              <circle cx="12" cy="12" r="3.4" fill="#fff" stroke="none" />
              <path d="M12 3v5M12 16v5M3 12h5M16 12h5" />
            </svg>
          </div>
          {!collapsed && (
            <div style={{ display: 'flex', flexDirection: 'column', lineHeight: 1.2 }}>
              <span style={{ fontSize: 14, fontWeight: 600, color: 'var(--ac-fg)', letterSpacing: '-0.01em', whiteSpace: 'nowrap' }}>
                Agent Console
              </span>
              <span style={{ fontSize: 10, color: 'var(--ac-fg-faint)', letterSpacing: '0.1em', textTransform: 'uppercase', marginTop: 1 }}>
                智能体应用平台
              </span>
            </div>
          )}
        </div>

        {/* Navigation */}
        <div style={{ padding: '8px 0' }}>
          <Menu
            mode="inline"
            selectedKeys={[location.pathname]}
            items={menuItems}
            onClick={({ key }) => navigate(key)}
            style={{ border: 'none', background: 'transparent' }}
          />
        </div>
      </Sider>

      {/* Main area */}
      <AntLayout
        style={{
          marginLeft: collapsed ? 64 : 248,
          transition: 'margin-left 200ms cubic-bezier(0.4, 0, 0.2, 1)',
          background: 'var(--ac-bg)',
        }}
      >
        {/* Header */}
        <Header
          style={{
            height: 56,
            lineHeight: '56px',
            background: 'var(--ac-surface)',
            padding: '0 24px',
            borderBottom: '1px solid var(--ac-border)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            position: 'sticky',
            top: 0,
            zIndex: 99,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <Tooltip title={collapsed ? '展开侧栏' : '收起侧栏'}>
              <button
                onClick={() => setCollapsed(!collapsed)}
                style={{
                  width: 32,
                  height: 32,
                  border: 'none',
                  background: 'transparent',
                  cursor: 'pointer',
                  display: 'grid',
                  placeItems: 'center',
                  color: 'var(--ac-fg-muted)',
                  borderRadius: 6,
                  transition: 'all 150ms cubic-bezier(0.4, 0, 0.2, 1)',
                }}
                onMouseEnter={e => {
                  e.currentTarget.style.background = 'var(--ac-muted-bg)';
                  e.currentTarget.style.color = 'var(--ac-fg)';
                }}
                onMouseLeave={e => {
                  e.currentTarget.style.background = 'transparent';
                  e.currentTarget.style.color = 'var(--ac-fg-muted)';
                }}
              >
                {collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
              </button>
            </Tooltip>
            <span style={{ fontSize: 14, fontWeight: 600, color: 'var(--ac-fg)' }}>
              {currentLabel}
            </span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <div
              style={{
                width: 32,
                height: 32,
                borderRadius: 8,
                background: 'var(--ac-accent-bg)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontSize: 13,
                fontWeight: 600,
                color: 'var(--ac-accent-text)',
                cursor: 'pointer',
                transition: 'all 150ms cubic-bezier(0.4, 0, 0.2, 1)',
              }}
              onMouseEnter={e => {
                e.currentTarget.style.background = 'var(--ac-accent)';
                e.currentTarget.style.color = '#fff';
              }}
              onMouseLeave={e => {
                e.currentTarget.style.background = 'var(--ac-accent-bg)';
                e.currentTarget.style.color = 'var(--ac-accent-text)';
              }}
            >
              A
            </div>
          </div>
        </Header>

        {/* Content */}
        <Content
          className="ac-fade-in"
          style={{
            padding: 'var(--ac-page-padding)',
            overflow: 'auto',
            minHeight: 'calc(100vh - 56px)',
            background: 'var(--ac-bg)',
          }}
        >
          {children}
        </Content>
      </AntLayout>
    </AntLayout>
  );
};

export default Layout;
