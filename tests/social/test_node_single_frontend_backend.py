import os
from django.conf import settings
from django.test import TestCase, Client

class US61ServerArchitectureTests(TestCase):
    '''
    Tests US 61: As a node admin, I don't want to have separate frontend 
    and backend web servers.
    '''
    def setUp(self):
        self.client = Client()

    def _assert_django_renders_html(self, path, description):
        """
        Helper: follow any redirects, then assert Django returned text/html
        rendered by its own template engine.
        """
        response = self.client.get(path, follow=True)

        self.assertEqual(
            response.status_code, 200,
            f"US 61 — '{description}' ({path}): expected 200 after following "
            f"redirects, got {response.status_code}"
        )

        content_type = response.headers.get('Content-Type', '')
        self.assertEqual(
            content_type.split(';')[0].strip(), 'text/html',
            f"US 61 — '{description}' ({path}): expected text/html, "
            f"got '{content_type}'. A separate frontend server may be in use."
        )

        self.assertGreater(
            len(response.content), 0,
            f"US 61 — '{description}' ({path}): response body is empty."
        )

        # Confirm Django's template engine produced the page —
        # if templates is empty, no Django template was rendered
        self.assertGreater(
            len(response.templates), 0,
            f"US 61 — '{description}' ({path}): no Django template was used. "
            f"Django may not be acting as the frontend server."
        )

    def test_login_page_served_by_django(self):
        """Django serves the login page as HTML using its template engine."""
        self._assert_django_renders_html('/login/', 'Login page')

    def test_no_spa_bundle_redirect(self):
        """
        US 61 (supplementary): Navigating to a standard page must not
        redirect to a separate port or external host — which would indicate
        a standalone frontend server (e.g. React on :3000, Next.js on :8080).
        """
        response = self.client.get('/login/')

        if response.status_code in (301, 302):
            location = response.headers.get('Location', '')
            self.assertFalse(
                location.startswith('http'),
                f"US 61: '/login/' redirects to an absolute URL '{location}'. "
                f"This suggests a separate frontend server is handling routing."
            )

    def test_response_contains_html_structure(self):
        """
        US 61 (supplementary): The HTML returned by Django must contain
        a real page structure — not just a bare <div id='root'> SPA mount
        point that delegates all rendering to a JS bundle on another server.
        """
        response = self.client.get('/login/', follow=True)

        if response.status_code == 200:
            content = response.content.decode('utf-8').lower()

            self.assertIn(
                '<html', content,
                "US 61: Response does not contain an <html> tag."
            )
            # A pure SPA shell typically has no server-rendered content beyond
            # a single root div — check that Django is rendering actual markup
            self.assertNotEqual(
                content.strip(), '<div id="root"></div>',
                "US 61: Response looks like a bare SPA mount point. "
                "Django must render the frontend, not delegate to a JS server."
            )

    def test_django_is_configured_for_frontend(self):
        """
        Tests US 61: Strongest Evidence.
        
        Proof 1: Django TEMPLATES are configured to use DjangoTemplates backend,
        proving the backend is responsible for rendering HTML.
        Proof 2: Django static files are configured to be served by the backend.
        """
        # 1. Check template engine is using Django's template engine
        template_backends = [tpl.get('BACKEND') for tpl in settings.TEMPLATES]
        self.assertIn(
            'django.template.backends.django.DjangoTemplates', 
            template_backends,
            "Django template engine is not configured. This suggests a separate frontend."
        )

        # 2. Check static files are managed by Django
        self.assertTrue(hasattr(settings, 'STATIC_URL'), "STATIC_URL is not configured.")
        self.assertTrue(getattr(settings, 'STATIC_URL'), "STATIC_URL is empty.")
        self.assertIn(
            'django.contrib.staticfiles', 
            settings.INSTALLED_APPS,
            "Django staticfiles app is missing. Static assets might be managed externally."
        )

    def test_no_separate_frontend_project_file(self):
        """
        Tests US 61: Ensures there is no separate React/Vue/Node project
        root configuration (like package.json) in the Django project root.
        """
        project_root = settings.BASE_DIR
        package_json_path = os.path.join(project_root, 'package.json')
        
        self.assertFalse(
            os.path.exists(package_json_path),
            "A package.json file was found. This implies a separate Node.js frontend exists."
        )

