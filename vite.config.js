import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { resolve } from 'path'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': resolve(__dirname, 'src')
    }
  },
  server: {
    port: 3000,
    open: true,
    proxy: {
      '/api-grad': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api-grad/, '/api'),
      },
      '/api-research': {
        target: 'http://127.0.0.1:8888',
        changeOrigin: true,
        // 科研系统路由挂在 /api/ 下，需去掉 /api-research 前缀
        rewrite: (path) => path.replace(/^\/api-research/, ''),
      },
      // 知识库/智能体服务（独立进程，不依赖任何子系统）
      '/kb': {
        target: 'http://127.0.0.1:8900',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/kb/, ''),
      },
      // 科研系统通过主门户同源代理嵌入，避免跨端口 iframe 被浏览器拦截。
      '/research-app': {
        target: 'http://127.0.0.1:8888',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/research-app/, ''),
        configure: (proxy) => {
          proxy.on('proxyRes', (response) => {
            // 科研 Django 服务默认发送 DENY；主门户代理后已是同源页面，可安全嵌入。
            delete response.headers['x-frame-options']
          })
        },
      },
      '/api': { target: 'http://127.0.0.1:8888', changeOrigin: true },
      '/static': { target: 'http://127.0.0.1:8888', changeOrigin: true },
      '/project': { target: 'http://127.0.0.1:8888', changeOrigin: true },
      '/fund': { target: 'http://127.0.0.1:8888', changeOrigin: true },
      '/achievement': { target: 'http://127.0.0.1:8888', changeOrigin: true },
      '/analysis': { target: 'http://127.0.0.1:8888', changeOrigin: true },
      '/dept': { target: 'http://127.0.0.1:8888', changeOrigin: true },
      '/search': { target: 'http://127.0.0.1:8888', changeOrigin: true },
    },
  }
})
