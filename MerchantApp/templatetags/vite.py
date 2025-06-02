import json
import os
from django.conf import settings
from django.utils.safestring import mark_safe
from django import template

register = template.Library()


@register.simple_tag
def render_vite_bundle(entry):
    manifest_path = os.path.join(settings.BASE_DIR, "static", "flow", "dist", "manifest.json")

    with open(manifest_path, "r") as f:
        manifest = json.load(f)

    if entry not in manifest:
        return f'<!-- Entry "{entry}" not found in manifest -->'

    tags = ""
    entry_data = manifest[entry]

    # CSS (can be a list)
    css_files = entry_data.get("css", [])
    for css in css_files:
        tags += f'<link rel="stylesheet" href="/static/flow/dist/{css}">\n'

    # JS file
    js_file = entry_data["file"]
    tags += f'<script type="module" src="/static/flow/dist/{js_file}"></script>\n'

    return mark_safe(tags)
