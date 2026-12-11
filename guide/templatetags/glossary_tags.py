"""Reusable, keyboard-accessible glossary term explanations."""
from django import template
from django.utils.html import format_html, escape

from guide.glossary import TERMS

register = template.Library()


@register.simple_tag
def define(key, label=None):
    term = TERMS.get(key)
    if term is None:
        return label or key
    return format_html(
        '<span class="definition-wrap">'
        '<button type="button" class="definition-term" aria-label="Definition: {}" '
        'aria-describedby="term-tip-{}">{}<span aria-hidden="true" class="term-help">?</span></button>'
        '<span class="definition-pop" id="term-tip-{}" role="tooltip"><strong>{}</strong><span>{}</span>'
        '<em>{}</em></span></span>',
        term.name, key.replace(" ", "-"), escape(label or term.name),
        key.replace(" ", "-"), term.name, term.definition, term.example,
    )
