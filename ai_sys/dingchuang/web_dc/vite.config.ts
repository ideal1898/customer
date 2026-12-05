import { readFileSync } from 'node:fs'
import { fileURLToPath, URL } from 'node:url'
import vue from '@vitejs/plugin-vue'
import { defineConfig, loadEnv } from 'vite'

// envDir 指向项目内 config/ 目录（可选，放前端专属 VITE_ 变量）；
// 系统级配置在 /home/ubuntu/sysconfig/dingchuang/.env（后端使用）。
const envDir = fileURLToPath(new URL('../config', import.meta.url))

// 构建信息注入前端，出问题时能确认页面跑的是哪一版
const pkg = JSON.parse(
  readFileSync(new URL('./package.json', import.meta.url), 'utf-8'),
) as { version?: string }
const buildTime = `${new Date().toISOString().slice(0, 16).replace('T', ' ')} UTC`

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, envDir, '')
  const proxyTarget = env.VITE_API_PROXY_TARGET || 'http://127.0.0.1:6910'
  const devPort = Number(env.FRONTEND_DEV_PORT || 5173)
  const previewPort = Number(env.FRONTEND_PREVIEW_PORT || 4173)

  // 开发(5173) 与预览(4173) 共用同一份代理配置
  const proxyConf = {
    '/api': {
      target: proxyTarget,
      changeOrigin: true,
    },
  }

  return {
    plugins: [vue()],
    envDir,
    define: {
      __APP_VERSION__: JSON.stringify(pkg.version || '0.0.0'),
      __BUILD_TIME__: JSON.stringify(buildTime),
    },
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url)),
      },
    },
    server: {
      host: '0.0.0.0',
      port: devPort,
      proxy: proxyConf,
    },
    preview: {
      host: '0.0.0.0',
      port: previewPort,
      proxy: proxyConf,
    },
  }
})
