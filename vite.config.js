import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'
import { resolve } from 'path'

// 仅对主门户同源代理返回的科研页面响应移除 iframe 嵌入限制；
// 不修改科研 Django 的全局安全设置（直接访问 8888 时保护保持不变）。
const stripFrameAncestors = (proxy) => {
  proxy.on('proxyRes', (response) => {
    delete response.headers['x-frame-options']
    const csp = response.headers['content-security-policy']
    if (typeof csp === 'string' && /frame-ancestors/i.test(csp)) {
      response.headers['content-security-policy'] = csp
        .split(';')
        .filter((part) => !/^\s*frame-ancestors\b/i.test(part))
        .join(';')
    }
  })
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const teachingApiTarget = env.VITE_TEACHING_API_TARGET || 'http://127.0.0.1:8000'
  const hrApiTarget = env.VITE_HR_API_TARGET || 'http://127.0.0.1:3002'
  const researchTarget = env.VITE_RESEARCH_API_TARGET || 'http://127.0.0.1:8888'
  const graduateApiTarget = env.VITE_GRADUATE_API_TARGET || 'http://127.0.0.1:8000'

  const researchHtmlProxy = {
    target: researchTarget,
    changeOrigin: true,
    configure: stripFrameAncestors,
  }
  const researchEmbedProxy = {
    target: researchTarget,
    changeOrigin: true,
    rewrite: (path) => path.replace(/^\/research-app/, ''),
    configure: stripFrameAncestors,
  }
  const researchApiProxy = {
    target: researchTarget,
    changeOrigin: true,
    rewrite: (path) => path.replace(/^\/api-research/, ''),
    configure: stripFrameAncestors,
  }

  return {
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
          target: graduateApiTarget,
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/api-grad/, '/api'),
        },
        '/api-research': researchApiProxy,
        // 教学系统接口代理：/api-teaching/... -> <教学后端>/...
        '/api-teaching': {
          target: teachingApiTarget,
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/api-teaching/, ''),
        },
        // 人事系统接口代理：/api-hr/... -> <人事后端>/...
        '/api-hr': {
          target: hrApiTarget,
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/api-hr/, ''),
        },
        // 知识库/智能体服务（独立进程，不依赖任何子系统）
        '/kb': {
          target: 'http://127.0.0.1:8900',
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/kb/, ''),
        },
        // 科研系统统一嵌入入口：/research-app/... -> 科研系统根路径
        '/research-app': researchEmbedProxy,
        // 科研系统内部页面（含详情页与静态资源、接口），主门户同源代理
        '/project-detail': researchHtmlProxy,
        '/project': researchHtmlProxy,
        '/achievement-detail': researchHtmlProxy,
        '/achievement': researchHtmlProxy,
        '/fund': researchHtmlProxy,
        '/analysis': researchHtmlProxy,
        '/dept': researchHtmlProxy,
        '/research-query': researchHtmlProxy,
        '/real-research': researchHtmlProxy,
        '/search': researchHtmlProxy,
        '/static': researchHtmlProxy,
        '/api': researchHtmlProxy,
      },
    }
  }
})
