import math, sys, random
CX, CY, R = 512, 500, 350
random.seed(7)
def poly(p): return "M"+" L".join(f"{x:.1f},{y:.1f}" for x,y in p)+" Z"
def sparkle(x,y,s,o=1,c="#fff"): return f'<path d="M{x},{y-s} Q{x+s*.12},{y-s*.12} {x+s},{y} Q{x+s*.12},{y+s*.12} {x},{y+s} Q{x-s*.12},{y+s*.12} {x-s},{y} Q{x-s*.12},{y-s*.12} {x},{y-s} Z" fill="{c}" opacity="{o}"/>'
stars="".join(f'<circle cx="{random.randint(0,1024)}" cy="{random.randint(0,1024)}" r="{random.choice([1.2,1.6,2.2])}" fill="#fff1d6" opacity="{random.uniform(.3,.9):.2f}"/>' for _ in range(70))
clouds="".join(f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="#fff6d0" opacity="{o}"/>' for x,y,rx,ry,o in
   [(360,300,150,60,.30),(640,250,170,55,.25),(720,430,140,50,.18),(300,520,160,50,.18),(560,690,200,60,.2),(380,740,150,45,.15)])
inner=[(CX+150*math.cos(math.radians(a)), CY-30+150*math.sin(math.radians(a))) for a in range(-75,285,60)]
outer=[(CX+R*math.cos(math.radians(a)), CY+R*math.sin(math.radians(a))) for a in range(-90,270,30)]
facets=""
for k in range(12):
    tri=[outer[k],outer[(k+1)%12],inner[(k//2)%6]]
    facets+=f'<path d="{poly(tri)}" fill="{"#ffffff" if k%2 else "#7a3200"}" opacity="{0.10 if k%2 else 0.07}"/>'
for k in range(6):
    facets+=f'<path d="{poly([inner[k],inner[(k+1)%6],outer[(2*k+1)%12]])}" fill="#fff" opacity="{0.05 if k%2 else 0.1}"/>'
flines="".join(f'<line x1="{outer[k][0]:.1f}" y1="{outer[k][1]:.1f}" x2="{inner[(k//2)%6][0]:.1f}" y2="{inner[(k//2)%6][1]:.1f}"/>' for k in range(12))

# ---------- chàng lãng tử quay lưng (bóng mờ kiểu watermark) ----------
hair = ("M474,372 C470,345 478,322 492,310 L482,268 L507,300 L516,250 L530,296 L562,262 L552,304 "
        "L604,290 L566,322 L622,330 L572,345 L612,368 L566,366 L580,392 L548,382 "
        "C540,398 486,400 474,372 Z")
headband = "M474,350 C500,343 530,343 556,352 L555,364 C530,356 500,356 475,362 Z"
band_tails = ("M552,356 C600,350 630,330 690,338 C660,350 640,362 600,372 Z "
              "M552,362 C590,375 640,372 680,392 C640,396 600,388 552,372 Z")
neck = "M496,392 L528,392 L532,428 L492,428 Z"
scarf = ("M478,420 C500,408 530,408 552,420 C600,410 650,385 720,392 C760,396 780,380 800,365 "
         "C792,395 770,420 720,425 C670,430 620,440 552,448 C530,452 500,452 478,444 Z")
torso = ("M512,428 C470,428 440,436 428,456 C420,480 424,520 444,548 C458,570 470,585 478,598 "
         "L546,598 C554,585 566,570 580,548 C600,520 604,480 596,456 C584,436 554,428 512,428 Z")
belt = "M474,590 L550,590 L552,606 L472,606 Z"
legs = ("M478,604 C470,680 462,760 452,838 L486,842 C494,770 502,700 512,646 "
        "C522,700 532,770 540,842 L574,838 C564,760 554,680 546,604 Z")
tails = ("M478,604 C470,660 458,715 446,770 L472,758 L482,792 L506,766 L524,780 "
         "C546,748 584,726 650,716 L618,703 L670,686 C618,668 576,640 548,604 Z")
arms = ("M430,458 C410,500 402,552 408,602 C412,616 430,616 432,602 C434,562 440,522 452,488 Z "
        "M594,458 C614,500 622,552 616,602 C612,616 594,616 592,602 C590,562 584,522 572,488 Z")
aura = "".join(f'<path d="M{512+dx},{820} Q{512+dx*1.6},{600} {512+dx*1.1+random.randint(-20,20)},{300+abs(dx)*0.8}" stroke="#fff3c0" stroke-width="{random.randint(10,22)}" fill="none" stroke-linecap="round" opacity=".35"/>'
              for dx in (-150,-120,-95,-70,95,120,150,175))
figure = f'''
<g opacity=".85" filter="url(#soft1)">
 <g filter="url(#blur8)">{aura}</g>
 <g fill="url(#wm)">
  <path d="{legs}"/><path d="{tails}"/><path d="{torso}"/><path d="{belt}"/><path d="{arms}"/>
  <path d="{scarf}"/><path d="{band_tails}"/><path d="{neck}"/><ellipse cx="514" cy="370" rx="40" ry="44"/><path d="{hair}"/>
 </g>
 <path d="{headband}" fill="#7a2a00" opacity=".35"/>
 <g fill="none" stroke="#fff6cf" stroke-width="2.5" opacity=".45">
  <path d="{hair}"/><path d="{torso}"/><path d="{tails}"/><path d="{scarf}"/>
 </g>
</g>'''

rounded=len(sys.argv)>1
print(f'''<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">
<defs>
 <clipPath id="bgc"><rect width="1024" height="1024" rx="{225 if rounded else 0}"/></clipPath>
 <radialGradient id="bg" cx="50%" cy="45%" r="75%"><stop offset="0" stop-color="#3a1d6e"/><stop offset=".6" stop-color="#160c3a"/><stop offset="1" stop-color="#070418"/></radialGradient>
 <radialGradient id="halo"><stop offset=".6" stop-color="#ffc24a" stop-opacity=".55"/><stop offset=".8" stop-color="#ff8a00" stop-opacity=".15"/><stop offset="1" stop-color="#ff8a00" stop-opacity="0"/></radialGradient>
 <radialGradient id="orb" cx="38%" cy="32%" r="75%"><stop offset="0" stop-color="#fff7cf"/><stop offset=".22" stop-color="#ffd54a"/><stop offset=".6" stop-color="#ffa000"/><stop offset=".88" stop-color="#e06a00"/><stop offset="1" stop-color="#a84800"/></radialGradient>
 <linearGradient id="wm" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#5a2200" stop-opacity=".55"/><stop offset=".7" stop-color="#6a2a00" stop-opacity=".38"/><stop offset="1" stop-color="#6a2a00" stop-opacity=".05"/></linearGradient>
 <radialGradient id="burst"><stop offset="0" stop-color="#ffffff"/><stop offset=".2" stop-color="#fffbe6" stop-opacity=".95"/><stop offset=".5" stop-color="#ffe27a" stop-opacity=".45"/><stop offset="1" stop-color="#ffd54a" stop-opacity="0"/></radialGradient>
 <linearGradient id="flareH" x1="0" x2="1"><stop offset="0" stop-color="#fff3c0" stop-opacity="0"/><stop offset=".5" stop-color="#ffffff"/><stop offset="1" stop-color="#fff3c0" stop-opacity="0"/></linearGradient>
 <linearGradient id="flareV" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#fff3c0" stop-opacity="0"/><stop offset=".5" stop-color="#ffffff"/><stop offset="1" stop-color="#fff3c0" stop-opacity="0"/></linearGradient>
 <linearGradient id="shine" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".9"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
 <clipPath id="mc"><circle cx="{CX}" cy="{CY}" r="{R}"/></clipPath>
 <filter id="blur"><feGaussianBlur stdDeviation="22"/></filter>
 <filter id="soft1" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="1.6"/></filter>
 <filter id="blur8" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="9"/></filter>
</defs>
<g clip-path="url(#bgc)">
 <rect width="1024" height="1024" fill="url(#bg)"/>{stars}
 <circle cx="{CX}" cy="{CY}" r="{R+160}" fill="url(#halo)"/>
 <circle cx="{CX}" cy="{CY+14}" r="{R}" fill="#3a1500" opacity=".5"/>
 <circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#orb)"/>
 <g clip-path="url(#mc)">
  <g filter="url(#blur)">{clouds}</g>
  {facets}
  <circle cx="640" cy="285" r="180" fill="url(#burst)" opacity=".9"/>
  <rect x="300" y="283" width="680" height="5" fill="url(#flareH)" opacity=".8"/>
  
  <g stroke="#ffffff" stroke-opacity=".3" stroke-width="2">{flines}</g>
  <ellipse cx="{CX-140}" cy="{CY-210}" rx="170" ry="80" fill="url(#shine)" opacity=".6" transform="rotate(-30 {CX-140} {CY-210})"/>
  <ellipse cx="{CX+190}" cy="{CY+240}" rx="70" ry="26" fill="#fff" opacity=".22" transform="rotate(-40 {CX+190} {CY+240})"/>
 </g>
 <circle cx="{CX}" cy="{CY}" r="{R-3}" fill="none" stroke="#fff3b0" stroke-opacity=".7" stroke-width="6"/>
 <circle cx="{CX}" cy="{CY}" r="{R}" fill="none" stroke="#7a3300" stroke-opacity=".6" stroke-width="3"/>
 {sparkle(640,285,40,.95)}
 {sparkle(170,190,20,.9)}{sparkle(860,200,14,.8)}{sparkle(880,860,18,.8)}{sparkle(140,830,12,.7)}{sparkle(CX-200,CY-230,24,.9)}
</g>
</svg>''')
