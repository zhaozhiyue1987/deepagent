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
          // AI 网关门户 - 浅蓝品牌色
          colorPrimary: '#3B82F6',
          colorLink: '#3B82F6',
          colorSuccess: '#22C55E',
          colorWarning: '#F59E0B',
          colorError: '#EF4444',
          colorInfo: '#3B82F6',

          // Typography
          fontFamily:
            '"Noto Sans SC", system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
          fontSize: 14,
          fontSizeSM: 12,
          fontSizeLG: 16,
          fontSizeXL: 20,

          // Surfaces
          colorBgContainer: '#FFFFFF',
          colorBgLayout: '#FAFBFF',
          colorBgElevated: '#FFFFFF',
          colorBgSpotlight: '#0F172A',
          colorBorder: '#E6EBF5',
          colorBorderSecondary: '#F4F7FC',
          colorSplit: '#E6EBF5',

          // Text
          colorText: '#0F172A',
          colorTextSecondary: '#64748B',
          colorTextTertiary: '#94A3B8',
          colorTextQuaternary: '#CBD5E1',

          // Radius - 胶囊按钮 + 大圆角卡片
          borderRadius: 10,
          borderRadiusLG: 16,
          borderRadiusSM: 10,

          // Shadow
          boxShadow: '0 1px 3px rgba(0, 0, 0, 0.04), 0 4px 12px rgba(59, 130, 246, 0.06)',
          boxShadowSecondary: '0 2px 8px rgba(0, 0, 0, 0.06), 0 8px 24px rgba(59, 130, 246, 0.10)',

          // Motion
          motionDurationMid: '200ms',
          motionDurationSlow: '250ms',
          motionEaseInOut: 'cubic-bezier(0.4, 0, 0.2, 1)',
          motionEaseOut: 'cubic-bezier(0, 0, 0.2, 1)',

          // Control
          controlHeight: 36,
          controlHeightSM: 28,
          controlHeightLG: 40,
          controlOutline: 'rgba(59, 130, 246, 0.18)',
          controlOutlineWidth: 3,

          // Spacing
          padding: 16,
          paddingSM: 12,
          paddingLG: 24,
          paddingXS: 8,
        },
        components: {
          Button: {
            borderRadius: 9999,
            controlHeight: 36,
            controlHeightSM: 28,
            controlHeightLG: 40,
            fontWeight: 500,
            primaryShadow: '0 14px 36px -14px rgba(37, 99, 235, 0.45)',
            defaultShadow: 'none',
            dangerShadow: 'none',
            defaultBorderColor: '#CBD5E1',
            defaultHoverBorderColor: '#3B82F6',
            defaultHoverColor: '#3B82F6',
          },
          Card: {
            borderRadiusLG: 16,
            boxShadowTertiary: 'none',
            headerFontSize: 15,
            headerFontSizeSM: 13,
            paddingLG: 24,
            headerHeight: 50,
          },
          Table: {
            headerBg: '#F4F7FC',
            headerColor: '#64748B',
            headerSplitColor: 'transparent',
            rowHoverBg: '#F4F7FC',
            borderColor: '#E6EBF5',
            cellPaddingBlock: 12,
            cellPaddingInline: 16,
            cellFontSize: 13,
            headerBorderRadius: 16,
            footerBg: '#F4F7FC',
          },
          Input: {
            controlHeight: 36,
            borderRadius: 10,
            activeBorderColor: '#3B82F6',
            hoverBorderColor: '#CBD5E1',
            activeShadow: '0 0 0 3px rgba(59, 130, 246, 0.18)',
          },
          Select: {
            controlHeight: 36,
            borderRadius: 10,
            optionSelectedBg: '#E3F0FF',
            optionActiveBg: '#F4F7FC',
          },
          Modal: {
            borderRadiusLG: 16,
            titleFontSize: 16,
            headerBg: '#FFFFFF',
            contentBg: '#FFFFFF',
          },
          Tag: {
            borderRadiusSM: 9999,
            defaultBg: '#F4F7FC',
          },
          Menu: {
            itemBg: 'transparent',
            itemColor: '#64748B',
            itemHoverBg: '#F4F7FC',
            itemHoverColor: '#0F172A',
            itemSelectedBg: '#E3F0FF',
            itemSelectedColor: '#1D4ED8',
            itemBorderRadius: 10,
            itemMarginInline: 8,
            itemPaddingInline: 12,
            iconSize: 18,
            collapsedIconSize: 18,
          },
          Tabs: {
            itemSelectedColor: '#1D4ED8',
            itemHoverColor: '#3B82F6',
            inkBarColor: '#3B82F6',
            titleFontSize: 14,
          },
          Descriptions: {
            titleColor: '#64748B',
            contentColor: '#0F172A',
            borderRadiusLG: 10,
          },
          Collapse: {
            borderRadiusLG: 10,
            headerBg: '#F4F7FC',
            contentPadding: 16,
          },
          Statistic: {
            titleFontSize: 13,
            contentFontSize: 34,
          },
          Form: {
            labelFontSize: 14,
            labelColor: '#0F172A',
            labelRequiredMarkColor: '#EF4444',
            itemMarginBottom: 20,
          },
          Switch: {
            colorPrimary: '#3B82F6',
            colorPrimaryHover: '#2563EB',
          },
          Tooltip: {
            borderRadius: 6,
            colorBgSpotlight: '#0F172A',
            colorTextLightSolid: '#FFFFFF',
          },
          Message: {
            borderRadiusLG: 10,
          },
          Pagination: {
            borderRadius: 6,
          },
          Radio: {
            colorPrimary: '#3B82F6',
            buttonSolidCheckedBg: '#3B82F6',
            buttonSolidCheckedColor: '#FFFFFF',
            buttonSolidCheckedHoverBg: '#2563EB',
          },
          Slider: {
            colorPrimary: '#3B82F6',
            colorPrimaryBorder: '#3B82F6',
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
