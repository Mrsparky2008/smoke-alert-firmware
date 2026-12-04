"""Shared helpers for the rev E boards (opto board + power board). Run everything with KiCad 10's python."""
import os, re
import pcbnew
from pcbnew import VECTOR2I, FromMM

FPDIR = os.path.join(os.environ["LOCALAPPDATA"], r"Programs\KiCad\10.0\share\kicad\footprints")
RES = "R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"
RES_V = "R_Axial_DIN0207_L6.3mm_D2.5mm_P2.54mm_Vertical"
HV = {"AC_L", "AC_LF", "N", "I", "Q1B", "Q1E", "LED_A", "TEST_V", "TEST_D", "TEST_SRC"}

# Geometry shared by both boards (top level seen from above, y = 0 at the antenna end)
W_O, H_O = 35.0, 99.0                     # opto board
GAP_LO = 2.0                              # gap between opto board and 4G board
LX = W_O + GAP_LO                         # 4G board's left edge (it sits to the right of the opto board)
W_L, H_L = 33.13, 110.54                  # 4G board (maker's DXF)
W_B, H_B = LX + W_L, H_L                  # power board = the footprint of the whole top level
OPTO_HOLES = [(3.0, 2.66), (W_O - 3.0, 2.66), (3.0, H_O - 2.66), (W_O - 3.0, H_O - 2.66)]
LILY_HOLES = [(LX + x, y) for x, y in [(2.66, 2.66), (30.47, 2.66), (2.66, 108.22), (30.47, 108.22)]]


def P(x, y):
    return VECTOR2I(FromMM(x), FromMM(y))


class Board:
    def __init__(self, path, mains_clear=2.4):
        self.path = path
        self.b = b = pcbnew.NewBoard(path)
        ds = b.GetDesignSettings()
        ds.SetCopperLayerCount(2)
        ds.m_TrackMinWidth = FromMM(0.2); ds.m_MinClearance = FromMM(0.25)
        ns = ds.m_NetSettings
        d = ns.GetDefaultNetclass()
        d.SetTrackWidth(FromMM(0.4)); d.SetClearance(FromMM(0.3))
        d.SetViaDiameter(FromMM(0.9)); d.SetViaDrill(FromMM(0.45))
        pw = pcbnew.NETCLASS("Power")
        pw.SetTrackWidth(FromMM(0.8)); pw.SetClearance(FromMM(0.3))
        pw.SetViaDiameter(FromMM(1.2)); pw.SetViaDrill(FromMM(0.6))
        ns.SetNetclass("Power", pw)
        for n in ["VBUS", "5V_IN", "GND", "N", "I", "TEST_SRC"]:
            ns.SetNetclassPatternAssignment(n, "Power")
        mn = pcbnew.NETCLASS("Mains")
        mn.SetTrackWidth(FromMM(1.0)); mn.SetClearance(FromMM(mains_clear))
        mn.SetViaDiameter(FromMM(1.4)); mn.SetViaDrill(FromMM(0.7))
        ns.SetNetclass("Mains", mn)
        for n in ["AC_L", "AC_LF"]:
            ns.SetNetclassPatternAssignment(n, "Mains")
        self.nets = {}

    def net(self, name):
        if name not in self.nets:
            n = pcbnew.NETINFO_ITEM(self.b, name); self.b.Add(n); self.nets[name] = n
        return self.nets[name]

    def fp(self, lib, name, ref, value, x, y, rot=0, padnets=None):
        f = pcbnew.FootprintLoad(os.path.join(FPDIR, lib + ".pretty"), name)
        if f is None:
            raise SystemExit(f"footprint not found: {lib}:{name}")
        f.SetReference(ref); f.SetValue(value); f.SetPosition(P(x, y)); f.SetOrientationDegrees(rot)
        self.b.Add(f)
        for pad in f.Pads():
            n = (padnets or {}).get(pad.GetNumber())
            if n:
                pad.SetNet(self.net(n))
        return f

    @staticmethod
    def padxy(f, num):
        p = next(p for p in f.Pads() if p.GetNumber() == num)
        return pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)

    def hole(self, i, x, y):
        h = self.fp("MountingHole", "MountingHole_3.2mm_M3", f"H{i}", "M3", x, y)
        h.Reference().SetVisible(False); h.Value().SetVisible(False)

    def edge_poly(self, pts):
        for p1, p2 in zip(pts, pts[1:] + pts[:1]):
            s = pcbnew.PCB_SHAPE(self.b); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(P(*p1)); s.SetEnd(P(*p2)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FromMM(0.1))
            self.b.Add(s)

    def keepout(self, x1, y1, x2, y2, name=""):
        z = pcbnew.ZONE(self.b); z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); z.SetLayerSet(ls)
        o = z.Outline(); o.NewOutline()
        for x, y in [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]:
            o.Append(FromMM(x), FromMM(y))
        if name: z.SetZoneName(name)
        self.b.Add(z)

    def text(self, s, x, y, size=1.0, layer=pcbnew.F_SilkS, bold=False, angle=0, mirrored=False):
        t = pcbnew.PCB_TEXT(self.b)
        t.SetText(s); t.SetPosition(P(x, y)); t.SetLayer(layer)
        t.SetTextSize(VECTOR2I(FromMM(size), FromMM(size))); t.SetTextThickness(FromMM(size * 0.15))
        t.SetBold(bold)
        if angle: t.SetTextAngle(pcbnew.EDA_ANGLE(angle, pcbnew.DEGREES_T))
        if mirrored: t.SetMirrored(True)
        self.b.Add(t); return t

    def save(self, dsn):
        self.b.Save(self.path)
        print("saved", self.path, "dsn:", pcbnew.ExportSpecctraDSN(self.b, dsn))


def _sexp(text):
    toks = re.findall(r'"[^"]*"|\(|\)|[^\s()]+', text)
    stack = [[]]
    for tk in toks:
        if tk == "(":
            stack.append([])
        elif tk == ")":
            done = stack.pop(); stack[-1].append(done)
        else:
            stack[-1].append(tk.strip('"'))
    return stack[0][0]


def import_ses(pcb_path, ses_path, extra=None):
    board = pcbnew.LoadBoard(pcb_path)
    board.GetDesignSettings().m_TrackMinWidth = FromMM(0.2)
    ses = _sexp(open(ses_path, encoding="utf-8").read())
    routes = next(x for x in ses if isinstance(x, list) and x[0] == "routes")
    res = next(x for x in routes if isinstance(x, list) and x[0] == "resolution")
    scale = {"um": 1e-3, "mm": 1.0, "mil": 0.0254}[res[1]] / float(res[2])
    vias = {}
    lib = next((x for x in routes if isinstance(x, list) and x[0] == "library_out"), [])
    for ps in lib[1:]:
        if isinstance(ps, list) and ps[0] == "padstack":
            shape = next(s for s in ps if isinstance(s, list) and s[0] == "shape")
            vias[ps[1]] = float(shape[1][2]) * scale
    for tr in list(board.GetTracks()):
        board.Remove(tr)
    layers = {"F.Cu": pcbnew.F_Cu, "B.Cu": pcbnew.B_Cu}
    nw = next(x for x in routes if isinstance(x, list) and x[0] == "network_out")
    nwires = nvias = 0
    for n in nw[1:]:
        for item in n[2:]:
            if item[0] == "wire":
                path = item[1]; width = float(path[2]) * scale
                xy = [float(v) * scale for v in path[3:]]
                pts = [(xy[i], -xy[i + 1]) for i in range(0, len(xy), 2)]
                for a, c in zip(pts, pts[1:]):
                    t = pcbnew.PCB_TRACK(board)
                    t.SetStart(P(*a)); t.SetEnd(P(*c)); t.SetWidth(FromMM(width))
                    t.SetLayer(layers[path[1]]); t.SetNet(board.FindNet(n[1])); board.Add(t); nwires += 1
            elif item[0] == "via":
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(P(float(item[2]) * scale, -float(item[3]) * scale))
                dd = vias.get(item[1], 0.9)
                v.SetWidth(FromMM(dd)); v.SetDrill(FromMM(round(dd / 2, 2)))
                v.SetNet(board.FindNet(n[1])); board.Add(v); nvias += 1
    if extra:
        extra(board)
    board.Save(pcb_path)
    print(f"imported {nwires} track segments, {nvias} vias")
