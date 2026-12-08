"""Server-rendered, dependency-free charts.

Charts are plain SVG + HTML: no JavaScript library, no CDN, and no inline
``style`` attributes, so they work under a strict Content-Security-Policy.
Geometry lives in an SVG ``viewBox`` stretched with ``preserveAspectRatio="none"``;
strokes use ``vector-effect: non-scaling-stroke`` so lines stay 2px and markers
stay round at any width. Axis labels are laid out with CSS flex/grid so they line
up exactly with the plot without per-element positioning.

``pulse.js`` progressively enhances each chart with a crosshair and tooltip; the
``<details>`` table view keeps every value reachable without JavaScript.
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence

from django.utils.html import escape, format_html, format_html_join
from django.utils.safestring import SafeString, mark_safe
from django.utils.translation import gettext as _

VIEW_W = 1000
VIEW_H = 100
MAX_SLOTS = 8


def compact(value) -> str:
    """Format a number for display: ``1,284`` / ``12.9K`` / ``4.2M``."""
    if value is None:
        return "—"
    number = float(value)
    sign = "-" if number < 0 else ""
    number = abs(number)
    for threshold, divisor, suffix in ((1e9, 1e9, "B"), (1e6, 1e6, "M"), (1e4, 1e3, "K")):
        if number >= threshold:
            text = f"{number / divisor:.1f}".rstrip("0").rstrip(".")
            if text == "1000" and suffix != "B":  # e.g. 999,950 rounds to "1000K"
                text, suffix = "1", "M" if suffix == "K" else "B"
            return f"{sign}{text}{suffix}"
    if number == int(number):
        return f"{sign}{int(number):,}"
    return f"{sign}{number:,.1f}"


def nice_ticks(max_value, count: int = 4) -> list[int]:
    """Evenly spaced, human-friendly axis ticks from 0 covering ``max_value``."""
    if not max_value or max_value <= 0:
        return list(range(count + 1))
    raw = max_value / count
    magnitude = 10 ** math.floor(math.log10(raw))
    # 2.5 only makes sense once steps are >= 25; below that it rounds to 3.
    multipliers = (1, 2, 2.5, 5, 10) if magnitude >= 10 else (1, 2, 5, 10)
    step = next(m * magnitude for m in multipliers if m * magnitude >= raw)
    step = max(1, int(math.ceil(step)))
    top = int(math.ceil(max_value / step)) * step
    return list(range(0, top + 1, step))


def _slot(index: int, explicit=None) -> int:
    if explicit:
        return max(1, min(MAX_SLOTS, int(explicit)))
    return index % MAX_SLOTS + 1


def _x(index: int, count: int) -> float:
    """Centre of bucket ``index`` so points line up with CSS grid x labels."""
    return round((index + 0.5) / count * VIEW_W, 2)


def _y(value: float, top: float) -> float:
    return round(VIEW_H - (value / top * VIEW_H if top else 0), 2)


def _label_indices(count: int, maximum: int = 6) -> set[int]:
    """Evenly spaced label positions, anchored on the most recent bucket."""
    if count <= maximum:
        return set(range(count))
    step = math.ceil(count / maximum)
    return set(range(count - 1, -1, -step))


def _normalise(series: Sequence[dict], count: int) -> list[dict]:
    result = []
    for index, item in enumerate(series):
        values = [float(v or 0) for v in list(item.get("values", []))[:count]]
        values += [0.0] * (count - len(values))
        result.append(
            {
                "name": str(item.get("name", "")),
                "values": values,
                "slot": _slot(index, item.get("slot")),
            }
        )
    return result


def _y_axis(ticks: list[int]) -> SafeString:
    labels = format_html_join(
        "", '<span class="pa-chart-ytick">{}</span>', ((compact(t),) for t in ticks)
    )
    return format_html('<div class="pa-chart-yaxis" aria-hidden="true">{}</div>', labels)


def _x_axis(labels: Sequence[str]) -> SafeString:
    shown = _label_indices(len(labels))
    cells = format_html_join(
        "",
        '<span class="pa-chart-xtick">{}</span>',
        ((label if index in shown else "",) for index, label in enumerate(labels)),
    )
    return format_html('<div class="pa-chart-xaxis" aria-hidden="true">{}</div>', cells)


def _grid(ticks: list[int], top: float) -> SafeString:
    return format_html_join(
        "",
        '<line class="pa-grid" x1="0" x2="{}" y1="{}" y2="{}"></line>',
        ((VIEW_W, _y(t, top), _y(t, top)) for t in ticks),
    )


def _legend(series: list[dict], kind: str) -> SafeString:
    if len(series) < 2:
        return mark_safe("")
    items = format_html_join(
        "",
        '<li><span class="pa-key pa-key-{} pa-series-{}"></span>{}</li>',
        ((kind, s["slot"], s["name"]) for s in series),
    )
    return format_html('<ul class="pa-legend">{}</ul>', items)


def _table(labels: Sequence[str], series: list[dict], caption: str) -> SafeString:
    head = format_html_join("", '<th scope="col">{}</th>', ((s["name"],) for s in series))
    rows = format_html_join(
        "",
        '<tr><th scope="row">{}</th>{}</tr>',
        (
            (
                label,
                format_html_join("", "<td>{}</td>", ((compact(s["values"][i]),) for s in series)),
            )
            for i, label in enumerate(labels)
        ),
    )
    return format_html(
        '<details class="pa-chart-table"><summary>{}</summary>'
        '<div class="pa-table-scroll"><table><caption class="visually-hidden">{}</caption>'
        '<thead><tr><th scope="col">{}</th>{}</tr></thead><tbody>{}</tbody></table></div>'
        "</details>",
        _("View as table"),
        caption,
        _("Period"),
        head,
        rows,
    )


def _payload(labels: Sequence[str], series: list[dict]) -> str:
    return json.dumps(
        {
            "labels": list(labels),
            "series": [
                {"name": s["name"], "slot": s["slot"], "values": s["values"]} for s in series
            ],
        },
        separators=(",", ":"),
    )


def _frame(kind, labels, series, ticks, svg_body, title, height) -> SafeString:
    return format_html(
        '<figure class="pa-chart pa-chart-{kind} pa-h-{height}" data-pulse-chart="{payload}"'
        ' role="group" aria-label="{title}">'
        "{legend}"
        '<div class="pa-chart-body">{yaxis}'
        '<div class="pa-chart-plot">'
        '<svg class="pa-chart-svg" viewBox="0 0 {w} {h}" preserveAspectRatio="none"'
        ' aria-hidden="true" focusable="false">{grid}{body}</svg>'
        '<div class="pa-crosshair" hidden></div><div class="pa-tooltip" hidden></div>'
        "</div></div>"
        '<div class="pa-chart-xrow"><span class="pa-chart-yspacer"></span>{xaxis}</div>'
        "{table}</figure>",
        kind=kind,
        height=height,
        payload=_payload(labels, series),
        title=title,
        legend=_legend(series, "line" if kind == "line" else "box"),
        yaxis=_y_axis(ticks),
        w=VIEW_W,
        h=VIEW_H,
        grid=_grid(ticks, ticks[-1]),
        body=svg_body,
        xaxis=_x_axis(labels),
        table=_table(labels, series, title),
    )


def line_chart(
    labels: Sequence[str],
    series: Sequence[dict],
    *,
    title: str = "",
    area: bool = True,
    height: str = "md",
) -> SafeString:
    """Render a multi-series line chart.

    ``series`` is a list of ``{"name": str, "values": [numbers], "slot": int?}``.
    ``height`` is one of ``sm``, ``md`` or ``lg``.
    """
    labels = [str(label) for label in labels]
    count = len(labels)
    if not count:
        return empty_state(_("No data for this period yet."))
    data = _normalise(series, count)
    peak = max((v for s in data for v in s["values"]), default=0)
    ticks = nice_ticks(peak)
    top = ticks[-1]
    parts = []
    for s in data:
        points = [(_x(i, count), _y(v, top)) for i, v in enumerate(s["values"])]
        line = "M" + " L".join(f"{x},{y}" for x, y in points)
        if area and len(data) == 1:
            first_x, last_x = points[0][0], points[-1][0]
            parts.append(
                format_html(
                    '<path class="pa-area pa-series-{}" d="{} L{},{} L{},{} Z"></path>',
                    s["slot"],
                    line,
                    last_x,
                    VIEW_H,
                    first_x,
                    VIEW_H,
                )
            )
        parts.append(
            format_html('<path class="pa-line pa-series-{}" d="{}"></path>', s["slot"], line)
        )
        end_x, end_y = points[-1]
        parts.append(
            format_html(
                '<path class="pa-dot-ring" d="M{},{} h0"></path>'
                '<path class="pa-dot pa-series-{}" d="M{},{} h0"></path>',
                end_x,
                end_y,
                s["slot"],
                end_x,
                end_y,
            )
        )
    body = mark_safe("".join(parts))
    return _frame("line", labels, data, ticks, body, title, height)


def column_chart(
    labels: Sequence[str],
    series: Sequence[dict],
    *,
    title: str = "",
    height: str = "md",
) -> SafeString:
    """Render a stacked column chart (a single series renders as plain columns)."""
    labels = [str(label) for label in labels]
    count = len(labels)
    if not count:
        return empty_state(_("No data for this period yet."))
    data = _normalise(series, count)
    totals = [sum(s["values"][i] for s in data) for i in range(count)]
    ticks = nice_ticks(max(totals, default=0))
    top = ticks[-1]
    parts = []
    for i in range(count):
        x = _x(i, count)
        base = 0.0
        for s in data:
            value = s["values"][i]
            if value <= 0:
                continue
            y1, y2 = _y(base, top), _y(base + value, top)
            parts.append(
                format_html(
                    '<line class="pa-col pa-series-{}" x1="{}" x2="{}" y1="{}" y2="{}"></line>',
                    s["slot"],
                    x,
                    x,
                    y1,
                    y2,
                )
            )
            base += value
    dense = " pa-dense" if count > 16 else ""
    body = mark_safe("".join(parts))
    html = _frame("column" + dense, labels, data, ticks, body, title, height)
    return html


def sparkline(values: Sequence[float], *, label: str = "") -> SafeString:
    """A tiny trend line for stat tiles. The last point is marked in the accent."""
    values = [float(v or 0) for v in values]
    if len(values) < 2:
        return mark_safe("")
    count = len(values)
    peak = max(values) or 1
    points = [
        (round(i / (count - 1) * VIEW_W, 2), round(VIEW_H - v / peak * (VIEW_H - 8) - 4, 2))
        for i, v in enumerate(values)
    ]
    line = "M" + " L".join(f"{x},{y}" for x, y in points)
    end_x, end_y = points[-1]
    return format_html(
        '<svg class="pa-sparkline" viewBox="0 0 {} {}" preserveAspectRatio="none"'
        ' role="img" aria-label="{}"><path class="pa-spark-line" d="{}"></path>'
        '<path class="pa-spark-dot" d="M{},{} h0"></path></svg>',
        VIEW_W,
        VIEW_H,
        label,
        line,
        end_x,
        end_y,
    )


def bar_list(items: Sequence[dict], *, value_label=compact, slot: int = 1) -> SafeString:
    """Horizontal bars for ranked categories: ``[{"label", "value", "share"?}]``.

    Bar length is relative to the largest value so differences stay visible.
    """
    if not items:
        return empty_state(_("Nothing to show yet."))
    peak = max(float(item["value"]) for item in items) or 1
    rows = []
    for item in items:
        width = round(float(item["value"]) / peak * 100, 2)
        share = item.get("share")
        share_html = (
            format_html('<span class="pa-bar-share">{}%</span>', share) if share is not None else ""
        )
        rows.append(
            format_html(
                '<li class="pa-bar-row{}"><div class="pa-bar-text"><span class="pa-bar-label">{}</span>'
                '<span class="pa-bar-value">{}{}</span></div>'
                '<svg class="pa-bar" viewBox="0 0 100 10" preserveAspectRatio="none" aria-hidden="true">'
                '<rect class="pa-bar-track" x="0" y="0" width="100" height="10"></rect>'
                '<rect class="pa-bar-fill pa-series-{}" x="0" y="0" width="{}" height="10"></rect>'
                "</svg></li>",
                " pa-bar-other" if item.get("other") else "",
                item["label"],
                value_label(item["value"]),
                share_html,
                slot,
                width,
            )
        )
    return format_html('<ol class="pa-bars">{}</ol>', mark_safe("".join(rows)))


def progress_bar(percent: float) -> SafeString:
    """A thin bar filled to ``percent`` (capped at 100), drawn without inline
    styles so it works under a strict Content Security Policy."""
    width = max(0.0, min(100.0, float(percent)))
    return format_html(
        '<svg class="pa-bar pa-progress{}" viewBox="0 0 100 10" preserveAspectRatio="none" '
        'aria-hidden="true"><rect class="pa-bar-track" x="0" y="0" width="100" height="10"></rect>'
        '<rect class="pa-bar-fill" x="0" y="0" width="{}" height="10"></rect></svg>',
        " pa-progress-met" if percent >= 100 else "",
        round(width, 2),
    )


def segmented_bar(items: Sequence[dict]) -> SafeString:
    """One whole split into parts, with a legend: ``[{"label", "value", "slot"?}]``."""
    total = sum(float(item["value"]) for item in items)
    if not total:
        return empty_state(_("Nothing to show yet."))
    rects, separators, legend = [], [], []
    cursor = 0.0
    for index, item in enumerate(items):
        slot = _slot(index, item.get("slot"))
        width = float(item["value"]) / total * 100
        if width > 0:
            rects.append(
                format_html(
                    '<rect class="pa-seg pa-series-{}" x="{}" y="0" width="{}" height="10"></rect>',
                    slot,
                    round(cursor, 3),
                    round(width, 3),
                )
            )
            if cursor > 0:
                separators.append(
                    format_html(
                        '<line class="pa-seg-gap" x1="{}" x2="{}" y1="0" y2="10"></line>',
                        round(cursor, 3),
                        round(cursor, 3),
                    )
                )
        cursor += width
        legend.append(
            format_html(
                '<li><span class="pa-key pa-key-box pa-series-{}"></span>{}'
                ' <strong>{}</strong> <span class="pa-muted">{}%</span></li>',
                slot,
                item["label"],
                compact(item["value"]),
                round(width, 1),
            )
        )
    return format_html(
        '<div class="pa-segmented"><svg class="pa-seg-bar" viewBox="0 0 100 10"'
        ' preserveAspectRatio="none" aria-hidden="true">{}{}</svg>'
        '<ul class="pa-legend pa-legend-stacked">{}</ul></div>',
        mark_safe("".join(rects)),
        mark_safe("".join(separators)),
        mark_safe("".join(legend)),
    )


def empty_state(message: str) -> SafeString:
    return format_html('<div class="pa-empty">{}</div>', message)


def delta_badge(delta, *, up_is_good: bool = True) -> SafeString:
    """Signed change vs the previous period. Direction is shown by arrow and sign,
    never by colour alone."""
    if delta is None:
        return format_html(
            '<span class="pa-delta pa-delta-flat" title="{}">—</span>',
            _("No previous data to compare"),
        )
    if delta > 0:
        tone = "good" if up_is_good else "bad"
        arrow, text = "↑", f"+{delta:g}%"
    elif delta < 0:
        tone = "bad" if up_is_good else "good"
        arrow, text = "↓", f"{delta:g}%"
    else:
        tone, arrow, text = "flat", "→", "0%"
    return format_html(
        '<span class="pa-delta pa-delta-{}"><span aria-hidden="true">{}</span> {}</span>',
        tone,
        arrow,
        escape(text),
    )
