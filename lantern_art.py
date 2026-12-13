"""Original cut-paper character and props. Coordinates are in film pixels."""
from functools import lru_cache
from math import pi, sin, cos
import aggdraw
from PIL import Image, ImageDraw, ImageFilter

INK='#102d32'
HAIR='#231f32'
RIM='#543044'
CREAM='#fff0ce'
GOLD='#ffc353'
PEACH='#de865b'
SKIN='#ed9967'
SHADE='#b65443'
RED='#e54a38'
BLUE='#235ed2'
TEAL='#157568'


def path(im, shape, fill=None, line=None, width=3):
    canvas=aggdraw.Draw(im)
    canvas.symbol((0,0),aggdraw.Symbol(shape),aggdraw.Pen(line,width) if line else None,
                  aggdraw.Brush(fill) if fill else None)
    canvas.flush()


def disc(d,x,y,r,c):
    d.ellipse((x-r,y-r,x+r,y+r),c)


def star(d,x,y,r,fill=GOLD,tips=4):
    d.polygon([(x+sin(pi*j/tips)*r*(.41 if j%2 else 1),
                y-cos(pi*j/tips)*r*(.41 if j%2 else 1)) for j in range(tips*2)],fill)


def put(im,layer,x,y):
    im.paste(layer,(round(x),round(y)),layer)


@lru_cache(None)
def portrait():
    im=Image.new('RGBA',(900,840))
    # Twisted bun, escaping curls, and the rim light from the stall lanterns.
    path(im,'M 303 512 C 107 505 38 336 159 202 C 106 73 337 4 403 109 C 556 42 775 165 711 371 C 783 497 688 641 539 638 L 290 650 Z',HAIR,RIM,7)
    path(im,'M 178 256 C 1 149 246 6 347 113 C 370 20 512 38 499 126',None,RIM,10)
    path(im,'M 150 222 C 109 111 241 48 338 86 C 231 77 164 145 150 222',GOLD)
    path(im,'M 219 257 Q 264 130 399 133 L 373 185 Q 284 198 219 299 Z',TEAL)
    for x,y in [(273,202),(309,173),(355,157)]:
        star(ImageDraw.Draw(im),x,y,11)
    path(im,'M 252 468 C 198 332 307 178 483 183 C 616 174 694 268 684 402 C 700 557 599 648 490 649 C 391 652 274 606 252 468 Z',SKIN)
    path(im,'M 250 459 C 221 377 265 262 370 247 Q 268 438 392 600 L 314 558 Z',PEACH)
    path(im,'M 270 484 Q 277 326 355 314 C 444 299 533 278 568 203 Q 594 280 690 311 C 685 124 422 89 304 213 Q 186 287 270 484',HAIR)
    path(im,'M 311 343 Q 495 261 515 170 Q 515 299 311 343 M 549 168 Q 570 275 660 288 Q 581 257 549 168',RIM)
    path(im,'M 240 419 C 120 465 231 582 293 522 Q 326 486 277 427 Z',SKIN)
    path(im,'M 211 465 Q 245 432 261 491 L 233 485',None,SHADE,8)
    d=ImageDraw.Draw(im)
    for x,y in [(353,506),(650,488)]:
        d.ellipse((x-36,y-20,x+36,y+20),'#e57755')
        for j in range(3): disc(d,x-15+14*j,y-4+5*(j%2),3,SHADE)
    path(im,'M 526 417 Q 531 455 556 471 Q 523 494 505 480',None,SHADE,6)
    # Indigo enamel frames with brass hinges.
    path(im,'M 254 425 L 314 430 M 488 425 Q 516 396 539 422',None,INK,12)
    for x,y,r in [(403,425,88),(613,410,77)]:
        d.ellipse((x-r,y-r,x+r,y+r),outline=INK,width=11)
        d.arc((x-r+17,y-r+17,x+r-17,y+r-17),186,219,CREAM,width=5)
    disc(d,315,429,7,GOLD)
    d.ellipse((222,510,277,578),outline=GOLD,width=8)
    star(d,249,577,18)
    return im.crop((0,0,900,675))


@lru_cache(None)
def sweater():
    im=Image.new('RGBA',(1110,1020))
    path(im,'M 48 1020 C 47 809 145 709 337 670 L 365 644 L 560 641 C 726 697 837 735 851 1020 Z',GOLD)
    path(im,'M 337 525 L 542 537 L 535 682 Q 445 816 337 690 Z',PEACH)
    path(im,'M 348 549 L 544 560 L 535 681 Q 487 710 334 639 Z',SHADE)
    path(im,'M 303 685 Q 435 816 570 684 L 606 703 Q 448 897 267 705 Z','#e79637')
    path(im,'M 280 700 Q 453 867 586 692',None,CREAM,6)
    path(im,'M 453 749 Q 528 821 559 1000 L 698 1000 Q 619 855 591 700 Z',TEAL)
    path(im,'M 240 705 Q 298 806 307 1000 L 383 1000 Q 356 812 307 681 Z',TEAL)
    path(im,'M 279 863 L 660 839 L 741 1020 L 226 1020 Z',TEAL)
    d=ImageDraw.Draw(im)
    for x,y in [(314,863),(605,847)]:
        disc(d,x,y,20,INK);disc(d,x,y-3,15,GOLD);disc(d,x-4,y-7,4,CREAM)
    star(d,486,935,44,CREAM,5)
    path(im,'M 94 1015 Q 105 826 192 800 L 206 1015 Z','#ef9b36')
    return im


@lru_cache(None)
def hand(pose):
    im=Image.new('RGBA',(1110,1020))
    if pose=='point':
        path(im,'M 683 819 Q 780 709 835 609 L 952 670 Q 952 838 792 1009 L 675 1018 Z','#e99a38')
        path(im,'M 811 659 L 810 584 Q 810 540 866 491 L 998 397 Q 1045 366 1051 404 Q 1057 421 1021 449 L 944 514 C 1030 555 986 614 938 637 L 910 700 Z',SKIN)
        path(im,'M 940 514 L 905 549 Q 891 571 925 579 L 964 557 M 911 579 Q 912 613 970 587',None,SHADE,6)
        path(im,'M 777 661 L 807 619 L 942 681 L 923 744 Z',GOLD)
    elif pose=='think':
        path(im,'M 464 1020 Q 391 920 411 736 L 514 736 L 632 1020 Z','#e89a34')
        path(im,'M 412 771 Q 387 700 430 659 L 528 597 Q 568 588 556 627 L 519 660 Q 563 705 510 782 Z',SKIN)
        path(im,'M 403 760 L 539 735 L 553 791 L 408 817 Z',GOLD)
    else:
        path(im,'M 651 947 Q 765 839 822 735 L 945 756 Q 929 909 843 1020 L 689 1020 Z','#eea53a')
        path(im,'M 819 769 Q 837 714 819 680 L 796 623 Q 789 590 823 606 L 864 657 L 956 584 Q 994 557 995 600 Q 1041 584 1033 620 Q 1078 624 1059 658 L 981 726 Q 955 746 919 758 L 895 802 Z',SKIN)
        path(im,'M 995 600 L 932 656 M 1033 620 L 960 683 M 864 657 Q 898 671 900 710',None,SHADE,6)
        path(im,'M 791 760 L 816 718 L 948 780 L 924 835 Z',GOLD)
    return im


def mira(im,x,y,height,t,volume,pose='point',gaze=0):
    actor=sweater().copy()
    head=portrait().copy()
    d=ImageDraw.Draw(head)
    blink=min(1,abs((t+1.3)%3.85-1.925)*11)
    for j,(cx,cy) in enumerate([(408,422),(610,410)]):
        h=30*blink
        if h>2:
            d.ellipse((cx-38,cy-h,cx+38,cy+h),CREAM)
            ix=cx+14*gaze-3
            disc(d,ix,cy,21*blink,HAIR);disc(d,ix+6,cy-8,6*blink,'white')
        d.arc((cx-39,cy-h-1,cx+39,cy+h+5),186,350,HAIR,width=6)
        brow=cy-103-8*sin(t*2.6)-int(pose=='think' and j)*17
        path(head,f'M {cx-45} {brow+6} Q {cx} {brow-21} {cx+42} {brow}',None,HAIR,12)
    # Curved cheeks and a moving lower lip follow the dry narration envelope.
    lip=int(548+52*volume)
    path(head,f'M 445 529 Q 510 557 573 519 Q 520 {lip+40} 445 529 Z',HAIR)
    path(head,f'M 457 537 Q 508 557 560 530 Q 520 {561+int(18*volume)} 457 537 Z',CREAM)
    if volume>.38:
        lower=round(542+26*volume)
        path(head,f'M 490 {lower} Q 518 {lower-19} 537 {lower-7} Q 517 {lower+2} 490 {lower}', '#eb7a6b')
    if pose=='think' or pose=='listen':
        head=head.rotate(-6,resample=Image.Resampling.BILINEAR,center=(446,490))
    put(actor,head,4*sin(t*1.8),6*sin(t*2.1)+volume*5)
    put(actor,hand(pose),0,5*sin(3*t)-10*volume)
    if height!=1020:
        actor=actor.resize((round(1110*height/1020),height),Image.Resampling.BILINEAR)
    put(im,actor,x,y+6*sin(t*1.6))


@lru_cache(256)
def token(r,blue):
    im=Image.new('RGBA',(440,440));d=ImageDraw.Draw(im)
    disc(d,220,239,193,'#05181d');disc(d,220,228,191,'#b97038')
    disc(d,220,220,190,'#f7c37c');disc(d,220,211,190,CREAM)
    disc(d,220,211,173,BLUE if blue else RED)
    d.ellipse((65,56,375,366),outline='#a9daff' if blue else '#ffbc83',width=4)
    if blue:
        disc(d,210,209,104,CREAM);disc(d,265,171,95,BLUE)
        star(d,272,159,44,CREAM);star(d,314,228,21,CREAM)
    else:
        for i in range(12):
            a=i*pi/6
            d.line((220+92*cos(a),211+92*sin(a),220+123*cos(a),211+123*sin(a)),CREAM,width=12)
        disc(d,220,211,73,CREAM)
    size=round(r*440/190)
    return im.resize((size,size),Image.Resampling.LANCZOS)


def puck(im,x,y,r,blue=False):
    layer=token(round(r),blue)
    put(im,layer,x-layer.width/2,y-layer.height/2)


@lru_cache(12)
def bag(width):
    im=Image.new('RGBA',(760,690));d=ImageDraw.Draw(im)
    d.ellipse((50,541,721,678),'#0a2227')
    path(im,'M 169 79 C 123 72 104 152 193 197 C 17 395 10 577 220 621 Q 419 669 594 606 C 745 540 718 367 549 194 Q 654 55 508 54 Z',TEAL,INK,12)
    path(im,'M 524 220 Q 652 609 222 606 Q 890 717 524 220','#0e514f')
    path(im,'M 220 221 Q 122 540 295 589 Q 21 528 220 221','#218d74')
    d.ellipse((146,29,611,174),INK,outline='#72b89a',width=16)
    path(im,'M 190 182 C 258 228 512 226 564 179 C 624 152 710 338 651 355 Q 606 362 579 252',None,GOLD,14)
    for x,y in [(651,352),(581,253)]:
        disc(d,x,y,21,GOLD);disc(d,x-6,y-5,7,CREAM)
    disc(d,367,399,109,GOLD);disc(d,414,361,100,TEAL)
    star(d,432,370,65);star(d,486,311,20,CREAM);star(d,320,290,25,CREAM)
    return im.resize((width,round(width*690/760)),Image.Resampling.LANCZOS)
