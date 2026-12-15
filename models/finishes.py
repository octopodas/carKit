"""Shared paint, interior, trim and instrument palettes."""
import carkit

def materials(paint_rgb, second_rgb=None):
    mat = carkit.material
    M = {
        'paint': mat('Traffic paint', paint_rgb, 0, .42, **{'Coat Weight': 1, 'Coat Roughness': .045}),
        'chrome': mat('Polished chrome', (.9, .9, .9), 1, .06),
        'glass': mat('Traffic glazing', (.02, .03, .03), 0, .02),
        'lens': mat('Headlamp lens', (.9, .9, .88), 0, .03),
        'lens_amber': mat('Parking lamp lens', (.95, .93, .86), 0, .05),
        'bowl': mat('Headlamp bowl chrome', (.95, .95, .95), 1, .04),
        'bulb': mat('Lamp bulb chrome', (.9, .88, .8), 1, .1),
        'red': mat('Tail lamp ruby lens', (.42, .012, .01), 0, .12),
        'amber': mat('Indicator amber lens', (.75, .2, .01), 0, .12),
        'rubber': mat('Window rubber seal', (.012, .012, .013), 0, .55),
        'tyre': mat('Tyre rubber', (.03, .03, .032), 0, .86),
        'tyre_dark': mat('Tyre tread groove', (.012, .012, .012), 0, .9),
        'rim': mat('Wheel silver paint', (.62, .63, .64), 0, .3),
        'black': mat('Satin black trim', (.02, .021, .022), 0, .5),
        'satin': mat('Exhaust satin steel', (.45, .45, .46), 1, .35),
        'seat': mat('Seat vinyl', (.30, .06, .045), 0, .5),
        'piping': mat('Seat piping vinyl', (.20, .04, .03), 0, .55),
        'wheel': mat('Steering wheel bakelite', (.80, .77, .68), 0, .35),
        'canvas': mat('Folding roof canvas', (.03, .032, .034), 0, .82),
        'floor': mat('Floor rubber mat', (.02, .02, .02), 0, .9),
        'arch': mat('Wheel arch underseal', (.018, .018, .018), 0, .85),
        'enamel': mat('Badge enamel', (.35, .02, .02), 0, .2),
        'mirror': mat('Mirror glass chrome', (.95, .95, .95), 1, .02),
        'leather': mat('Suitcase leather', (.28, .12, .06), 0, .45),
        'strap': mat('Suitcase strap', (.10, .06, .035), 0, .6),
        'bay': mat('Engine bay satin black', (.018, .019, .02), 0, .55),
        'engine': mat('Engine block alloy', (.42, .43, .44), 1, .45),
        'wood': mat('Dashboard wood veneer', (.20, .09, .04), 0, .35),
    }
    if second_rgb: M['paint2'] = mat('Ivory roof paint', second_rgb, 0, .32)
    return M
