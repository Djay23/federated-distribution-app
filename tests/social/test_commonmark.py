from django.test import TestCase
from django.template import Template, Context
from django.contrib.auth.models import User
from social.models import Author, Entry, EntryContentType, EntryVisibility
from social.templatetags.markdown_extras import commonmark


class CommonMarkFilterTests(TestCase):
    """Tests for the commonmark template filter itself."""

    def test_image_link_renders_as_img_tag(self):
        md = "![My Cat](https://example.com/cat.jpg)"
        result = commonmark(md)
        self.assertIn("<img", result)
        self.assertIn('src="https://example.com/cat.jpg"', result)
        self.assertIn('alt="My Cat"', result)

    def test_multiple_images(self):
        md = (
            "![First](https://example.com/a.png)\n\n"
            "![Second](https://example.com/b.png)"
        )
        result = commonmark(md)
        self.assertIn('src="https://example.com/a.png"', result)
        self.assertIn('src="https://example.com/b.png"', result)

    def test_image_inside_paragraph(self):
        md = "Check this out: ![pic](https://example.com/pic.jpg) cool right?"
        result = commonmark(md)
        self.assertIn("<img", result)
        self.assertIn("Check this out:", result)

    def test_heading_renders(self):
        result = commonmark("# Hello")
        self.assertIn("<h1>", result)
        self.assertIn("Hello", result)

    def test_bold_and_italic(self):
        result = commonmark("**bold** and *italic*")
        self.assertIn("<strong>bold</strong>", result)
        self.assertIn("<em>italic</em>", result)

    def test_link_renders_as_anchor(self):
        result = commonmark("[click here](https://example.com)")
        self.assertIn('<a href="https://example.com">', result)
        self.assertIn("click here", result)

    def test_empty_string_returns_empty(self):
        self.assertEqual(commonmark(""), "")

    def test_none_returns_empty(self):
        self.assertEqual(commonmark(None), "")

    def test_plain_text_wrapped_in_paragraph(self):
        result = commonmark("Just some text")
        self.assertIn("<p>", result)
        self.assertIn("Just some text", result)


class CommonMarkTemplateIntegrationTests(TestCase):
    """Tests that the filter works correctly when used inside Django templates."""

    def test_template_renders_markdown_content(self):
        template = Template(
            '{% load markdown_extras %}'
            '{{ content|commonmark }}'
        )
        context = Context({"content": "![Cat](https://example.com/cat.jpg)"})
        rendered = template.render(context)
        self.assertIn("<img", rendered)
        self.assertIn('src="https://example.com/cat.jpg"', rendered)

    def test_template_conditional_rendering(self):
        """Simulates the if/else logic used in stream.html and profile.html."""
        template = Template(
            '{% load markdown_extras %}'
            '{% if content_type == "text/markdown" %}'
            '{{ content|commonmark }}'
            '{% else %}'
            '{{ content }}'
            '{% endif %}'
        )

        # Markdown entry should render HTML
        md_context = Context({
            "content_type": "text/markdown",
            "content": "![Photo](https://example.com/photo.png)",
        })
        rendered = template.render(md_context)
        self.assertIn("<img", rendered)

        # Plain text entry should NOT render HTML
        plain_context = Context({
            "content_type": "text/plain",
            "content": "![Not an image](https://example.com/photo.png)",
        })
        rendered = template.render(plain_context)
        self.assertNotIn("<img", rendered)
        self.assertIn("![Not an image]", rendered)


class CommonMarkEntryModelTests(TestCase):
    """Tests that entries with markdown content_type store and retrieve content correctly."""

    def setUp(self):
        self.user = User.objects.create_user(username="testuser", password="password")
        # Signal auto-creates an Author, so fetch it instead of creating a duplicate. I hate this..
        self.author = Author.objects.get(user=self.user)
        self.author.display_name = "Test Author"
        self.author.save()

    def test_create_markdown_entry_with_image(self):
        entry = Entry.objects.create(
            author=self.author,
            fqid="http://localhost:8000/api/authors/{}/posts/test1".format(self.author.id),
            serial="test1",
            title="My Post with Image",
            content="Here is my cat:\n\n![Cat](https://example.com/cat.jpg)",
            content_type=EntryContentType.MARKDOWN,
            visibility=EntryVisibility.PUBLIC,
        )
        entry.refresh_from_db()
        self.assertEqual(entry.content_type, "text/markdown")

        # Verify the content renders correctly through the filter
        rendered = commonmark(entry.content)
        self.assertIn("<img", rendered)
        self.assertIn('src="https://example.com/cat.jpg"', rendered)
        self.assertIn('alt="Cat"', rendered)

    def test_plain_entry_content_unchanged(self):
        entry = Entry.objects.create(
            author=self.author,
            fqid="http://localhost:8000/api/authors/{}/posts/test2".format(self.author.id),
            serial="test2",
            title="Plain Post",
            content="Just plain text, no markdown here.",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )
        entry.refresh_from_db()
        self.assertEqual(entry.content_type, "text/plain")
        # Plain content should not be passed through the markdown filter in templates
        self.assertEqual(entry.content, "Just plain text, no markdown here.")
