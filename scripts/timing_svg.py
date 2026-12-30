"""Draw timing diagrams as SVG from events recorded in Renode's virtual time."""
from html import escape

WIDTH, LEFT, RIGHT = 960, 130, 24
LANE, HIGH = 52, 26
INK, MUTED, GRID, SURFACE = "#191919", "#666666", "#e7e7e7", "#ffffff"
SIGNAL, FILL = "#257de0", "#e9f2fe"


class Panel:
    """One time axis with a stack of signal lanes."""

    def __init__(self, title, start, end, step, unit):
        self.title, self.start, self.end = title, start, end
        self.step, self.unit = step, unit
        self.lanes = []

    def x(self, time):
        return LEFT + (time - self.start) / (self.end - self.start) * (WIDTH - LEFT - RIGHT)

    def level(self, name, edges):
        """A 0/1 signal. edges: [(time, level)], first entry at or before start."""
        level = [v for t, v in edges if t <= self.start][-1]
        path = f"M{self.x(self.start):.1f} {{{level}}}"
        for time, value in edges:
            if self.start < time <= self.end and value != level:
                path += f"H{self.x(time):.1f}V{{{value}}}"
                level = value
        path += f"H{self.x(self.end):.1f}"
        self.lanes.append((name, lambda y: (
            f'<path d="{path.format(y + HIGH, y)}" fill="none" stroke="{SIGNAL}" '
            f'stroke-width="2"/>'
            f'<text x="{LEFT - 10}" y="{y + 5}" class="s" text-anchor="end">1</text>'
            f'<text x="{LEFT - 10}" y="{y + HIGH + 4}" class="s" text-anchor="end">0</text>')))

    def events(self, name, times):
        """Instants, drawn as vertical marks because they are too short to have width."""
        slack = (self.end - self.start) / 500  # Keep marks that sit on the panel edge.
        marks = [self.x(t) for t in times if self.start - slack <= t <= self.end + slack]
        self.lanes.append((name, lambda y: (
            f'<path d="M{LEFT} {y + HIGH}H{WIDTH - RIGHT}" stroke="{GRID}"/>' + "".join(
                f'<path d="M{x:.1f} {y}V{y + HIGH}" stroke="{SIGNAL}" stroke-width="2"/>'
                for x in marks))))

    def segments(self, name, items):
        """Spans: [(start, end, label)]. Labels too wide for their box are left out."""
        def draw(y):
            out = []
            for start, end, label in items:
                x, width = self.x(start), self.x(end) - self.x(start) - 2
                out.append(f'<rect x="{x:.1f}" y="{y}" width="{width:.1f}" height="{HIGH}" '
                           f'rx="3" fill="{FILL}" stroke="{SIGNAL}"/>')
                if width >= 5 * len(label):
                    out.append(f'<text x="{x + width / 2:.1f}" y="{y + 18}" class="d" '
                               f'text-anchor="middle">{escape(label)}</text>')
            return "".join(out)
        self.lanes.append((name, draw))

    @property
    def height(self):
        return 34 + LANE * len(self.lanes) + 30

    def draw(self, top):
        base = top + 34 + LANE * len(self.lanes) - 8
        out = [f'<text x="{LEFT}" y="{top + 14}" class="p">{escape(self.title)}</text>']
        for i in range(round((self.end - self.start) / self.step) + 1):
            time = self.start + i * self.step
            if time > self.end + self.step * 1e-6:
                break
            x = self.x(time)
            label = f"{time:g}" + (f" {self.unit}" if i == 0 else "")
            out.append(f'<path d="M{x:.1f} {top + 26}V{base}" stroke="{GRID}"/>'
                       f'<text x="{x:.1f}" y="{base + 18}" class="s" '
                       f'text-anchor="middle">{label}</text>')
        for i, (name, draw) in enumerate(self.lanes):
            y = top + 36 + LANE * i
            out.append(f'<text x="{LEFT - 28}" y="{y + 18}" class="l" '
                       f'text-anchor="end">{escape(name)}</text>{draw(y)}')
        return "".join(out)


def render(title, description, notes, panels):
    body, top = [], 48
    for panel in panels:
        body.append(panel.draw(top))
        top += panel.height + 12
    for note in notes:
        body.append(f'<text x="20" y="{top + 6}" class="s">{escape(note)}</text>')
        top += 18
    height = top + 10
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" '
        f'width="{WIDTH}" height="{height}" role="img" aria-labelledby="t d">\n'
        f'<title id="t">{escape(title)}</title><desc id="d">{escape(description)}</desc>\n'
        "<style>text{font-family:system-ui,'Segoe UI',sans-serif;fill:" + INK + "}"
        ".h{font-size:18px;font-weight:600}.p{font-size:13px;font-weight:600}"
        ".l{font-size:13px}.d{font-size:12px}.s{font-size:11.5px;fill:" + MUTED + "}</style>\n"
        f'<rect width="100%" height="100%" fill="{SURFACE}"/>\n'
        f'<text x="20" y="30" class="h">{escape(title)}</text>\n'
        + "\n".join(body) + "\n</svg>\n")
