"""Local Windows demo. The web root contains only built frontend assets."""
import hashlib
import mimetypes
import os
from pathlib import Path
import secrets
from socketserver import ThreadingMixIn
import subprocess
import sys
import threading
import webbrowser
from wsgiref.simple_server import make_server, WSGIServer

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / 'backend'
os.chdir(ROOT)
sys.path.insert(0, str(BACKEND))
os.environ.update(DJANGO_SETTINGS_MODULE='config.settings', DEBUG='False',
                  ZHENGGUAN_EDGE_HOME=str(ROOT / 'edge'), PREDICTION_EDGE_MODEL='4b',
                  PREDICTION_AGENT_ENABLED='False', PREDICTION_EXPOSE_DEBUG='False',
                  PREDICTION_LLM_PROVIDER='deepseek', PREDICTION_LLM_MODEL='deepseek-v4-pro',
                  PREDICTION_LLM_BASE_URL='https://api.deepseek.com', PREDICTION_LLM_API_STYLE='chat_completions',
                  PREDICTION_LLM_THINKING_TYPE='disabled', PREDICTION_LLM_MAX_RETRIES='1')
keyfile = ROOT / 'cloud-key.txt'
key = keyfile.read_text(encoding='utf-8-sig').strip() if keyfile.exists() else ''
os.environ.update(PREDICTION_LLM_API_KEY=key, PREDICTION_LLM_ENABLED=str(bool(key)),
                  PRIVACY_DEMO_ALLOW_CLOUD=str(bool(key)))
secret = ROOT / '.instance-secret'
if not secret.exists():
    secret.write_text(secrets.token_urlsafe(62), encoding='ascii')
os.environ['SECRET_KEY'] = secret.read_text(encoding='ascii')
print('正在校验本地 Qwen3 4B 权重…', flush=True)
weights = ROOT / 'edge/qwen4.gguf'
with weights.open('rb') as stream:
    if hashlib.file_digest(stream, 'sha256').hexdigest() != '7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5':
        raise SystemExit('模型文件损坏，请从原迁移包重新复制 edge 文件夹。')
try:
    gpu = subprocess.run(['nvidia-smi','--query-gpu=name','--format=csv,noheader'],
                         capture_output=True,timeout=5,check=True).stdout.strip()
except (OSError,subprocess.SubprocessError):
    gpu = b''
os.environ['ZHENGGUAN_CUDA'] = '1' if gpu and not (ROOT/'cpu-only.txt').exists() else '0'
print('推理方式：', '优先 CUDA，失败回退 CPU' if os.environ['ZHENGGUAN_CUDA']=='1' else 'CPU')
print('群体云端解读：', '已配置' if key else '关闭，离线模式')
from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
from django.conf import settings
from django.contrib.auth import get_user_model
from django.urls import re_path
from django.views.static import serve
# Windows registry entries can mislabel JavaScript modules as plain text.
mimetypes.add_type('text/javascript', '.js')
mimetypes.add_type('text/css', '.css')
from config.urls import urlpatterns
urlpatterns.append(re_path(r'^(?P<path>(?!api/|admin/).*)$',
    lambda request,path: serve(request, path or 'index.html', document_root=ROOT/'dist')))
class LocalServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True

def main():
    user_model = get_user_model()
    if not user_model.objects.filter(username='admin').exists():
        from getpass import getpass
        print('首次使用：请为本机演示账号 admin 设置密码。输入时屏幕不显示字符。')
        while True:
            value = getpass('密码（至少 10 位）：')
            if len(value)>=10 and value==getpass('再次输入：'):
                break
            print('密码过短或两次输入不一致，请重试。')
        user_model.objects.create_superuser(username='admin',password=value,role='admin')
    with make_server('127.0.0.1',0,application,server_class=LocalServer) as server:
        url = f'http://127.0.0.1:{server.server_port}/#/intelligent-prediction'
        print('登录账号 admin。请保留此窗口，按 Ctrl+C 停止服务。\n'+url,flush=True)
        threading.Timer(0.7,webbrowser.open,args=[url]).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

if __name__ == '__main__':
    main()
