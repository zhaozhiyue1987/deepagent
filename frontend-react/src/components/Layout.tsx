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
    { key: '/', icon: <DashboardOutlined />, label: '仪表盘' },
    { key: '/apps', icon: <AppstoreOutlined />, label: '应用管理' },
    { key: '/sessions', icon: <MessageOutlined />, label: '会话管理' },
    { key: '/chat', icon: <RobotOutlined />, label: '智能对话' },
    { key: '/mcp', icon: <ApiOutlined />, label: 'MCP 服务' },
    { key: '/skills', icon: <ThunderboltOutlined />, label: '技能管理' },
    { key: '/settings', icon: <SettingOutlined />, label: '系统设置' },
  ];

  const currentLabel = menuItems.find(i => i.key === location.pathname)?.label || 'DeepAgent';

  return (
    <AntLayout style={{ minHeight: '100vh' }}>
      {/* Sidebar */}
      <Sider
        collapsible
        collapsed={collapsed}
        onCollapse={setCollapsed}
        trigger={null}
        width={256}
        collapsedWidth={72}
        theme="light"
        style={{
          background: '#ffffff',
          borderRight: '1px solid var(--md-border-light)',
          position: 'fixed',
          left: 0,
          top: 0,
          bottom: 0,
          zIndex: 100,
          overflow: 'hidden',
          transition: 'width var(--md-duration-long) var(--md-easing-standard)',
        }}
      >
        {/* Logo area */}
        <div
          className="md-state-layer"
          style={{
            height: 64,
            display: 'flex',
            alignItems: 'center',
            padding: collapsed ? '0 16px' : '0 20px',
            borderBottom: '1px solid var(--md-border-light)',
            gap: 12,
            cursor: 'pointer',
            transition: 'padding var(--md-duration-medium) var(--md-easing-standard)',
          }}
          onClick={() => navigate('/')}
        >
          <div
            style={{
              width: 36,
              height: 36,
              borderRadius: 8,
              background: 'linear-gradient(135deg, #1a73e8 0%, #4285f4 100%)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              flexShrink: 0,
              transition: 'transform var(--md-duration-medium) var(--md-easing-standard)',
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.transform = 'scale(1.05)';
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.transform = 'scale(1)';
            }}
          >
            <RobotOutlined style={{ fontSize: 20, color: '#fff' }} />
          </div>
          {!collapsed && (
            <span
              style={{
                fontSize: 18,
                fontWeight: 500,
                color: 'var(--md-text-primary)',
                letterSpacing: '-0.025em',
                whiteSpace: 'nowrap',
                overflow: 'hidden',
                transition: 'opacity var(--md-duration-medium), transform var(--md-duration-medium)',
              }}
            >
              DeepAgent
            </span>
          )}
        </div>

        {/* Navigation */}
        <div style={{ padding: '8px 0' }}>
          <Menu
            mode="inline"
            selectedKeys={[location.pathname]}
            items={menuItems}
            onClick={({ key }) => navigate(key)}
            style={{
              border: 'none',
              background: 'transparent',
            }}
          />
        </div>
      </Sider>

      {/* Main area */}
      <AntLayout
        style={{
          marginLeft: collapsed ? 72 : 256,
          transition: 'margin-left var(--md-duration-long) var(--md-easing-standard)',
          background: 'var(--md-bg-gray)',
        }}
      >
        {/* Header */}
        <Header
          style={{
            height: 64,
            lineHeight: '64px',
            background: '#ffffff',
            padding: '0 24px',
            borderBottom: '1px solid var(--md-border-light)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            position: 'sticky',
            top: 0,
            zIndex: 100,
            boxShadow: '0 1px 2px 0 rgba(60,64,67,0.3), 0 1px 3px 1px rgba(60,64,67,0.15)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <Tooltip title={collapsed ? '展开侧栏' : '收起侧栏'}>
              <button
                className="md-icon-button"
                onClick={() => setCollapsed(!collapsed)}
                style={{
                  color: 'var(--md-text-secondary)',
                  transition: 'all var(--md-duration-short) var(--md-easing-standard)',
                }}
                onMouseEnter={e => {
                  e.currentTarget.style.color = 'var(--md-text-primary)';
                }}
                onMouseLeave={e => {
                  e.currentTarget.style.color = 'var(--md-text-secondary)';
                }}
              >
                {collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
              </button>
            </Tooltip>
            <span
              style={{
                fontSize: 16,
                fontWeight: 500,
                color: 'var(--md-text-primary)',
                transition: 'all var(--md-duration-medium) var(--md-easing-standard)',
              }}
            >
              {currentLabel}
            </span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
            <div
              className="md-state-layer"
              style={{
                width: 40,
                height: 40,
                borderRadius: '50%',
                background: 'var(--md-blue-light)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontSize: 15,
                fontWeight: 500,
                color: 'var(--md-blue)',
                cursor: 'pointer',
                transition: 'all var(--md-duration-medium) var(--md-easing-standard)',
              }}
              onMouseEnter={e => {
                e.currentTarget.style.background = 'var(--md-blue-hover)';
                e.currentTarget.style.transform = 'scale(1.05)';
              }}
              onMouseLeave={e => {
                e.currentTarget.style.background = 'var(--md-blue-light)';
                e.currentTarget.style.transform = 'scale(1)';
              }}
            >
              A
            </div>
          </div>
        </Header>

        {/* Content */}
        <Content
          className="md-fade-in"
          style={{
            padding: 'var(--md-page-padding)',
            overflow: 'auto',
            minHeight: 'calc(100vh - 64px)',
            background: 'var(--md-bg-gray)',
          }}
        >
          {children}
        </Content>
      </AntLayout>
    </AntLayout>
  );
};

export default Layout;
