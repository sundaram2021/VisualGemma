"""VisualGemma director v3: typed scene data, never model-provided Python."""
import json
import math
import re

INSTRUCTION = '''Direct a 15-second educational animation. Return ONLY one JSON object:
{"title":"short topic","shots":[["kind",[data],"caption","speech"], ...]}
Use 3 to 5 shots. Each is a complete state. Choose a visual kind:
cards: list of short labels; chain: ordered labels joined by right arrows;
dots: list of color names (red, blue, green, yellow, orange, purple, white), one per object;
bars: list of nonnegative numbers; equation: one or two formula strings;
plot: [slope,intercept,[x,y],[x,y],...] draws the line and vertical gaps to points.
Use 1-10 items, labels up to 12 characters. Caption up to 50 characters and speech up to 12 words per shot, 42 spoken words total. Show the initial state, reasoning steps and final answer with exact numbers. Use plain text, no code.
Lesson: '''


def require(test, why):
    if not test:
        raise ValueError(why)


def text(s, n):
    return isinstance(s, str) and s.strip() and s.isprintable() and len(s) <= n


def number(x):
    return type(x) in (int, float) and -10000 <= x <= 10000


def validate(plan):
    require(isinstance(plan, dict) and set(plan)=={'title','shots'} and text(plan['title'],40), 'title or fields')
    shots = plan['shots']
    require(isinstance(shots,list) and 3 <= len(shots) <= 5,'shot count')
    words = 0
    for shot in shots:
        require(isinstance(shot,list) and len(shot)==4,'shot shape')
        kind, data, caption, speech = shot
        require(text(caption,50) and text(speech,120) and len(speech.split())<=12,'caption or speech')
        words += len(speech.split())
        require(isinstance(data,list) and 1 <= len(data) <= 10,'visual item count')
        if kind == 'graph':
            require(len(data)==2 and type(data[0]) is list and type(data[1]) is list,'graph')
            edges, path = data
            require(1<=len(edges)<=12 and len(path)<=6,'graph size')
            require(all(type(e) is list and len(e)==3 and text(e[0],3) and text(e[1],3)
                        and e[0]!=e[1] and number(e[2]) for e in edges),'edges')
            nodes = {u for e in edges for u in e[:2]}
            require(len(nodes)<=6 and all(x in nodes for x in path),'vertices')
        elif kind in ('cards','chain'):
            require(all(text(x,12) for x in data),'labels')
        elif kind=='equation':
            require(len(data)<=2 and all(text(x,45) for x in data),'equation')
        elif kind=='dots':
            require(all(x in ('red','blue','green','yellow','orange','purple','white') for x in data),'colors')
        elif kind=='bars':
            require(all(number(x) and x>=0 for x in data) and max(data)>0,'bars')
        elif kind=='plot':
            require(len(data)>=3 and number(data[0]) and number(data[1]) and all(
                isinstance(p,list) and len(p)==2 and all(map(number,p)) for p in data[2:]),'plot')
        else:
            raise ValueError('unknown kind')
    require(words<=42,'speech exceeds 42 words')
    return plan


def parse(raw, repair=False):
    require(isinstance(raw,str) and len(raw)<=16000,'invalid response')
    if repair:
        # One bounded presentation-only repair. Never infer answers or modify numbers.
        match = re.fullmatch(r'\s*```(?:json)?\s*(\{.*\})\s*```\s*',raw,re.S)
        if match:
            raw = match[1]
    plan = json.loads(raw)
    if repair and isinstance(plan,dict) and isinstance(plan.get('shots'),list):
        for shot in plan['shots']:
            if not isinstance(shot,list) or len(shot)!=4 or not isinstance(shot[1],list):
                continue
            if shot[0] in ('cards','chain'):
                shot[1] = [str(x) if number(x) else x for x in shot[1]]
            if shot[0]=='dots':
                shot[1] = [x.lower() if isinstance(x,str) else x for x in shot[1]]
    return validate(plan)


def compile_scene(plan):
    validate(plan)
    # Output is editable Manim. Only JSON-typed values are inserted as literals.
    return SCENE.replace('DIRECTOR_PLAN', repr(plan))


SCENE = '''from manim import *

class Lesson(Scene):
    def construct(self):
        plan = DIRECTOR_PLAN
        def label(s, size=34, color=WHITE, width=12):
            obj = Text(str(s), font_size=size, color=color)
            if obj.width > width:
                obj.scale_to_fit_width(width)
            return obj

        def diagram(kind, values):
            if kind == 'graph':
                edges, path = values
                nodes = list(dict.fromkeys(x for edge in edges for x in edge[:2]))
                positions = {x:np.array([4.2*np.cos(i*TAU/len(nodes)),1.75*np.sin(i*TAU/len(nodes)),0]) for i,x in enumerate(nodes)}
                group = VGroup()
                active = [{a,b} for a,b in zip(path,path[1:])]
                for u,v,w in edges:
                    a,b = positions[u],positions[v]
                    color = YELLOW if {u,v} in active else BLUE
                    group.add(Line(a,b,color=color))
                    weight = label(w,26,width=.95).move_to(.62*a+.38*b)
                    weight.add_background_rectangle(opacity=1,buff=.05)
                    group.add(weight)
                for x,p in positions.items():
                    group.add(Circle(radius=.37, color=TEAL, fill_color=BLACK,fill_opacity=1).move_to(p),label(x,27,width=.6).move_to(p))
                return group
            if kind == 'plot':
                slope, intercept, *points = values
                lo, hi = min(p[0] for p in points)-.5, max(p[0] for p in points)+.5
                ys = [p[1] for p in points]+[lo*slope+intercept, hi*slope+intercept]
                def xy(x,y):
                    return [-4+8*(x-lo)/(hi-lo), -1.7+3.4*(y-min(ys)+.5)/(max(ys)-min(ys)+1),0]
                group = VGroup(Line(xy(lo,lo*slope+intercept),xy(hi,hi*slope+intercept),color=BLUE))
                for x,y in points:
                    if abs(y-x*slope-intercept)>1e-8:
                        group.add(Line(xy(x,y),xy(x,x*slope+intercept),color=YELLOW,stroke_width=6))
                    group.add(Dot(xy(x,y),color=WHITE))
                return group
            if kind == 'equation':
                return VGroup(*(label(s,40,YELLOW) for s in values)).arrange(DOWN,buff=.5)
            group = VGroup()
            for i,x in enumerate(values):
                if kind == 'dots':
                    colors = dict(red=RED, blue=BLUE, green=GREEN, orange=ORANGE, purple=PURPLE, yellow=YELLOW, white=WHITE)
                    item = Dot(radius=.38,color=colors[x])
                elif kind == 'bars':
                    bar = Rectangle(height=max(.02,2.8*x/max(values)),width=.72,color=TEAL,fill_opacity=.6)
                    item = VGroup(bar,label(x,26).next_to(bar,UP,buff=.12))
                else:
                    if i and kind == 'chain':
                        group.add(Arrow(LEFT*.32,RIGHT*.32,buff=0,color=YELLOW))
                    txt = label(x,32,width=2.6)
                    item = VGroup(RoundedRectangle(width=max(1,txt.width+.38),height=1,corner_radius=.12,color=BLUE),txt)
                group.add(item)
            group.arrange(RIGHT,buff=.17,aligned_edge=DOWN if kind=='bars' else ORIGIN)
            if group.width > 12.4:
                group.scale_to_fit_width(12.4)
            return group

        self.add(label(plan['title'],42,TEAL).move_to(UP*3.32))
        previous = None
        for kind,values,caption,speech in plan['shots']:
            image = VGroup(diagram(kind,values),label(caption,34).move_to(DOWN*2.86))
            if previous is not None:
                self.play(FadeOut(previous),run_time=.2)
            self.play(FadeIn(image,shift=.16*UP),run_time=.6)
            self.wait(15/len(plan['shots'])-(.8 if previous is not None else .6))
            previous = image
'''
