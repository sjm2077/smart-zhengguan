# 政管学院本科教学演示（Windows）
本版教学源码位于 `teaching/sppa-ug-20261221` 分支的 `教学系统` 目录。独立演示只需完成前两步。联调主门户时还需要在同一台电脑上运行含 dev/sjm 新版门户代码的项目。若整合分支已含两者，下载该整合分支即可。ZIP 请先完整解压。

1. 启动器优先使用已创建的独立演示环境。若没有，启动器会离线检查 `frontend/backend/.venv` 的 Python 版本（3.11 及以上）和 `backend/requirements-show.in` 列出的依赖。检查通过后复用解释器，不修改项目依赖。若项目环境缺失或不兼容，需安装支持 `py -3.11` 的 Python 3.11，启动器会创建演示环境并联网安装依赖。首次构建前端还需 Node.js 22.12+ 和 npm。门户补丁需要 Git。
2. 双击 教学系统/frontend/StartTeaching.cmd。第一次 npm ci 会重建本目录 node_modules，建议用全新解压的工作目录。保持窗口打开，等待 READY。每次登录用 sppa_demo 和该窗口当次显示的临时密码。不要将密码投屏。打开 http://127.0.0.1:5174/ 登录，教学分析切换到“合成演示”。端口冲突先检查占用，研究生后端请单独用 8001。
3. 只在尚未适配教学接口的新版门户应用补丁。在有门户 src、vite.config.js 的根目录运行
```powershell
$p = (Resolve-Path '.\教学系统\frontend\portal-teaching.patch').Path
git apply --check $p
if ($LASTEXITCODE -eq 0) { git apply $p }
```
若教学与门户分开解压，将 $p 改为教学补丁绝对路径。旧 A2 已应用则跳过。补丁基于 dev/sjm，检查失败不要覆盖其他人修改，git apply --reverse --check $p 成功表示已应用。此补丁仅修改本机门户，需 A 自行决定是否提交。
4. 核对门户根目录 .env.development.local，保留其他变量
```ini
VITE_TEACHING_URL=http://127.0.0.1:5174/
VITE_TEACHING_API_BASE=/api-teaching
VITE_TEACHING_API_TARGET=http://127.0.0.1:8000
```
根目录 vite.config.js 应将 /api-teaching 前缀去掉后转发给 8000。若 /api-grad 仍指向 8000，仅将其 target 改为研究生后端 8001。安装门户自身依赖，随后在门户根目录 npm.cmd run dev -- --host 127.0.0.1 --port 3000 --strictPort。不要直接打开 dist/index.html。
5. 新窗口从门户根目录执行 py -3.11 -X utf8 ".\教学系统\frontend\backend\check_teaching.py"。PROXY OK 后实际进入教学管理，独立登录，搜索“公共行政学”，打开本科通知。若目录缺失，教学演示模式使用公开课程和通知摘选，不含师生名册，教师目录未提供时为 null。预警未接入、工号未核验 404 属于预期。门户正式统计不得使用演示业务数。
6. 教学演示使用独立模拟 SQLite，仅包含政管学院本科业务样本。示例包含 139 个合成学生、10 位模拟教师、30 个教学班和 120 组评教。不会迁移个人 MySQL、备忘、密码、真实学生资料或模型，外部大模型和模型回放不属于此演示。公开资料与模拟业务分开。数据及 Python 环境保留在 %LOCALAPPDATA%\SPPA_Undergrad_Show_v3，不上传。请勿在演示库录入真实信息。教学窗口 Ctrl+C 退出。更新源码后在 frontend 运行 .\StartTeaching.cmd rebuild。常规 manage.py 启动仍使用原 MySQL 配置。
