import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from markdownify.templatetags.markdownify import markdownify

test_content = "Normal text. ![alt image](http://localhost:8000/media/uploads/images/test.png) <script>alert('xss')</script>"
rendered = markdownify(test_content)

print("--- Rendered Output ---")
print(rendered)

if "<script>" in rendered:
    print("FAILED: Script tag was not stripped!")
elif "<img>" in rendered or "<img" in rendered:
    print("SUCCESS: Image tag preserved, script tag stripped!")
else:
    print("UNKNOWN STATE")
