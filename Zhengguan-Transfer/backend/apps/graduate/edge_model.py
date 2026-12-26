"""Reuse offline model weights; isolate the context and deadline of every request."""
import atexit
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from threading import BoundedSemaphore, Timer
import time

from django.conf import settings

SLOTS = BoundedSemaphore(1)
UNSUPPORTED_OUTCOME = re.compile(
    r'未就业|失业|待就业|学分.{0,3}(不足|不够|未达标)|整体滞后|'
    r'(未|没|没有|缺乏).{0,4}指导|延期|延毕|推迟毕业'
)
MODELS = {
    '4b': ('Qwen3 4B', 'qwen4.gguf', 2497280256),
    '1.5b': ('Qwen2.5 1.5B', 'qwen.gguf', 1117320736),
}
RUNNER = Path(__file__).resolve().parents[2] / 'edge_inference.mjs'


def configuration():
    home = Path(os.getenv('ZHENGGUAN_EDGE_HOME') or
                Path(os.getenv('LOCALAPPDATA') or Path.home()) / 'ZhengguanEdge')
    bundled = home.parent / 'runtime' / 'node.exe'
    node = str(bundled) if bundled.is_file() else shutil.which('node')
    if not node or not RUNNER.is_file() or not (home / 'node_modules/node-llama-cpp/dist/index.js').is_file():
        return None
    choice = getattr(settings, 'PREDICTION_EDGE_MODEL', 'auto')
    for key, (name, filename, size) in MODELS.items():
        if choice not in ('auto', key):
            continue
        try:
            if (home / filename).stat().st_size == size:
                return home, node, key, name
        except OSError:
            continue
    return None


def model_name():
    config = configuration()
    return config[-1] if config else ''


def gpu_room(key):
    """Skip cold CUDA load under pressure. llama.cpp still chooses actual layers."""
    if not shutil.which('nvidia-smi'):
        return True
    try:
        result = subprocess.run(['nvidia-smi', '--query-gpu=memory.free', '--format=csv,noheader,nounits'],
                                capture_output=True, timeout=2, check=True,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        return int(result.stdout.splitlines()[0]) >= (3072 if key == '4b' else 1536)
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return True


class Worker:
    """Called only while holding SLOTS. A timed-out pipe is never reused."""
    proc = identity = idle = None

    def close(self):
        if self.idle:
            self.idle.cancel()
        p, self.proc = self.proc, None
        if p:
            if p.poll() is None:
                p.kill()
            p.wait()
            p.stdin.close()
            p.stdout.close()

    def expire(self, proc, token):
        with SLOTS:
            if self.proc is proc and self.idle is token:
                self.close()

    def run(self, config, cuda, data, timeout):
        home, node, key, _ = config
        identity = (home, node, key, cuda)
        if self.idle:
            self.idle.cancel()
        if self.identity != identity or self.proc is None or self.proc.poll() is not None:
            self.close()
            env = {k: v for k, v in os.environ.items() if k.upper() in {
                'PATH', 'SYSTEMROOT', 'TEMP', 'TMP', 'USERPROFILE', 'LOCALAPPDATA',
                'APPDATA', 'HOME', 'WINDIR', 'PROGRAMFILES', 'PROGRAMDATA', 'COMSPEC'}}
            self.proc = subprocess.Popen([node, str(RUNNER)], cwd=home,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                env={**env, 'ZHENGGUAN_CUDA': str(int(cuda))},
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            self.identity = identity
        proc = self.proc
        deadline = Timer(timeout, proc.kill)
        deadline.daemon = True
        deadline.start()
        try:
            proc.stdin.write(json.dumps(data).encode() + b'\n')
            proc.stdin.flush()
            result = json.loads(proc.stdout.readline())
            if not isinstance(result.get('answer'), str) or result.get('device') not in ('cuda', 'cpu'):
                raise ValueError('Invalid edge response')
        except Exception:
            self.close()
            raise
        finally:
            deadline.cancel()
            deadline.join()
        idle = Timer(120, lambda: self.expire(proc, idle))
        self.idle = idle
        idle.daemon = True
        idle.start()
        return result


worker = Worker()
atexit.register(worker.close)


def suggest(facts, question):
    config = configuration()
    if not config or not SLOTS.acquire(blocking=False):
        return '', ''
    _, node, key, name = config
    try:
        data = {'facts': facts[:650], 'question': question[:240], 'large': key == '4b'}
        gpu = os.getenv('ZHENGGUAN_CUDA') == '1'
        # Cap combined CUDA and CPU retries so contention cannot hold chat open
        # indefinitely. A failed model call still leaves the local rule intact.
        deadline = time.monotonic() + 70
        warm = worker.proc is not None and worker.proc.poll() is None
        if gpu and not warm and not gpu_room(key):
            return '', ''
        for cuda in ([True, False] if gpu else [False]):
            try:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired([node, str(RUNNER)], 70)
                result = worker.run(config, cuda, data, min(65 if cuda else 30, remaining))
                break
            except (OSError, ValueError, subprocess.SubprocessError):
                if not cuda:
                    raise
        name += ' · ' + result['device'].upper()
        answer = result['answer'].split('</think>')[-1].strip()
        # Keep measured facts in deterministic fields, never let free text replace them.
        if not 5 <= len(answer) <= 60 or re.search(r'\d|[<>]|https?://|已确诊|必须处分|建议退学', answer):
            return '', ''
        if UNSUPPORTED_OUTCOME.search(answer):
            return '', ''
        return name, answer
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
        return '', ''
    finally:
        SLOTS.release()

