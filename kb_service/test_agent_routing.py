"""验证检索优先、未命中回退和附件分支；不访问外部模型。"""
import base64
import unittest
from unittest.mock import Mock, patch

import config
from agent import KB, extract_attachment_text


class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.index = Mock()
        self.index.search.return_value = []
        self.kb = KB(self.index, {})
        self.kb._call_llm = Mock(return_value='通用解释')
        self.config = patch.multiple(config, LLM_API_KEY='test-only', LLM_PROXY='')
        self.config.start()
        self.addCleanup(self.config.stop)

    def hit(self):
        self.index.search.return_value = [{
            'title': '测试资料', 'source': '测试来源', 'type': 'policy',
            'url': 'https://example.org/policy', 'text': '完整段落' * 110,
            'score': 10, 'coverage': 1,
        }]

    def test_local_hit_never_calls_model_and_keeps_source(self):
        self.hit()
        result = self.kb.answer('测试资料')
        self.assertEqual(result['mode'], 'retrieval')
        self.kb._call_llm.assert_not_called()
        self.assertIn('完整段落' * 110, result['answer'])
        self.assertIn('[1]', result['answer'])
        self.assertEqual(result['citations'][0]['url'], 'https://example.org/policy')
        self.assertNotIn('未配置', result['answer'])

    def test_miss_calls_model_with_no_fake_citations(self):
        result = self.kb.answer('火星氧气循环')
        self.kb._call_llm.assert_called_once()
        self.assertEqual(result['mode'], 'llm')
        self.assertEqual(result['citations'], [])
        self.assertIn('不作为学院官方依据', result['answer'])

    def test_miss_without_model(self):
        with patch.multiple(config, LLM_API_KEY='', LLM_PROXY=''):
            result = self.kb.answer('火星氧气循环')
        self.kb._call_llm.assert_not_called()
        self.assertIn('没有检索到', result['answer'])

    def test_model_failure_is_explicit(self):
        self.kb._call_llm.return_value = ''
        result = self.kb.answer('火星氧气循环')
        self.assertEqual(result['mode'], 'retrieval')
        self.assertIn('大模型暂时不可用', result['answer'])
        self.assertIn('没有检索到', result['answer'])

    def test_document_uses_model_even_with_local_hit(self):
        self.hit()
        encoded = base64.b64encode('附件正文'.encode()).decode()
        self.kb.answer('测试资料', [{'name': '说明.txt', 'type': 'text/plain', 'data': 'data:text/plain;base64,' + encoded}])
        self.assertIn('附件正文', self.kb._call_llm.call_args.args[1])

    def test_image_reaches_model_even_with_local_hit(self):
        self.hit()
        image = 'data:image/png;base64,aW1hZ2U='
        self.kb.answer('测试资料', [{'name': '截图.png', 'type': 'image/png', 'data': image}])
        self.assertEqual(self.kb._call_llm.call_args.args[2], [image])

    def test_text_proxy_does_not_pretend_to_see_images(self):
        kb = KB(self.index, {})
        kb._post = Mock()
        with patch.multiple(config, LLM_API_KEY='', LLM_PROXY='http://example.org'):
            result = kb.answer('看图', [{'name': '图.png', 'type': 'image/png', 'data': 'data:image/png;base64,aW1hZ2U='}])
        kb._post.assert_not_called()
        self.assertIn('图片尚未完成识别', result['answer'])

    def test_unrelated_numbers_and_notices_do_not_create_hits(self):
        self.kb.meta = {'stats': {'teacher_total': 93}, 'notices': [{'title': '学院通知'}]}
        for question in ('火星有多少氧气？', '2030火星着陆通知'):
            result = self.kb.answer(question)
            self.assertEqual(result['mode'], 'llm')
            self.assertEqual(result['citations'], [])

    def test_empty_statistics_do_not_create_citations(self):
        result = self.kb.answer('学院有多少在职教师？')
        self.assertEqual(result['citations'], [])
        self.assertEqual(result['mode'], 'llm')

    def test_pdf_bytes_are_not_treated_as_text(self):
        self.assertEqual(extract_attachment_text('broken.pdf', 'application/pdf', b'%PDF-1.4 binary stream'), '')


if __name__ == '__main__':
    unittest.main()
