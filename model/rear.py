"""E29 liftback in its parked configuration, with separate flush spoiler and lighting."""
from math import pi, sin

from body import REAR, deck, end_point, rear_at
from geometry import box, lerp, line, patch, points


def spoiler(groups, mats):
    # Trace both seams on the hatch surface. Keeping its surface normals continuous
    # is what makes the stowed blade read as part of the fastback in a rear three-quarter.
    body, trim = groups["body"], groups["trim"]
    def skin(q,v):
        lead=2.324-.054*q*q
        x=lerp(lead,REAR,v)
        t=.808*q
        px,py,pz=deck(x,t)
        return px,py,pz+.0020+.0028*sin(pi*v)*(1-.55*q*q)
    patch("Spoiler | flush upper airfoil",lambda a,v:skin(2*a-1,v),94,18,mats["paint"],body,True)
    def back(a,v):
        p=skin(2*a-1,1)
        return p[0]-.0015*v,p[1],p[2]-.015*v
    patch("Spoiler | rolled trailing edge",back,94,4,mats["paint"],body,True)
    line("Hatch | leading spoiler reveal",points(lambda a:skin(2*a-1,0),86),.0028,mats["gap"],trim)
    for s in (-1,1):
        line("Hatch | spoiler side reveal",points(lambda a:skin(s,a),46),.0028,mats["gap"],trim)
    # The underside stays with the editable blade when it is selected in Blender.
    def underside(a,v):
        x,y,z=skin(2*a-1,v)
        return x,y,z-.016
    patch("Spoiler | inner airfoil",underside,94,10,mats["trim"],trim)


def badges(trim, mat):
    # Vector strokes keep the widely spaced hatch lettering independent of system fonts.
    glyphs={
        "X":[[(0,0),(1,1)],[(0,1),(1,0)]],
        "P":[[(0,0),(0,1),(.82,1),(1,.84),(1,.64),(.83,.52),(0,.52)]],
        "E":[[(1,1),(0,1),(0,0),(1,0)],[(.03,.53),(.80,.53)]],
        "N":[[(0,0),(0,1),(1,0),(1,1)]],
        "G":[[(.96,.81),(.84,1),(.14,1),(0,.84),(0,.19),(.14,0),(.9,0),(1,.13),(1,.46),(.56,.46)]],
        "7":[[(0,1),(1,1),(.40,0)]],
        "小":[[(.50,1),(.50,.08),(.39,0)],[(.24,.67),(.16,.43),(.03,.24)],
             [(.74,.68),(.85,.48),(.95,.26)]],
        "鹏":[[(0,.04),(.07,.30),(.07,.86),(.25,.86),(.25,.03),(.19,.01)],
             [(.08,.62),(.23,.62)],[(.07,.39),(.23,.39)],
             [(.28,.04),(.34,.30),(.34,.86),(.52,.86),(.52,.03),(.45,.01)],
             [(.34,.62),(.50,.62)],[(.34,.39),(.50,.39)],
             [(.74,1),(.67,.86)],[(.61,.85),(.95,.85),(.94,.59),(.85,.53)],
             [(.70,.75),(.81,.67)],[(.61,.85),(.61,.43),(.98,.43),(.94,.04),(.82,0)],
             [(.57,.23),(.86,.23)]],
    }
    def word(text,cy,z,w,h,spacing,radius,italic=False):
        origin=cy-(w*len(text)+spacing*(len(text)-1))/2
        for i,char in enumerate(text):
            for stroke in glyphs[char]:
                vertices=[]
                for x,y in stroke:
                    sy=origin+i*(w+spacing)+w*(x+(.22*y if italic else 0))
                    height=z+y*h
                    scale=rear_at(1,height)[1]
                    vertices.append(rear_at(sy/scale,height,.0085))
                line("Hatch | "+char+" emblem",vertices,radius,mat,trim)
    word("XPENG",0,.729,.023,.016,.020,.0020)
    word("P7",.598,.726,.041,.023,.008,.0027,True)
    word("小鹏",-.602,.725,.030,.025,.006,.0018)


def build_rear(groups, m):
    body, trim, lamps = [groups[key] for key in ("body","trim","lights")]
    patch("Rear | bumper",lambda a,v:end_point(REAR,2*a-1,v),128,64,m["paint"],body,True)
    spoiler(groups,m)

    # The real lamp is level across the deck; its corner modules splay out toward the bumper.
    def band(name,left,right,low,high,depth,mat,group):
        def surface(a,b):
            t=lerp(left,right,a)
            return rear_at(t,lerp(low(t),high(t),b),depth)
        return patch(name,surface,92,6,mat,group)
    band("Hatch | trailing edge seal",-.849,.849,lambda t:.899+.006*t*t,
         lambda t:.933+.006*t*t,.002,m["gap"],trim)
    band("Rear | smoked lamp carrier",-.851,.851,lambda t:.814+.004*t*t,
         lambda t:.927+.006*t*t,.004,m["lampglass"],lamps)
    band("Rear | ruby light guide",-.838,.838,lambda t:.869+.005*t*t,
         lambda t:.892+.005*t*t,.006,m["ruby"],lamps)
    band("Rear | light signature",-.832,.832,lambda t:.874+.005*t*t,
         lambda t:.886+.005*t*t,.008,m["tail"],lamps)
    band("Hatch | lower shadow seam",-.953,.953,lambda t:.479+.022*t*t,
         lambda t:.495+.022*t*t,.005,m["gap"],trim)

    def sail(z):
        return .853+.115*max(0,min(1,(.943-z)/.434))
    for s in (-1,1):
        def strip(name,z0,z1,half,offset,mat):
            def face(a,v):
                z=lerp(z0,z1,a)
                return rear_at(s*(sail(z)+(2*v-1)*half),z,offset)
            patch(name,face,46,4,mat,lamps,s>0)
        strip("Rear | corner cassette",.501,.935,.030,.005,m["lampglass"])
        for low,high in ((.522,.832),(.901,.935)):
            strip("Rear | corner ruby glass",low,high,.012,.009,m["ruby"])
            strip("Rear | swept light return",low+.004,high-.004,.006,.011,m["tail"])
        def deck_rail(a):
            x=lerp(2.210,REAR,a)
            t=s*lerp(.805,.853,a)
            p=deck(x,t)
            return p[0],p[1],p[2]+.003
        line("Hatch | upper lamp seal",points(deck_rail,40),.008,m["lampglass"],lamps)
        line("Hatch | upper lamp return",[(x,y,z+.006) for x,y,z in points(lambda a:deck_rail(.55+.45*a),24)],
             .0038,m["tail"],lamps)
        line("Rear | bumper side joint",points(lambda a:rear_at(s*lerp(sail(.869)+.025,1,a),
             .869,.0008),28),.0016,m["gap"],trim)

    # One clean bumper ledge, with body-coloured aero cheeks inset below its black shoulders.
    band("Rear | wraparound lower valance",-1,1,lambda t:.225+.006*t*t,
         lambda t:.482+.024*t*t,.004,m["trim"],trim)
    for s in (-1,1):
        def cheek(a,v):
            t=lerp(.324+.008*v,lerp(.929,.751,v),a)
            z=lerp(.272+.008*a,.417+.010*a,v)
            return rear_at(s*t,z,.011+.018*sin(pi*v)*sin(pi*a))
        patch("Rear | folded aero cheek",cheek,44,15,m["paint"],body,s<0)
        def reflector(a,b):
            t=lerp(.357,.749,a)
            return rear_at(s*t,.430+.008*a+(b-.5)*.012,.013)
        patch("Rear | passive bumper reflector",reflector,32,3,m["ruby"],lamps,s<0)
        def marker(a,v):
            t=s*lerp(.293,.349,a)
            return rear_at(t,.432+.014*(v-.5),.014)
        patch("Rear | ADS lens, standby",marker,8,3,m["mirror"],lamps,s<0)
    band("Rear | undertray lip",-.959,.959,lambda t:.226+.007*t*t,
         lambda t:.253+.010*t*t,.015,m["blackchrome"],trim)
    for t in (-.69,-.37,.37,.69):
        x,y,z=rear_at(t,.240,.002)
        box("Rear | undertray guide",(x-.043,y,z-.009),(.082,.009,.026),m["trim"],trim,.003)
    band("Rear | reversing lens",-.064,.064,lambda t:.241,lambda t:.250,.019,m["mirror"],lamps)
    badges(trim,m["gunmetal"])
