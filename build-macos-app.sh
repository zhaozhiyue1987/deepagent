#!/bin/bash
# 将 PyInstaller 产出的单文件可执行封装为 macOS .app 应用包
# 使用方式：在 pyinstaller 构建完成后执行 ./build-macos-app.sh

set -e

PROJECT_ROOT="$(cd "$(dirname "$0")" && pwd)"
APP_NAME="DeepAgent"
APP_DIR="$PROJECT_ROOT/dist/${APP_NAME}.app"
EXE_FILE="$PROJECT_ROOT/dist/deepagent"

if [ ! -f "$EXE_FILE" ]; then
  echo "错误：找不到 $EXE_FILE，请先执行 pyinstaller 构建"
  exit 1
fi

echo "正在创建 .app 包..."

# 清理旧的 .app
rm -rf "$APP_DIR"

# 创建标准 .app 目录结构
mkdir -p "$APP_DIR/Contents/MacOS"
mkdir -p "$APP_DIR/Contents/Resources"

# 复制可执行文件
cp "$EXE_FILE" "$APP_DIR/Contents/MacOS/deepagent"
chmod +x "$APP_DIR/Contents/MacOS/deepagent"

# 生成 Info.plist
cat > "$APP_DIR/Contents/Info.plist" << 'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key>
    <string>DeepAgent</string>
    <key>CFBundleDisplayName</key>
    <string>DeepAgent</string>
    <key>CFBundleIdentifier</key>
    <string>com.deepagent.app</string>
    <key>CFBundleVersion</key>
    <string>1.0.0</string>
    <key>CFBundleShortVersionString</key>
    <string>1.0.0</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleExecutable</key>
    <string>deepagent</string>
    <key>CFBundleInfoDictionaryVersion</key>
    <string>6.0</string>
    <key>LSMinimumSystemVersion</key>
    <string>10.14</string>
    <key>NSHighResolutionCapable</key>
    <true/>
    <key>LSUIElement</key>
    <false/>
</dict>
</plist>
PLIST

# 复制 logo 作为应用图标（如果有 png 转 icns，这里直接用 png）
if [ -f "$PROJECT_ROOT/frontend-react/src/assets/logo.png" ]; then
  cp "$PROJECT_ROOT/frontend-react/src/assets/logo.png" "$APP_DIR/Contents/Resources/AppIcon.png"
fi

# ============ 代码签名 ============
# 默认使用 ad-hoc 签名（免费，无需开发者账号）
# 如需 Developer ID 签名，可设置环境变量：
#   CODE_SIGN_IDENTITY="Developer ID Application: 你的名字 (TEAMID)" ./build-macos-app.sh
if command -v codesign >/dev/null 2>&1; then
  IDENTITY="${CODE_SIGN_IDENTITY:--}"
  echo "签名身份: $IDENTITY"
  codesign --force --sign "$IDENTITY" "$APP_DIR"
  codesign --verify --verbose=2 "$APP_DIR"
  echo "✅ 签名验证通过"
else
  echo "⚠️ 未找到 codesign，跳过签名"
fi

echo "✅ .app 包创建完成: $APP_DIR"
echo ""
echo "双击运行: open \"$APP_DIR\""
echo ""
echo "注意：ad-hoc 签名仅在签名机器上受信任，分发给其他 Mac 时需右键 → 打开。"
