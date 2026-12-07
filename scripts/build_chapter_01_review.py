#!/usr/bin/env python3
"""Build an author-review PDF and editable vector thumbnail sheets.
No artwork is generated or altered. The scenario and sketches remain separable.
Run with the project's reportlab and PyMuPDF dependencies.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import re
from pathlib import Path
from xml.sax.saxutils import escape

import fitz
from reportlab.lib import colors
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph
from reportlab.graphics import renderPDF, renderSVG
from reportlab.graphics.shapes import Drawing, Rect, Circle, Ellipse, Polygon, Line, String

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "storyboards/chapter_01_script_v01.json"
SOURCE_MAP = ROOT / "storyboards/chapter_01_source_map_v01.json"
THUMBS = ROOT / "storyboards/chapter_01_thumbnails_v01"
PDF = ROOT / "exports/chapter_01_script_and_thumbnails_review.pdf"
PILOT = ROOT / "exports/xfiles_style_test/comic_pilot.pdf"

pdfmetrics.registerFont(TTFont("Studio", str(ROOT / "assets/fonts/DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("StudioBold", str(ROOT / "assets/fonts/DejaVuSans-Bold.ttf")))
pdfmetrics.registerFontFamily("Studio", normal="Studio", bold="StudioBold")
C = colors.HexColor
INK = C("#202C32")
MUTED = C("#536267")
TEAL = C("#315C60")
PALE = C("#E9EFEC")
PAPER = C("#FCFAF6")
COPPER = C("#955933")
LIGHT_GOLD = C("#F7E6CD")
RULE = C("#CBD4D0")
WHITE = colors.white
ACTORS = {"C01": C("#344F60"), "C11": C("#9B5846"), "C12": C("#426F68")}
ACTOR_NAMES = {"C01": "герой", "C11": "официантка", "C12": "бармен", "G04": "посетители"}
TYPE_LABEL = {
    "verbatim": "Д", "contiguous_excerpt": "Ф", "abridged": "С", "abridgement": "С",
    "excerpt": "Ф", "adaptation": "А", "adapted": "А", "proposed": "А", "adapted_caption": "А",
    "source_derived": "А", "proposed_bridge": "А", "proposed_link": "А", "adaptation_proposal": "А",
}
NAME = {
    "artem": "герой", "hero": "герой", "C01": "герой", "waitress": "официантка", "C11": "официантка",
    "bartender": "бармен", "C12": "бармен", "narrator": "авторский текст", "max":"Макс", "letter":"письмо",
    "sound": "звук", "environment": "среда", "source_object":"внутрикадровый текст",
}
KIND = {"speech": "реплика", "caption": "подпись", "thought": "мысль", "sfx": "звук",
        "sound": "звук", "letter": "письмо", "sign": "надпись", "diegetic_text": "надпись",
        "document": "письмо", "inscription": "надпись"}


def val(v):
    if v is None:
        return ""
    if isinstance(v, dict):
        return "; ".join(f"{k}: {val(x)}" for k, x in v.items())
    if isinstance(v, list):
        return "; ".join(val(x) for x in v)
    return str(v)

# Human-facing version of the machine-state values preserved in the pilot.
# The source JSON is not changed.
PILOT_STATES = {
    "eyes: closed":"глаза закрыты","eyes: opening":"открывает глаза",
    "glass: not_visible":"бокал вне кадра","glass: not_yet_on_table":"бокал ещё не поставлен",
    "glass: filled_on_table":"полный бокал на столе","glass_count_hero_table: 1":"на столе героя один бокал",
    "glass: being_emptied_in_right_hand":"допивает из бокала в правой руке",
    "glass_at_panel_end: empty":"к концу кадра бокал пуст",
    "glass: empty_on_table_near_right_hand":"пустой бокал у правой руки",
    "glass: empty_on_same_table":"пустой бокал на прежнем столе","glass: empty_upright_on_table":"пустой бокал стоит на столе",
    "left_wrist: covered":"левое запястье скрыто одеждой",
    "left_wrist: out_of_frame_covered":"левое запястье скрыто одеждой, вне кадра",
    "hero_screen_side: left":"герой слева","waitress_screen_side: right":"официантка справа",
    "waitress_enters_from: screen_right":"официантка подходит справа",
    "waitress: at_screen_right_edge_or_offscreen_right":"официантка у правого края или вне кадра",
    "pain: absent":"боль прошла","room: BAR_V03_NO_PAINTINGS":"принятый бар без картин",
    "lights: flame_lanterns_candles_torches_only":"источники света: фонари, свечи и факелы с живым пламенем",
    "doors_or_windows_to_exterior: none":"наружных дверей и окон нет",
    "paintings_or_frames: none":"картин и рам нет","exit_visible: False":"выход не виден",
    "exterior_windows_visible: False":"окон наружу не видно",
    "wall_state: continuous_panelling_muted_red_wall_no_frames":"непрерывная приглушённо-красная стена, без рам",
    "memory: skills_present_personal_history_unavailable":"навыки сохранены, личная история недоступна",
    "no_hud: True":"без интерфейсной графики","no_new_injury: True":"новой травмы нет",
    "bill_requested: True":"счёт запрошен","bill_delivered: False":"счёт ещё не принесли",
    "payment_made: False":"оплаты ещё нет","no_receipt_or_skull_bowl_yet: True":"бумажки и чаши-черепа ещё нет",
    "memory: autobiographical_amnesia_fully_realized":"осознал амнезию",
    "name_known_to_hero: False":"собственного имени не знает","letter: unseen_in_pocket":"письмо ещё не обнаружено, в кармане",
}
PILOT_PREFIXES={"transition":"переход","patrons":"посетители","deer_head":"олень","no_effects":"без эффектов","waitress":"официантка"}

def continuity_for_pdf(value):
    parts=val(value).split("; ")
    out=[]
    for item in parts:
        if item in PILOT_STATES:
            item=PILOT_STATES[item]
        elif ": " in item and item.split(": ",1)[0] in PILOT_PREFIXES:
            k,v=item.split(": ",1)
            item=PILOT_PREFIXES[k]+": "+v
        item=item.replace("side=anatomical_left","анатомически слева").replace("visible=true","видимы")
        item=item.rstrip(".")
        if item not in out: out.append(item)
    return "; ".join(out)


def q(s):
    return escape(val(s)).replace("\n", "<br/>")


def pages_text(v):
    return ", ".join(str(x) for x in v) if isinstance(v, list) else str(v or "—")


def text_sequence(p):
    entries = p.get("dialogue", []) + p.get("captions", []) + p.get("sounds", []) + p.get("texts", [])
    indexed = {t["id"]: t for t in entries if t.get("id")}
    ordered = [indexed.pop(t) for t in p.get("text_reading_order", []) if t in indexed]
    return ordered + list(indexed.values()) + [t for t in entries if not t.get("id")]


def label_type(t):
    typ = t.get("quotation_type", "")
    return TYPE_LABEL.get(typ, typ or "А")


def cam_short(shot):
    shot = val(shot).lower()
    if any(s in shot for s in ("деталь", "сверхкруп", "макро", "предметный")):
        return "ДЕТ."
    if "крупн" in shot:
        return "КП"
    if "общ" in shot or "дальн" in shot or "панорам" in shot:
        return "ОП"
    if "субъект" in shot or "pov" in shot or "от перв" in shot:
        return "POV"
    return "СП"


def body_scale(v):
    try:
        return min(1.4, max(.17, float(v)))
    except (TypeError, ValueError):
        s = val(v).lower()
        if "круп" in s or "close" in s: return .92
        if "общ" in s or "wide" in s or "small" in s: return .38
        return .64


def facing_angle(v):
    s = val(v).lower()
    if "вниз-влево" in s: return -3*math.pi/4
    if "left" in s or "влев" in s or "слева" in s: return math.pi
    if "right" in s or "вправ" in s or "справа" in s: return 0
    if "up" == s or "вверх" in s or "внутрь зала" in s or "вперёд" in s or "наружу" in s: return math.pi / 2
    if "down" == s or "вниз" in s: return -math.pi / 2
    if "back" in s or "спиной" in s or "в глуб" in s: return math.pi / 2
    if "назад" in s: return -math.pi/2
    if "к улице" in s: return math.pi/2
    return None


def drawing_for(page, selected=None):
    """Vector schema: actors are explicit placement signs, not representations.
    Coordinates from script, normalized within each panel. Text zone proportions
    are approximate and are exposed as editable SVG shapes.
    """
    d = Drawing(400, 600)
    d.add(Rect(0, 0, 400, 600, fillColor=WHITE, strokeColor=INK, strokeWidth=1.2))
    area_x, area_y, area_w, area_h = 8, 8, 384, 584
    for index,p in enumerate(page["panels"], 1):
        x, y, w, h = [float(v) for v in p["rect"]]
        x = area_x + x * area_w
        y = area_y + (1 - y - h) * area_h
        w *= area_w; h *= area_h
        inset = 2
        x += inset; y += inset; w -= 2*inset; h -= 2*inset
        is_selected = not selected or p["id"] in selected
        d.add(Rect(x,y,w,h, fillColor=PALE if is_selected else C("#F6F7F6"),
                   strokeColor=TEAL if is_selected else RULE, strokeWidth=1.6))
        # Number and camera distance occupy narrow outer header, not action zone.
        d.add(Rect(x,y+h-20,w,20, fillColor=INK if is_selected else MUTED, strokeColor=None))
        d.add(String(x+5,y+h-15,str(index), fontName="StudioBold", fontSize=12, fillColor=WHITE))
        d.add(String(x+w-5,y+h-15,cam_short(p.get("shot","")), textAnchor="end",
                     fontName="StudioBold", fontSize=11, fillColor=WHITE))
        ac = p.get("actors", [])
        items = p.get("schematic_items", [])
        # Actor signs and props use supplied plot positions. Reserve an interior
        # frame for glyphs, rather than depicting body or inferred environment.
        frame_bottom = y+5
        frame_top = y+h-23
        inner_h = max(frame_top-frame_bottom, 10)
        inner_w = max(w-10,10)
        actors=[]
        for actor in ac:
            aid = str(actor.get("id",actor.get("label","?")))
            px = x+5 + max(.03,min(.97,float(actor.get("x", .5))))*inner_w
            py = frame_bottom+(1-max(.03,min(.97,float(actor.get("y",.5)))))*inner_h
            sc = body_scale(actor.get("scale",.65))
            rad = max(8.0,min(23, min(w,h)*(.06 + sc*.08)))
            px = max(x+rad+4,min(x+w-rad-4,px))
            py = max(frame_bottom+rad+8,min(frame_top-rad-1,py))
            actors.append((aid,px,py,rad,actor))
        # Explicit prop positions from scenario, rendered as annotation
        # callouts after actors and text boxes to avoid collisions.
        props=[]
        for item in items:
            name=val(item.get("label",item.get("id","предмет")))
            px=x+5+max(.025,min(.975,float(item.get("x",.5))))*inner_w
            py=frame_bottom+(1-max(.025,min(.975,float(item.get("y",.5)))))*inner_h
            props.append((name,px,py))
        def overlap_area(a,b):
            return max(0,min(a[0]+a[2],b[0]+b[2])-max(a[0],b[0])) * max(0,min(a[1]+a[3],b[1]+b[3])-max(a[1],b[1]))
        for aid,px,py,rad,actor in actors:
            color=ACTORS.get(aid,C("#697A7B"))
            d.add(Circle(px,py,rad,fillColor=color,strokeColor=WHITE,strokeWidth=.9))
            label=aid if len(aid)<8 else aid[:6]+"…"
            fs=min(10.5,max(7.0,rad*.82))
            d.add(String(px,py-fs*.35,label,textAnchor="middle",fontName="StudioBold",fontSize=fs,fillColor=WHITE))
            facing=val(actor.get("facing","")).lower()
            angle=facing_angle(facing)
            if angle is None:
                targets={"к двери":"двер", "к стене":"стен", "в зеркало":"зеркал", "к улице":"улиц"}
                word=targets.get(facing)
                point=next(((xx,yy) for label,xx,yy in props if word and word in label.lower()),None)
                if point:
                    angle=math.atan2(point[1]-py,point[0]-px)
            if angle is not None:
                ux,uy=math.cos(angle),math.sin(angle)
                ax,ay=px+ux*(rad+2),py+uy*(rad+2)
                bx,by=px+ux*(rad+8),py+uy*(rad+8)
                if x+2 < bx < x+w-2 and frame_bottom < by < frame_top:
                    d.add(Line(ax,ay,bx,by,strokeColor=color,strokeWidth=1.3))
                    d.add(Polygon([bx,by, bx-ux*3-uy*2,by-uy*3+ux*2,bx-ux*3+uy*2,by-uy*3-ux*2],
                                  fillColor=color,strokeColor=None))
        # Lettering zones: preserve sequential numbering. Position text marks by
        # free region preferred by hint, with conflict penalty around actor signs.
        entries = text_sequence(p)
        taken=[]
        for j,t in enumerate(entries,1):
            hint=val(t.get("lettering_hint","")).lower()
            is_speech=t.get("kind")=="speech"
            amount=len(t.get("text",""))
            # A compact open text zone, shaped proportionally to the approximate
            # text volume; full wording is given in scenario, not forced in mini.
            th=min(inner_h*.38,max(15,13+amount/15))
            tw=min(w-10,max(24,min(w*.84,22+amount/3.0)))
            if amount>160:
                tw=min(w-10,w*.82)
                th=min(inner_h*.57,max(th,inner_h*.35))
            # If there are many turns, use consistent small cells instead of
            # implying the text will overlap faces.
            if len(entries)>3:
                th=max(13,min(th,inner_h*.24))
                tw=min(tw,w*.42)
            left=x+4; right=x+w-4-tw
            top=frame_top-th-2; bottom=frame_bottom+1
            if t.get("kind")=="inscription" and p["id"]=="P014-02":
                # The two lines are intra-panel signage, not balloons.
                tw=min(w*.88,max(tw,w*.60))
                left=x+(w-tw)/2; right=left
                top=frame_bottom+inner_h*.58
                bottom=frame_bottom+inner_h*.30
            mid=(left+right)/2
            mid_y=(top+bottom)/2
            # Positional clauses precede tail/face instructions. E.g. "выше
            # слева; хвост к бармену справа" reserves a LEFT text zone.
            loc_hint=re.split(r";|хвост",hint, maxsplit=1)[0]
            xprefer = "right" if any(word in loc_hint for word in ("справа","правее","правой границ","правому кра","правый край")) else "left" if any(word in loc_hint for word in ("слева","левее","левой част","левый край")) else ""
            yprefer = "bottom" if any(word in loc_hint for word in ("внизу","снизу","нижн")) else "mid" if j>1 and any(word in loc_hint for word in ("ниже","второй ниже")) else "top"
            if t.get("kind")=="inscription" and p["id"] in ("P005-02","P014-02"):
                yprefer="top" if j==1 else "bottom"
            candidates=[(xx,yy,pos,vert) for yy,vert in [(top,"top"),(mid_y,"mid"),(bottom,"bottom")]
                        for xx,pos in [(left,"left"),(mid,"mid"),(right,"right")]]
            intersects=overlap_area
            def rank(c):
                xx,yy,pos,vert=c
                box=(xx,yy,tw,th)
                a_overlap=sum(intersects(box,(px-rad-3,py-rad-3,2*rad+6,2*rad+6)) for _,px,py,rad,_ in actors)
                overlap=sum(intersects(box,z) for z in taken)
                reading_penalty=0
                if taken:
                    prev=taken[-1]
                    if yy+th>prev[1]+prev[3]+2: reading_penalty+=24
                    elif abs((yy+th)-(prev[1]+prev[3]))<=3 and xx<prev[0]: reading_penalty+=15
                return a_overlap*2.5 + overlap*8 + (0 if vert==yprefer else 20) + (0 if not xprefer or pos==xprefer else 20) + reading_penalty + (xx-x)*.001
            xx,yy,_,_=min(candidates,key=rank)
            taken.append((xx,yy,tw,th))
            if is_speech:
                d.add(Ellipse(xx+tw/2,yy+th/2,tw/2,th/2,
                              fillColor=LIGHT_GOLD,strokeColor=COPPER,strokeWidth=.8,strokeDashArray=[2,1]))
            else:
                d.add(Rect(xx,yy,tw,th,rx=1.6,ry=1.6,fillColor=LIGHT_GOLD,strokeColor=COPPER,strokeWidth=.8,strokeDashArray=[2,1]))
            d.add(String(xx+tw/2,yy+th/2-3.4,f"Т{j}",textAnchor="middle",fontName="StudioBold",
                         fontSize=min(10.5,max(8.0,th*.58)),fillColor=COPPER))
        # Resolve prop labels in free space. Keep the source position via the
        # little square; a thin leader connects an offset label to its anchor.
        occupied=taken + [(px-rad-3,py-rad-3,2*rad+6,2*rad+6) for _,px,py,rad,_ in actors]
        marker_boxes=[(px-3,py-3,6,6) for _,px,py in props]
        for name,px,py in props:
            fs=9.2 if w>90 else 7.5
            label=name
            max_len=w-12
            while len(label)>3 and pdfmetrics.stringWidth(label,"Studio",fs)>max_len:
                label=label.rstrip("…")[:-1]+"…"
            # Long explanatory item labels are shortened in the miniature only.
            # Full prop wording remains in the card.
            if len(label)>30: label=label[:29].rstrip()+"…"
            width=pdfmetrics.stringWidth(label,"Studio",fs)
            lh=fs+3
            def candidates():
                for xx,yy in [
                    (px+6,py+4),(px-width-6,py+4),(px+6,py-lh-4),
                    (px-width-6,py-lh-4),(px-width/2,py+7),(px-width/2,py-lh-7)
                ]:
                    yield max(x+3,min(x+w-3-width,xx)), max(frame_bottom,min(frame_top-lh,yy))
                for row in range(7):
                    for col in range(7):
                        yield x+3+col*(max(0,w-6-width))/6, frame_bottom+row*(max(0,frame_top-frame_bottom-lh))/6
            def rank_label(c):
                xx,yy=c
                b=(xx-1,yy-1,width+2,lh+2)
                ov=sum(overlap_area(b,z) for z in occupied+marker_boxes)
                dist=math.hypot(xx+width/2-px,yy+lh/2-py)
                return ov*90+dist
            lx,ly=min(candidates(),key=rank_label)
            b=(lx,ly,width,lh)
            # If a text block occupies almost the entire panel (full letter),
            # a concise label may be placed in an unoccupied gap.
            if sum(overlap_area(b,z) for z in occupied)>2:
                for fs2 in (8,7,6):
                    fs=fs2
                    width=pdfmetrics.stringWidth(label,"Studio",fs)
                    lh=fs+3
                    lx,ly=min(candidates(),key=rank_label)
                    b=(lx,ly,width,lh)
                    if sum(overlap_area(b,z) for z in occupied)<=2: break
            if sum(overlap_area(b,z) for z in occupied)>2:
                # Never allow text to overlap another label or participant.
                # The complete prop label and composition are on the scenario card.
                continue
            base_y=ly+2
            if math.hypot(lx+width/2-px,ly+lh/2-py)>13:
                tx=max(lx,min(lx+width,px))
                ty=max(ly,min(ly+lh,py))
                d.add(Line(px,py,tx,ty,strokeColor=COPPER,strokeWidth=.55,strokeDashArray=[1.5,1.5]))
            # A marker underlying an actor or text block is not drawn over it.
            if not any(overlap_area((px-2.5,py-2.5,5,5),z)>10 for z in occupied):
                d.add(Rect(px-2.5,py-2.5,5,5,fillColor=WHITE,strokeColor=COPPER,strokeWidth=.8))
            d.add(String(lx,base_y,label,fontName="Studio",fontSize=fs,fillColor=COPPER))
            occupied.append((lx-2,ly-2,width+4,lh+4))
    return d


def make_svg(page,d):
    target=THUMBS / f"{page['id'].lower()}.svg"
    renderSVG.drawToFile(d, str(target), autoSize=1)
    # Shape labels remain selectable/editable. Add title + explanatory desc and
    # font-family fallback without introducing external dependencies.
    data=target.read_text(encoding="utf-8")
    data=data.replace("font-family: StudioBold","font-family: DejaVu Sans, sans-serif; font-weight: bold")
    data=data.replace("font-family: Studio","font-family: DejaVu Sans, sans-serif")
    data=data.replace("<title>...</title>",f"<title>{escape(page['id']+' · '+page.get('title',''))}</title>")
    data=data.replace("<desc>...</desc>","<desc>Условная редактируемая схема кадрирования, позиций, взглядов, предметов и зон набора. Не рисунок.</desc>")
    data=re.sub(r"<!DOCTYPE svg.*?>\n","",data,flags=re.S)
    target.write_text(data,encoding="utf-8")


class Review:
    W,H=landscape(A3)
    M=42
    BOTTOM=45
    def __init__(self, data):
        self.data=data
        PDF.parent.mkdir(parents=True,exist_ok=True)
        THUMBS.mkdir(parents=True,exist_ok=True)
        self.c=canvas.Canvas(str(PDF),pagesize=(self.W,self.H),pageCompression=1)
        self.c.setTitle("Незакрытый счёт · Глава 1 · Сценарий и раскадровка v01")
        self.c.setAuthor("Андрей Яров · Comic Kit")
        self.c.setSubject("Предложение постановки для авторского согласования")
        self.n=0
        self.contents=[]
        self.styles={}
        for name,size,lead,col,font in [
            ("body",13.3,18.5,INK,"Studio"),
            ("small",10.2,13.2,INK,"Studio"),
            ("note",9.45,12.2,MUTED,"Studio"),
            ("tiny",8.9,11.5,MUTED,"Studio"),
            ("label",11,14.6,TEAL,"StudioBold"),
            ("paneltitle",11.7,15.0,INK,"StudioBold"),
            ("subtitle",15.2,19.5,INK,"StudioBold"),
            ("large",18,24,INK,"StudioBold"),
            ("white",11,15,WHITE,"StudioBold"),
        ]:
            self.styles[name]=ParagraphStyle(name,fontName=font,fontSize=size,leading=lead,textColor=col,
                                               splitLongWords=True,allowWidows=0,allowOrphans=0)
        self.drawings={p["id"]:drawing_for(p) for p in data["pages"]}

    def paragraph_obj(self,s,kind,w):
        p=Paragraph(s,self.styles[kind])
        _,height=p.wrap(w,2000)
        return p,height

    def para(self,s,x,top,w,kind="body",gap=6):
        p,h=self.paragraph_obj(s,kind,w)
        if top-h < self.BOTTOM-2: raise ValueError(f"PDF page {self.n}: overflow {s[:90]} {top-h}")
        p.drawOn(self.c,x,top-h)
        return top-h-gap

    def start(self,section,title,subtitle=None):
        self.n+=1
        c=self.c
        c.setFillColor(PAPER); c.rect(0,0,self.W,self.H,fill=1,stroke=0)
        c.setFillColor(TEAL); c.rect(0,self.H-6,self.W,6,fill=1,stroke=0)
        c.setFont("StudioBold",9); c.setFillColor(TEAL); c.drawString(self.M,self.H-24,"НЕЗАКРЫТЫЙ СЧЁТ   /   ГЛАВА 1   /   v01")
        c.setFont("Studio",8.5); c.setFillColor(MUTED); c.drawRightString(self.W-self.M,self.H-24,section)
        title_size=26
        while title_size>14 and pdfmetrics.stringWidth(title,"StudioBold",title_size)>self.W-self.M*2:
            title_size-=.5
        if pdfmetrics.stringWidth(title,"StudioBold",title_size)>self.W-self.M*2:
            raise ValueError(f"Title too long: {title}")
        c.setFont("StudioBold",title_size); c.setFillColor(INK); c.drawString(self.M,self.H-53,title)
        self.contents.append((self.n,section,title))
        if subtitle:
            top=self.para(q(subtitle),self.M,self.H-63,self.W-2*self.M,"note",0)
        else:
            top=self.H-62
        c.setStrokeColor(RULE); c.line(self.M,top-5,self.W-self.M,top-5)
        return top-15

    def end(self):
        c=self.c
        c.setStrokeColor(RULE); c.line(self.M,31,self.W-self.M,31)
        c.setFont("Studio",8); c.setFillColor(MUTED)
        c.drawString(self.M,18,"Авторский просмотр · сценарий и условные схемы · не финальный арт и не печатный оригинал")
        c.drawRightString(self.W-self.M,18,f"{self.n:02d}")
        c.showPage()

    def cover(self):
        top=self.start("КАРТА ГЛАВЫ","Глава 1. Сценарий и постановка","Полная адаптация физических страниц книги 3–8. Версия 01 · ожидает решения автора · обзор A3 (не формат издания)")
        count=sum(len(p["panels"]) for p in self.data["pages"])
        width=(self.W-self.M*2-2*12)/3
        for i,(n,label) in enumerate([(116,"утверждённых эталонных листов"),(3,"сохранённые страницы пилота"),(len(self.data["pages"]),f"сценарных страниц • {count} кадров")]):
            x=self.M+i*(width+12)
            self.c.setFillColor(PALE); self.c.roundRect(x,top-66,width,66,5,fill=1,stroke=0)
            self.c.setFillColor(TEAL); self.c.setFont("StudioBold",23); self.c.drawString(x+12,top-29,str(n))
            self.para(q(label),x+12,top-37,width-24,"note",0)
        top-=83
        top=self.para("Что предлагается к утверждению",self.M,top,self.W-2*self.M,"subtitle")
        top=self.para("Вся глава — от пробуждения в баре до решения сохранить письмо в весеннем Затонске. "
                      "Утверждённые мастера и исходный тушевой пилот не меняются. "
                      "Размеры и чередование кадров — предложение по темпу; схемы показывают положения, планы, "
                      "направления и текстовые зоны, но не новую рисовку.",self.M,top,self.W-2*self.M)
        top=self.para("Последовательность раскрытий",self.M,top,self.W-2*self.M,"subtitle")
        scenes=self.data.get("scenes",[])
        # Present a compact explicit scene map with PDF and comic page coverage.
        if not scenes:
            scenes=[
                {"title":"Пробуждение и амнезия","source_pages":[3,4,5],"comic_pages":"P001–P003"},
                {"title":"Письмо и имя","source_pages":[5,6],"comic_pages":"P004–P006"},
                {"title":"Разговор и пять меток","source_pages":[6],"comic_pages":"P007–P008"},
                {"title":"Другой счёт и выход","source_pages":[7],"comic_pages":"P009–P012"},
                {"title":"Затонск и решение","source_pages":[8],"comic_pages":"P013–P014"},
            ]
        colw=(self.W-2*self.M-20)/2
        midpoint=(len(scenes)+1)//2
        for col,arr in enumerate((scenes[:midpoint],scenes[midpoint:])):
            yy=top
            for s in arr:
                if not isinstance(s,dict):
                    desc=q(s)
                else:
                    src=s.get("book_physical_pages",s.get("source_pages",s.get("pdf_pages",s.get("source",[]))))
                    if isinstance(src,dict): src=src.get("pages",src.get("pdf_pages",""))
                    comic=s.get("comic_pages",s.get("pages",s.get("page_ids","")))
                    if isinstance(comic,dict): comic=val(comic)
                    title=s.get("title",s.get("name",s.get("id","Сцена")))
                    desc=f"<b>{q(title)}</b> · PDF {q(pages_text(src))}"
                    if comic: desc+=f" · {q(pages_text(comic))}"
                yy=self.para(desc,self.M+col*(colw+20),yy,colw,"small",3)
                if isinstance(s,dict) and s.get("beats"):
                    yy=self.para(" → ".join(q(beat) for beat in s["beats"]),self.M+col*(colw+20),yy,colw,"note",10)
            if col==0: left_end=yy
        top=min(left_end,yy)-15
        top=self.para("Состояние визуальных эталонов",self.M,top,self.W-2*self.M,"subtitle",7)
        # Read the current exact leaf counts; aggregate only the named categories.
        ap=json.loads((ROOT/"review/APPROVAL_PROGRESS.json").read_text(encoding="utf-8"))
        rows={r["id"]:r for r in ap["summary"]}
        grouped=[
            ("Индивидуальные персонажи",["core","additional"]),
            ("Состояния, существа, группы, пара и кот",["state","bestiary","group","epilogue_pair","animal"]),
            ("Локации и план бара",["location"]),
            ("Реквизит и знаки",["prop"]),
            ("Обложка и прочие материалы",["cover"]),
        ]
        widths=[self.W-2*self.M-320,110,110,100]
        columns=[self.M,self.M+widths[0],self.M+widths[0]+widths[1],self.M+widths[0]+widths[1]+widths[2]]
        def table_row(values,y,header=False):
            self.c.setFillColor(PALE if header else WHITE)
            self.c.rect(self.M,y-24,self.W-2*self.M,24,stroke=0,fill=1)
            self.c.setStrokeColor(RULE); self.c.line(self.M,y-24,self.W-self.M,y-24)
            self.c.setFont("StudioBold" if header else "Studio",10.5)
            self.c.setFillColor(TEAL if header else INK)
            for j,v in enumerate(values):
                if j==0: self.c.drawString(columns[j]+9,y-16,str(v))
                else: self.c.drawCentredString(columns[j]+widths[j]/2,y-16,str(v))
            return y-24
        top=table_row(["Категория  ·  листы","Согласовано","На просмотре","Осталось"],top,True)
        totals=[]
        for label,ids in grouped:
            approved=sum(rows[k]["approved"] for k in ids)
            remain=sum(rows[k]["remaining"] for k in ids)
            pending=0
            if remain!=0: raise ValueError("Reference approval changed: update the review table semantics")
            totals.append(approved)
            top=table_row([label,approved,pending,remain],top)
        if sum(totals)!=116: raise ValueError("Reference count no longer matches the approved batch")
        top=table_row(["Всего",sum(totals),0,0],top,True)
        self.para(f"Отдельно: три страницы тушевой пробы сохранены; {len(self.data['pages'])} сценарных страниц и {count} кадров — на просмотре. "
                  "Это разные единицы учёта, не процент готовности книги.",self.M,top-10,self.W-2*self.M,"note",0)
        self.end()

    def contact(self):
        top=self.start("РАСКАДРОВКА","Вся глава одним взглядом","Чтение слева направо, сверху вниз. Условные схемы, все реплики приведены на следующих листах.")
        cols=7
        available=self.W-2*self.M
        cellw=available/cols
        tw=min(140,cellw-10); th=tw*1.5
        per=14
        pages=self.data["pages"]
        for start in range(0,len(pages),per):
            if start:
                top=self.start("РАСКАДРОВКА","Вся глава одним взглядом · продолжение")
            for k,p in enumerate(pages[start:start+per]):
                col,row=k%cols,k//cols
                x=self.M+col*cellw+(cellw-tw)/2
                t=top-row*(th+53)
                self.thumb(p,x,t-th,tw)
                yy=self.para(f"<b>{q(p['id'])}</b> · {q(p.get('title',''))}",x,t-th-5,tw,"tiny",0)
            self.para("Условные знаки: круг с ID — позиция героя; стрелка — направление; □ — предмет; Т1… — зона набора.",
                      self.M,top-2*(th+53)+4,self.W-2*self.M,"note",0)
            self.end()

    def thumb(self,p,x,y,width,selected=None):
        d=self.drawings[p["id"]] if selected is None else drawing_for(p,selected)
        scale=width/d.width
        self.c.saveState(); self.c.translate(x,y); self.c.scale(scale,scale)
        renderPDF.draw(d,self.c,0,0)
        self.c.restoreState()

    def pilot(self):
        t=self.start("ПРИНЯТЫЙ ВИЗУАЛЬНЫЙ ФОРМАТ","Три существующие страницы пилота",
                     "Историческая тушевая проба: принятый стиль и формат. Не новое художественное согласование; файлы сохранены.")
        with fitz.open(PILOT) as doc:
            if len(doc)!=3: raise ValueError("Ожидалось три страницы пилота")
            wh=(self.W-2*self.M-26)/3
            maxh=min(t-89,wh*1.5)
            for i,page in enumerate(doc):
                pix=page.get_pixmap(matrix=fitz.Matrix(1.0,1.0),alpha=False)
                im=ImageReader(io.BytesIO(pix.tobytes("png")))
                ratio=pix.width/pix.height
                w=maxh*ratio
                x=self.M+i*(wh+13)+(wh-w)/2
                self.c.drawImage(im,x,t-maxh,w,maxh,mask="auto")
                self.c.setFillColor(INK); self.c.setFont("StudioBold",9)
                self.c.drawCentredString(x+w/2,t-maxh-15,f"Пилот {i+1} · историческая страница")
        self.para("В черновом сценарии все предложенные изменения текста, даже в границах пилотной последовательности, относятся к новому рассмотрению, а не к переписыванию исходного арта.",
                  self.M,t-maxh-30,self.W-2*self.M,"note",0)
        self.end()

    def card_lines(self,p,i):
        lines=[]
        location=p.get("location")
        cast=p.get("cast",[])
        shot=p.get("shot","")
        lines.append(("paneltitle",f"{i:02d}  ◇  {q(shot)}"))
        lines.append(("note",f"PDF {q(pages_text(p.get('source_pages',[])))} · {q(location)}"+(f" · {q(', '.join(str(x) for x in cast))}" if cast else "")))
        lines.append(("small",f"<b>Действие:</b> {q(p.get('main_action',''))}"))
        comp=p.get("composition",p.get("placement",""))
        if comp:
            lines.append(("small",f"<b>Постановка:</b> {q(comp)}"))
        props=p.get("props")
        if props:
            lines.append(("note",f"<b>Реквизит:</b> {q(props)}"))
        cont=p.get("continuity")
        if cont:
            lines.append(("note",f"<b>Связность:</b> {q(continuity_for_pdf(cont))}"))
        for j,t in enumerate(text_sequence(p),1):
            speaker=t.get("speaker","")
            speaker=NAME.get(speaker,speaker)
            kind=KIND.get(t.get("kind"),t.get("kind","текст"))
            lines.append(("small",f"<b>Т{j} · {q(speaker or kind)}{(' / '+q(kind)) if speaker and kind!='реплика' else ''} · {q(label_type(t))}, PDF {q(t.get('source_page','—'))}</b>  «{q(t.get('text',''))}»"))
            if t.get("lettering_hint"):
                lines.append(("tiny",f"Набор: {q(t['lettering_hint'])}"))
        if not text_sequence(p):
            lines.append(("note","Без набора."))
        elif p.get("negative_space_for_lettering"):
            lines.append(("note",f"Свободная зона: {q(p['negative_space_for_lettering'])}"))
        return lines

    def measure(self,lines,w):
        return 14+sum(self.paragraph_obj(txt,k,w-18)[1]+(1 if k in ("tiny","note") else 2) for k,txt in lines)

    def draw_card(self,lines,x,y,w,h):
        self.c.setFillColor(WHITE); self.c.setStrokeColor(RULE)
        self.c.roundRect(x,y-h,w,h,4,stroke=1,fill=1)
        yy=y-7
        for kind,txt in lines:
            yy=self.para(txt,x+9,yy,w-18,kind,1 if kind in ("tiny","note") else 2)
        if yy<y-h+4:
            raise ValueError("Unexpected panel overflow")
        return y-h-6

    def scenario(self):
        self.scenario_pages=[]
        for p in self.data["pages"]:
            # Text card pagination is deliberate: a second review leaf of the
            # same comic page is not a new planned comic page.
            todo=[(i,el,self.card_lines(el,i)) for i,el in enumerate(p["panels"],1)]
            part=1
            while todo:
                title=f"{p['id']} · {p.get('title','')}"
                if part>1: title+=f" · продолжение {part}"
                top=self.start("СЦЕНАРИЙ / СХЕМА",title,
                               f"Книга: физические PDF {pages_text(p.get('source',{}).get('pages',[]))}. Номера кадров соответствуют схеме.")
                lx=self.M
                thumbw=320; thumbh=thumbw*1.5
                x=lx+thumbw+21; w=self.W-self.M-x
                yy=top
                fit_count=0
                for i,el,lines in todo:
                    h=self.measure(lines,w)
                    if h>top-self.BOTTOM:
                        raise ValueError(f"Single panel text longer than review page: {el['id']} {h}")
                    if yy-h<self.BOTTOM: break
                    yy-=h+6
                    fit_count+=1
                # Avoid a nearly empty continuation containing only one last
                # panel when the split can be made more balanced.
                if len(todo)-fit_count==1 and fit_count>=3:
                    fit_count-=1
                yy=top
                selected=[]
                for i,el,lines in todo[:fit_count]:
                    h=self.measure(lines,w)
                    yy=self.draw_card(lines,x,yy,w,h)
                    selected.append(el["id"])
                if not selected: raise ValueError(f"No panel fits: {p['id']}")
                self.thumb(p,lx,top-thumbh,thumbw,selected)
                y=self.para("СХЕМА · НЕ РИСУНОК",lx,top-thumbh-9,thumbw,"label",2)
                y=self.para("Круги с ID — позиции участников (C01 — герой, C11 — официантка, C12 — бармен, G04 — группа); стрелка — направление; □ — предмет. Т1… — текстовые зоны в порядке чтения. ОП — общий; СП — средний; КП — крупный; ДЕТ. — деталь; POV — взгляд героя.",lx,y,thumbw,"tiny",3)
                y=self.para("Д — дословно; Ф — фрагмент; С — сокращение; А — адаптация (предложение).",lx,y,thumbw,"tiny",0)
                self.scenario_pages.append({"pdf_page":self.n,"comic_page":p["id"],"panels":selected})
                todo=todo[len(selected):]
                self.end(); part+=1

    def appendix_rows(self,items,section,title,subtitle):
        if not items: return
        top=self.start(section,title,subtitle)
        y=top; width=self.W-2*self.M
        for i,item in enumerate(items,1):
            if isinstance(item,dict):
                label=item.get("title",item.get("id",f"{i:02d}"))
                # Generic, explicit source-map labels; preserve full text.
                mapped={
                    "source_page":"PDF книги","source_pages":"PDF книги","book_physical_pages":"PDF книги",
                    "page":"Страница","panel":"Кадр","panel_id":"Кадр","panels":"Кадры","decision_id":"Решение",
                    "source_excerpt":"Исходный текст","source_text":"Исходный текст","original":"Исходный текст",
                    "text":"Предложение","adapted_text":"Предложение","proposal":"Предложение","change":"Предложение",
                    "proposed_change":"Предложение","approval_status":"Статус",
                    "reason":"Причина","rationale":"Причина","type":"Тип","quotation_type":"Тип",
                    "question":"Вопрос","recommendation":"Рекомендуемый вариант","recommended":"Рекомендуемый вариант","options":"Варианты",
                    "before":"Исходный текст","after":"Предложение","notes":"Примечание",
                }
                rows=[("paneltitle",q(label))]
                meta=[]
                if item.get("panels"): meta.append("Кадры: "+val(item["panels"]))
                if item.get("book_physical_pages"): meta.append("PDF книги: "+pages_text(item["book_physical_pages"]))
                if item.get("decision_id"): meta.append("Решение: "+val(item["decision_id"]))
                status=item.get("approval_status")
                if status=="proposed_for_author_review": meta.append("Статус: предложено, не согласовано")
                if status=="author_approved_visual_override": meta.append("Статус: ранее согласовано автором; не пересматривается")
                if meta: rows.append(("note",q("  ·  ".join(meta))))
                for k,v in item.items():
                    if k in ("id","title","panels","book_physical_pages","decision_id","approval_status") or v in (None,[],{}, ""): continue
                    field=mapped.get(k,k)
                    if k=="approval_status":
                        if v=="proposed_for_author_review": v="Предложено, не согласовано"
                        if v=="author_approved_visual_override": v="Ранее согласовано автором; не пересматривается"
                    if k=="proposed_change" and item.get("approval_status")=="author_approved_visual_override":
                        field="Ранее принятое решение"
                    rows.append(("small",f"<b>{q(field)}:</b> {q(v)}"))
            else:
                rows=[("small",f"{i:02d}. {q(item)}")]
            hh=self.measure(rows,width)
            if y-hh<self.BOTTOM:
                self.end()
                y=self.start(section,title+" · продолжение",subtitle)
            if hh>y-self.BOTTOM: raise ValueError(f"Appendix row too tall {i}")
            y=self.draw_card(rows,self.M,y,width,hh)
        self.end()

    def make(self):
        for p in self.data["pages"]: make_svg(p,self.drawings[p["id"]])
        (THUMBS/"README.md").write_text(
            "# Глава 1 · миниатюрная раскадровка v01\n\n"
            "Условные векторные схемы, не рисунки и не готовые художественные страницы. "
            "Порядок страниц — P001, P002 и далее; порядок кадров — по нумерации. "
            "В каждом SVG редактируются рамки, условные обозначения расположения участников, предметы, направление и зоны текста. "
            "Размеры рабочего холста 400 × 600 (пропорция 170 × 255 мм); физический формат печати здесь не утверждается.\n\n"
            "Обозначения: круг с ID — позиция участника; цвет служит различению; стрелка — направление; "
            "малый квадрат — предмет; охристые Т1… — порядок и приблизительная зона набора. "
            "ОП — общий, СП — средний, КП — крупный план, ДЕТ. — деталь, POV — взгляд от лица героя. "
            "Полные действия, участники, точные тексты, источники и условия — в соседнем chapter_01_script_v01.json. "
            "Эти схемы не заменяют утверждённые референсы и три существующие тушевые страницы пилота.\n\n"
            "Пересборка из корня проекта: `python scripts/build_chapter_01_review.py`. "
            "Требуются локальные reportlab и PyMuPDF из requirements.txt, сетевых вызовов нет. "
            "Изменения схемы и сценария подлежат авторскому согласованию.\n",
            encoding="utf-8")
        self.cover()
        self.contact()
        self.pilot()
        self.scenario()
        source_data=json.loads(SOURCE_MAP.read_text(encoding="utf-8")) if SOURCE_MAP.exists() else {}
        entries=self.data.get("abridgements") or source_data.get("abridgements",[])
        self.appendix_rows(entries,"РЕДАКЦИЯ","Предложения по сокращению и визуальной адаптации",
                           "Новые предложения не утверждены; A04 — ранее принятое визуальное решение. Источник и основание приведены отдельно.")
        questions=self.data.get("open_questions") or source_data.get("open_questions",[])
        self.appendix_rows(questions,"РЕШЕНИЯ АВТОРА","Что необходимо решить в главе 1",
                           "Только конкретные развилки этой главы; поздние главы здесь не редактируются.")
        self.c.save()
        return {"pdf_pages":self.n,"comic_pages":len(self.data["pages"]),
                "panels":sum(len(p["panels"]) for p in self.data["pages"]),
                "scenario_pages":self.scenario_pages,"sections":self.contents}


def main():
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("--render-dir", type=Path, help="Temporary PNG rendering directory for inspection")
    args.add_argument("--report", type=Path, help="Temporary output JSON of build checks")
    a=args.parse_args()
    data=json.loads(SCRIPT.read_text(encoding="utf-8"))
    geometry=[]
    for page in data["pages"]:
        used=[]
        for panel in page["panels"]:
            x,y,w,h=map(float,panel["rect"])
            assert 0<=x<=1 and 0<=y<=1 and w>0 and h>0 and x+w<=1.00001 and y+h<=1.00001, panel["id"]
            for xx,yy,ww,hh in used:
                assert not (min(xx+ww,x+w)-max(xx,x)>1e-5 and min(yy+hh,y+h)-max(yy,y)>1e-5), f"Panel overlap on {page['id']}"
            used.append((x,y,w,h))
        geometry.append({"page":page["id"],"panels":len(used),"within_canvas":True,"no_overlap":True})
    report=Review(data).make()
    report["geometry"]=geometry
    with fitz.open(PDF) as doc:
        if len(doc)!=report["pdf_pages"]: raise AssertionError("PDF page count mismatch")
        # Read all pages back; actual visual review is a separate step.
        texts=[p.get_text() for p in doc]
        report["pdf_text_characters"]=[len(t) for t in texts]
        if not all(report["pdf_text_characters"]): raise AssertionError("PDF empty text page")
        def compact(s): return re.sub(r"\s+", "", str(s)).replace("\u00ad","")
        extracted=compact("\n".join(texts))
        all_items=[item for p in data["pages"] for panel in p["panels"] for item in text_sequence(panel)]
        missing=[item.get("id",item.get("text","")) for item in all_items
                 if compact(item.get("text","")) not in extracted]
        report["scenario_text_count"]=len(all_items)
        report["unmatched_scenario_text_ids"]=missing
        if missing:
            raise AssertionError(f"Scenario text not found in rendered PDF: {missing}")
        if a.render_dir:
            a.render_dir.mkdir(exist_ok=True,parents=True)
            for i,p in enumerate(doc,1):
                pix=p.get_pixmap(matrix=fitz.Matrix(1.5,1.5),alpha=False)
                pix.save(a.render_dir/f"review_{i:02d}.png")
    report["pdf_sha256"]=hashlib.sha256(PDF.read_bytes()).hexdigest()
    report["thumbnail_svg_count"]=len(data["pages"])
    if a.report: a.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
