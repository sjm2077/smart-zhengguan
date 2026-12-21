from django.template.loader import get_template
from django.test import SimpleTestCase
from django.urls import resolve, reverse


class ResearchPortalNavigationTests(SimpleTestCase):
    def test_embedded_home_uses_same_view_as_standalone_home(self):
        self.assertEqual(reverse("research_embedded_home"), "/research-app/")
        self.assertEqual(resolve("/research-app/").func, resolve("/").func)

    def test_sidebar_uses_stable_home_url(self):
        html = get_template("includes/research_sidebar.html").render()
        self.assertIn('href="/research-app/" data-route="/"', html)

    def test_query_back_link_uses_stable_home_url(self):
        template = get_template("科研综合查询.html")
        self.assertIn('class="rq-back" href="/research-app/"', template.template.source)
