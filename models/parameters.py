"""Starting proportions in metres. Only the editable road-car template uses these."""
import math

STYLES = {
    # length, width, height, wheelbase, wheel radius, cabin start, cabin end, roof start, roof end
    'coupe': (4.40, 1.83, 1.34, 2.64, .325, -.23, .36, -.095, .175),
    'saloon': (4.62, 1.80, 1.47, 2.76, .33, -.25, .345, -.125, .225),
    'wagon': (4.72, 1.85, 1.55, 2.82, .345, -.25, .439, -.125, .39),
    'hatch': (3.85, 1.75, 1.49, 2.45, .305, -.26, .44, -.135, .355)
}
KEYS = ('length', 'width', 'height', 'wheelbase', 'wheel_radius',
        'cowl', 'deck', 'roof_front', 'roof_rear')

def parameters(style, **overrides):
    cfg = dict(zip(KEYS, STYLES[style]))
    for key in ('length', 'width', 'height', 'wheelbase', 'wheel_radius'):
        if overrides.get(key) is not None:
            cfg[key] = overrides[key]
    if overrides.get('wheelbase') is None:
        cfg['wheelbase'] = round(cfg['length']*STYLES[style][3]/STYLES[style][0], 4)
    if overrides.get('wheel_radius') is None:
        cfg['wheel_radius'] = round(cfg['height']*STYLES[style][4]/STYLES[style][2], 4)
    cfg['track'] = overrides.get('track') if overrides.get('track') is not None else round(cfg['width']*.85, 4)
    cfg['tyre_width'] = round(cfg['width']*.113, 4)
    validate(cfg)
    return cfg

def validate(data):
    for k in (*KEYS, 'track', 'tyre_width'):
        if type(data.get(k)) not in (int,float) or not math.isfinite(data[k]):
            raise ValueError(f'{k} needs a finite number')
    l, w, h, wb, r, a, b, c, d = (data[k] for k in KEYS)
    if not (l > 0 and w > 0 and h > 0 and r > 0):
        raise ValueError('dimensions must be positive')
    if not (.7*w <= data['track'] <= w-data['tyre_width'] and .05*w <= data['tyre_width'] < .25*w):
        raise ValueError('check track and tyre_width against body width')
    if not (.52*l <= wb < l-2.7*r and .14*h < r < .285*h and r < .098*l):
        raise ValueError('wheelbase or wheel radius leaves too little room for the arches or door')
    if not (-.34 < a < c < 0 < d < b < .46):
        raise ValueError('cabin stations should follow cowl < roof_front < 0 < roof_rear < deck')
