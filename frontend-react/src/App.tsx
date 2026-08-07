import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { ConfigProvider } from 'antd';
import zhCN from 'antd/locale/zh_CN';
import Layout from './components/Layout';
import Dashboard from './pages/Dashboard';
import Apps from './pages/Apps';
import Sessions from './pages/Sessions';
import Chat from './pages/Chat';
import MCP from './pages/MCP';
import MCPDetail from './pages/MCP/Detail';
import Skills from './pages/Skills';
import Settings from './pages/Settings';

function App() {
  return (
    <ConfigProvider
      locale={zhCN}
      theme={{
        token: {
          // Google Brand Colors
          colorPrimary: '#1a73e8',
          colorLink: '#1a73e8',
          colorSuccess: '#188038',
          colorWarning: '#f9ab00',
          colorError: '#d93025',
          colorInfo: '#1a73e8',

          // Typography
          fontFamily: "'Google Sans', Roboto, 'Helvetica Neue', 'PingFang SC', 'Microsoft YaHei', Arial, sans-serif",
          fontSize: 14,
          fontSizeSM: 12,
          fontSizeLG: 16,
          fontSizeXL: 20,

          // Surfaces
          colorBgContainer: '#ffffff',
          colorBgLayout: '#f8f9fa',
          colorBgElevated: '#ffffff',
          colorBgSpotlight: '#202124',
          colorBorder: '#dadce0',
          colorBorderSecondary: '#e8eaed',
          colorSplit: '#e8eaed',

          // Text
          colorText: '#202124',
          colorTextSecondary: '#5f6368',
          colorTextTertiary: '#9aa0a6',
          colorTextQuaternary: '#bdc1c6',

          // Radius (Material Design)
          borderRadius: 4,
          borderRadiusLG: 8,
          borderRadiusSM: 4,

          // Shadows (Material elevation)
          boxShadow: '0 1px 2px 0 rgba(60,64,67,0.3), 0 1px 3px 1px rgba(60,64,67,0.15)',
          boxShadowSecondary: '0 1px 2px 0 rgba(60,64,67,0.3), 0 2px 6px 2px rgba(60,64,67,0.15)',

          // Motion
          motionDurationMid: '200ms',
          motionDurationSlow: '300ms',
          motionEaseInOut: 'cubic-bezier(0.4, 0, 0.2, 1)',
          motionEaseOut: 'cubic-bezier(0, 0, 0.2, 1)',

          // Control heights
          controlHeight: 36,
          controlHeightSM: 28,
          controlHeightLG: 40,

          // Spacing
          padding: 16,
          paddingSM: 12,
          paddingLG: 24,
          paddingXS: 8,
          margin: 16,
          marginSM: 12,
          marginLG: 24,
          marginXS: 8,
        },
        components: {
          Button: {
            borderRadius: 4,
            controlHeight: 36,
            controlHeightSM: 28,
            controlHeightLG: 40,
            fontWeight: 500,
            primaryShadow: 'none',
            defaultShadow: 'none',
            dangerShadow: 'none',
          },
          Card: {
            borderRadiusLG: 12,
            boxShadowTertiary: '0 1px 2px 0 rgba(60,64,67,0.3), 0 1px 3px 1px rgba(60,64,67,0.15)',
            headerFontSize: 16,
            headerFontSizeSM: 14,
            paddingLG: 24,
          },
          Table: {
            headerBg: '#f8f9fa',
            headerColor: '#5f6368',
            headerSplitColor: 'transparent',
            rowHoverBg: '#f1f3f4',
            borderColor: '#e8eaed',
            cellPaddingBlock: 12,
            cellPaddingInline: 16,
            cellFontSize: 14,
            headerBorderRadius: 8,
            footerBg: '#f8f9fa',
          },
          Input: {
            controlHeight: 36,
            borderRadius: 4,
            activeBorderColor: '#1a73e8',
            hoverBorderColor: '#174ea6',
            activeShadow: '0 0 0 2px rgba(26, 115, 232, 0.12)',
          },
          Select: {
            controlHeight: 36,
            borderRadius: 4,
            optionSelectedBg: '#e8f0fe',
            optionActiveBg: '#f1f3f4',
          },
          Modal: {
            borderRadiusLG: 12,
            titleFontSize: 18,
            headerBg: '#ffffff',
            contentBg: '#ffffff',
          },
          Tag: {
            borderRadiusSM: 4,
            defaultBg: '#f1f3f4',
          },
          Menu: {
            itemBg: 'transparent',
            itemColor: '#5f6368',
            itemHoverBg: '#f1f3f4',
            itemHoverColor: '#202124',
            itemSelectedBg: '#e8f0fe',
            itemSelectedColor: '#1a73e8',
            itemBorderRadius: 8,
            itemMarginInline: 8,
            itemPaddingInline: 12,
            iconSize: 20,
            collapsedIconSize: 20,
          },
          Tabs: {
            itemSelectedColor: '#1a73e8',
            itemHoverColor: '#174ea6',
            inkBarColor: '#1a73e8',
            titleFontSize: 14,
          },
          Descriptions: {
            titleColor: '#5f6368',
            contentColor: '#202124',
            borderRadiusLG: 8,
          },
          Collapse: {
            borderRadiusLG: 8,
            headerBg: '#f8f9fa',
            contentPadding: 16,
          },
          Statistic: {
            titleFontSize: 13,
            contentFontSize: 28,
          },
          Form: {
            labelFontSize: 14,
            labelColor: '#202124',
            labelRequiredMarkColor: '#d93025',
            itemMarginBottom: 20,
          },
          Switch: {
            colorPrimary: '#1a73e8',
            colorPrimaryHover: '#174ea6',
          },
          Tooltip: {
            borderRadius: 4,
            colorBgSpotlight: '#202124',
            colorTextLightSolid: '#ffffff',
          },
          Message: {
            borderRadiusLG: 8,
          },
          Pagination: {
            borderRadius: 4,
          },
        },
      }}
    >
      <BrowserRouter>
        <Layout>
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/apps" element={<Apps />} />
            <Route path="/sessions" element={<Sessions />} />
            <Route path="/chat" element={<Chat />} />
            <Route path="/mcp" element={<MCP />} />
            <Route path="/mcp/:serverId" element={<MCPDetail />} />
            <Route path="/skills" element={<Skills />} />
            <Route path="/settings" element={<Settings />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Layout>
      </BrowserRouter>
    </ConfigProvider>
  );
}

export default App;
