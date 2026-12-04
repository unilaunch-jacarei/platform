"""Normaliza o desenho monocromático usado como máscara da medalha."""

import math
import re
from xml.etree import ElementTree as ET

MAX_RELIEF_BYTES = 32 * 1024
_NAMESPACE = "http://www.w3.org/2000/svg"
_SHAPES = {"path", "rect", "circle", "ellipse", "line", "polygon", "polyline"}
_GEOMETRY = {"d", "points", "x", "y", "x1", "x2", "y1", "y2", "cx", "cy", "r", "rx", "ry"}
_PRESENTATION = {
    "fill-opacity",
    "fill-rule",
    "opacity",
    "stroke-opacity",
    "stroke-width",
    "stroke-linecap",
    "stroke-linejoin",
    "stroke-miterlimit",
    "stroke-dasharray",
    "stroke-dashoffset",
    "transform",
}
_METADATA = {"version", "id", "class", "role", "aria-hidden", "aria-label", "focusable"}
_PAINT = re.compile(r"#[0-9a-fA-F]{3,8}|[a-zA-Z]+|rgba?\([\d.,%+\-\s]+\)")
_DIMENSION = re.compile(r"([+\-]?(?:\d*\.)?\d+(?:[eE][+\-]?\d+)?)(?:px)?")
_VALUE = re.compile(r"[a-zA-Z\d.,%+\-()\s]+")


def _view_box(root: ET.Element) -> str:
    raw_view_box = root.get("viewBox")
    if raw_view_box is not None:
        parts = raw_view_box.replace(",", " ").split()
    else:
        parts = ["0", "0"]
        for attribute, default in (("width", "300"), ("height", "150")):
            dimension = _DIMENSION.fullmatch(root.get(attribute, default).strip())
            if dimension is None:
                raise ValueError("Informe um viewBox ou dimensões em pixels no SVG")
            parts.append(dimension[1])

    try:
        left, top, width, height = map(float, parts)
    except ValueError as exc:
        raise ValueError("O SVG precisa de um viewBox válido") from exc
    if not all(map(math.isfinite, (left, top, width, height))) or min(width, height) <= 0:
        raise ValueError("O SVG precisa de um viewBox válido")
    return " ".join(str(value) for value in (left, top, width, height))


def normalize_relief(value: str | None) -> str | None:
    if value is None:
        return None
    if len(value.encode("utf-8")) > MAX_RELIEF_BYTES:
        raise ValueError("O SVG deve ter até 32 KiB")
    if "<!DOCTYPE" in value or "<!ENTITY" in value:
        raise ValueError("O SVG não pode declarar DTDs ou entidades")
    try:
        source = ET.fromstring(value)
    except ET.ParseError as exc:
        raise ValueError("Envie um arquivo SVG válido") from exc
    if source.tag not in {"svg", f"{{{_NAMESPACE}}}svg"}:
        raise ValueError("Envie um arquivo SVG válido")

    shape_count = 0
    element_count = 0

    def copy_element(element: ET.Element, depth: int) -> ET.Element:
        nonlocal shape_count, element_count
        tag = element.tag.removeprefix(f"{{{_NAMESPACE}}}")
        element_count += 1
        if depth > 16 or element_count > 256:
            raise ValueError("O SVG tem muitos grupos ou formas")
        if depth > 0 and tag not in _SHAPES | {"g"}:
            raise ValueError("Use apenas formas e grupos no SVG da medalha")
        shape_count += tag in _SHAPES

        result = ET.Element(tag)
        for name, attribute in element.attrib.items():
            if name in _METADATA or (depth == 0 and name in {"viewBox", "preserveAspectRatio"}):
                continue
            if name in {"fill", "stroke"} and _PAINT.fullmatch(attribute.strip()):
                result.set(name, "none" if attribute.strip().lower() == "none" else "black")
            elif name in _GEOMETRY | _PRESENTATION | {"width", "height"}:
                if not _VALUE.fullmatch(attribute) or "url" in attribute.lower():
                    raise ValueError("O SVG contém um atributo inválido")
                result.set(name, attribute)
            else:
                raise ValueError("O SVG contém um atributo incompatível com o relevo")

        for child in element:
            tag = child.tag.removeprefix(f"{{{_NAMESPACE}}}")
            if tag not in {"title", "desc"}:
                result.append(copy_element(child, depth + 1))
        return result

    relief = copy_element(source, 0)
    if not shape_count:
        raise ValueError("O SVG precisa conter pelo menos uma forma vetorial")
    relief.set("xmlns", _NAMESPACE)
    relief.set("viewBox", _view_box(source))
    relief.attrib.pop("width", None)
    relief.attrib.pop("height", None)
    return ET.tostring(relief, encoding="unicode")
