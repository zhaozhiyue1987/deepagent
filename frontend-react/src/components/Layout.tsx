import React, { useState } from 'react';
import { Layout as AntLayout, Menu } from 'antd';
import { 
  DashboardOutlined, 
  AppstoreOutlined, 
  MessageOutlined, 
  ApiOutlined, 
  ThunderboltOutlined,
  RobotOutlined,
  SettingOutlined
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
    {
      key: '/',
      icon: <DashboardOutlined />,
      label: '仪表盘',
    },
    {
      key: '/apps',
      icon: <AppstoreOutlined />,
      label: '应用管理',
    },
    {
      key: '/sessions',
      icon: <MessageOutlined />,
      label: '会话管理',
    },
    {
      key: '/chat',
      icon: <RobotOutlined />,
      label: '智能对话',
    },
    {
      key: '/mcp',
      icon: <ApiOutlined />,
      label: 'MCP 服务',
    },
    {
      key: '/skills',
      icon: <ThunderboltOutlined />,
      label: '技能管理',
    },
    {
      key: '/settings',
      icon: <SettingOutlined />,
      label: '系统设置',
    },
  ];

  const handleMenuClick = ({ key }: { key: string }) => {
    navigate(key);
  };

  return (
    <AntLayout style={{ minHeight: '100vh', overflow: 'hidden' }}>
      <Sider 
        collapsible 
        collapsed={collapsed} 
        onCollapse={setCollapsed}
        theme="light"
        style={{
          boxShadow: '2px 0 8px rgba(0,0,0,0.05)',
          overflow: 'auto',
          height: '100vh',
          position: 'fixed',
          left: 0,
          top: 0,
          bottom: 0,
        }}
      >
        <div style={{ 
          height: 64, 
          display: 'flex', 
          alignItems: 'center', 
          justifyContent: 'center',
          borderBottom: '1px solid #f0f0f0',
          padding: '0 16px'
        }}>
          <RobotOutlined style={{ fontSize: 24, color: '#1890ff' }} />
          {!collapsed && (
            <span style={{ 
              marginLeft: 12, 
              fontSize: 18, 
              fontWeight: 600,
              color: '#1890ff'
            }}>
              DeepAgent
            </span>
          )}
        </div>
        <Menu
          mode="inline"
          selectedKeys={[location.pathname]}
          items={menuItems}
          onClick={handleMenuClick}
          style={{ borderRight: 0 }}
        />
      </Sider>
      <AntLayout style={{ marginLeft: collapsed ? 80 : 200, transition: 'margin-left 0.2s' }}>
        <Header style={{ 
          background: '#fff', 
          padding: '0 24px',
          boxShadow: '0 2px 8px rgba(0,0,0,0.05)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          position: 'sticky',
          top: 0,
          zIndex: 10,
        }}>
          <div style={{ fontSize: 16, fontWeight: 500 }}>
            {menuItems.find(item => item.key === location.pathname)?.label || 'DeepAgent'}
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
            <span style={{ color: '#666' }}>管理员</span>
          </div>
        </Header>
        <Content style={{ 
          margin: 16, 
          padding: 16, 
          background: '#fff', 
          borderRadius: 8,
          overflow: 'auto',
          maxHeight: 'calc(100vh - 96px)',
        }}>
          {children}
        </Content>
      </AntLayout>
    </AntLayout>
  );
};

export default Layout;
