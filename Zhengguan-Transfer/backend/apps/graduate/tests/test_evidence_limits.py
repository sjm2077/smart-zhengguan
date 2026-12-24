import gzip
import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from apps.graduate import collaboration_tasks, services
from apps.graduate.views import IntelligentPredictionDataView


class EvidenceTests(SimpleTestCase):
    def test_limits_and_cloud_review(self):
        cases = [
            ("逾期就会延期毕业吗？", "无法判断", "该生会延期毕业"),
            ("群体均分能判断个人学分不足吗？", "无法说明", "个人学分不足"),
            ("去向未知算未就业吗？", "待核实", "应计入未就业"),
            ("同步缺失说明导师未指导吗？", "无法据此", "导师没有指导"),
        ]
        for question, expected, claim in cases:
            with self.subTest(question=question):
                answer = services.build_prediction_chat_answer({}, question)
                self.assertIn(expected, answer["directAnswer"])
                self.assertTrue(answer["actionPlan"])
                self.assertTrue(collaboration_tasks.unsupported_judgment({"directAnswer": claim}))
        self.assertFalse(collaboration_tasks.unsupported_judgment(
            {"directAnswer": "记录缺失不能代表导师没有指导，需进一步核实。"}))
        self.assertIsNone(services.evidence_limit_answer("导师沟通前核实什么？"))
        self.assertIsNone(services.evidence_limit_answer("延期毕业的逾期申请流程是什么？"))

    def test_prediction_gzip_preserves_payload(self):
        data = {"students": [{"recordKind": "demonstration"}] * 100}
        for encoding in ("gzip", "identity"):
            request = APIRequestFactory().get("/", HTTP_ACCEPT_ENCODING=encoding)
            force_authenticate(request, user=get_user_model()(pk=1))
            with patch.object(IntelligentPredictionDataView, "builder", return_value=data):
                response = IntelligentPredictionDataView.as_view()(request).render()
            self.assertEqual(response.get("Content-Encoding", "identity"), encoding)
            body = gzip.decompress(response.content) if encoding == "gzip" else response.content
            self.assertEqual(json.loads(body), data)

    def test_public_trace_keeps_actual_edge_device_and_latency_only(self):
        trace = services.sanitize_prediction_trace({
            "model": "Qwen3 4B · CUDA", "generationMode": "edge_generation",
            "edgeInferenceMs": 5200, "promptVersion": "internal",
        })
        self.assertEqual(trace, {
            "model": "Qwen3 4B · CUDA", "generationMode": "edge_generation",
            "edgeInferenceMs": 5200,
        })
