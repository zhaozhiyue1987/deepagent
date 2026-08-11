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
          // Agent Console v1.2 - 信号绿
          colorPrimary: '#15765A',
          colorLink: '#15765A',
          colorSuccess: '#34A853',
          colorWarning: '#D9852B',
          colorError: '#D9483F',
          colorInfo: '#3B7DF7',

          // Typography
          fontFamily:
            "-apple-system, BlinkMacSystemFont, 'SF Pro Text', 'Segoe UI', 'Inter', 'PingFang SC', 'Microsoft YaHei', system-ui, sans-serif",
          fontSize: 14,
          fontSizeSM: 12,
          fontSizeLG: 16,
          fontSizeXL: 20,

          // Surfaces
          colorBgContainer: '#FFFFFF',
          colorBgLayout: '#F5F6F8',
          colorBgElevated: '#FFFFFF',
          colorBgSpotlight: '#1A1D24',
          colorBorder: '#E4E6EA',
          colorBorderSecondary: '#F2F3F5',
          colorSplit: '#E4E6EA',

          // Text
          colorText: '#1A1D24',
          colorTextSecondary: '#5A5E67',
          colorTextTertiary: '#8C9098',
          colorTextQuaternary: '#C8CBD0',

          // Radius
          borderRadius: 6,
          borderRadiusLG: 10,
          borderRadiusSM: 4,

          // Shadow
          boxShadow: '0 1px 2px rgba(26,29,36,0.04)',
          boxShadowSecondary: '0 4px 12px rgba(26,29,36,0.08)',

          // Motion
          motionDurationMid: '150ms',
          motionDurationSlow: '200ms',
          motionEaseInOut: 'cubic-bezier(0.4, 0, 0.2, 1)',
          motionEaseOut: 'cubic-bezier(0, 0, 0.2, 1)',

          // Control
          controlHeight: 36,
          controlHeightSM: 28,
          controlHeightLG: 40,
          controlOutline: 'rgba(34, 166, 126, 0.28)',
          controlOutlineWidth: 3,

          // Spacing
          padding: 16,
          paddingSM: 12,
          paddingLG: 24,
          paddingXS: 8,
        },
        components: {
          Button: {
            borderRadius: 6,
            controlHeight: 36,
            controlHeightSM: 28,
            controlHeightLG: 40,
            fontWeight: 500,
            primaryShadow: 'none',
            defaultShadow: 'none',
            dangerShadow: 'none',
            defaultBorderColor: '#C8CBD0',
            defaultHoverBorderColor: '#22A67E',
            defaultHoverColor: '#15765A',
          },
          Card: {
            borderRadiusLG: 10,
            boxShadowTertiary: 'none',
            headerFontSize: 14,
            headerFontSizeSM: 13,
            paddingLG: 22,
            headerHeight: 48,
          },
          Table: {
            headerBg: '#F7F8FA',
            headerColor: '#5A5E67',
            headerSplitColor: 'transparent',
            rowHoverBg: '#F2F3F5',
            borderColor: '#E4E6EA',
            cellPaddingBlock: 12,
            cellPaddingInline: 16,
            cellFontSize: 13,
            headerBorderRadius: 10,
            footerBg: '#F7F8FA',
          },
          Input: {
            controlHeight: 36,
            borderRadius: 6,
            activeBorderColor: '#22A67E',
            hoverBorderColor: '#C8CBD0',
            activeShadow: '0 0 0 3px rgba(34, 166, 126, 0.28)',
          },
          Select: {
            controlHeight: 36,
            borderRadius: 6,
            optionSelectedBg: '#E6F7F0',
            optionActiveBg: '#F2F3F5',
          },
          Modal: {
            borderRadiusLG: 10,
            titleFontSize: 16,
            headerBg: '#FFFFFF',
            contentBg: '#FFFFFF',
          },
          Tag: {
            borderRadiusSM: 4,
            defaultBg: '#F2F3F5',
          },
          Menu: {
            itemBg: 'transparent',
            itemColor: '#5A5E67',
            itemHoverBg: '#F2F3F5',
            itemHoverColor: '#1A1D24',
            itemSelectedBg: '#E6F7F0',
            itemSelectedColor: '#15765A',
            itemBorderRadius: 6,
            itemMarginInline: 8,
            itemPaddingInline: 12,
            iconSize: 18,
            collapsedIconSize: 18,
          },
          Tabs: {
            itemSelectedColor: '#15765A',
            itemHoverColor: '#22A67E',
            inkBarColor: '#15765A',
            titleFontSize: 14,
          },
          Descriptions: {
            titleColor: '#5A5E67',
            contentColor: '#1A1D24',
            borderRadiusLG: 8,
          },
          Collapse: {
            borderRadiusLG: 8,
            headerBg: '#F7F8FA',
            contentPadding: 16,
          },
          Statistic: {
            titleFontSize: 13,
            contentFontSize: 28,
          },
          Form: {
            labelFontSize: 14,
            labelColor: '#1A1D24',
            labelRequiredMarkColor: '#D9483F',
            itemMarginBottom: 20,
          },
          Switch: {
            colorPrimary: '#15765A',
            colorPrimaryHover: '#22A67E',
          },
          Tooltip: {
            borderRadius: 4,
            colorBgSpotlight: '#1A1D24',
            colorTextLightSolid: '#FFFFFF',
          },
          Message: {
            borderRadiusLG: 8,
          },
          Pagination: {
            borderRadius: 4,
          },
          Radio: {
            colorPrimary: '#15765A',
            buttonSolidCheckedBg: '#15765A',
            buttonSolidCheckedColor: '#FFFFFF',
            buttonSolidCheckedHoverBg: '#126146',
          },
          Slider: {
            colorPrimary: '#15765A',
            colorPrimaryBorder: '#22A67E',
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
