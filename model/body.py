"""E29 exterior study. Longitudinal X is positive towards the tail."""
from math import cos, exp, pi, sin, sqrt, tanh
from geometry import box, lerp, line, mesh, patch, points, spline

FRONT, REAR = -2.5085, 2.5085
AXLES = (-1.513, 1.495)
WHEEL_Z = .366
ARCH_R = .397
WIDTH = [(FRONT,.884),(-2.37,.923),(-1.85,.974),(-1.48,.985),(-.92,.968),
         (-.25,.957),(.62,.967),(1.46,.985),(1.92,.978),(2.32,.936),(REAR,.857)]
BELT = [(FRONT,.659),(-2.32,.744),(-1.85,.876),(-1.47,.913),(-.90,.935),
        (-.25,.937),(.48,.964),(1.13,1.013),(1.63,1.045),(2.08,1.005),(REAR,.926)]
CROWN = [(FRONT,.663),(-2.32,.731),(-1.83,.824),(-1.34,.871),(-.87,.922),
         (.42,.949),(1.35,.992),(1.95,1.018),(2.25,.984),(REAR,.928)]
CANOPY = [(-1.09,.916),(-.90,1.014),(-.61,1.166),(-.34,1.281),
          (-.08,1.365),(.19,1.411),(.43,1.4238),(.68,1.417),(.91,1.392),
          (1.18,1.331),(1.49,1.241),(1.74,1.161),(2.03,1.069),(2.19,1.012),(2.31,.961)]
GLASS_BASE = [(-1.09,.855),(-.72,.866),(-.20,.865),(.55,.875),(1.09,.854),
              (1.65,.820),(2.31,.718)]
# Upper and lower outlines digitized against the factory broadside photograph.
# Heights converge above the rising rear shoulder, leaving the thick metal C-pillar.
SIDE_UPPER = [(-.91,.940),(-.78,.992),(-.56,1.089),(-.30,1.211),
              (-.135,1.279),(-.035,1.310),(.12,1.334),(.25,1.345),(.53,1.345),(.85,1.322),
              (1.12,1.286),(1.39,1.229),(1.54,1.182),(1.586,1.148),(1.598,1.123)]
SIDE_LOWER = [(-.91,.938),(-.78,.942),(-.25,.956),(.25,.974),(.72,.995),
              (1.09,1.021),(1.36,1.050),(1.52,1.073),(1.578,1.091),(1.598,1.122)]


def width(x): return spline(WIDTH, x)
def belt(x): return spline(BELT, x)


def bottom(x):
    z = spline([(FRONT,.198),(-1.87,.206),(-1.08,.239),(-.27,.253),
                (.73,.255),(1.85,.223),(REAR,.220)],x)
    for axle in AXLES:
        d = abs(x-axle)
        r = ARCH_R
        if d <= r:
            return WHEEL_Z + sqrt(max(0,r*r-d*d))
        if d < r+.035:
            return lerp(WHEEL_Z,z,(d-r)/.035)
    return z


def end_bias(x, t, u=0):
    front = max(0,1-(x-FRONT)/.66)**2
    rear = max(0,1-(REAR-x)/.55)**2
    if front:
        relief=spline([(0,.009),(.09,.009),(.18,.012),(.51,.021),(.59,.029),
                       (.72,.058),(.90,.084),(1,.035)],u)
        return front*(.359*abs(t)**2.65+relief+.089*u**1.4*abs(t)**3)
    # The deck and lamp terminate on a crisp ledge. Most of the wrap into
    # the quarter panel happens outboard of the lamp, not across the tailgate.
    setback=spline([(0,0),(.13,.013),(.47,.047),(.54,.056),(.59,.071),
                    (.63,.065),(.69,.047),(.82,.068),(1,.120)],u)
    edge=max(0,(abs(t)-.92)/.08)
    return -rear*(setback+.012*abs(t)**4+.035*edge**2
                  +u*(.020*abs(t)**2+.022*edge**2))


def deck_z(x,t):
    t = abs(t)
    # Transverse crown on the clamshell, shoulder over each axle and rolled door edge.
    front=exp(-((x+1.62)/.77)**4)
    hip=exp(-((x-1.47)/.81)**4)
    drop=.082-.043*front+.012*hip
    z=(lerp(spline(CROWN,x),belt(x),t*t*(3-2*t))
       -.014*front*exp(-((t-.62)/.19)**2)
       +(.012+.017*front+.022*hip)*exp(-((t-.85)/.19)**2)-drop*t**13)
    nose=max(0,1-(x-FRONT)/.42)**2
    tail=max(0,1-(REAR-x)/.43)**2
    return lerp(lerp(z,.663+.002*t*t-.012*t**8,nose),.928+.008*t*t-.032*t**8,tail)


def deck(x,t):
    return (x+end_bias(x,t),(width(x)-.011)*t,deck_z(x,t))


def side(x,u,s):
    z = lerp(deck_z(x,1),bottom(x),u)
    depth = deck_z(x,1)-z
    door=exp(-((x-.10)/1.28)**4)
    tangent=(width(x)-.011)/max(.32,(deck_z(x,.997)-deck_z(x,1))/.003)
    sweep=.30+.072*sin((x+.55)*1.8)
    # The door turns inward below its shoulder, then flares into the rocker.
    edge=(.011*exp(-depth*tangent/.011)+.080*(depth/.68)**1.75
          +door*.058*(1-exp(-depth/.10))**2*exp(-((depth-sweep)/.18)**2))
    haunch=min(1,max(0,(x-1.77)/.33))
    edge+=.0038*haunch*(1+tanh((rear_joint_z(x)-z)/.024))*.5
    return (x+end_bias(x,1,u),s*(width(x)-edge),z)


def rear_joint_z(x):
    return spline([(1.79,.681),(1.97,.719),(2.28,.802),(REAR,.869)],x)


def end_point(x,t,u,offset=0):
    sign = -1 if x<0 else 1
    _, shell_y, _ = side(x,u,1)
    return (x+end_bias(x,t,u)+sign*offset,shell_y*t,lerp(deck_z(x,t),bottom(x),u))


def side_at(x,z,s,offset=0):
    top=deck_z(x,1)
    p=side(x,(top-z)/(top-bottom(x)),s)
    return p[0],p[1]+s*offset,p[2]


def rear_at(t,z,offset=0):
    top = deck_z(REAR,t)
    return end_point(REAR,t,(top-z)/(top-bottom(REAR)),offset)


def canopy_x(x,t):
    k = max(0,1-(x+1.09)/.60)
    r = max(0,1-(2.31-x)/.76)
    return x+(.20*k*k-.043*r*r)*t*t


def roof_shell(x,t):
    sx=canopy_x(x,t)
    y=t*spline(GLASS_BASE,x)
    fraction=y/(width(sx)-.011)
    base=deck_z(sx,fraction)
    join=min(1,max(0,(x+1.09)/.10),max(0,(2.31-x)/.13))
    z=lerp(base,spline(CANOPY,x)-.020*t*t,(1-abs(t)**6.7)*join)
    return sx+end_bias(sx,fraction),y,z


WINDSHIELD_FOOT, WINDSHIELD_HEADER = -1.078, -.135


def windshield_limit(u):
    return lerp(.971,.792,u)


def front_section(u,t):
    """Ruled windshield and adjacent pillar, calibrated at the cowl and roof rail."""
    edge=windshield_limit(u)
    q=min(1,abs(t)/edge)
    # Bow varies across the glass. Its longitudinal ruling is nearly straight.
    foot_x=-1.078+.182*q*q
    head_x=-.255+.073*q*q
    foot_z=deck_z(foot_x,.838*q/(width(foot_x)-.011))+.003
    head_z=1.350-.026*q*q
    x=lerp(foot_x,head_x,u)
    y=lerp(.838,.671,u)*q
    z=lerp(foot_z,head_z,u)+.005*sin(pi*u)*(1-.4*q*q)
    if abs(t)>edge:
        across=(abs(t)-edge)/(1-edge)
        station=lerp(WINDSHIELD_FOOT,WINDSHIELD_HEADER,u)
        outer_x,outer_y,outer_z=roof_shell(station,1)
        x=lerp(x,outer_x,across)
        y=lerp(y,outer_y,across)
        z=lerp(z,outer_z,across**1.16)
    return x,(-y if t<0 else y),z


def canopy(x,t,offset=0):
    foot,head=WINDSHIELD_FOOT,WINDSHIELD_HEADER
    if x<foot:
        mix=(x+1.09)/(foot+1.09)
        p=tuple(lerp(a,b,mix) for a,b in zip(roof_shell(-1.09,t),front_section(0,t)))
    elif x<=head:
        p=front_section((x-foot)/(head-foot),t)
    elif x<.22:
        # Carry the glass tangent into the short painted header, then turn
        # onto the flatter roof. The shoulder perimeter still meets the deck.
        end=.22
        span=end-head
        u=(x-head)/span
        a,b=front_section(1,t),roof_shell(end,t)
        near=front_section(.995,t);far=roof_shell(end+.005,t)
        p=tuple(lerp(a[i],b[i],u*u*(3-2*u))+
                span*((a[i]-near[i])/(.005*(head-foot))*u*(1-u)**2-
                      (far[i]-b[i])/.005*u*u*(1-u)) for i in range(3))
    else:
        p=roof_shell(x,t)
    # All panels terminate on the same continuous opening in the stamped deck.
    if abs(t)>.95 and head<x<.22:
        k=(abs(t)-.95)/.05
        p=tuple(lerp(a,b,k*k*(3-2*k)) for a,b in zip(p,roof_shell(x,t)))
    return p[0],p[1]+t*offset,p[2]+offset


from functools import lru_cache


@lru_cache(maxsize=12000)
def side_limits(x):
    def at_height(height):
        lo,hi=.45,.997
        for _ in range(17):
            mid=(lo+hi)/2
            if canopy(x,mid)[2]>height: lo=mid
            else: hi=mid
        return (lo+hi)/2
    return at_height(spline(SIDE_UPPER,x)),at_height(spline(SIDE_LOWER,x))


def build_nose(groups,m):
    body, trim, lamps = [groups[k] for k in ('body','trim','lights')]
    patch("Front | bumper",lambda a,u:end_point(FRONT,2*a-1,u),104,52,m['paint'],body)

    def lip_height(t):
        return .584+.043*abs(t)**2
    def lower(a,v):
        t=lerp(-.982,.982,a)
        return end_point(FRONT,t,lerp(lip_height(t),1,v),.002)
    patch("Front | recessed valance",lower,90,16,m['trim'],trim)
    for j in range(-9,10):
        t=j*.064
        line("Front | closed intake shutter",points(lambda v:end_point(FRONT,t,
             lerp(lip_height(t)+.015,.95,v),.004),12),.0026,m['gap'],trim)
    for v in (.17,.88):
        line("Front | intake rail",points(lambda a:lower(.18+.64*a,v),70),.0027,m['gap'],trim)
    def chin(a,v):
        t=lerp(-.986,.986,a)
        return end_point(FRONT,t,.965+.035*v,.005+.021*v)
    patch("Front | continuous lower splitter",chin,90,5,m['blackchrome'],trim)
    def bars(name,left,right,lo,hi,offset,mat):
        def surface(a,v):
            t=lerp(left,right,a)
            return end_point(FRONT,t,lerp(lo(t),hi(t),v),offset)
        patch(name,surface,96,4,mat,lamps)
    def upper(t):
        return .035+.022*(1-t*t)
    bars("Front | full-width lamp housing",-.945,.945,lambda t:upper(t)-.013,
         lambda t:upper(t)+.102+.012*t*t,.0025,m['lampglass'])
    bars("Front | light signature",-.928,.928,upper,lambda t:upper(t)+.012,.009,m['drl'])
    for s in (-1,1):
        def corner(u):
            return .950+.009*u-.034*u*u
        def blade(a,v):
            u=.992*a
            half=.024+.060*max(0,u-.57)
            return end_point(FRONT,s*(corner(u)+(2*v-1)*half),u,.004)
        patch("Front | black corner cassette",blade,48,6,m['lampglass'],lamps,s<0)
        def returned(a,v):
            u=lerp(.154,.567,a)
            return end_point(FRONT,s*(corner(u)+(2*v-1)*.0052),u,.008)
        patch("Front | lamp return",returned,22,4,m['drl'],lamps,s<0)
        def vane(a,v):
            outside=.943-.021*v
            inside=lerp(.784,.445,v)
            t=s*lerp(inside,outside,a)
            return end_point(FRONT,t,lerp(lip_height(t)+.011,.965,v),
                             .008+.029*sin(pi*a)*sin(pi*v))
        patch("Front | folded air curtain",vane,24,16,m['blackchrome'],trim,s<0)
        for j in range(6):
            t=s*(.557+j*.061)
            def optic(a,v):
                ty=t+s*((a-.5)*.041+.010*(v-.5))
                return end_point(FRONT,ty,upper(ty)+.053+.040*v,.006+.003*sin(pi*a))
            patch("Front | matrix optic",optic,7,4,m['mirror'],lamps,s<0)
            patch("Front | matrix core",lambda a,v:optic(.16+.66*a,.27+.38*v),
                  6,3,m['lowbeam'],lamps,s<0)


def build(groups, m):
    body, glazing, trim, lamps = [groups[k] for k in ('body','glass','trim','lights')]
    xs = (FRONT, REAR)
    # The cabin shell occupies a real opening. Build the bonnet, waist and rear
    # deck to its perimeter; a full-width deck underneath would pierce both screens.
    cowl,tail=-1.09,2.31
    def rim_station(x,s,v):
        half=spline(GLASS_BASE,x)
        station=lerp(canopy_x(x,1),x,v)
        y=lerp(half,width(station)-.011,v)
        return station,s*y/(width(station)-.011)
    for s in (-1,1):
        def shoulder(a,v):
            x,t=rim_station(lerp(cowl,tail,a),s,v)
            return deck(x,t)
        patch("Body | cabin shoulder",shoulder,156,32,m['paint'],body,s<0)
    for name,end,station in (("Hood",FRONT,cowl),("Rear deck",REAR,tail)):
        def end_panel(a,b):
            t=2*b-1
            if abs(t)<=.80:
                q=t/.80
                limit=canopy_x(station,q)
                target=q*spline(GLASS_BASE,station)/(width(limit)-.011)
            else:
                limit,target=rim_station(station,1 if t>0 else -1,(abs(t)-.80)/.20)
            return deck(lerp(end,limit,a),lerp(t,target,a))
        patch(name,end_panel,75,100,m['paint'],body,end==REAR)
    box("Aero undertray",(.01,0,.189),(4.24,1.36,.078),m['rubber'],trim,.030)
    for s, label in ((-1,"L"),(1,"R")):
        # Actual separate door skins. Their shared boundaries follow the sill and rear arch.
        def boundaries(u):
            return [FRONT,-.777-.154*(1-exp(-5*u))+.014*u,.270-.037*u+.033*sin(pi*u),
                    1.249+.058*sin(pi*u)-.041*u,REAR]
        for n,name in enumerate(("Front wing","Front door","Rear door","Rear quarter")):
            def panel(a,u,n=n):
                u=u**1.25
                cuts=boundaries(u)
                x=lerp(cuts[n],cuts[n+1],a)
                return side(x,u,s)
            patch(label+" | "+name,panel,(105,54,62,115)[n],42,m['paint'],body,s<0)
        for idx in (1,2,3):
            def gap(a,u):
                x=boundaries(u)[idx]+(a-.5)*.0058
                px,y,z=side(x,u,s)
                return px,y+s*.00035,z
            patch(label+" | door shut "+str(idx),gap,2,54,m['gap'],trim,s<0)
            x=boundaries(0)[idx]
            glass_p=canopy(x,s*side_limits(min(max(x,-.91),1.598))[1])
            t_inner=abs(glass_p[1])/(width(x)-.011)
            rail=points(lambda a:deck(x,s*lerp(1,t_inner,a)),19)
            rail.append(glass_p)
            line(label+" | shoulder shut "+str(idx),[(px,y,z+.002) for px,y,z in rail],.0025,m['gap'],trim)
        if s>0:
            def charge_port(a):
                th=2*pi*a
                signed=lambda v: (1 if v>=0 else -1)*abs(v)**.44
                xp=1.97+.126*signed(cos(th))
                height=.823+.061*signed(sin(th))
                upper=deck_z(xp,1)
                if height>upper:
                    lo,hi=.78,1
                    for _ in range(15):
                        t=(lo+hi)/2
                        if deck_z(xp,t)>height: lo=t
                        else: hi=t
                    p=deck(xp,s*(lo+hi)/2)
                else:
                    p=side(xp,(upper-height)/(upper-bottom(xp)),s)
                return p[0],p[1]+.0008,p[2]
            line("Rear right | charge flap",points(charge_port,88)[:-1],.0026,m['gap'],trim,True)
        # A sill flange and wheel-well return prevent daylight through the arches.
        def liner(a,b):
            x=lerp(*xs,a)
            p=side(x,1,s)
            return (p[0],lerp(p[1],s*.671,b),p[2]-.007*sin(pi*b))
        patch(label+" | wheel housing returns",liner,272,4,m['rubber'],trim,s>0)
        for axle in AXLES:
            def arch(a):
                angle=lerp(-.05,pi+.05,a)
                x=axle+ARCH_R*cos(angle)
                return x,side(x,1,s)[1],WHEEL_Z+ARCH_R*sin(angle)
            line(label+" | rolled arch hem",points(arch),.0016,m['paint'],body)
            def arch_fold(a,v):
                th=pi*a
                x=axle+ARCH_R*cos(th)
                px,py,pz=side(x,1,s)
                return px-.004*v*cos(th),py-s*.020*v,pz-.004*v*sin(th)
            patch(label+" | pressed wheel opening",arch_fold,88,4,m['paint'],body,s>0)
            def well(a,b):
                th=pi*a
                return axle+(ARCH_R+.004)*cos(th),s*lerp(.928,.64,b),WHEEL_Z+(ARCH_R+.004)*sin(th)
            patch(label+" | inner arch",well,64,3,m['rubber'],trim,s<0)
        def rocker(a,v):
            x=lerp(AXLES[0]+ARCH_R+.036,AXLES[1]-ARCH_R-.036,a)
            taper=sin(pi*a)**.65
            lip=side(x,1,s)
            z=lerp(lip[2]+.004,.174+.010*a,v)
            return x,lip[1]+s*(.025*v+.031*taper*sin(pi*v)),z
        patch(label+" | graphite rocker",rocker,88,10,m['blackchrome'],trim,s<0)
        for xc,zc in ((.028,.793),(1.009,.824)):
            def handle(a,v):
                th=2*pi*a
                def rounded(t): return (1 if t>=0 else -1)*abs(t)**.43
                x=xc+.097*rounded(cos(th))*v
                z=zc+.016*rounded(sin(th))*v+.008*(x-xc)
                return side_at(x,z,s,.0013)
            patch(label+" | flush handle",handle,48,6,m['paint'],body,s>0)
            line(label+" | handle reveal",points(lambda a:handle(a,1),64)[:-1],
                 .0026,m['gap'],trim,True)
        def fender_pod(a,v):
            # Narrow at its nose; tall rear edge shares the front-door cut.
            x=lerp(-1.006,-.932,a)
            corner=sin(pi*a)**.50
            z=lerp(.590-.020*a-.007*corner,.690+.069*a+.006*corner,v)
            return side_at(x,z,s,.0024+.005*sin(pi*v)*corner)
        patch(label+" | fender camera panel",fender_pod,24,14,m['lampglass'],trim,s<0)
        px,py,pz=fender_pod(.46,.70)
        box(label+" | fender optical window",(px,py+s*.004,pz),(.043,.006,.018),
            m['blackchrome'],trim,.004)
        def lower_quarter(a,v):
            xp=lerp(1.918,REAR,a)
            low=bottom(xp);top=deck_z(xp,1)
            lip=max(low,spline([(1.918,.220),(2.04,.225),(2.17,.263),
                    (2.32,.361),(2.43,.476),(REAR,.561)],xp))
            h=lerp((top-lip)/(top-low),1,v)
            px,py,pz=side(xp,h,s)
            return px,py+s*.003,pz
        patch(label+" | rear bumper return",lower_quarter,38,9,m['trim'],trim,s<0)
        def rear_joint(a):
            x=lerp(1.795,REAR,a)
            return side_at(x,rear_joint_z(x),s,.0008)
        line(label+" | rear bumper joint",points(rear_joint,82),.0012,m['gap'],trim)
        # Oval cap, inclined mirror glass and swept stalk of the frameless mirror.
        line(label+" | mirror arm",[(-.641,s*.842,.925),(-.607,s*.924,.937),
                                    (-.560,s*1.003,.975)],.022,m['trim'],trim)
        def mirror_shell(a,v):
            th=2*pi*a
            # v is measured rearwards from the pointed leading end.
            r=sin(v*pi*.60)**.74
            return (-.716+.204*v+.011*cos(th)*v,
                    s*(1.008+.098*r*cos(th)),.999+.047*r*sin(th)+.020*sin(pi*v))
        shell=patch(label+" | aero mirror",mirror_shell,64,28,m['trim'],trim,s>0)
        shell.data.materials.append(m['rimdark'])
        for face in shell.data.polygons:
            if face.center.z>1.007: face.material_index=1
        patch(label+" | mirror glass",lambda a,v:(-.510+.011*v*cos(2*pi*a),
              s*(1.008+.092*v*cos(2*pi*a)),.999+.043*v*sin(2*pi*a)),
              64,8,m['mirror'],trim,s>0)

    from rear import build_rear
    build_rear(groups,m)
    build_nose(groups,m)
    # Narrow hood channels fade into the cowl, as on the E29.
    for s in (-1,1):
        def bonnet(a,v=.5):
            x=lerp(FRONT,-.90,a)
            width_t=lerp(.039,.014,a)
            t=s*(lerp(.950,.858,a**1.35)+(v-.5)*width_t)
            px,y,z=deck(x,t)
            return px,y,z+.0018
        patch("Hood | swept black fender channel",bonnet,96,6,m['lampglass'],trim,s<0)
        def hood_lamp(a,v):
            x,y,z=bonnet(.002+.149*a,.36+.26*v)
            return x,y,z+.0009
        patch("Hood | fender position lamp",hood_lamp,30,4,m['drl'],lamps,s<0)
    def hood_joint(a):
        t=lerp(-.949,.949,a)
        p=deck(-2.297+.068*t*t,t)
        return p[0],p[1],p[2]+.001
    line("Hood | transverse shut line",points(hood_joint),.0022,m['gap'],trim)
    # Four inset silver blades make up the nose emblem; all are editable geometry.
    def emblem_vertex(x,y):
        px,py,pz=deck(x,y/width(x))
        return px,py,pz+.005
    for s in (-1,1):
        for f in (-1,1):
            outline=[(-2.37,s*.005),(-2.37+f*.030,s*.044),
                     (-2.37+f*.031,s*.068),(-2.37+f*.006,s*.035)]
            mesh("Hood | emblem blade",[emblem_vertex(x,y) for x,y in outline],
                 [(0,1,2,3)],m['badge'],trim,False)

    def glass_edge(x,requested,rail):
        if SIDE_UPPER[0][0] <= x <= SIDE_UPPER[-1][0]:
            return min(requested,side_limits(x)[0]-rail)
        return requested
    panes=[("Windshield",WINDSHIELD_FOOT,WINDSHIELD_HEADER,windshield_limit,m['glass']),
           ("Panoramic glass roof",.012,.925,lambda t:glass_edge(lerp(.012,.925,t),.764,.064),m['roofglass']),
           ("Hatch glass",.941,2.280,lambda t:lerp(.640,.685,t)/spline(GLASS_BASE,lerp(.941,2.280,t)),m['hatchglass'])]
    # Build the painted frame around real apertures so that the cockpit stays accessible.
    side_start,side_end=SIDE_UPPER[0][0],SIDE_UPPER[-1][0]
    cuts=sorted({-1.09,2.31,side_start,side_end,*[p[j] for p in panes for j in (1,2)]})
    for xa,xb in zip(cuts,cuts[1:]):
        mid=(xa+xb)/2
        p=next((p for p in panes if p[1]<mid<p[2]),None)
        side_open=side_start<mid<side_end
        for sign in (-1,1):
            def rail(a,v):
                x=lerp(xa,xb,a)
                inner=p[3]((x-p[1])/(p[2]-p[1])) if p else 0
                outer=side_limits(x)[0] if side_open else 1
                return canopy(x,sign*lerp(inner,outer,v))
            a_pillar=p and p[0]=="Windshield"
            patch("Cabin | A pillar" if a_pillar else "Cabin | painted roof frame",rail,
                  max(3,int((xb-xa)*65)),20,m['frit'] if a_pillar else m['paint'],body,sign<0)
            if side_open:
                patch("Cabin | glazing sill",lambda a,v:canopy(lerp(xa,xb,a),sign*lerp(side_limits(lerp(xa,xb,a))[1],1,v)),
                      max(3,int((xb-xa)*65)),3,m['paint'],body,sign<0)
    def pane(name,xa,xb,edge,mat):
        def surface(a,v):
            x=lerp(xa,xb,a)
            return canopy(x,(2*v-1)*edge(a),.0032)
        patch(name,surface,58,48,mat,glazing)
        rim=(points(lambda t:surface(0,t),40)+points(lambda t:surface(t,1),54)
             +points(lambda t:surface(1,1-t),40)+points(lambda t:surface(1-t,0),54))
        line(name+" | bonded seal",rim,.0026,m['frit'],glazing,True)
    for spec in panes:
        pane(*spec)
    def cowl(a,v):
        t=2*a-1
        station=WINDSHIELD_FOOT+(.061+.021*abs(t)**4)*v
        return canopy(station,t*windshield_limit((station-WINDSHIELD_FOOT)/(WINDSHIELD_HEADER-WINDSHIELD_FOOT)),.0043)
    patch("Windshield | ceramic lower border",cowl,75,4,m['frit'],glazing,True)
    def sensor_mask(a,v,offset=-.008):
        x=WINDSHIELD_HEADER-.017-.105*a
        t=(2*v-1)*(.135-.053*a)
        return canopy(x,t,offset)
    patch("Windshield | camera shroud",sensor_mask,16,12,m['frit'],glazing)
    patch("Windshield | sensor aperture",lambda a,v:sensor_mask(.30+.43*a,.48+.30*v,-.007),
          8,6,m['lampglass'],glazing)
    for offset in (-.43,.40):
        line("Windshield | resting wiper",points(lambda a:canopy(-1.025+.021*sin(pi*a),
             offset+lerp(-.38,.34,a),.005),40),.0038,m['gap'],trim)
    # Door glass meets the enamel pillars edge to edge. The B-pillar leans forward
    # at the belt, while the small rear quarter-light tapers into the metal C-pillar.
    for s,label in ((-1,"L"),(1,"R")):
        def window(x,v):
            return canopy(x,s*lerp(*side_limits(x),v),.0044)
        def stations(v):
            b=lerp(.387,.268,v)
            q=lerp(1.09,1.153,v)
            return (side_start,b-.048,b+.048,q-.011,q+.011,side_end)
        for i,(name,material) in enumerate((("front door glass","sideglass"),("black B pillar","frit"),
                  ("rear door glass","sideglass"),("quarter glass divider","frit"),("quarter-light","sideglass"))):
            def opening(a,v):
                cuts=stations(v)
                return window(lerp(cuts[i],cuts[i+1],a),v)
            patch(label+" | "+name,opening,(60,6,44,3,32)[i],18,m[material],glazing,s<0)
        def edge(a,v):
            return window(lerp(side_start,side_end,a),v)
        for v in (0,1):
            line(label+" | black window seal",points(lambda a:edge(a,v),100),.0042,m['frit'],glazing)
        for v in (0,1):
            def enamel(a,b):
                x,y,z=window(lerp(side_start,side_end,a),abs(v-lerp(0,.027,b)))
                return x,y+s*.0006,z+.0002
            patch(label+" | bonded side glass edge",enamel,95,3,m['frit'],glazing,s<0 if v==0 else s>0)
