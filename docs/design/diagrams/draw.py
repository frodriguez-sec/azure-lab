"""Draws the design diagrams as SVG files, all in one drawing style.

Rules of the style: lines are straight and turn at right angles. Lines do not
cross. Each line has a number or a letter, and a table gives its meaning. Each
sheet has a key and a title block.

    python3 draw.py
"""

INK = "#1f2933"
BLUE = "#1f4e79"
GREY = "#eef0f2"
MID = "#52606d"
RED = "#b03a2e"
TINT = "#f4f7fa"
DATE = "2026-12-09"


class Sheet:
    def __init__(self, width, height):
        self.w, self.h, self.o = width, height, []

    def add(self, text):
        self.o.append(text)

    def text(self, x, y, s, size=13, bold=False, fill=INK, anchor="start"):
        weight = ' font-weight="700"' if bold else ""
        self.add(f'<text x="{x}" y="{y}" font-size="{size}"{weight} fill="{fill}" text-anchor="{anchor}">{s}</text>')

    def lines(self, x, y, rows, size=13, gap=17, fill=INK):
        for i, row in enumerate(rows):
            self.text(x, y + i * gap, row, size, fill=fill, anchor="middle")

    def box(self, x, y, w, h, name, kind, desc, ours=True):
        fill, stroke, sw = ("#ffffff", BLUE, 2) if ours else (GREY, "#7b8794", 1.5)
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
        self.text(x + w / 2, y + 26, name, 16, True, anchor="middle")
        self.lines(x + w / 2, y + 45, kind, 11.5, 14, MID)
        self.lines(x + w / 2, y + 54 + len(kind) * 14, desc)

    def cylinder(self, x, y, w, h, name, kind, desc):
        r = 12
        self.add(f'<path d="M{x},{y+r} v{h-2*r} a{w/2},{r} 0 0 0 {w},0 v-{h-2*r} a{w/2},{r} 0 0 0 -{w},0 a{w/2},{r} 0 0 0 {w},0" fill="#ffffff" stroke="{BLUE}" stroke-width="2"/>')
        self.text(x + w / 2, y + 48, name, 16, True, anchor="middle")
        self.lines(x + w / 2, y + 67, kind, 11.5, 14, MID)
        self.lines(x + w / 2, y + 76 + len(kind) * 14, desc)

    def process(self, cx, cy, r, rows):
        self.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#ffffff" stroke="{BLUE}" stroke-width="2"/>')
        self.lines(cx, cy + 5 - (len(rows) - 1) * 8, rows, 13, 16)

    def store(self, x, y, w, h, rows):
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#ffffff" stroke="none"/>')
        for yy in (y, y + h):
            self.add(f'<line x1="{x}" y1="{yy}" x2="{x+w}" y2="{yy}" stroke="{BLUE}" stroke-width="2"/>')
        self.lines(x + w / 2, y + h / 2 + 5 - (len(rows) - 1) * 8, rows, 13, 16)

    def outside(self, x, y, w, h, rows):
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="{GREY}" stroke="#7b8794" stroke-width="1.5"/>')
        self.text(x + w / 2, y + 28, rows[0], 15, True, anchor="middle")
        self.lines(x + w / 2, y + 48, rows[1:], 12.5, 16)

    def boundary(self, x, y, w, h, label):
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{RED}" stroke-width="1.6" stroke-dasharray="8 5"/>')
        self.text(x + 14, y + 22, label, 12.5, True, RED)

    def line(self, points, mark, badge, dashed=False):
        d = "M" + " L".join(f"{x},{y}" for x, y in points)
        dash = ' stroke-dasharray="7 5"' if dashed else ""
        self.add(f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="1.6"{dash} marker-end="url(#arrow)"/>')
        bx, by = badge
        self.add(f'<circle cx="{bx}" cy="{by}" r="12" fill="{INK}"/>')
        self.text(bx, by + 4.5, mark, 13, True, "#ffffff", "middle")

    def table(self, x, y, widths, head, rows, row_h=28):
        total = sum(widths)
        self.add(f'<rect x="{x}" y="{y}" width="{total}" height="{row_h*(len(rows)+1)}" fill="#ffffff" stroke="{INK}" stroke-width="1.2"/>')
        self.add(f'<rect x="{x}" y="{y}" width="{total}" height="{row_h}" fill="{GREY}" stroke="{INK}" stroke-width="1.2"/>')
        edges = [x]
        for w in widths:
            edges.append(edges[-1] + w)
        for cx in edges[1:-1]:
            self.add(f'<line x1="{cx}" y1="{y}" x2="{cx}" y2="{y+row_h*(len(rows)+1)}" stroke="#9aa5b1" stroke-width="0.8"/>')
        for cx, t in zip(edges, head):
            self.text(cx + 12, y + 19, t, 12, True)
        for i, row in enumerate(rows):
            yy = y + row_h * (i + 1)
            self.add(f'<line x1="{x}" y1="{yy}" x2="{x+total}" y2="{yy}" stroke="#9aa5b1" stroke-width="0.8"/>')
            for j, (cx, t) in enumerate(zip(edges, row)):
                self.text(cx + 12, yy + 19, t, 13, j == 0)

    def title_block(self, x, y, title, notation, revision="A", status="PLANNED. NOT MADE.", date=DATE):
        w = 400
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="136" fill="#ffffff" stroke="{INK}" stroke-width="1.4"/>')
        self.text(x + 12, y + 24, title, 15, True)
        self.add(f'<line x1="{x}" y1="{y+36}" x2="{x+w}" y2="{y+36}" stroke="{INK}" stroke-width="1"/>')
        cells = [("STATUS", status), ("NOTATION", notation), ("DATE", date), ("REVISION", revision)]
        for i, (k, v) in enumerate(cells):
            cx, cy = x + (i % 2) * 200, y + 36 + (i // 2) * 50
            self.add(f'<rect x="{cx}" y="{cy}" width="200" height="50" fill="none" stroke="{INK}" stroke-width="1"/>')
            self.text(cx + 10, cy + 16, k, 10, fill=MID)
            self.text(cx + 10, cy + 37, v, 14, True, RED if k == "STATUS" and status.startswith("PLANNED") else INK)

    def key(self, x, y, items):
        """One row. A drawing must explain itself when a person sees it alone."""
        self.text(x, y + 4, "KEY", 12, True)
        kx, ky = x + 48, y
        for kind, label in items:
            if kind == "outside":
                self.add(f'<rect x="{kx}" y="{ky-9}" width="26" height="16" fill="{GREY}" stroke="#7b8794"/>')
            elif kind == "part":
                self.add(f'<rect x="{kx}" y="{ky-9}" width="26" height="16" fill="#ffffff" stroke="{BLUE}" stroke-width="2"/>')
            elif kind == "process":
                self.add(f'<circle cx="{kx+13}" cy="{ky-1}" r="9" fill="#ffffff" stroke="{BLUE}" stroke-width="2"/>')
            elif kind == "store":
                for yy in (ky - 8, ky + 6):
                    self.add(f'<line x1="{kx}" y1="{yy}" x2="{kx+26}" y2="{yy}" stroke="{BLUE}" stroke-width="2"/>')
            elif kind == "subnet":
                self.add(f'<rect x="{kx}" y="{ky-9}" width="26" height="16" fill="{TINT}" stroke="{BLUE}" stroke-width="1"/>')
            elif kind == "boundary":
                self.add(f'<line x1="{kx}" y1="{ky-1}" x2="{kx+26}" y2="{ky-1}" stroke="{RED}" stroke-width="1.6" stroke-dasharray="6 4"/>')
            elif kind in ("request", "response"):
                dash = ' stroke-dasharray="5 4"' if kind == "response" else ""
                self.add(f'<path d="M{kx},{ky-1} L{kx+26},{ky-1}" stroke="{INK}" stroke-width="1.6"{dash} marker-end="url(#arrow)"/>')
            self.text(kx + 34, ky + 4, label, 12.5)
            kx += 34 + len(label) * 6.9 + 30

    def subnet(self, x, y, w, h, name, detail):
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{TINT}" stroke="{BLUE}" stroke-width="1"/>')
        self.text(x + 12, y + 20, name, 12.5, True, BLUE)
        self.text(x + 12, y + 37, detail, 12, fill=MID)

    def save(self, path, description):
        body = "\n".join(self.o)
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}" font-family="Arial, Helvetica, sans-serif" role="img">
<title>{description}</title>
<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{INK}"/></marker></defs>
<rect width="100%" height="100%" fill="#ffffff"/>
{body}
</svg>
'''
        open(path, "w").write(svg)


def container_diagram():
    s = Sheet(1400, 870)
    s.boundary(340, 50, 1020, 500, "AZURE PRIVATE NETWORK")
    s.box(40, 90, 220, 110, "Receiver", ["[External system]"], ["Sender software and a TPM.", "Sends position reports."], False)
    s.box(40, 270, 220, 90, "Entra ID", ["[External system]"], ["Gives access tokens."], False)
    s.box(40, 430, 220, 110, "Viewer", ["[Person or external system]"], ["Sends a request for", "the latest positions."], False)
    s.box(380, 230, 230, 150, "Ingest service", ["[Container]", "Python, FastAPI, on Container Apps"], ["Examines reports. Puts them", "in the queue. Gives the", "latest positions."])
    s.box(720, 100, 210, 110, "Queue", ["[Container]", "Redis, on Container Apps"], ["Keeps batches until the", "worker gets them."])
    s.box(1050, 100, 210, 110, "Worker", ["[Container]", "Python, on Container Apps"], ["Writes batches to", "the database."])
    s.cylinder(1040, 370, 230, 150, "Database", ["[Container]", "Azure Database for PostgreSQL"], ["Keeps all reports and the", "latest position of each object."])
    s.line([(150, 200), (150, 270)], 1, (150, 235))
    s.line([(260, 145), (310, 145), (310, 275), (380, 275)], 2, (310, 210))
    s.line([(260, 485), (310, 485), (310, 335), (380, 335)], 3, (310, 410))
    s.line([(495, 230), (495, 155), (720, 155)], 4, (600, 155))
    s.line([(930, 155), (1050, 155)], 5, (990, 155))
    s.line([(1155, 210), (1155, 372)], 6, (1155, 290))
    s.line([(495, 380), (495, 455), (1040, 455)], 7, (760, 455))
    s.table(40, 580, [56, 570, 254], ["NO.", "WHAT OCCURS", "HOW"], [
        ["1", "The receiver gets an access token from Entra ID.", "HTTPS/443"],
        ["2", "The receiver sends reports to the ingest service.", "HTTPS/443 + access token"],
        ["3", "The viewer sends a request for the latest positions.", "HTTPS/443 + access token"],
        ["4", "The ingest service puts batches in the queue.", "Redis, TCP/6379"],
        ["5", "The worker gets batches from the queue.", "Redis, TCP/6379"],
        ["6", "The worker writes rows to the database.", "PostgreSQL with TLS, TCP/5432"],
        ["7", "The ingest service reads the latest positions.", "PostgreSQL with TLS, TCP/5432"],
    ])
    s.key(40, 836, [("outside", "External to the system"), ("part", "Part of the system"), ("boundary", "Network boundary"), ("request", "Connection, with a number")])
    s.title_block(960, 580, "Sensors platform: container diagram", "C4 model, level 2")
    s.save("container-diagram.svg", "Container diagram of the sensors platform")


def sequence(path, title, people, groups, steps, rows, description, height_extra=0):
    """people: (name, x). steps: (kind, from, to, mark) or ('self', who, mark)."""
    top, gap = 150, 58
    life_end = top + gap * len(steps) + 30
    table_y = life_end + 70
    key_y = max(table_y + 28 * (len(rows) + 1), table_y + 136) + 32
    s = Sheet(1400, key_y + 34)
    xs = dict(people)
    for label, x1, x2 in groups:
        s.boundary(x1, 40, x2 - x1, life_end - 10, label)
    for name, x in people:
        s.add(f'<line x1="{x}" y1="{top-30}" x2="{x}" y2="{life_end}" stroke="#7b8794" stroke-width="1.2"/>')
        s.add(f'<rect x="{x-85}" y="{top-78}" width="170" height="48" rx="3" fill="#ffffff" stroke="{BLUE}" stroke-width="2"/>')
        s.text(x, top - 48, name, 15, True, anchor="middle")
    for i, step in enumerate(steps):
        y = top + gap * i + 20
        if step[0] == "self":
            _, who, mark = step
            x = xs[who]
            s.add(f'<rect x="{x-9}" y="{y-16}" width="18" height="32" fill="#ffffff" stroke="{INK}" stroke-width="1.6"/>')
            s.add(f'<circle cx="{x+34}" cy="{y}" r="12" fill="{INK}"/>')
            s.text(x + 34, y + 4.5, mark, 13, True, "#ffffff", "middle")
        else:
            kind, a, b, mark = step
            s.line([(xs[a], y), (xs[b], y)], mark, ((xs[a] + xs[b]) / 2, y), dashed=(kind == "response"))
    s.table(40, table_y, [56, 824], ["NO.", "WHAT OCCURS"], rows)
    s.key(40, key_y, [("request", "Request"), ("response", "Response"), ("boundary", "Trust boundary")])
    s.title_block(960, table_y, title, "UML sequence diagram")
    s.save(path, description)


def good_token():
    people = [("TPM", 170), ("Sender", 400), ("Entra ID", 700), ("Container Apps", 1000), ("Ingest service", 1240)]
    groups = [("RECEIVER", 60, 510), ("AZURE PRIVATE NETWORK", 890, 1350)]
    steps = [("request", "Sender", "TPM", 1), ("response", "TPM", "Sender", 2), ("request", "Sender", "Entra ID", 3),
             ("response", "Entra ID", "Sender", 4), ("request", "Sender", "Container Apps", 5), ("self", "Container Apps", 6),
             ("request", "Container Apps", "Ingest service", 7), ("response", "Ingest service", "Sender", 8)]
    rows = [["1", "The sender tells the TPM to sign a request. The private key stays in the TPM."],
            ["2", "The TPM gives the signature to the sender."],
            ["3", "The sender sends the signed request to Entra ID. The request identifies the receiver."],
            ["4", "Entra ID gives an access token to the sender. The token is correct for one hour."],
            ["5", "The sender sends the reports and the access token to Container Apps."],
            ["6", "Container Apps examines the token. Signed by Entra ID? For this service? In its time limit?"],
            ["7", "Container Apps gives the reports to the ingest service."],
            ["8", "The ingest service sends a response to the sender: it accepted the reports."]]
    sequence("device-identity-correct-token.svg", "Receiver identity: correct token", people, groups, steps, rows,
             "Sequence diagram: a receiver with a correct access token")


def bad_token():
    people = [("Sender", 300), ("Container Apps", 800), ("Ingest service", 1160)]
    groups = [("AZURE PRIVATE NETWORK", 690, 1350)]
    steps = [("request", "Sender", "Container Apps", 1), ("self", "Container Apps", 2), ("response", "Container Apps", "Sender", 3)]
    rows = [["1", "A sender sends reports with no access token, or with an incorrect token."],
            ["2", "Container Apps examines the token. One result is not correct."],
            ["3", "Container Apps does not accept the reports. It sends error 401 to the sender."],
            ["", "The ingest service receives nothing."]]
    sequence("device-identity-incorrect-token.svg", "Receiver identity: incorrect token", people, groups, steps, rows,
             "Sequence diagram: a sender with no access token or an incorrect token")


def data_flow():
    s = Sheet(1400, 1100)
    s.boundary(270, 170, 310, 250, "TRUST BOUNDARY: RECEIVER")
    s.boundary(640, 50, 720, 490, "TRUST BOUNDARY: AZURE PRIVATE NETWORK")
    s.outside(40, 70, 200, 70, ["Entra ID", "Gives access tokens."])
    s.outside(40, 440, 200, 90, ["Viewer", "Sends a request for", "the latest positions."])
    s.store(300, 330, 130, 46, ["TPM", "private key"])
    s.process(500, 260, 46, ["Sender"])
    s.process(730, 260, 54, ["Container", "Apps", "token check"])
    s.process(930, 260, 48, ["Ingest", "service"])
    s.store(1040, 119, 130, 46, ["Redis", "queue"])
    s.process(1270, 142, 42, ["Worker"])
    s.store(1170, 379, 150, 46, ["PostgreSQL"])
    s.line([(430, 353), (500, 353), (500, 306)], "A", (500, 334))
    s.line([(500, 214), (500, 105), (240, 105)], "B", (370, 105))
    s.line([(140, 140), (140, 240), (459, 240)], "C", (140, 195))
    s.line([(546, 260), (676, 260)], "D", (610, 260))
    s.line([(784, 260), (882, 260)], "E", (833, 260))
    s.line([(930, 212), (930, 142), (1040, 142)], "F", (985, 142))
    s.line([(1170, 142), (1228, 142)], "G", (1199, 142))
    s.line([(1270, 184), (1270, 379)], "H", (1270, 285))
    s.line([(240, 465), (730, 465), (730, 314)], "I", (400, 465))
    s.line([(1170, 402), (950, 402), (950, 304)], "J", (1060, 402))
    s.line([(910, 304), (910, 505), (240, 505)], "K", (480, 505))
    s.table(40, 580, [60, 420, 110, 730], ["FLOW", "DATA THAT MOVES", "BOUNDARY", "WHAT EXAMINES THE DATA"], [
        ["A", "Signature", "No", ""],
        ["B", "Signed request for an access token", "Yes", "Entra ID compares the signature with the certificate of the receiver."],
        ["C", "Access token", "Yes", "Entra ID signs the token. The token is correct for one hour."],
        ["D", "Reports and access token", "Yes", "Container Apps examines the token."],
        ["E", "Reports and requests that have a correct token", "No", ""],
        ["F", "Batches of reports", "No", ""],
        ["G", "Batches of reports", "No", ""],
        ["H", "Rows", "No", ""],
        ["I", "Request for the latest positions, and access token", "Yes", "Container Apps examines the token."],
        ["J", "Latest position of each object", "No", ""],
        ["K", "Latest positions", "Yes", "Only a viewer with a correct token gets the response. TLS encrypts the response."],
    ])
    s.key(40, 956, [("outside", "External to the system"), ("process", "Process"), ("store", "Data store"), ("boundary", "Trust boundary"), ("request", "Data flow, with a letter")])
    s.title_block(960, 944, "Sensors platform: data flow", "Data flow diagram")
    s.save("data-flow.svg", "Data flow diagram of the sensors platform with trust boundaries")


def network():
    """The lab with deploy_firewall and registry_private both on."""
    s = Sheet(1400, 1582)
    s.boundary(310, 50, 975, 720, "VIRTUAL NETWORK 10.40.0.0/24")
    s.subnet(340, 95, 600, 420, "SUBNET snet-apps 10.40.0.0/26", "Container Apps environment")
    s.subnet(970, 95, 290, 420, "SUBNET snet-database", "10.40.0.64/28")
    s.subnet(340, 575, 275, 170, "SUBNET snet-endpoints", "10.40.0.80/28")
    s.subnet(635, 575, 310, 170, "SUBNET AzureFirewallSubnet", "10.40.0.128/26")
    s.subnet(965, 575, 295, 170, "SUBNET AzureFirewallManagementSubnet", "10.40.0.192/26")
    s.lines(1112, 660, ["Azure manages the firewall here.", "The Basic tier needs it.", "No traffic of the lab."], 12.5, 17, MID)
    s.outside(40, 160, 200, 95, ["Internet", "Receivers and", "viewers."])
    s.outside(425, 830, 200, 95, ["Container registry", "Azure service. Keeps", "the container images."])
    s.outside(760, 830, 200, 95, ["Internet", "Names on the", "allow-list only."])
    s.box(370, 160, 185, 95, "Ingest service", ["Public address"], ["HTTPS/443"])
    s.box(700, 160, 175, 95, "Queue", ["No public address"], ["Redis, TCP/6379"])
    s.box(700, 330, 175, 95, "Worker", ["No public address"], ["Accepts no connections"])
    s.cylinder(1028, 230, 175, 200, "Database", ["No public address"], ["PostgreSQL", "TCP/5432"])
    s.box(450, 625, 150, 95, "Private endpoint", ["No public address"], ["HTTPS/443"])
    s.box(785, 625, 150, 95, "Firewall", ["Azure Firewall Basic"], ["Allows by name"])
    s.line([(240, 207), (370, 207)], 1, (280, 207))
    s.line([(555, 207), (700, 207)], 2, (627, 207))
    s.line([(787, 330), (787, 255)], 3, (787, 293))
    s.line([(875, 377), (1028, 377)], 4, (955, 377))
    s.line([(462, 255), (462, 470), (1115, 470), (1115, 432)], 5, (590, 470))
    s.line([(525, 515), (525, 625)], 6, (525, 545))
    s.line([(525, 720), (525, 830)], 7, (525, 800))
    s.line([(860, 515), (860, 625)], 8, (860, 545))
    s.line([(860, 720), (860, 830)], 9, (860, 800))
    s.table(40, 970, [56, 260, 220, 150, 634], ["NO.", "FROM", "TO", "PROTOCOL/PORT", "NOTES"], [
        ["1", "Internet", "Ingest service", "HTTPS/443", "The only public address. Container Apps examines the access token."],
        ["2", "Ingest service", "Queue", "TCP/6379", "Redis protocol. Internal to the environment."],
        ["3", "Worker", "Queue", "TCP/6379", "Redis protocol. Internal to the environment."],
        ["4", "Worker", "Database", "TCP/5432", "PostgreSQL with TLS. The worker identity signs in. No password. It can write."],
        ["5", "Ingest service", "Database", "TCP/5432", "PostgreSQL with TLS. The ingest identity signs in. No password. It can read."],
        ["6", "Container Apps environment", "Private endpoint", "HTTPS/443", "Gets the container images. Each part signs in with its own identity."],
        ["7", "Private endpoint", "Container registry", "HTTPS/443", "Azure Private Link. The public path of the registry is closed."],
        ["8", "Container Apps environment", "Firewall", "All", "A route on snet-apps sends all traffic that leaves the network to the firewall."],
        ["9", "Firewall", "Internet", "HTTPS/443", "Names on the allow-list only. The firewall refuses and records all others."],
        ["", "Internet", "Queue, worker, database", "None", "No connection is possible. These parts have no public address."],
        ["", "Other subnets", "Database", "None", "The database subnet rules permit TCP/5432 from snet-apps only. Setting read. Not yet tested."],
        ["", "Other subnets", "Private endpoint", "None", "The snet-endpoints rules permit TCP/443 from snet-apps only. Setting read. Not yet tested."],
    ])
    s.key(40, 1378, [("outside", "External to the virtual network"), ("subnet", "Subnet"), ("part", "Part of the system"), ("boundary", "Virtual network"), ("request", "Permitted connection")])
    s.title_block(960, 1412, "Sensors platform: network diagram", "Network diagram", revision="C", status="PARTLY MADE. SEE PAGE.", date="2026-12-12")
    s.save("network-diagram.svg", "Network diagram of the sensors platform")


def as_built():
    """What exists today. The other sheets show planned work."""
    s = Sheet(1400, 900)
    s.boundary(30, 50, 1340, 230, "APPLIED IN AZURE AND DATADOG")
    s.boundary(30, 320, 1340, 240, "TESTED ON ONE COMPUTER, AND ON EACH PUSH")
    s.box(60, 120, 200, 110, "Terraform", ["[Code in monitoring/]"], ["Makes the parts", "in this row."])
    s.box(350, 120, 220, 110, "App registration", ["[Entra ID]"], ["Federated credential.", "No stored secret."])
    s.box(670, 120, 220, 110, "Datadog", ["[External service]"], ["Sends an alert when", "logs stop."], False)
    s.box(990, 120, 220, 110, "Azure subscription", ["[Azure]"], ["Metrics.", "Read-only access."])
    s.line([(260, 175), (350, 175)], 1, (305, 175))
    s.line([(670, 175), (570, 175)], 2, (620, 175))
    s.line([(890, 175), (990, 175)], 3, (940, 175))
    s.box(60, 395, 190, 110, "Simulator", ["[Test tool]"], ["Sends invented", "reports."], False)
    s.box(330, 395, 210, 110, "Ingest service", ["[Python, FastAPI]"], ["Examines reports.", "Sends 503 when full."])
    s.box(620, 395, 190, 110, "Queue", ["[Redis stream]"], ["Keeps batches.", "Has a limit."])
    s.box(890, 395, 170, 110, "Worker", ["[Python]"], ["Writes batches."])
    s.cylinder(1140, 385, 200, 135, "Database", ["[PostgreSQL]"], ["Keeps each report", "one time."])
    s.line([(250, 450), (330, 450)], 4, (290, 450))
    s.line([(540, 450), (620, 450)], 5, (580, 450))
    s.line([(810, 450), (890, 450)], 6, (850, 450))
    s.line([(1060, 450), (1140, 450)], 7, (1100, 450))
    s.table(40, 600, [56, 594, 230], ["NO.", "WHAT OCCURS", "WHERE TO LOOK"], [
        ["1", "Terraform makes the app registration, the role and the alert.", "monitoring/"],
        ["2", "Datadog signs in as the app registration. No secret is stored.", "docs/decisions/0002"],
        ["3", "Datadog reads metrics from one subscription. It can change nothing.", "docs/decisions/0001"],
        ["4", "The simulator sends invented reports to the ingest service.", "sensors/simulator/"],
        ["5", "The ingest service puts batches in the queue. It sends 503 when the queue is full.", "docs/decisions/0004"],
        ["6", "The worker gets batches from the queue.", "sensors/app/worker.py"],
        ["7", "The worker writes to the database. A report that comes two times is kept one time.", "docs/decisions/0005"],
    ])
    s.key(40, 862, [("outside", "External to the system"), ("part", "Part of the system"), ("boundary", "Where the part operates"), ("request", "Connection, with a number")])
    s.title_block(960, 600, "Azure lab: what exists today", "Block diagram", status="MADE AND TESTED")
    s.save("as-built.svg", "Block diagram of what exists today in the azure-lab repository")


if __name__ == "__main__":
    container_diagram()
    good_token()
    bad_token()
    data_flow()
    network()
    as_built()
