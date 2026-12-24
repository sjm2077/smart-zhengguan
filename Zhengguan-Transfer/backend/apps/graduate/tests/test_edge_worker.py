import os
from io import BytesIO
from unittest.mock import Mock, patch
from django.test import SimpleTestCase
from apps.graduate import edge_model as edge


class WorkerTests(SimpleTestCase):
    def test_reuse_and_expiry(self):
        worker = edge.Worker()
        config = ('.', 'node', '4b', 'qwen')
        child = Mock(stdin=BytesIO(), stdout=BytesIO(b'{"device":"cuda","answer":"hello"}\n'*2))
        child.poll.return_value = None
        with patch.object(edge.subprocess, 'Popen', return_value=child) as start:
            try:
                worker.run(config, True, {}, 3)
                old = worker.idle
                worker.run(config, True, {}, 3)
                worker.expire(child, old)
                child.kill.assert_not_called()
                worker.expire(child, worker.idle)
                child.kill.assert_called_once()
                start.assert_called_once()
                self.assertIsNone(worker.proc)
            finally:
                worker.close()

    @patch.object(edge, 'configuration', return_value=('.', 'node', '4b', 'qwen'))
    @patch.dict(os.environ, {'ZHENGGUAN_CUDA':'0'})
    def test_refuse_invalid_answer_and_release_slot(self, config):
        with patch.object(edge.worker,'run') as run:
            for bad in ('推断学生会延期毕业', '你有8项任务', '请'*61):
                run.return_value = dict(device='cpu',answer=bad)
                self.assertEqual(edge.suggest('事实','问题'), ('',''))
            run.return_value = dict(device='cuda',answer='请核实上传时间。')
            self.assertEqual(edge.suggest('事实','问题'), ('qwen · CUDA','请核实上传时间。'))

    @patch.dict(os.environ, {'ZHENGGUAN_CUDA':'1'})
    @patch.object(edge, 'configuration', return_value=('.', 'node', '4b', 'qwen'))
    @patch.object(edge, 'gpu_room', return_value=False)
    def test_cold_load_under_pressure_uses_rules(self, room, config):
        with patch.object(edge.worker, 'run') as run:
            self.assertEqual(edge.suggest('事实', '问题'), ('', ''))
            run.assert_not_called()
