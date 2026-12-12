#!/usr/bin/env python3
"""Create the cohesive, high-resolution storybook art set for Koshki-Kroshki v13.
All characters and environments are authored as SVG paths, then rasterised at
4x and downsampled with Lanczos. No screenshot or flattened game UI is used.
"""
from pathlib import Path
import math
import cairosvg
from PIL import Image, ImageFilter
import io

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'assets'
ASSETS.mkdir(exist_ok=True)

# Runtime frame budgets are tuned for the game's 30 FPS Win32 presentation loop.
CAT_IDLE_FRAMES = 12
CAT_ATTACK_FRAMES = 12
CAT_ANIM_FRAMES = CAT_IDLE_FRAMES + CAT_ATTACK_FRAMES
DOG_ANIM_FRAMES = 16

PALETTE = {
 'archer': dict(coat='#D88A45', light='#F4C17F', shade='#A85E34', cloth='#315B4B', cloth2='#477A61', metal='#B68B58', accent='#E5B85F', eye='#33252A'),
 'cannon': dict(coat='#899CAB', light='#D3E1E9', shade='#536C7E', cloth='#35495D', cloth2='#536C7C', metal='#A8B5C0', accent='#D6B56E', eye='#222C3A'),
 'mage': dict(coat='#77708D', light='#BEB0D2', shade='#51455F', cloth='#49365E', cloth2='#6A4D85', metal='#BDA1D8', accent='#E3C47B', eye='#281F36'),
 'guard': dict(coat='#B99570', light='#E8D0A9', shade='#806247', cloth='#405767', cloth2='#617B8C', metal='#A9C0CA', accent='#DDB96E', eye='#342B29'),
 'bomber': dict(coat='#343B49', light='#697489', shade='#202735', cloth='#823D42', cloth2='#A8514C', metal='#768394', accent='#D8A45E', eye='#171D28'),
 'medic': dict(coat='#E4D9C2', light='#FFF1D6', shade='#AFA18C', cloth='#597768', cloth2='#789883', metal='#CBBDA4', accent='#C96B64', eye='#413B36'),
}
CAT_NAMES = ['archer','cannon','mage','guard','bomber','medic']

DOGS = {
 'puppy': dict(body='#B9764D', light='#E9B58A', shade='#7B4739', armor='#78414B', armor2='#A85E62', nose='#392C2B', ear='#754333', scale=0.83),
 'runner': dict(body='#C6A15B', light='#F2D997', shade='#8B6B3C', armor='#446B66', armor2='#69908A', nose='#40352A', ear='#A57B40', scale=0.78),
 'bulldog': dict(body='#9A665B', light='#DDAA91', shade='#60434A', armor='#3E5E70', armor2='#7192A0', nose='#33272B', ear='#70494A', scale=1.05),
 'doberman': dict(body='#3E4351', light='#858697', shade='#262A37', armor='#6B3940', armor2='#9B5960', nose='#211E27', ear='#282B38', scale=0.90),
 'boss': dict(body='#554A4A', light='#A58B7B', shade='#302B35', armor='#333C4E', armor2='#6E5360', nose='#201D24', ear='#332A33', scale=1.50),
}

def svg_doc(body, width=320, height=320, defs='', palette=None):
    # Pass character colours explicitly; SVG generation must not depend on a
    # mutable module-global palette or on which sprite was rendered before it.
    palette = palette or {}
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
    <defs>
      <linearGradient id="coat" x1="0" y1="0" x2="0.8" y2="1"><stop offset="0" stop-color="{palette.get('light','#fff')}"/><stop offset="0.48" stop-color="{palette.get('coat','#aaa')}"/><stop offset="1" stop-color="{palette.get('shade','#555')}"/></linearGradient>
      <linearGradient id="cloth" x1="0" y1="0" x2="0.2" y2="1"><stop offset="0" stop-color="{palette.get('cloth2','#aaa')}"/><stop offset="1" stop-color="{palette.get('cloth','#555')}"/></linearGradient>
      <linearGradient id="metal" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#F3E2B9"/><stop offset="0.35" stop-color="{palette.get('metal','#aaa')}"/><stop offset="1" stop-color="#59616B"/></linearGradient>
      <linearGradient id="leather" x1="0" y1="0" x2="0.6" y2="1"><stop offset="0" stop-color="#C58A53"/><stop offset="1" stop-color="#744532"/></linearGradient>
      <linearGradient id="gem" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFF8DA"/><stop offset="0.45" stop-color="#E4BD75"/><stop offset="1" stop-color="#8A5E3F"/></linearGradient>
      <radialGradient id="magic"><stop offset="0" stop-color="#FFFFFF"/><stop offset="0.32" stop-color="#E7D7FF"/><stop offset="1" stop-color="#9879D8" stop-opacity=".2"/></radialGradient>
      <filter id="soft" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="5"/></filter>
      {defs}
    </defs>{body}</svg>'''


def _catmull_component(p0, p1, p2, p3, t):
    t2, t3 = t * t, t * t * t
    return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2*p0 - 5*p1 + 4*p2 - p3) * t2 + (-p0 + 3*p1 - 3*p2 + p3) * t3)


def _catmull_value(p0, p1, p2, p3, t):
    if isinstance(p1, (tuple, list)):
        return tuple(_catmull_component(a, b, c, d, t) for a, b, c, d in zip(p0, p1, p2, p3))
    return _catmull_component(p0, p1, p2, p3, t)


def sample_open(points, position):
    """Smoothly sample a non-looping keyframe track, clamping its endpoints."""
    position = max(0.0, min(float(len(points) - 1), float(position)))
    index = int(math.floor(position))
    if index >= len(points) - 1:
        return points[-1]
    t = position - index
    p0 = points[max(0, index - 1)]
    p1 = points[index]
    p2 = points[index + 1]
    p3 = points[min(len(points) - 1, index + 2)]
    return _catmull_value(p0, p1, p2, p3, t)


def sample_loop(points, position):
    """Cyclic Catmull-Rom sampling with matched position and velocity at wrap."""
    count = len(points)
    position %= count
    index = int(math.floor(position))
    t = position - index
    return _catmull_value(points[(index - 1) % count], points[index], points[(index + 1) % count], points[(index + 2) % count], t)

def p(d, fill='url(#coat)', stroke='#45333A', sw=5, extra=''):
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round" {extra}/>'
def ell(cx,cy,rx,ry,fill,stroke='#45333A',sw=4,extra=''):
    return f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" {extra}/>'
def line(d, stroke, sw=4, extra=''):
    return f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round" {extra}/>'

def cat_svg(kind, frame):
    c = PALETTE[kind]
    frame = int(frame) % CAT_ANIM_FRAMES
    attack = frame >= CAT_IDLE_FRAMES
    if attack:
        action_frame = frame - CAT_IDLE_FRAMES
        action_t = action_frame * 3.0 / max(1, CAT_ATTACK_FRAMES - 1)
        phase = action_t
    else:
        idle_t = 2.0 * math.pi * frame / CAT_IDLE_FRAMES
        action_t = 0.0

    # Four expressive attack key poses are sampled as a continuous curve. The
    # idle loop is generated parametrically, so breathing and tail motion do
    # not jump between a handful of repeated drawings.
    action = {
      'archer': [(0,-2,-4,-8),(-8,-12,-43,-2),(-20,-20,-82,15),(0,0,-2,-8)],
      'cannon': [(0,1,-2,-5),(5,-4,-18,-2),(18,8,27,11),(0,0,0,-5)],
      'mage': [(0,-2,-4,-10),(-8,-10,-40,-4),(-18,-18,-72,16),(0,0,-2,-10)],
      'guard': [(0,-2,-4,-7),(-10,-8,-43,-1),(-22,-7,42,15),(0,0,0,-7)],
      'bomber': [(0,-3,-5,-12),(-12,-12,-55,-4),(-25,-20,48,18),(0,0,-1,-12)],
      'medic': [(0,-1,-3,-6),(-7,-8,-37,0),(-15,-14,-65,13),(0,0,-1,-6)],
    }
    if attack:
        bob, lean, armrot, tailrot = sample_open(action[kind], action_t)
        headrot = sample_open([0,-4,-7,0], action_t)
        leg_left = sample_open([(0,0),(-4,3),(-7,5),(0,0)], action_t)[0]
        leg_right = sample_open([(0,0),(2,-2),(5,4),(0,0)], action_t)[0]
        blink = False
    else:
        bob = 3.3 * math.sin(idle_t)
        lean = 1.5 * math.sin(idle_t - 0.28)
        armrot = 2.6 * math.sin(idle_t + 0.35)
        tailrot = 12.0 * math.sin(idle_t - 0.55)
        headrot = 2.2 * math.sin(idle_t - 0.1)
        leg_left = 1.1 * math.sin(idle_t)
        leg_right = -1.1 * math.sin(idle_t)
        blink = frame == 10

    if blink:
        eye_draw = '<path d="M108 120 Q119 128 131 120 M162 120 Q171 126 180 119" stroke="#33252A" stroke-width="6" fill="none" stroke-linecap="round"/>'
    else:
        eye_draw = f'<ellipse cx="119" cy="119" rx="10" ry="15" fill="{c["eye"]}"/><ellipse cx="122" cy="114" rx="3.5" ry="5" fill="#FFF8E8"/><ellipse cx="171" cy="119" rx="8" ry="12" fill="{c["eye"]}"/><ellipse cx="173" cy="115" rx="2.8" ry="4" fill="#FFF8E8"/>'

    # Distinct accessories, silhouette and weapon for every class.
    headgear = {
      'archer': '<path d="M91 102 Q89 60 136 46 Q178 37 210 72 L208 93 Q166 75 119 100Z" fill="#315B4B" stroke="#42313A" stroke-width="6"/><path d="M103 88 Q147 56 194 82" fill="none" stroke="#D3B17A" stroke-width="7" stroke-linecap="round"/><path d="M193 75 L213 84 L202 99" fill="#E6B75E" stroke="#42313A" stroke-width="4"/>',
      'cannon': '<path d="M91 89 L106 52 Q130 35 159 48 L190 83 L185 102Z" fill="url(#metal)" stroke="#3B4652" stroke-width="7"/><path d="M105 78 Q142 58 180 85" fill="none" stroke="#F7E5BC" stroke-width="5"/><circle cx="145" cy="60" r="8" fill="#D9B66D"/>',
      'mage': '<path d="M88 98 Q108 48 164 44 Q203 44 227 91 Q185 77 156 85 Q120 88 88 98Z" fill="#49365E" stroke="#382C45" stroke-width="7"/><path d="M111 83 Q152 57 202 82" fill="none" stroke="#C6A2DC" stroke-width="6"/><path d="M161 44 L178 20 L191 51" fill="#E4C57C" stroke="#443346" stroke-width="5"/>',
      'guard': '<path d="M91 94 L104 53 L140 44 L174 56 L190 94Z" fill="url(#metal)" stroke="#43515B" stroke-width="7"/><path d="M108 74 L164 61" stroke="#F3E9D1" stroke-width="6"/><path d="M140 47 L154 25 L168 53" fill="#DDB96E" stroke="#43515B" stroke-width="4"/>',
      'bomber': '<path d="M95 96 Q96 50 145 45 Q186 43 207 85 L198 101Z" fill="#343B49" stroke="#252B36" stroke-width="7"/><path d="M108 84 Q145 62 191 84" fill="none" stroke="#AA5A55" stroke-width="8"/><circle cx="178" cy="56" r="8" fill="#D8A45E"/>',
      'medic': '<path d="M92 96 Q99 51 149 46 Q187 47 209 91 L200 103Z" fill="#597768" stroke="#435A50" stroke-width="7"/><path d="M111 79 Q149 59 190 84" stroke="#E7DDC7" stroke-width="8" fill="none"/><path d="M149 48 L149 28 M139 38 L159 38" stroke="#C96B64" stroke-width="8" stroke-linecap="round"/>'
    }[kind]
    # Weapons drawn on the incoming-left side so every cat faces the dog entry.
    weapon = {
      'archer': '''<g transform="translate(0 0)"><path d="M77 164 Q32 118 46 83 Q61 64 79 82 Q56 125 77 164" fill="none" stroke="#8A5738" stroke-width="8"/><path d="M47 84 Q64 123 77 164" fill="none" stroke="#E9C88A" stroke-width="2"/><path d="M47 82 L29 74 M77 164 L91 178" stroke="#D4B17B" stroke-width="4"/><path d="M18 127 L98 127" stroke="#D6C6A0" stroke-width="2"/><path d="M16 127 L32 119 L32 135Z" fill="#B8C7C6" stroke="#41424A" stroke-width="3"/></g>''',
      'cannon': '''<g><path d="M34 166 L110 153 L119 181 L39 194Z" fill="#35495D" stroke="#303943" stroke-width="6"/><path d="M28 148 Q24 130 47 125 L109 125 Q125 132 121 154 L112 168 L43 166Z" fill="url(#metal)" stroke="#354351" stroke-width="7"/><path d="M24 134 L91 129 L91 148 L26 154Z" fill="#354553" stroke="#283744" stroke-width="5"/><ellipse cx="26" cy="144" rx="8" ry="14" fill="#202A34" stroke="#AAB5B9" stroke-width="4"/><circle cx="61" cy="165" r="7" fill="#D9B66D"/></g>''',
      'mage': '''<g><path d="M97 170 L54 101 Q44 88 32 99" fill="none" stroke="#8D664B" stroke-width="10" stroke-linecap="round"/><path d="M54 102 Q36 81 20 94" fill="none" stroke="#D8BD8D" stroke-width="3"/><circle cx="30" cy="91" r="20" fill="url(#magic)"/><circle cx="30" cy="91" r="9" fill="#E9D9FF"/><path d="M11 68 L18 51 M39 49 L44 31 M2 104 L-5 109" stroke="#D8C8F6" stroke-width="4" stroke-linecap="round"/></g>''',
      'guard': '''<g><path d="M58 120 Q25 111 19 148 L24 209 Q56 229 88 203 L91 146 Q84 123 58 120Z" fill="url(#metal)" stroke="#344957" stroke-width="7"/><path d="M59 137 L59 201 M34 169 L82 169" stroke="#D8E5E5" stroke-width="6"/><path d="M59 148 L70 160 L59 172 L48 160Z" fill="#DDB96E" stroke="#59616B" stroke-width="3"/></g>''',
      'bomber': '''<g><circle cx="42" cy="165" r="25" fill="#232A35" stroke="#111820" stroke-width="6"/><path d="M51 144 Q56 128 70 124" fill="none" stroke="#D6A25B" stroke-width="5"/><path d="M66 120 Q78 115 83 126" fill="none" stroke="#F3C46F" stroke-width="4"/><circle cx="76" cy="122" r="7" fill="#FFF0BB"/></g>''',
      'medic': '''<g><path d="M43 149 Q20 135 14 164 Q9 195 42 204 L68 185 L64 157Z" fill="#597768" stroke="#3F5C4E" stroke-width="6"/><path d="M36 160 L36 187 M23 174 L50 174" stroke="#F6EDE0" stroke-width="8" stroke-linecap="round"/><circle cx="81" cy="118" r="20" fill="#D8E2CD" stroke="#5D7B68" stroke-width="4"/><path d="M81 105 L81 131 M68 118 L94 118" stroke="#C96B64" stroke-width="7" stroke-linecap="round"/></g>'''
    }[kind]
    # Small, controlled movement; attacks change body posture and forearm/weapon.
    # Subtle coat patterns make each class look like an individual cat, not a recolour.
    fur_marks = {
      'archer': '<path d="M151 172 Q167 183 182 172 M148 181 Q166 192 184 181" stroke="#8F5637" stroke-width="4" fill="none" opacity=".72" stroke-linecap="round"/>',
      'cannon': '<path d="M144 168 Q164 179 183 168" stroke="#566B7C" stroke-width="5" fill="none" opacity=".75" stroke-linecap="round"/><path d="M155 188 l8 7 l8 -7" stroke="#E3E9E9" stroke-width="4" fill="none" opacity=".8"/>',
      'mage': '<path d="M151 165 Q169 179 188 165" stroke="#51465F" stroke-width="4" fill="none" opacity=".75"/><path d="M157 180 l8 9 l8 -9" stroke="#D5C2E8" stroke-width="4" fill="none"/>',
      'guard': '<path d="M145 174 L158 184 L171 174 M151 190 L164 199 L177 190" stroke="#8A6A50" stroke-width="4" fill="none" opacity=".7"/>',
      'bomber': '<path d="M145 170 Q165 181 185 170 M150 187 Q166 196 183 187" stroke="#222A37" stroke-width="4" fill="none" opacity=".8"/>',
      'medic': '<path d="M144 170 Q166 184 188 170" stroke="#B6A891" stroke-width="5" fill="none" opacity=".85"/><circle cx="165" cy="189" r="4" fill="#C96B64" opacity=".8"/>',
    }[kind]
    torso = {
      'archer': '<path d="M118 175 Q132 151 174 156 Q215 160 227 202 L215 254 Q183 275 141 259 Q117 238 118 175Z"',
      'cannon': '<path d="M105 174 Q124 145 180 151 Q225 157 238 204 L224 264 Q178 282 131 260 Q104 237 105 174Z"',
      'mage': '<path d="M121 171 Q139 147 176 153 Q208 158 218 188 L238 270 Q181 291 123 267 L111 195Z"',
      'guard': '<path d="M101 174 Q121 143 178 149 Q231 155 244 201 L229 265 Q174 284 125 259 Q99 237 101 174Z"',
      'bomber': '<path d="M112 183 Q132 151 180 156 Q220 161 230 199 L218 256 Q178 279 134 261 Q107 240 112 183Z"',
      'medic': '<path d="M111 175 Q130 148 174 154 Q220 160 228 208 L214 260 Q172 276 131 257 Q105 237 111 175Z"',
    }[kind]
    body_group = f'''<g transform="translate({lean*1.12} {bob}) rotate({lean*0.34} 164 218)">
      <ellipse cx="167" cy="283" rx="76" ry="15" fill="#2A2A35" opacity=".17" filter="url(#soft)"/>
      <g transform="rotate({tailrot} 218 222)"><path d="M211 223 C260 220 278 187 268 162 C259 141 236 146 236 163 C236 176 252 177 255 166" fill="none" stroke="#42333A" stroke-width="22" stroke-linecap="round"/><path d="M211 223 C260 220 278 187 268 162 C259 141 236 146 236 163 C236 176 252 177 255 166" fill="none" stroke="url(#coat)" stroke-width="15" stroke-linecap="round"/><path d="M248 154 Q260 151 263 163" fill="none" stroke="{c['light']}" stroke-width="4" stroke-linecap="round"/></g>
      <g stroke="#42333A" stroke-width="6" stroke-linecap="round" stroke-linejoin="round">
       <g transform="translate(0 {leg_left})"><path d="M132 235 Q120 259 124 274 Q129 286 148 282 L157 270 L151 235Z" fill="url(#coat)"/><path d="M119 275 Q133 266 151 278 Q159 291 145 298 L119 296 Q108 290 119 275Z" fill="url(#leather)"/></g>
       <g transform="translate(0 {leg_right})"><path d="M180 236 Q184 261 181 276 Q186 289 204 281 L210 268 L202 232Z" fill="url(#coat)"/><path d="M180 276 Q195 267 212 279 Q222 291 205 298 L181 296 Q170 290 180 276Z" fill="url(#leather)"/></g>
      </g>
      {torso} fill="url(#coat)" stroke="#42333A" stroke-width="7"/>
      <path d="M139 178 Q176 161 207 186 L215 228 Q183 248 144 232 Q129 214 139 178Z" fill="{c['light']}" opacity=".26"/>
      <path d="M125 204 Q166 215 214 201 L216 250 Q177 274 137 253Z" fill="url(#cloth)" stroke="#42333A" stroke-width="6"/>
      {fur_marks}
      <path d="M137 212 Q170 226 207 212" fill="none" stroke="{c['accent']}" stroke-width="5"/>
      <circle cx="176" cy="235" r="9" fill="url(#gem)" stroke="#6B4E3D" stroke-width="3"/>
      <g transform="rotate({armrot} 124 193)"><path d="M129 185 Q107 178 97 195 L91 216 Q101 229 116 219 L139 204Z" fill="url(#coat)" stroke="#42333A" stroke-width="6"/><path d="M99 201 Q87 201 83 214 Q87 226 101 223 L114 214Z" fill="url(#coat)" stroke="#42333A" stroke-width="5"/>{weapon}</g>
      <g transform="rotate({headrot} 145 142)">
      {headgear}
      <path d="M97 101 L83 53 Q81 38 94 48 L124 77Z" fill="url(#coat)" stroke="#42333A" stroke-width="7"/><path d="M170 76 L195 38 Q208 27 208 48 L203 101Z" fill="url(#coat)" stroke="#42333A" stroke-width="7"/>
      <path d="M92 70 L94 55 L111 78Z" fill="#C97C79" opacity=".85"/><path d="M188 77 L201 53 L197 86Z" fill="#C97C79" opacity=".85"/>
      <path d="M84 101 Q94 63 139 63 Q193 61 211 105 Q222 139 200 169 Q176 192 130 181 Q91 170 77 140 Q72 119 84 101Z" fill="url(#coat)" stroke="#42333A" stroke-width="7"/>
      <path d="M92 104 Q102 82 133 79" fill="none" stroke="{c['light']}" stroke-width="8" opacity=".65" stroke-linecap="round"/>
      <path d="M99 133 Q105 117 124 120 Q143 123 145 140 Q137 158 116 159 Q99 157 93 145Z" fill="{c['light']}" stroke="#6C4B40" stroke-width="3.5"/>
      <path d="M111 132 Q122 127 136 135" fill="none" stroke="#FFF0D8" stroke-width="5" opacity=".68" stroke-linecap="round"/>
      {eye_draw}
      <path d="M91 141 L100 134 L108 141 L100 149Z" fill="#C96F79" stroke="#613F45" stroke-width="2.5" stroke-linejoin="round"/>
      <path d="M100 149 Q108 157 117 152 M100 149 Q109 165 120 158" fill="none" stroke="#64434A" stroke-width="3" stroke-linecap="round"/>
      <path d="M99 145 Q80 137 66 138 M101 151 Q80 153 66 160 M107 155 Q92 164 82 171" fill="none" stroke="#F7EBDD" stroke-width="2.8" stroke-linecap="round" opacity=".96"/>
      <circle cx="111" cy="140" r="2.2" fill="#8A5E59"/><circle cx="119" cy="143" r="2" fill="#8A5E59"/>
      <path d="M129 144 Q140 149 148 143 M129 152 Q141 159 149 151" fill="none" stroke="#D28E83" stroke-width="2.5" stroke-linecap="round" opacity=".72"/>
      <path d="M116 88 Q131 78 145 84" fill="none" stroke="{c['shade']}" stroke-width="5" opacity=".55"/>
      <path d="M102 91 L111 96 M184 91 L192 97" stroke="{c['shade']}" stroke-width="4" stroke-linecap="round" opacity=".6"/>
      </g>
    </g>'''
    # Distinct class emblems, shoulder / back gear, and magical lighting.
    extras = {
      'archer': '<path d="M203 202 Q230 189 244 211 L233 243 Q216 254 204 240Z" fill="url(#leather)" stroke="#42333A" stroke-width="5"/><path d="M214 207 L235 216 L222 239" fill="none" stroke="#EACB91" stroke-width="4"/>',
      'cannon': '<path d="M193 193 Q223 177 241 201 L235 249 Q213 262 196 240Z" fill="url(#metal)" stroke="#354351" stroke-width="6"/><circle cx="219" cy="216" r="10" fill="#D9B66D" stroke="#4A535E" stroke-width="3"/>',
      'mage': '<path d="M200 205 Q225 192 238 218 L224 253 Q206 256 193 239Z" fill="#49365E" stroke="#382C45" stroke-width="5"/><path d="M214 211 L222 224 L209 235" stroke="#E3C47B" stroke-width="4" fill="none"/><circle cx="236" cy="183" r="13" fill="url(#magic)"/>',
      'guard': '<path d="M195 188 Q222 180 237 202 L228 252 Q208 262 194 240Z" fill="url(#metal)" stroke="#344957" stroke-width="6"/><path d="M206 205 L225 220 L207 239Z" fill="#DDB96E" stroke="#43515B" stroke-width="3"/>',
      'bomber': '<path d="M193 199 Q224 185 238 207 L229 250 Q208 261 193 241Z" fill="#823D42" stroke="#322E37" stroke-width="5"/><path d="M208 210 L224 230 M224 210 L208 230" stroke="#E2B16A" stroke-width="4"/>',
      'medic': '<path d="M194 200 Q223 185 240 211 L229 252 Q209 260 195 240Z" fill="#597768" stroke="#435A50" stroke-width="5"/><path d="M216 205 L216 239 M199 222 L233 222" stroke="#F6EDE0" stroke-width="8" stroke-linecap="round"/>'
    }[kind]
    action_fx = ''
    if attack:
        if kind == 'archer':
            arrow_x = sample_open([-5,-24,-62,-38], action_t)
            opacity = sample_open([0.25,0.55,1.0,0.42], action_t)
            action_fx = f'<g opacity="{opacity}"><path d="M{arrow_x+55} 126 L{arrow_x} 126" stroke="#F8E7C4" stroke-width="3"/><path d="M{arrow_x-14} 126 L{arrow_x+1} 118 L{arrow_x+1} 134Z" fill="#D9C6A0" stroke="#4D4A4D" stroke-width="2"/><path d="M{arrow_x+60} 126 L{arrow_x+75} 119" stroke="#F5CD83" stroke-width="3"/></g>'
        elif kind == 'cannon':
            r = sample_open([8,15,29,12], action_t)
            action_fx = f'<g><circle cx="19" cy="144" r="{r}" fill="#FFCE78" opacity=".48"/><path d="M{18-r} 144 L{18+r} 144 M18 {144-r} L18 {144+r}" stroke="#FFF0C8" stroke-width="5" stroke-linecap="round"/><circle cx="18" cy="144" r="{int(max(3,r/3))}" fill="#FFF7DE"/></g>'
        elif kind == 'mage':
            r = sample_open([12,20,30,17], phase)
            action_fx = f'<g><circle cx="23" cy="94" r="{r+12}" fill="url(#magic)" opacity=".42"/><circle cx="23" cy="94" r="{r}" fill="#A68BE0" stroke="#F0E7FF" stroke-width="3"/><path d="M23 {94-r-9} L23 {94-r-19} M{23-r-9} 94 L{23-r-19} 94 M{23+r+9} 94 L{23+r+19} 94" stroke="#F2E7FF" stroke-width="4" stroke-linecap="round"/></g>'
        elif kind == 'guard':
            slash = sample_open([0,12,30,9], action_t)
            slash_opacity = sample_open([.18,.48,.95,.35], action_t)
            action_fx = f'<g opacity="{slash_opacity}"><path d="M{90-slash} 88 Q{20-slash} 126 {8-slash} 190" fill="none" stroke="#F2E8D3" stroke-width="9" stroke-linecap="round"/><path d="M{72-slash} 97 Q{22-slash} 128 {13-slash} 173" fill="none" stroke="#DDBA79" stroke-width="4" stroke-linecap="round"/></g>'
        elif kind == 'bomber':
            bx = sample_open([56,38,10,2], action_t); by = sample_open([136,115,91,103], action_t)
            action_fx = f'<g><circle cx="{bx}" cy="{by}" r="16" fill="#222A35" stroke="#C69A60" stroke-width="4"/><path d="M{bx+8} {by-13} q7 -13 16 -9" fill="none" stroke="#E5B765" stroke-width="4"/><path d="M{bx+22} {by-25} l8 -8 M{bx+27} {by-8} l11 -2" stroke="#FFE2A4" stroke-width="3" stroke-linecap="round"/></g>'
        elif kind == 'medic':
            r = sample_open([13,20,30,18], phase)
            action_fx = f'<g opacity="{sample_open([.35,.65,1,.48], phase)}"><circle cx="25" cy="114" r="{r+12}" fill="#8DCE9A" opacity=".2"/><circle cx="25" cy="114" r="{r}" fill="none" stroke="#B6E9B5" stroke-width="4"/><path d="M25 {114-r//2} L25 {114+r//2} M{25-r//2} 114 L{25+r//2} 114" stroke="#F0FFE6" stroke-width="7" stroke-linecap="round"/></g>'
    return svg_doc(f'''<ellipse cx="160" cy="296" rx="75" ry="10" fill="#1C2730" opacity=".13"/>
      {body_group}{extras}{action_fx}''', palette=c)


def dog_svg(kind, frame):
    c = DOGS[kind]
    frame = int(frame) % DOG_ANIM_FRAMES
    # The original eight poses are retained as animator-authored keyframes,
    # then sampled twice as densely with cyclic cubic interpolation. This
    # removes the hard foot/body jumps at the old 8 FPS playback rate.
    phase = frame * 8.0 / DOG_ANIM_FRAMES
    back_foot = sample_loop([(99,236),(66,249),(32,232),(58,209),(108,227),(147,248),(166,224),(127,202)], phase)
    front_foot = sample_loop([(236,237),(279,250),(313,225),(311,198),(266,222),(220,250),(198,224),(218,199)], phase)
    back_knee = sample_loop([(91,207),(70,218),(51,201),(73,190),(103,203),(124,220),(139,197),(110,184)], phase)
    front_knee = sample_loop([(223,208),(250,223),(279,198),(287,181),(252,197),(224,221),(206,196),(220,178)], phase)
    body_y = sample_loop([4,0,-8,-11,-4,4,8,2], phase)
    head_y = sample_loop([0,-2,-7,-9,-3,2,4,1], phase)
    tail_angle = sample_loop([-10,-2,10,16,12,1,-9,-16], phase)
    if kind == 'puppy': bodyrx, bodyry, legw = 80,47,18
    elif kind == 'runner': bodyrx, bodyry, legw = 84,38,15
    elif kind == 'bulldog': bodyrx, bodyry, legw = 84,57,24
    elif kind == 'doberman': bodyrx, bodyry, legw = 84,42,17
    else: bodyrx, bodyry, legw = 103,66,27

    ears = {
      'puppy': '<path d="M207 106 Q177 67 178 89 Q176 128 206 151 Q229 150 232 126 Q223 113 207 106Z" fill="url(#ear)" stroke="#46323A" stroke-width="7"/><path d="M202 111 Q189 96 188 89" stroke="#F1B3A0" stroke-width="5" fill="none"/>',
      'runner': '<path d="M220 103 Q207 42 229 44 Q247 53 246 111Z" fill="url(#ear)" stroke="#46323A" stroke-width="6"/><path d="M250 104 Q262 48 281 67 Q287 86 269 116Z" fill="url(#ear)" stroke="#46323A" stroke-width="6"/>',
      'bulldog': '<path d="M210 114 Q188 88 202 78 Q224 75 239 122 Q230 140 216 135Z" fill="url(#ear)" stroke="#46323A" stroke-width="7"/><path d="M254 121 Q269 82 288 98 Q292 122 267 140Z" fill="url(#ear)" stroke="#46323A" stroke-width="7"/>',
      'doberman': '<path d="M220 109 L214 38 Q220 16 237 48 L244 120Z" fill="url(#ear)" stroke="#312D38" stroke-width="7"/><path d="M254 111 L274 43 Q290 25 290 62 L272 130Z" fill="url(#ear)" stroke="#312D38" stroke-width="7"/>',
      'boss': '<path d="M220 119 L209 28 Q217 4 242 47 L252 138Z" fill="url(#ear)" stroke="#302C34" stroke-width="9"/><path d="M266 126 L295 30 Q315 16 314 61 L288 146Z" fill="url(#ear)" stroke="#302C34" stroke-width="9"/>'
    }[kind]
    collar = {
      'puppy': '<path d="M173 151 Q214 165 252 145 L263 167 Q214 192 171 172Z" fill="#873D4A" stroke="#49333A" stroke-width="5"/><circle cx="218" cy="172" r="9" fill="#E5BE70" stroke="#634638" stroke-width="3"/>',
      'runner': '<path d="M177 145 Q218 158 250 140 L257 157 Q216 179 178 162Z" fill="#416C65" stroke="#3A4140" stroke-width="5"/><path d="M197 157 L235 163" stroke="#E7D29A" stroke-width="4"/>',
      'bulldog': '<path d="M165 148 Q216 166 271 143 L281 181 Q220 205 163 179Z" fill="url(#metal)" stroke="#374B59" stroke-width="7"/><path d="M190 160 L203 145 L215 164 L229 143 L242 161 L255 143" fill="none" stroke="#E2C47F" stroke-width="7"/>',
      'doberman': '<path d="M182 145 Q223 159 258 140 L263 157 Q220 177 180 161Z" fill="#893F47" stroke="#292C36" stroke-width="5"/><circle cx="222" cy="161" r="7" fill="#D6A45E"/>',
      'boss': '<path d="M156 144 Q224 171 296 139 L309 191 Q224 225 151 185Z" fill="url(#metal)" stroke="#292B35" stroke-width="8"/><path d="M177 151 L194 130 L210 158 L229 128 L247 157 L267 127 L285 153" fill="none" stroke="#D4B06B" stroke-width="10"/><circle cx="232" cy="180" r="12" fill="#A84E4D" stroke="#E3BE74" stroke-width="4"/>'
    }[kind]
    armor = ''
    if kind in ('bulldog','boss'):
        armor = '<path d="M75 143 Q118 107 181 132 L183 197 Q123 229 69 192Z" fill="url(#armor)" stroke="#343B48" stroke-width="7"/><path d="M89 151 Q127 128 165 150" stroke="#D7C394" stroke-width="5" fill="none"/><circle cx="120" cy="174" r="10" fill="#D5B06B" stroke="#4A4D54" stroke-width="3"/><path d="M83 183 L112 194 M143 196 L172 184" stroke="#D8E4E5" stroke-width="4" opacity=".55"/>'
    elif kind == 'runner':
        armor = '<path d="M82 150 Q120 125 171 145 L174 169 Q126 188 83 170Z" fill="url(#armor)" stroke="#374F51" stroke-width="6"/><path d="M102 155 L157 156" stroke="#E9D8AA" stroke-width="4"/><path d="M95 167 L151 172" stroke="#B6D1C4" stroke-width="3"/>'
    elif kind == 'doberman':
        armor = '<path d="M77 145 Q116 127 171 145 L177 171 Q117 193 73 170Z" fill="url(#armor)" stroke="#34313D" stroke-width="6"/><path d="M93 151 L157 161" stroke="#D6A45E" stroke-width="4"/>'
    # Breed-specific head silhouettes: a soft puppy, a narrow runner, a broad bulldog,
    # a wedge-headed doberman and an oversized boss. These avoid one generic rodent face.
    head_shapes = {
      'puppy': '<path d="M178 111 Q183 70 224 66 Q276 66 296 111 Q310 145 284 180 Q259 207 222 198 Q184 190 174 153 Q172 130 178 111Z" fill="url(#coat)" stroke="#44343B" stroke-width="7"/>', 
      'runner': '<path d="M180 108 Q189 70 230 70 Q272 73 292 111 Q303 139 279 171 Q258 193 231 186 Q197 180 181 151 Q174 128 180 108Z" fill="url(#coat)" stroke="#44343B" stroke-width="7"/>', 
      'bulldog': '<path d="M164 121 Q168 67 225 67 Q291 69 310 120 Q320 158 286 190 Q257 215 213 199 Q166 190 160 151 Q158 134 164 121Z" fill="url(#coat)" stroke="#44343B" stroke-width="8"/>', 
      'doberman': '<path d="M180 108 Q194 67 243 70 Q285 78 299 121 Q306 151 278 179 Q252 194 221 182 Q186 171 178 140 Q176 122 180 108Z" fill="url(#coat)" stroke="#44343B" stroke-width="7"/>', 
      'boss': '<path d="M151 118 Q160 55 232 58 Q309 62 332 123 Q343 169 299 207 Q260 235 207 204 Q153 184 147 146 Q146 129 151 118Z" fill="url(#coat)" stroke="#44343B" stroke-width="9"/>',     }[kind]
    snouts = {
      'puppy': '<ellipse cx="268" cy="160" rx="25" ry="19" fill="{light}" stroke="#71504A" stroke-width="4"/>',
      'runner': '<ellipse cx="268" cy="157" rx="22" ry="16" fill="{light}" stroke="#71504A" stroke-width="4"/>',
      'bulldog': '<path d="M242 150 Q272 132 296 157 Q305 184 278 191 Q246 190 238 169Z" fill="{light}" stroke="#71504A" stroke-width="5"/>',
      'doberman': '<ellipse cx="270" cy="155" rx="22" ry="16" fill="{light}" stroke="#71504A" stroke-width="4"/>',
      'boss': '<path d="M252 157 Q293 134 319 166 Q327 204 285 213 Q251 205 243 179Z" fill="{light}" stroke="#44343B" stroke-width="6"/>',
    }[kind].format(light=c['light'])
    nose_shapes = {
      'puppy': '<ellipse cx="291" cy="153" rx="9" ry="8" fill="{nose}" stroke="#44343B" stroke-width="3"/>',
      'runner': '<ellipse cx="291" cy="152" rx="8" ry="7" fill="{nose}" stroke="#44343B" stroke-width="3"/>',
      'bulldog': '<path d="M282 151 Q296 145 299 158 Q295 170 281 166 Q275 160 282 151Z" fill="{nose}" stroke="#44343B" stroke-width="3"/>',
      'doberman': '<path d="M280 149 Q294 140 299 153 Q296 165 281 162Z" fill="{nose}" stroke="#44343B" stroke-width="3"/>',
      'boss': '<path d="M294 166 Q316 153 325 173 Q321 195 296 190 Q286 180 294 166Z" fill="{nose}" stroke="#302C34" stroke-width="4"/>',
    }[kind].format(nose=c['nose'])
    eye_x = {'puppy':226,'runner':229,'bulldog':225,'doberman':236,'boss':236}[kind]
    eye_y = {'puppy':125,'runner':123,'bulldog':128,'doberman':123,'boss':125}[kind]
    brow = {
      'puppy': f'<path d="M{eye_x-13} {eye_y-15} Q{eye_x} {eye_y-27} {eye_x+13} {eye_y-16}" stroke="{c["shade"]}" stroke-width="5" fill="none" stroke-linecap="round"/>',
      'runner': f'<path d="M{eye_x-12} {eye_y-15} Q{eye_x} {eye_y-23} {eye_x+13} {eye_y-18}" stroke="{c["shade"]}" stroke-width="4" fill="none" stroke-linecap="round"/>',
      'bulldog': f'<path d="M{eye_x-16} {eye_y-15} Q{eye_x} {eye_y-26} {eye_x+17} {eye_y-14}" stroke="{c["shade"]}" stroke-width="7" fill="none" stroke-linecap="round"/>',
      'doberman': f'<path d="M{eye_x-12} {eye_y-17} L{eye_x+14} {eye_y-12}" stroke="{c["shade"]}" stroke-width="5" fill="none" stroke-linecap="round"/>',
      'boss': f'<path d="M{eye_x-18} {eye_y-17} Q{eye_x} {eye_y-31} {eye_x+20} {eye_y-12}" stroke="{c["shade"]}" stroke-width="8" fill="none" stroke-linecap="round"/>',
    }[kind]
    mouths = {
      'puppy': '<path d="M278 174 Q266 186 251 177" fill="none" stroke="#70494A" stroke-width="4" stroke-linecap="round"/><path d="M264 179 Q268 190 277 184" fill="#D97E7F" stroke="#70494A" stroke-width="2"/>',
      'runner': '<path d="M278 169 Q265 180 254 171" fill="none" stroke="#70494A" stroke-width="3.5" stroke-linecap="round"/>',
      'bulldog': '<path d="M289 174 Q278 198 251 185 Q242 178 248 168" fill="#543D42" stroke="#44343B" stroke-width="4"/><path d="M265 184 Q275 199 285 185" fill="#D9787B" stroke="#6F4448" stroke-width="3"/><path d="M254 173 L262 183 L270 174" fill="#FFF2DF" stroke="#76514A" stroke-width="2"/>',
      'doberman': '<path d="M278 165 Q269 177 257 170" fill="none" stroke="#70494A" stroke-width="3.5" stroke-linecap="round"/>',
      'boss': '<path d="M307 177 Q297 207 270 194 Q255 185 263 170" fill="#49353B" stroke="#302C34" stroke-width="5"/><path d="M279 195 Q291 211 303 191" fill="#C96D72" stroke="#6D4449" stroke-width="3"/><path d="M265 177 L275 188 L284 177" fill="#FFF1DB" stroke="#76514A" stroke-width="3"/>',
    }[kind]
    def leg(start, knee, foot, inner, width):
        x0,y0 = start; x1,y1 = knee; x2,y2 = foot
        path = f'M{x0} {y0} Q{x1} {y1-15} {x1} {y1} Q{x2-8} {y2-10} {x2} {y2}'
        return (f'<path d="{path}" fill="none" stroke="#493740" stroke-width="{width+7}" stroke-linecap="round" stroke-linejoin="round"/>'
                f'<path d="{path}" fill="none" stroke="{inner}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>'
                f'<ellipse cx="{x2+5}" cy="{y2+1}" rx="17" ry="9" fill="{inner}" stroke="#493740" stroke-width="4"/>'
                f'<path d="M{x2-4} {y2-2} l-2 5 M{x2+4} {y2-3} l0 5 M{x2+12} {y2-2} l2 4" stroke="#F0D8B9" stroke-width="2" opacity=".55" stroke-linecap="round"/>')
    farlegs = leg((103,168),(back_knee[0]-7,back_knee[1]-15),(back_foot[0]-9,back_foot[1]),c['shade'],max(10,legw-5)) + leg((224,170),(front_knee[0]+10,front_knee[1]-14),(front_foot[0]+6,front_foot[1]),c['shade'],max(10,legw-5))
    nearlegs = leg((124,179),(back_knee[0]+13,back_knee[1]),(back_foot[0]+14,back_foot[1]+9),c['body'],legw) + leg((211,178),(front_knee[0]-7,front_knee[1]),(front_foot[0]+16,front_foot[1]+8),c['body'],legw)
    marks = {
      'puppy': '<path d="M91 141 Q117 124 141 140" fill="none" stroke="#F5D0A6" stroke-width="10" opacity=".65"/><ellipse cx="253" cy="169" rx="18" ry="11" fill="#F4D6B6" opacity=".75"/>',
      'runner': '<path d="M86 147 Q121 133 155 145" fill="none" stroke="#F3E2AE" stroke-width="9" opacity=".7"/><path d="M98 180 L146 187" stroke="#8A6B40" stroke-width="4" opacity=".4"/>',
      'bulldog': '<path d="M221 135 Q243 116 263 137" fill="none" stroke="#F0CFB8" stroke-width="14" opacity=".65"/><path d="M269 157 Q294 151 302 169 Q294 190 265 185Z" fill="#DDB7A5" stroke="#71504A" stroke-width="4"/>',
      'doberman': '<path d="M220 130 L239 143 L233 155" fill="none" stroke="#C78E70" stroke-width="7"/><path d="M86 150 Q112 132 147 146" stroke="#6F707C" stroke-width="8" fill="none" opacity=".6"/>',
      'boss': '<path d="M204 132 Q240 100 274 132" fill="none" stroke="#C3A78F" stroke-width="15" opacity=".65"/><path d="M256 160 Q297 148 311 174 Q304 203 261 194Z" fill="#B99D8E" stroke="#44343B" stroke-width="5"/>'
    }[kind]
    body = f'''<g transform="translate(0 {body_y})">
      <ellipse cx="157" cy="270" rx="114" ry="13" fill="#202934" opacity=".15" filter="url(#soft)"/>
      <g transform="rotate({tail_angle} 82 163)"><path d="M92 166 Q61 157 55 137 Q49 119 63 116 Q79 114 81 129 Q82 139 74 140" fill="none" stroke="#44343B" stroke-width="21" stroke-linecap="round"/><path d="M92 166 Q61 157 55 137 Q49 119 63 116 Q79 114 81 129 Q82 139 74 140" fill="none" stroke="url(#coat)" stroke-width="14" stroke-linecap="round"/></g>
      {farlegs}
      <ellipse cx="154" cy="158" rx="{bodyrx}" ry="{bodyry}" fill="url(#coat)" stroke="#44343B" stroke-width="7"/>
      <path d="M85 146 Q112 {122+body_y} 146 137 Q176 139 202 162" fill="none" stroke="{c['light']}" stroke-width="11" opacity=".35" stroke-linecap="round"/>
      {marks}{armor}
      <g transform="translate(0 {head_y})">
       {ears}
       {head_shapes}
       <path d="M204 141 Q221 126 243 136" fill="none" stroke="{c['light']}" stroke-width="8" opacity=".44" stroke-linecap="round"/>
       {snouts}{nose_shapes}
       <ellipse cx="{eye_x}" cy="{eye_y}" rx="9" ry="12" fill="#2B242B"/><ellipse cx="{eye_x+3}" cy="{eye_y-4}" rx="3" ry="4" fill="#FFF6E7"/>
       {brow}{mouths}
       <path d="M253 171 L291 180 M252 181 L286 196" fill="none" stroke="#F4DEC8" stroke-width="2.5" opacity=".72"/>
       <path d="M211 103 Q236 80 260 104" stroke="{c['light']}" stroke-width="7" fill="none" opacity=".5" stroke-linecap="round"/>
      </g>
      {collar}
      {nearlegs}
    </g>'''
    defs = f'<linearGradient id="ear" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c["light"]}"/><stop offset="1" stop-color="{c["ear"]}"/></linearGradient><linearGradient id="armor" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c["armor2"]}"/><stop offset="1" stop-color="{c["armor"]}"/></linearGradient>'
    return svg_doc(f'<ellipse cx="160" cy="281" rx="130" ry="12" fill="#1E2730" opacity=".12"/>{body}', 320, 320, defs, c)



def render_png(svg, path, size=512):
    data = cairosvg.svg2png(bytestring=svg.encode('utf-8'), output_width=size, output_height=size)
    im = Image.open(io.BytesIO(data)).convert('RGBA')
    im.save(path, optimize=True)

def save_sprite(svg, prefix, size, name):
    hi = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode('utf-8'), output_width=size*3, output_height=size*3))).convert('RGBA')
    hi = hi.resize((size,size), Image.Resampling.LANCZOS)
    hi.save(ASSETS / f'{prefix}_{name}_{size}x{size}.png', optimize=True)

def cat_frame_size(kind, frame, size):
    svg=cat_svg(kind, frame)
    im=Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode(),output_width=size*4,output_height=size*4))).convert('RGBA')
    im=im.resize((size,size),Image.Resampling.LANCZOS)
    im.save(ASSETS/f'cat_{kind}_{frame}_{size}x{size}.png',optimize=True)


def cat_frame_box(kind, frame, width, height):
    svg=cat_svg(kind, frame)
    im=Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode(), output_width=width*4, output_height=height*4))).convert('RGBA')
    im=im.resize((width,height), Image.Resampling.LANCZOS)
    im.save(ASSETS/f'cat_{kind}_{frame}_{width}x{height}.png', optimize=True)

def dog_frame_size(kind, frame, size):
    svg=dog_svg(kind, frame)
    # Keep side-on quadrupeds wider in the square canvas, scaled uniformly.
    im=Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode(),output_width=size*4,output_height=size*4))).convert('RGBA')
    im=im.resize((size,size),Image.Resampling.LANCZOS)
    im.save(ASSETS/f'dog_{kind}_{frame}_{size}x{size}.png',optimize=True)

# Background artwork: rich, clean storybook illustration with a coherent line,
# atmospheric depth, paved lanes, and clear deployment plinths.
def landscape_svg(theme='green', menu=False):
    themes={
      'green': dict(sky1='#8FAFC0',sky2='#F6D6A4',hill='#6B8C71',hill2='#476A5D',grass='#60805C',grass2='#85A46D',road='#D6AD70',road2='#B98455',stone='#89735F',castle='#B8A18A',roof='#9F5B4C',accent='#E6C47C',night='#263D56'),
      'moon': dict(sky1='#596B92',sky2='#B18CB0',hill='#53627E',hill2='#36465F',grass='#4C695F',grass2='#698273',road='#9F8D93',road2='#72677E',stone='#696A7C',castle='#85839C',roof='#675278',accent='#D9C0EF',night='#202A47'),
      'ice': dict(sky1='#759BB1',sky2='#DCE7E9',hill='#779DA9',hill2='#496D7A',grass='#6F928D',grass2='#A3BFB1',road='#B9C9C4',road2='#7D9D9E',stone='#849B9D',castle='#9EB6C0',roof='#4F728A',accent='#D4EEF0',night='#2B4B62')}
    t=themes[theme]
    if menu:
        return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="900" viewBox="0 0 1600 900"><defs>
        <linearGradient id="sky" x2="0" y2="1"><stop stop-color="{t['sky1']}"/><stop offset="1" stop-color="{t['sky2']}"/></linearGradient>
        <linearGradient id="grass" x2="0" y2="1"><stop stop-color="{t['grass2']}"/><stop offset="1" stop-color="{t['grass']}"/></linearGradient>
        <linearGradient id="stone" x2="0" y2="1"><stop stop-color="#E0D0B8"/><stop offset="1" stop-color="{t['castle']}"/></linearGradient>
        <linearGradient id="roof" x2="0" y2="1"><stop stop-color="#C57E61"/><stop offset="1" stop-color="{t['roof']}"/></linearGradient>
        <filter id="shadow"><feGaussianBlur stdDeviation="14"/></filter>
        <pattern id="grain" width="42" height="38" patternUnits="userSpaceOnUse"><circle cx="6" cy="8" r="1.3" fill="#fff" opacity=".16"/><circle cx="28" cy="20" r="1" fill="#443F44" opacity=".1"/></pattern></defs>
        <rect width="1600" height="900" fill="url(#sky)"/><circle cx="1240" cy="156" r="94" fill="#FCE6B3" opacity=".58"/><path d="M0 400 Q180 230 360 375 Q540 205 730 365 Q930 210 1100 360 Q1320 205 1600 365 V900H0Z" fill="{t['hill']}"/><path d="M0 495 Q230 330 440 488 Q630 310 830 465 Q1030 315 1220 467 Q1430 330 1600 460 V900H0Z" fill="{t['hill2']}"/><path d="M0 520 Q300 460 570 530 Q880 462 1110 530 Q1350 455 1600 505 V900H0Z" fill="url(#grass)"/>
        <g opacity=".35" fill="#294C43"><path d="M65 466 Q48 395 90 343 Q132 395 119 470Z"/><path d="M132 479 Q112 400 160 345 Q206 409 188 486Z"/><path d="M240 470 Q214 393 257 336 Q306 409 285 485Z"/><path d="M1320 490 Q1288 397 1332 326 Q1385 401 1360 490Z"/><path d="M1440 488 Q1416 410 1466 345 Q1509 412 1485 490Z"/></g>
        <g transform="translate(980 210)"><ellipse cx="280" cy="400" rx="300" ry="38" fill="#283E3D" opacity=".28" filter="url(#shadow)"/><path d="M50 205 L110 130 L166 205 V372 H50Z" fill="url(#stone)" stroke="#544C4B" stroke-width="10"/><path d="M110 130 L110 70 L166 70 L166 205Z" fill="url(#stone)" stroke="#544C4B" stroke-width="10"/><path d="M45 138 L110 55 L176 138Z" fill="url(#roof)" stroke="#514044" stroke-width="9"/><path d="M98 68 Q110 20 124 68" fill="none" stroke="#F3D28E" stroke-width="8"/><path d="M175 275 L250 135 L325 275 V392 H175Z" fill="url(#stone)" stroke="#544C4B" stroke-width="10"/><path d="M250 135 L250 74 L325 74 L325 275Z" fill="url(#stone)" stroke="#544C4B" stroke-width="10"/><path d="M166 152 L250 55 L338 152Z" fill="url(#roof)" stroke="#514044" stroke-width="9"/><path d="M216 390 Q220 302 250 302 Q281 302 284 390Z" fill="#473C43" stroke="#C7AD8D" stroke-width="8"/><path d="M250 55 Q270 4 282 55" fill="none" stroke="#514044" stroke-width="8"/><path d="M280 25 L342 43 L280 64Z" fill="#B64F4E"/><path d="M192 236 L226 236 L226 280 L192 280Z" fill="#F6D995" opacity=".85"/><path d="M287 236 L320 236 L320 280 L287 280Z" fill="#F6D995" opacity=".85"/><path d="M200 190 Q250 152 300 190" fill="none" stroke="#EBD7B8" stroke-width="7" opacity=".6"/></g>
        <g fill="#294C43" opacity=".85"><circle cx="120" cy="565" r="78"/><circle cx="210" cy="550" r="55"/><circle cx="400" cy="585" r="68"/><circle cx="510" cy="560" r="50"/><circle cx="1330" cy="570" r="66"/><circle cx="1450" cy="550" r="82"/></g>
        <g stroke="#DCE8C7" stroke-width="8" fill="none" opacity=".38"><path d="M65 540 Q100 455 145 526 M174 548 Q215 466 255 534 M1280 566 Q1310 477 1360 548 M1405 555 Q1450 454 1500 532"/></g>
        <path d="M0 694 Q300 645 580 690 Q920 640 1220 685 Q1430 638 1600 675 V900H0Z" fill="#537B62" opacity=".65"/><path d="M0 806 Q280 755 560 812 Q860 755 1120 805 Q1370 750 1600 790" fill="none" stroke="#B7C58F" stroke-width="6" opacity=".35"/>
        <g fill="#F7E5B2"><circle cx="210" cy="680" r="4"/><circle cx="245" cy="703" r="3"/><circle cx="580" cy="724" r="4"/><circle cx="760" cy="680" r="3"/><circle cx="1160" cy="720" r="4"/><circle cx="1490" cy="706" r="3"/></g>
        <rect width="1600" height="900" fill="url(#grain)" opacity=".8"/></svg>'''
    # Game battle ground, separate lanes with clear position pads.
    # palettes set across full art to avoid harsh value contrast with the sprites.
    lanes=[]
    for i,cy in enumerate([268,380,492,604,716]):
        y=cy-54
        lanes.append(f'''<path d="M95 {y+13} Q720 {y-2} 1350 {y+10} L1350 {y+101} Q700 {y+112} 95 {y+92}Z" fill="{t['road2']}" opacity=".95" stroke="#594B4C" stroke-width="8"/>
        <path d="M95 {y+12} Q720 {y-3} 1350 {y+9} L1350 {y+91} Q700 {y+101} 95 {y+83}Z" fill="url(#road)" stroke="#F4D6A2" stroke-width="5"/>
        <path d="M108 {y+26} Q720 {y+12} 1334 {y+23}" fill="none" stroke="#F9E8C4" stroke-width="3" opacity=".6"/>
        <path d="M108 {y+75} Q720 {y+91} 1334 {y+82}" fill="none" stroke="#8A654E" stroke-width="4" opacity=".55"/>''')
        # road surface detail
        for k in range(7):
            sx=175+k*165+(i%2)*37
            sy=y+36+(k%2)*23
            lanes.append(f'<path d="M{sx} {sy} q18 -8 34 1" stroke="#F3D8A9" stroke-width="3" fill="none" opacity=".36"/>')
        # pads exactly align with gameplay tower x positions, subtle raised stone plinths
        for x in [475,645,815,985,1155]:
            lanes.append(f'<ellipse cx="{x}" cy="{cy+28}" rx="48" ry="12" fill="#4C5A4A" opacity=".22"/><ellipse cx="{x}" cy="{cy+4}" rx="42" ry="23" fill="#A88A69" stroke="#5C4A45" stroke-width="5"/><ellipse cx="{x}" cy="{cy+1}" rx="35" ry="16" fill="#E2C99A" stroke="#F6E0B8" stroke-width="3"/><ellipse cx="{x}" cy="{cy-2}" rx="24" ry="8" fill="#C5A77A" opacity=".45"/>')
    # depth background and fortress / dog entry
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="900" viewBox="0 0 1600 900"><defs>
    <linearGradient id="sky" x2="0" y2="1"><stop stop-color="{t['sky1']}"/><stop offset="1" stop-color="{t['sky2']}"/></linearGradient>
    <linearGradient id="grass" x2="0" y2="1"><stop stop-color="{t['grass2']}"/><stop offset="1" stop-color="{t['grass']}"/></linearGradient>
    <linearGradient id="road" x2="0" y2="1"><stop stop-color="{t['road']}"/><stop offset="1" stop-color="{t['road2']}"/></linearGradient>
    <linearGradient id="wall" x2="0" y2="1"><stop stop-color="#D8C6A7"/><stop offset="1" stop-color="{t['castle']}"/></linearGradient>
    <linearGradient id="roof" x2="0" y2="1"><stop stop-color="#C57F67"/><stop offset="1" stop-color="{t['roof']}"/></linearGradient>
    <filter id="shadow"><feGaussianBlur stdDeviation="8"/></filter>
    <pattern id="grassgrain" width="52" height="43" patternUnits="userSpaceOnUse"><path d="M6 38 l4 -8 M16 40 l4 -10 M42 32 l4 -7" stroke="#E4E6B9" stroke-width="2" opacity=".12"/><circle cx="28" cy="12" r="1.5" fill="#fff" opacity=".18"/></pattern>
    </defs>
    <rect width="1600" height="900" fill="url(#sky)"/><circle cx="1160" cy="112" r="65" fill="#FFF0C9" opacity=".55"/>
    <path d="M0 205 Q160 105 330 195 Q530 70 720 188 Q910 84 1100 185 Q1330 72 1600 180 V900H0Z" fill="{t['hill']}"/>
    <path d="M0 260 Q220 155 420 258 Q620 142 820 250 Q1020 152 1245 255 Q1450 170 1600 240 V900H0Z" fill="{t['hill2']}"/>
    <path d="M0 210 L0 180 Q55 116 100 200 Q150 110 205 205 Q270 116 315 211 Q400 145 455 215 L455 265Z" fill="#3F6257" opacity=".72"/><path d="M1030 210 Q1078 130 1127 210 Q1175 108 1228 214 Q1290 118 1348 210 L1348 263Z" fill="#42665B" opacity=".72"/>
    <rect y="220" width="1600" height="680" fill="url(#grass)"/><rect y="220" width="1600" height="680" fill="url(#grassgrain)"/>
    <g opacity=".45" fill="#385B4F"><circle cx="80" cy="242" r="62"/><circle cx="145" cy="235" r="48"/><circle cx="325" cy="230" r="49"/><circle cx="390" cy="242" r="60"/><circle cx="1185" cy="223" r="58"/><circle cx="1255" cy="225" r="42"/></g>
    {''.join(lanes)}
    <g transform="translate(0 0)"><ellipse cx="55" cy="530" rx="104" ry="288" fill="#3D4B45" opacity=".23" filter="url(#shadow)"/><path d="M0 220 L90 220 L90 790 L0 790Z" fill="#574D4B" stroke="#433C40" stroke-width="8"/><path d="M0 266 Q44 194 90 266 L90 747 L0 747Z" fill="url(#wall)" stroke="#4F4546" stroke-width="8"/><path d="M10 353 Q44 292 80 353 L80 746 L10 746Z" fill="#3A343B" stroke="#8D7664" stroke-width="7"/><path d="M17 374 Q45 322 73 374" fill="none" stroke="#C8AC86" stroke-width="6"/><path d="M0 300 L90 300 M0 740 L90 740" stroke="#C3AB8D" stroke-width="10"/><path d="M19 226 L40 193 L61 226" fill="#A45E4E" stroke="#4D4141" stroke-width="6"/><path d="M20 486 L69 486 L69 548 L20 548Z" fill="#9D514A" stroke="#574347" stroke-width="5"/><path d="M44 497 L44 537 M30 517 L58 517" stroke="#E6CA8E" stroke-width="6"/></g>
    <g><ellipse cx="1450" cy="730" rx="186" ry="42" fill="#334A43" opacity=".25" filter="url(#shadow)"/><path d="M1328 195 L1328 166 L1385 166 L1385 195 M1440 175 L1440 142 L1500 142 L1500 175" fill="url(#wall)" stroke="#50464A" stroke-width="8"/><path d="M1290 250 L1360 132 L1430 250 L1430 780 L1290 780Z" fill="url(#wall)" stroke="#50464A" stroke-width="10"/><path d="M1360 132 L1360 81 L1419 81 L1419 250" fill="url(#wall)" stroke="#50464A" stroke-width="9"/><path d="M1282 238 L1360 112 L1437 238Z" fill="url(#roof)" stroke="#504044" stroke-width="9"/><path d="M1400 308 L1470 196 L1540 308 L1540 780 L1400 780Z" fill="url(#wall)" stroke="#50464A" stroke-width="10"/><path d="M1470 196 L1470 138 L1530 138 L1530 308" fill="url(#wall)" stroke="#50464A" stroke-width="9"/><path d="M1391 298 L1470 177 L1548 298Z" fill="url(#roof)" stroke="#504044" stroke-width="9"/><path d="M1495 413 L1533 413 L1533 502 L1495 502Z" fill="#F3D894" stroke="#6F574D" stroke-width="6"/><path d="M1340 780 Q1344 641 1402 641 Q1460 641 1465 780Z" fill="#3E3B44" stroke="#C9B294" stroke-width="10"/><path d="M1367 780 Q1370 683 1402 683 Q1436 683 1439 780" fill="none" stroke="#8A6D5B" stroke-width="7"/><path d="M1428 357 L1480 357 L1480 472 L1428 472Z" fill="#A64F4B" stroke="#67454A" stroke-width="5"/><path d="M1454 377 L1454 452 M1438 414 L1470 414" stroke="#F1D59B" stroke-width="10" stroke-linecap="round"/><path d="M1372 128 L1372 50 L1432 67 L1372 88" fill="#A94F4D" stroke="#584248" stroke-width="5"/><path d="M1474 183 L1474 112 L1522 124 L1474 145" fill="#A94F4D" stroke="#584248" stroke-width="5"/></g>
    <g fill="#F6E6BC" opacity=".75"><circle cx="180" cy="322" r="4"/><circle cx="217" cy="540" r="3"/><circle cx="365" cy="690" r="4"/><circle cx="760" cy="225" r="3"/><circle cx="1074" cy="754" r="4"/><circle cx="1245" cy="565" r="3"/></g>
    <g fill="#DFD1B3" opacity=".75"><path d="M180 278 l12 -17 l13 16Z"/><path d="M290 420 l13 -14 l15 13Z"/><path d="M350 745 l18 -14 l16 17Z"/><path d="M1210 300 l15 -17 l13 19Z"/><path d="M1260 660 l17 -13 l15 18Z"/></g>
    </svg>'''

def landscape_art(theme='green', menu=False):
    palette = {
        'green': dict(sky1='#7898A3', sky2='#EAC89A', sky3='#F5E0BA', hill1='#718A76', hill2='#4D6E5D', grass1='#8CA56D', grass2='#607D58', grass3='#3E624D', road1='#E2C18A', road2='#B9865E', road3='#825B4C', wall1='#E0CEAC', wall2='#A9987F', roof1='#C98068', roof2='#934E4B', accent='#E8C77F', shadow='#364D47', flower='#F7E5BC'),
        'moon': dict(sky1='#4C587C', sky2='#8C7F9D', sky3='#D2A9A6', hill1='#67718B', hill2='#48566D', grass1='#718577', grass2='#4F6A66', grass3='#344F56', road1='#C1A1A0', road2='#856C7F', road3='#57485E', wall1='#B7B2C0', wall2='#77768D', roof1='#A57B92', roof2='#6A4D73', accent='#DCC5E7', shadow='#303C58', flower='#E9D7E9'),
        'ice': dict(sky1='#7398AD', sky2='#B8D0D6', sky3='#EBE9DF', hill1='#86A8AF', hill2='#587D85', grass1='#A3BDB1', grass2='#789A92', grass3='#4E777B', road1='#D4E1D9', road2='#9EB8B4', road3='#6F9597', wall1='#D3E1DD', wall2='#93B1B8', roof1='#7E9EAF', roof2='#4E7289', accent='#D7EFF0', shadow='#365B65', flower='#F3F4E8')
    }
    t=palette[theme]

    def tree(cx, base, scale=1.0, variant=0):
        # Layered foliage, a narrow trunk, and warm edge-light create depth without photographic noise.
        trunk=f'<path d="M{cx-8*scale} {base} Q{cx-5*scale} {base-42*scale} {cx-15*scale} {base-82*scale} L{cx+13*scale} {base-82*scale} Q{cx+2*scale} {base-40*scale} {cx+10*scale} {base}Z" fill="#79553F" stroke="#493E3B" stroke-width="{4*scale}"/>'
        clusters=[]
        for dx,dy,rx,ry,col in [(-24,-82,35,34,'#315C4C'),(12,-100,41,40,'#3D6A53'),(-2,-132,34,37,'#507C5C'),(34,-76,30,31,'#527B58'),(-42,-58,27,25,'#456F54')]:
            shade=col
            clusters.append(f'<ellipse cx="{cx+dx*scale}" cy="{base+dy*scale}" rx="{rx*scale}" ry="{ry*scale}" fill="{shade}" stroke="#344F47" stroke-width="{3*scale}"/>')
            clusters.append(f'<path d="M{cx+(dx-rx*.45)*scale} {base+(dy-ry*.35)*scale} Q{cx+dx*scale} {base+(dy-ry*.95)*scale} {cx+(dx+rx*.2)*scale} {base+(dy-ry*.45)*scale}" fill="none" stroke="#95AA79" stroke-width="{3*scale}" opacity=".55" stroke-linecap="round"/>')
        return trunk+''.join(clusters)

    def shrub(cx,cy,scale=1.0):
        parts=[]
        for dx,dy,rx,ry,col in [(-27,0,25,17,'#416A52'),(0,-10,31,23,'#527D5A'),(28,1,25,18,'#385F4C'),(12,-22,19,17,'#6B8C61')]:
            parts.append(f'<ellipse cx="{cx+dx*scale}" cy="{cy+dy*scale}" rx="{rx*scale}" ry="{ry*scale}" fill="{col}" stroke="#3D5A4A" stroke-width="{3*scale}"/>')
        parts.append(f'<path d="M{cx-16*scale} {cy-13*scale} q13 -16 28 -12" fill="none" stroke="#A5B97D" stroke-width="{3*scale}" opacity=".7" stroke-linecap="round"/>')
        return ''.join(parts)

    def flower(cx,cy,scale=1.0,petal=None):
        c=petal or t['flower']
        return f'<path d="M{cx} {cy+7*scale} l-2 {11*scale} M{cx-2*scale} {cy+12*scale} l-7 {-4*scale}" stroke="#52764D" stroke-width="{2*scale}" fill="none"/><circle cx="{cx}" cy="{cy}" r="{5*scale}" fill="{c}" stroke="#88724F" stroke-width="{1.5*scale}"/><circle cx="{cx-5*scale}" cy="{cy-4*scale}" r="{3.5*scale}" fill="{c}"/><circle cx="{cx+5*scale}" cy="{cy-4*scale}" r="{3.5*scale}" fill="{c}"/><circle cx="{cx}" cy="{cy-8*scale}" r="{3.5*scale}" fill="{c}"/><circle cx="{cx}" cy="{cy}" r="{2*scale}" fill="#D9B66B"/>'

    if menu:
        # Distinct title-screen vista: a quiet kingdom panorama, never a battle lane map.
        house = '''<g stroke="#57474A" stroke-width="6" stroke-linejoin="round"><path d="M160 430 L160 314 L265 236 L370 314 L370 438Z" fill="#D8C6A7"/><path d="M142 322 L265 220 L389 322Z" fill="#A85E52"/><path d="M215 432 L215 349 Q265 300 315 349 L315 432Z" fill="#55434A"/><rect x="186" y="340" width="34" height="50" rx="8" fill="#F4D59A"/><rect x="309" y="340" width="34" height="50" rx="8" fill="#F4D59A"/><path d="M196 263 L196 220 L228 250 L260 220 L284 263" fill="#A85E52"/><path d="M300 268 L300 220 L331 249 L359 220 L359 276" fill="#A85E52"/></g>'''
        castle = '''<g stroke="#51464A" stroke-width="8" stroke-linejoin="round">
          <path d="M1000 390 L1000 250 L1092 172 L1180 250 L1180 710 L1000 710Z" fill="url(#stone)"/>
          <path d="M1162 710 L1162 315 L1272 220 L1385 315 L1385 710Z" fill="url(#stone)"/>
          <path d="M1360 710 L1360 390 L1442 306 L1525 390 L1525 710Z" fill="url(#stone)"/>
          <path d="M978 276 L1092 145 L1200 276Z" fill="url(#roof)"/><path d="M1140 336 L1272 180 L1406 336Z" fill="url(#roof)"/><path d="M1338 409 L1442 272 L1545 409Z" fill="url(#roof)"/>
          <path d="M1050 174 Q1020 120 1042 88 Q1068 118 1090 88 Q1110 126 1092 174Z" fill="url(#roof)"/><path d="M1215 206 Q1195 145 1222 104 Q1249 145 1275 105 Q1296 154 1274 206Z" fill="url(#roof)"/><path d="M1400 300 Q1380 241 1405 206 Q1433 242 1458 207 Q1478 258 1456 300Z" fill="url(#roof)"/>
          <path d="M1188 710 Q1190 520 1270 520 Q1352 520 1355 710Z" fill="#463C43" stroke="#D7C29B" stroke-width="10"/>
          <path d="M1224 710 Q1228 570 1270 570 Q1318 570 1320 710" fill="none" stroke="#8C725B" stroke-width="8"/>
          <path d="M1030 420 Q1090 378 1150 420 L1150 540 L1030 540Z" fill="#9D514A"/><g fill="#F1D69B"><ellipse cx="1090" cy="486" rx="17" ry="14"/><ellipse cx="1065" cy="459" rx="9" ry="12"/><ellipse cx="1083" cy="448" rx="9" ry="12"/><ellipse cx="1101" cy="448" rx="9" ry="12"/><ellipse cx="1117" cy="459" rx="9" ry="12"/></g>
          <path d="M1410 470 Q1440 446 1472 470 L1472 555 L1410 555Z" fill="#9D514A"/><g fill="#F1D69B"><ellipse cx="1441" cy="520" rx="14" ry="11"/><ellipse cx="1421" cy="498" rx="7" ry="9"/><ellipse cx="1437" cy="490" rx="7" ry="9"/><ellipse cx="1452" cy="491" rx="7" ry="9"/><ellipse cx="1465" cy="500" rx="7" ry="9"/></g>
          <path d="M1000 320 L1180 320 M1162 378 L1385 378 M1360 445 L1525 445" stroke="#F0E2C6" stroke-width="5" opacity=".75"/>
        </g>
        <g fill="#F8E2B1" stroke="#76584D" stroke-width="4"><rect x="1045" y="350" width="27" height="48" rx="13"/><rect x="1120" y="350" width="27" height="48" rx="13"/><rect x="1210" y="407" width="29" height="53" rx="14"/><rect x="1306" y="407" width="29" height="53" rx="14"/><rect x="1406" y="500" width="26" height="47" rx="13"/><rect x="1474" y="500" width="26" height="47" rx="13"/></g>
        <g stroke="#55474A" stroke-width="6"><path d="M1015 172 L1015 100 L1074 117 L1015 137Z" fill="#B95750"/><path d="M1190 128 L1190 55 L1250 75 L1190 94Z" fill="#B95750"/><path d="M1386 239 L1386 167 L1446 186 L1386 208Z" fill="#B95750"/></g>
        <g fill="#E7C77E"><circle cx="1092" cy="285" r="11"/><circle cx="1272" cy="335" r="12"/><circle cx="1442" cy="410" r="10"/></g>'''
        trees=''.join(tree(x, 540+(i%2)*18, 0.75+(i%3)*0.12, i) for i,x in enumerate([80,205,420,590,770,900,1510]))
        shrubs=''.join(shrub(x,y,s) for x,y,s in [(40,710,1.3),(255,725,1.2),(475,710,1),(760,720,1.2),(960,735,1.1),(1480,720,1.2)])
        flowers=''.join(flower(x,y,1 if i%2==0 else .7) for i,(x,y) in enumerate([(120,755),(176,730),(325,790),(525,753),(690,786),(850,760),(948,790),(1512,770)]))
        return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="900" viewBox="0 0 1600 900"><defs>
          <linearGradient id="sky" x2="0" y2="1"><stop stop-color="{t['sky1']}"/><stop offset=".66" stop-color="{t['sky2']}"/><stop offset="1" stop-color="{t['sky3']}"/></linearGradient>
          <linearGradient id="grass" x2="0" y2="1"><stop stop-color="{t['grass1']}"/><stop offset="1" stop-color="{t['grass2']}"/></linearGradient>
          <linearGradient id="stone" x2="0" y2="1"><stop stop-color="{t['wall1']}"/><stop offset="1" stop-color="{t['wall2']}"/></linearGradient>
          <linearGradient id="roof" x2="0" y2="1"><stop stop-color="{t['roof1']}"/><stop offset="1" stop-color="{t['roof2']}"/></linearGradient>
          <radialGradient id="sun"><stop stop-color="#FFF8D9"/><stop offset="1" stop-color="#F3D69A" stop-opacity=".2"/></radialGradient>
          <filter id="shade"><feGaussianBlur stdDeviation="17"/></filter>
          <pattern id="paper" width="43" height="39" patternUnits="userSpaceOnUse"><circle cx="9" cy="12" r="1.3" fill="#fff" opacity=".15"/><circle cx="30" cy="27" r="1" fill="#3A4740" opacity=".08"/></pattern>
        </defs>
        <rect width="1600" height="900" fill="url(#sky)"/><circle cx="1262" cy="160" r="132" fill="url(#sun)"/><circle cx="1262" cy="160" r="77" fill="#FFF0C8" opacity=".56"/>
        <path d="M0 400 L0 320 Q125 220 270 329 Q420 188 575 310 Q735 168 900 315 Q1080 185 1220 312 Q1410 190 1600 320 L1600 900 H0Z" fill="{t['hill1']}"/>
        <path d="M0 510 Q190 382 360 485 Q550 350 740 488 Q930 348 1108 480 Q1330 354 1600 475 V900H0Z" fill="{t['hill2']}"/>
        <path d="M0 620 Q210 520 430 608 Q710 490 930 605 Q1210 485 1600 600 V900 H0Z" fill="url(#grass)"/>
        <g opacity=".38" fill="#F5E5C5"><path d="M490 320 Q540 277 590 320 Q637 288 675 330 Q617 347 490 341Z"/><path d="M820 235 Q865 202 915 236 Q961 214 992 248 Q924 259 820 255Z"/><path d="M70 250 Q105 214 147 247 Q187 225 214 257 Q155 276 70 267Z"/></g>
        {house}
        <path d="M0 626 Q270 590 510 642 Q730 680 1000 635 Q1260 585 1600 640 V900H0Z" fill="url(#grass)"/>
        <path d="M0 825 Q260 745 555 820 Q840 893 1130 810 Q1390 745 1600 820" fill="none" stroke="#D3B17C" stroke-width="30" opacity=".68"/><path d="M0 825 Q260 745 555 820 Q840 893 1130 810 Q1390 745 1600 820" fill="none" stroke="#EBD09D" stroke-width="20" opacity=".82"/>
        {trees}{castle}{shrubs}{flowers}
        <g stroke="#775B49" stroke-width="8" stroke-linecap="round" opacity=".85"><path d="M0 760 L0 830 M80 756 L80 826 M0 774 L80 774"/><path d="M700 803 L700 855 M780 808 L780 858 M700 819 L780 819"/><path d="M1500 775 L1500 835 M1580 774 L1580 834 M1500 792 L1580 792"/></g>
        <rect width="1600" height="900" fill="url(#paper)" opacity=".65"/></svg>'''

    # Five clear, readable battle lines with paver detail and fixed deployment plinths.
    lanes=[]
    for i,cy in enumerate([268,380,492,604,716]):
        y=cy-54
        lanes.append(f'''<path d="M85 {y+15} Q720 {y-4} 1365 {y+11} L1365 {y+101} Q700 {y+114} 85 {y+93}Z" fill="{t['road3']}" stroke="#57464A" stroke-width="8"/>
        <path d="M90 {y+14} Q720 {y-3} 1360 {y+10} L1360 {y+89} Q700 {y+101} 90 {y+84}Z" fill="url(#road)" stroke="#F2D9AE" stroke-width="4"/>
        <path d="M105 {y+24} Q720 {y+8} 1345 {y+20}" fill="none" stroke="#FFF0D0" stroke-width="3" opacity=".52"/>
        <path d="M104 {y+76} Q720 {y+91} 1345 {y+75}" fill="none" stroke="#7E5A4B" stroke-width="4" opacity=".45"/>''')
        # Staggered cobble joints and a few larger worn stones, never noisy enough to compete with characters.
        for k in range(13):
            sx=126+k*94+(i%2)*42
            sy=y+36+(k%2)*25
            rw=21+(k%3)*4
            lanes.append(f'<path d="M{sx} {sy} q{rw//2} -7 {rw} 0 q-2 9 -{rw} 5Z" fill="#F4D8A7" opacity=".30" stroke="#91684F" stroke-width="2"/>')
            if k%4==0:
                lanes.append(f'<path d="M{sx+7} {sy+8} l8 -3" stroke="#FFF0D0" stroke-width="2" opacity=".45"/>')
        # Built-in deployment plinths; their concentric stone rings align with the placement grid.
        for x in [475,645,815,985,1155]:
            lanes.append(f'''<ellipse cx="{x}" cy="{cy+29}" rx="53" ry="15" fill="#394E43" opacity=".28"/>
            <ellipse cx="{x}" cy="{cy+5}" rx="45" ry="26" fill="#8E705A" stroke="#594947" stroke-width="5"/>
            <ellipse cx="{x}" cy="{cy+1}" rx="38" ry="20" fill="url(#plinth)" stroke="#E4CAA0" stroke-width="3"/>
            <path d="M{x-25} {cy-2} Q{x} {cy-14} {x+25} {cy-2}" stroke="#FFF0D0" fill="none" stroke-width="3" opacity=".55"/>''')
    lane_edges=[]
    for y in [206,312,424,536,648,758]:
        lane_edges.append(f'<path d="M105 {y} Q740 {y-11} 1350 {y}" stroke="#A7B77A" stroke-width="5" fill="none" opacity=".42"/>')
        for x in [180,330,1240]:
            lane_edges.append(shrub(x,y+5,.50))
    trees=''.join(tree(x, 214+(i%2)*12, .43+(i%3)*.06) for i,x in enumerate([150,330,490,1110,1240]))
    foreground=''.join(shrub(x,y,s) for x,y,s in [(110,850,1.1),(310,852,.9),(690,846,1.1),(1000,854,.9),(1230,850,1.2)])
    smallflowers=''.join(flower(x,y,.62) for x,y in [(180,230),(286,316),(350,430),(1100,420),(1180,538),(1280,650),(220,650),(1090,760)])
    gate='''<g stroke="#504549" stroke-width="9" stroke-linejoin="round"><path d="M0 176 L78 176 L78 790 L0 790Z" fill="url(#wall)"/><path d="M0 298 Q39 224 78 298 L78 752 L0 752Z" fill="#4A4146"/><path d="M7 330 Q38 267 71 330 L71 745 L7 745Z" fill="#2F3039"/><path d="M0 250 L78 250 M0 735 L78 735" stroke="#E7D1AE" stroke-width="10"/><path d="M8 188 L39 124 L70 188Z" fill="url(#roof)"/><path d="M19 492 L59 492 L59 554 L19 554Z" fill="#A44F4B"/><g fill="#F0D8A2"><ellipse cx="39" cy="530" rx="11" ry="9"/><ellipse cx="24" cy="513" rx="5.5" ry="7"/><ellipse cx="35" cy="507" rx="5.5" ry="7"/><ellipse cx="47" cy="508" rx="5.5" ry="7"/><ellipse cx="56" cy="516" rx="5.5" ry="7"/></g></g>'''
    castle='''<g stroke="#51464A" stroke-width="8" stroke-linejoin="round">
      <path d="M1280 283 L1365 172 L1450 283 L1450 786 L1280 786Z" fill="url(#wall)"/>
      <path d="M1376 334 L1465 220 L1555 334 L1555 786 L1376 786Z" fill="url(#wall)"/>
      <path d="M1260 296 L1365 149 L1470 296Z" fill="url(#roof)"/><path d="M1350 343 L1465 190 L1578 343Z" fill="url(#roof)"/>
      <path d="M1307 176 Q1280 116 1308 75 Q1335 112 1364 74 Q1390 132 1365 176Z" fill="url(#roof)"/>
      <path d="M1410 210 Q1386 145 1416 105 Q1444 145 1470 108 Q1495 163 1468 210Z" fill="url(#roof)"/>
      <path d="M1337 786 Q1342 646 1404 646 Q1468 646 1472 786Z" fill="#3E3A42" stroke="#D8C49E" stroke-width="10"/>
      <path d="M1366 786 Q1368 689 1404 689 Q1440 689 1442 786" fill="none" stroke="#8D725B" stroke-width="7"/>
      <path d="M1282 386 L1332 386 L1332 485 L1282 485Z" fill="#A64F4B"/><g fill="#F4D9A2"><ellipse cx="1307" cy="451" rx="11" ry="9"/><ellipse cx="1292" cy="432" rx="5.5" ry="7"/><ellipse cx="1303" cy="426" rx="5.5" ry="7"/><ellipse cx="1315" cy="426" rx="5.5" ry="7"/><ellipse cx="1324" cy="435" rx="5.5" ry="7"/></g>
      <path d="M1482 427 L1532 427 L1532 526 L1482 526Z" fill="#A64F4B"/><g fill="#F4D9A2"><ellipse cx="1507" cy="492" rx="11" ry="9"/><ellipse cx="1492" cy="473" rx="5.5" ry="7"/><ellipse cx="1503" cy="467" rx="5.5" ry="7"/><ellipse cx="1515" cy="467" rx="5.5" ry="7"/><ellipse cx="1524" cy="476" rx="5.5" ry="7"/></g>
      <path d="M1284 274 L1365 181 L1447 274 M1380 325 L1465 222 L1552 325" fill="none" stroke="#F0E2C7" stroke-width="5" opacity=".7"/>
      <path d="M1284 366 H1448 M1284 430 H1448 M1284 494 H1448 M1284 558 H1448 M1284 622 H1448 M1284 686 H1448 M1378 402 H1552 M1378 466 H1552 M1378 530 H1552 M1378 594 H1552 M1378 658 H1552" stroke="#796B61" stroke-width="3" opacity=".24" fill="none"/>
      <path d="M1325 366 V430 M1405 430 V494 M1340 494 V558 M1420 558 V622 M1330 622 V686 M1460 402 V466 M1510 466 V530 M1450 530 V594 M1518 594 V658" stroke="#796B61" stroke-width="3" opacity=".18" fill="none"/>
      <path d="M1350 148 L1350 58 L1412 79 L1350 100Z" fill="#A64F4B"/><path d="M1460 190 L1460 99 L1525 118 L1460 142Z" fill="#A64F4B"/>
      <path d="M1324 314 L1404 287 L1484 314" fill="none" stroke="#786052" stroke-width="6"/>
    </g>
    <g fill="#F5D99A" stroke="#6B514B" stroke-width="4"><rect x="1305" y="320" width="26" height="51" rx="13"/><rect x="1380" y="320" width="26" height="51" rx="13"/><rect x="1430" y="368" width="29" height="56" rx="14"/><rect x="1510" y="368" width="29" height="56" rx="14"/></g>
    <g fill="#E9C477"><circle cx="1365" cy="270" r="12"/><circle cx="1465" cy="326" r="12"/></g>'''
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="900" viewBox="0 0 1600 900"><defs>
      <linearGradient id="sky" x2="0" y2="1"><stop stop-color="{t['sky1']}"/><stop offset="1" stop-color="{t['sky2']}"/></linearGradient>
      <linearGradient id="grass" x2="0" y2="1"><stop stop-color="{t['grass1']}"/><stop offset=".52" stop-color="{t['grass2']}"/><stop offset="1" stop-color="{t['grass3']}"/></linearGradient>
      <linearGradient id="road" x2="0" y2="1"><stop stop-color="{t['road1']}"/><stop offset="1" stop-color="{t['road2']}"/></linearGradient>
      <linearGradient id="wall" x2="0" y2="1"><stop stop-color="{t['wall1']}"/><stop offset="1" stop-color="{t['wall2']}"/></linearGradient>
      <linearGradient id="roof" x2="0" y2="1"><stop stop-color="{t['roof1']}"/><stop offset="1" stop-color="{t['roof2']}"/></linearGradient>
      <linearGradient id="plinth" x2="0" y2="1"><stop stop-color="#F0DBB1"/><stop offset="1" stop-color="#B89468"/></linearGradient>
      <filter id="soft"><feGaussianBlur stdDeviation="8"/></filter>
      <pattern id="grassgrain" width="48" height="41" patternUnits="userSpaceOnUse"><path d="M7 38 l4 -9 M15 39 l4 -8 M37 34 l5 -8" stroke="#E5E8B6" stroke-width="2" opacity=".17"/><circle cx="29" cy="12" r="1.3" fill="#FFF8DB" opacity=".24"/></pattern>
      <pattern id="wallgrain" width="72" height="48" patternUnits="userSpaceOnUse"><path d="M0 24 H72 M36 0 V24 M18 24 V48" stroke="#77695F" stroke-width="2" opacity=".13"/></pattern>
    </defs>
    <rect width="1600" height="900" fill="url(#sky)"/><circle cx="1155" cy="96" r="74" fill="#FFF0D0" opacity=".48"/>
    <path d="M0 200 Q155 92 320 190 Q480 72 650 184 Q830 88 1005 180 Q1190 70 1380 182 Q1500 120 1600 176 V900 H0Z" fill="{t['hill1']}"/>
    <path d="M0 262 Q205 148 420 258 Q625 150 818 252 Q1025 140 1230 254 Q1420 158 1600 230 V900H0Z" fill="{t['hill2']}"/>
    <rect y="220" width="1600" height="680" fill="url(#grass)"/><rect y="220" width="1600" height="680" fill="url(#grassgrain)"/>
    <g opacity=".40">{trees}</g>
    <g opacity=".95">{''.join(lanes)}</g>
    {''.join(lane_edges)}{smallflowers}
    {gate}
    <g opacity=".94">{castle}</g>
    {foreground}
    <g fill="#F7E6C1" opacity=".78"><circle cx="160" cy="310" r="3"/><circle cx="235" cy="552" r="4"/><circle cx="398" cy="650" r="3"/><circle cx="1190" cy="573" r="4"/></g>
    <rect width="1600" height="900" fill="url(#grassgrain)" opacity=".25"/></svg>'''


# Generate character frames and exact-size derivatives expected by the native renderer.
for kind in CAT_NAMES:
    for frame in range(CAT_ANIM_FRAMES):
        for size in (148,154):
            cat_frame_size(kind, frame, size)
    cat_frame_box(kind, 0, 78, 75)
    for size in (96,145):
        cat_frame_size(kind, 0, size)
# Menu / codex showcase variants.
for frame in range(4):
    cat_frame_size('archer', frame, 350)
    cat_frame_size('mage', frame, 260)
cat_frame_size('mage',0,70)

for kind, d in DOGS.items():
    size = {'puppy':152,'runner':143,'bulldog':193,'doberman':165,'boss':238}[kind]
    for frame in range(DOG_ANIM_FRAMES): dog_frame_size(kind,frame,size)

for theme, name in [('green','map_greendale.png'),('moon','map_moonvale.png'),('ice','map_frosthollow.png')]:
    svg=landscape_art(theme,False)
    png=cairosvg.svg2png(bytestring=svg.encode(),output_width=3200,output_height=1800)
    Image.open(io.BytesIO(png)).convert('RGB').resize((1600,900),Image.Resampling.LANCZOS).save(ASSETS/name,quality=96)
svg=landscape_art('green',True)
png=cairosvg.svg2png(bytestring=svg.encode(),output_width=3200,output_height=1800)
Image.open(io.BytesIO(png)).convert('RGB').resize((1600,900),Image.Resampling.LANCZOS).save(ASSETS/'menu_background.png',quality=96)
print(f'v13 art generated: {CAT_ANIM_FRAMES} cat frames/class, {DOG_ANIM_FRAMES} dog frames/type')
